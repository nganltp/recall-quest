const icons = {
  trash: '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/>',
  code: '<path d="m8 5-6 7 6 7M16 5l6 7-6 7M14 3l-4 18"/>',
  calculator: '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 6h8M8 11h1M15 11h1M8 15h1M15 15h1M8 19h1M15 19h1"/>',
  flask: '<path d="M9 3h6M10 3v7L4 20a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1l-6-10V3M7 16h10"/>',
  globe: '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  music: '<path d="M9 18V5l11-2v13M9 8l11-2"/><ellipse cx="6" cy="18" rx="3" ry="2"/><ellipse cx="17" cy="16" rx="3" ry="2"/>',
  leaf: '<path d="M20 3C6 2 2 8 5 16c8 7 16-2 15-13ZM3 22 16 8"/>',
  palette: '<path d="M21 12a9 9 0 1 0-9 9h2a2 2 0 0 0 1-4 2 2 0 0 1 1-4h3a2 2 0 0 0 2-1Z"/><circle cx="8" cy="8" r="1"/><circle cx="13" cy="6" r="1"/><circle cx="17" cy="9" r="1"/>',
  briefcase: '<rect x="3" y="7" width="18" height="14" rx="2"/><path d="M8 7V3h8v4M3 12h18M10 12v3h4v-3"/>',
  brain: '<path d="M12 18V5a3 3 0 0 0-5.8-1A4 4 0 0 0 3 10a4 4 0 0 0 0 7 4 4 0 0 0 7 3M6 8a3 3 0 0 0 3-3M6 14a3 3 0 0 1-3-3M8 17a3 3 0 0 0 4-3M12 8h4l2-3M12 12h9M12 17h5l2 4"/><circle cx="19" cy="3" r="1"/><circle cx="21" cy="12" r="1"/><circle cx="20" cy="22" r="1"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  book: '<path d="M12 5v16M3 3l9 2 9-2v16l-9 2-9-2zM7 4v15M17 4v15"/>',
  swords: '<path d="m3 3 5 1 12 12-4 4L4 8zM14 17l7-7M3 21l4-4M3 16l5 5M14 7l6-4 1 5-4 4"/>',
  chart: '<path d="M4 21V12h3v9M11 21V4h3v17M18 21V8h3v13"/>',
  mistakes: '<path d="M14 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h13v11M8 3v13M16 17l5 5M21 17l-5 5"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V6a4 4 0 0 1 8 0v4M12 14v3"/>',
  zap: '<path d="m13 2-10 12h8l-1 8 11-13h-8l1-7z"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  network: '<circle cx="12" cy="4" r="2"/><circle cx="4" cy="20" r="2"/><circle cx="12" cy="20" r="2"/><circle cx="20" cy="20" r="2"/><path d="M12 6v12M4 18v-6h16v6"/>',
  eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  message: '<path d="M21 11a9 9 0 0 1-9 9H3l2-5A9 9 0 1 1 21 11Z"/><path d="M8 9h8M8 13h5"/>',
  sparkles: '<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5zM21 2v4M19 4h4"/>',
  search: '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>'
};
const main = document.querySelector('main');
const icon = name => name === '' ? '' : `<svg viewBox="0 0 24 24" aria-hidden="true">${icons[name] || icons.book}</svg>`;
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
let account, isAdmin=false;
let routeVersion = 0;
let pendingJob = sessionStorage.getItem('generationJob');
let polling = false;
let availableIcons = ['book','brain','code','network','eye','message','calculator','flask','globe','music','chart','leaf','palette','briefcase'];
function paintIcons(){ document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon)); }
async function api(path, options){
  const response = await fetch(`/api${path}`, options);
  const type = response.headers.get('content-type') || '';
  if (!type.includes('application/json')) throw new Error('Start the application with python -m backend to connect to the database.');
  const data = await response.json();
  if (!response.ok) {
    if(response.status===401 && account)location.reload();
    const error = new Error(data.error || 'The request failed. Please retry.');
    error.status = response.status;
    throw error;
  }
  return data;
}
function paths(items, allowDelete=false){
  return items.map(s => `${allowDelete ? '<div class="subject-list-row">' : ''}<a class="path" href="#subject/${s.id}" style="--accent:var(--purple)"><span class="path-icon">${icon(s.icon ?? 'book')}</span><div class="path-body"><h3>${escapeHTML(s.name)}</h3><span class="stat-label">${s.topic_count} topics · ${s.subtopic_count} subtopics · ${s.question_count} questions</span></div></a>${allowDelete ? `<button type="button" class="delete-subject-icon" data-delete-subject="${s.id}" aria-label="Delete ${escapeHTML(s.name)}" title="Delete subject">${icon('trash')}</button></div>` : ''}`).join('');
}
function emptyLibrary(){if(!isAdmin)return '<div class="empty">No subjects available yet.</div>'; return '<div class="empty">Your library is empty. Add a subject to generate its curriculum and questions.</div>'; }
function clearPendingJob(id){
  if(pendingJob === id){
    pendingJob=null;
    sessionStorage.removeItem('generationJob');
  }
}
async function pollJob(){
  if(polling || !pendingJob) return;
  polling = true;
  try {
    while(pendingJob){
      const watchedId = pendingJob;
      const job = await api(`/jobs/${watchedId}`);
      if(pendingJob !== watchedId) continue;
      const status = document.querySelector('#job-progress');
      if(status && location.hash === `#review/${watchedId}`) status.textContent=job.message;
      if(!['queued','running'].includes(job.status)){
        clearPendingJob(watchedId);
        if(location.hash === `#review/${watchedId}` || location.hash === '#library') await route();
        break;
      }
      await new Promise(resolve=>setTimeout(resolve,1500));
    }
  }catch(error){
    const status=document.querySelector('#job-progress');
    if(status) status.textContent=error.message;
  }
  finally{polling=false;}
}
function watchJob(id){pendingJob=id;sessionStorage.setItem('generationJob',id);pollJob();}
function iconPicker(selected){return `<div class="icon-picker" role="group" aria-label="Subject icon">${availableIcons.map(name=>`<button type="button" class="icon-option" data-icon-choice="${name}" aria-label="${name}" title="${name}" aria-pressed="${name===selected}">${icon(name)}</button>`).join('')}</div>`;}
async function editIcon(subjectId, selected){
  const dialog=document.createElement('dialog');dialog.className='subject-dialog';
  dialog.innerHTML=`<h2>Choose subject icon</h2>${iconPicker(selected)}<p role="alert" id="icon-error"></p><div class="dialog-actions"><button class="secondary remove" id="remove-icon">Remove icon</button><button class="secondary" id="close-icon">Cancel</button><button class="primary" id="save-icon">Save icon</button></div>`;
  document.body.append(dialog);dialog.onclose=()=>dialog.remove();
  dialog.querySelector('#close-icon').onclick=()=>dialog.close();
  dialog.querySelectorAll('[data-icon-choice]').forEach(button=>button.onclick=()=>{selected=button.dataset.iconChoice;dialog.querySelectorAll('[data-icon-choice]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));});
  async function save(value){
    const buttons=[...dialog.querySelectorAll('button')];buttons.forEach(button=>button.disabled=true);
    try{await api(`/subjects/${subjectId}/icon`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({icon:value})});dialog.close();await route();}
    catch(error){dialog.querySelector('#icon-error').textContent=error.message;buttons.forEach(button=>button.disabled=false);}
  }
  dialog.querySelector('#save-icon').onclick=()=>save(selected);
  dialog.querySelector('#remove-icon').onclick=()=>save('');
  dialog.showModal();
}
function openSubjectForm(){
  const dialog = document.createElement('dialog');
  dialog.className = 'subject-dialog';
  dialog.innerHTML = `<form id="subject-form"><h2>Add a subject</h2><p class="lesson-text">Enter what you want to learn. Create a subject draft first. Choose its suggested icon, then decide when to generate a curriculum.</p><label for="subject-name">Subject name</label><input id="subject-name" name="subject" required maxlength="120" placeholder="e.g. Python programming" autocomplete="off"><p class="footnote">You will approve each generation and saving step separately.</p><p id="form-error" class="error-message" role="alert"></p><div class="dialog-actions"><button type="button" class="secondary" id="cancel">Cancel</button><button class="primary" type="submit">Create subject draft</button></div></form>`;
  document.body.append(dialog);
  dialog.addEventListener('close',()=>dialog.remove());
  dialog.querySelector('#cancel').onclick=()=>dialog.close();
  dialog.querySelector('form').onsubmit=async event=>{
    event.preventDefault();
    const button=dialog.querySelector('[type=submit]');
    button.disabled=true;
    try {
      const {job_id}=await api('/subjects',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({subject:dialog.querySelector('input').value.trim()})});
      dialog.close();
      location.hash=`#review/${job_id}`;
    } catch(error){ dialog.querySelector('#form-error').textContent=error.message; button.disabled=false; }
  };
  dialog.showModal();
}
function library(subjects, jobs=[]){
  main.innerHTML=`<div class="section-heading"><h1>Knowledge Library</h1><button class="primary" id="add-subject">+ Add subject</button></div><p class="intro">Everything you’re learning, in one place.</p><div class="draft-list">${jobs.map(job=>`<a class="path draft-card" href="#review/${job.id}"><span class="path-icon">${icon(job.icon)}</span><div class="path-body"><h3>${escapeHTML(job.subject)}</h3><span class="stat-label">${escapeHTML(job.message || job.status)}</span></div><span class="text-link">Open draft</span></a>`).join('')}</div><div class="library-toolbar"><label class="search-wrap"><span data-icon="search"></span><input type="search" placeholder="Search subjects…" aria-label="Search subjects"></label></div><div class="section-heading"><h2>Your subjects</h2><span id="subject-count" class="text-link">${subjects.length} subjects</span></div><div class="paths" id="library-results">${paths(subjects,isAdmin) || emptyLibrary()}</div>`;
  if(!isAdmin)document.querySelector('#add-subject').remove();
  else document.querySelector('#add-subject').onclick=openSubjectForm;
  document.querySelector('#library-results').onclick=event=>{const button=event.target.closest('[data-delete-subject]');if(button)deleteSubjectDialog(subjects.find(subject=>subject.id===Number(button.dataset.deleteSubject)));};
  document.querySelector('input').oninput=event=>{
    const filtered=subjects.filter(s=>s.name.toLowerCase().includes(event.target.value.trim().toLowerCase()));
    document.querySelector('#library-results').innerHTML=paths(filtered,isAdmin) || '<p class="empty">No matching subjects.</p>';
    document.querySelector('#subject-count').textContent=`${filtered.length} subjects`;
  };
}
function overview(subjects, progress){
  const topics=subjects.reduce((total,s)=>total+s.topic_count,0);
  const questions=subjects.reduce((total,s)=>total+s.question_count,0);
  main.innerHTML=`<h1>Welcome back!</h1><p class="intro">Your progress · ${progress.correct} correct out of ${progress.answers} answers</p><section class="continue-card"><p class="eyebrow">${icon('sparkles')} Master what you know</p><h2>Your next quest starts here.</h2><p class="topic">Build your library, then put your knowledge into practice.</p><div class="card-footer"><a class="primary" href="#library">Explore knowledge library</a></div></section><section class="stats">${[[subjects.length,'Subjects','book'],[topics,'Topics','network'],[questions,'Questions','check']].map(([value,label,symbol])=>`<div class="stat" style="--accent:var(--purple)"><span data-icon="${symbol}"></span><div class="stat-value">${value}</div><div class="stat-label">${label}</div></div>`).join('')}</section><div class="section-heading"><h2>Your subjects</h2><a class="text-link" href="#library">View library</a></div><div class="paths">${paths(subjects) || emptyLibrary()}</div>`;
}
function curriculumEditor(jobId, job){
  const storageKey = `curriculumDraft:${jobId}`;
  let draft = job.curriculum;
  try { draft = JSON.parse(sessionStorage.getItem(storageKey)) || draft; } catch { /* Use the server draft when local storage is invalid. */ }
  function remember(){sessionStorage.setItem(storageKey,JSON.stringify(draft));}
  function render(){
    main.innerHTML=`<a class="back-link" href="#library">Back to library</a><h1>Review curriculum</h1><p class="intro">${escapeHTML(job.subject)} · Add, remove, or rename topics and subtopics.</p><p class="review-notice">Approve and save this curriculum first. You can generate questions in the next step.</p><form id="curriculum-form"><div id="topic-editor" class="paths">${draft.topics.map((topic,i)=>`<section class="practice-card"><div class="editor-row"><label class="editor-label">Topic ${i+1}<input required maxlength="200" data-topic="${i}" value="${escapeHTML(topic.name)}"></label><button type="button" class="secondary remove" data-remove-topic="${i}" aria-label="Remove topic ${i+1}">Remove topic</button></div><div class="editor-subtopics">${topic.subtopics.map((name,j)=>`<div class="editor-row"><label class="editor-label">Subtopic ${j+1}<input required maxlength="200" data-parent="${i}" data-subtopic="${j}" value="${escapeHTML(name)}"></label><button type="button" class="secondary remove" data-remove-subtopic="${i}:${j}" aria-label="Remove subtopic ${j+1} from topic ${i+1}">Remove</button></div>`).join('')}</div><button type="button" class="secondary" data-add-subtopic="${i}">+ Add subtopic</button></section>`).join('')}</div><button type="button" class="secondary add-topic" id="add-topic">+ Add topic</button><p id="review-feedback" role="status">${escapeHTML(job.message)}</p><div class="review-actions"><button type="button" class="secondary remove" id="discard-draft">Discard draft</button><button type="button" class="secondary" id="save-draft">Save draft</button><button type="submit" class="primary">Approve &amp; save curriculum</button></div></form><p class="footnote">Saved drafts are stored in your database. Unsaved edits are kept in this browser tab.</p>`;
    document.querySelectorAll('[data-topic]').forEach(input=>input.oninput=()=>{draft.topics[Number(input.dataset.topic)].name=input.value;remember();});
    document.querySelectorAll('[data-subtopic]').forEach(input=>input.oninput=()=>{draft.topics[Number(input.dataset.parent)].subtopics[Number(input.dataset.subtopic)]=input.value;remember();});
    document.querySelectorAll('[data-remove-topic]').forEach(button=>button.onclick=()=>{draft.topics.splice(Number(button.dataset.removeTopic),1);remember();render();});
    document.querySelectorAll('[data-remove-subtopic]').forEach(button=>button.onclick=()=>{const [i,j]=button.dataset.removeSubtopic.split(':').map(Number);draft.topics[i].subtopics.splice(j,1);remember();render();});
    document.querySelectorAll('[data-add-subtopic]').forEach(button=>button.onclick=()=>{const i=Number(button.dataset.addSubtopic);draft.topics[i].subtopics.push('');remember();render();document.querySelectorAll(`[data-parent="${i}"]`)[draft.topics[i].subtopics.length-1].focus();});
    document.querySelector('#add-topic').onclick=()=>{draft.topics.push({name:'',subtopics:['']});remember();render();document.querySelector(`[data-topic="${draft.topics.length-1}"]`).focus();};
    async function submit(action){
      const form=document.querySelector('#curriculum-form');
      if(action!=='discard' && !form.reportValidity())return;
      const buttons=[...form.querySelectorAll('button')];
      buttons.forEach(button=>button.disabled=true);
      try{
        await api(`/jobs/${jobId}/${action}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(draft)});
        if(action==='draft'){
          document.querySelector('#review-feedback').textContent='Draft saved. You can continue editing before approval.';
        }else{
          sessionStorage.removeItem(storageKey);
          clearPendingJob(jobId);
          if(action==='discard') location.hash='#library'; else await route();
        }
      }catch(error){document.querySelector('#review-feedback').textContent=error.message;}
      finally{buttons.forEach(button=>button.disabled=false);}
    }
    document.querySelector('#save-draft').onclick=()=>submit('draft');
    document.querySelector('#discard-draft').onclick=()=>submit('discard');
    addReviewJumpButton(document.querySelector('#curriculum-form'));
    document.querySelector('#curriculum-form').onsubmit=event=>{event.preventDefault();submit('approve');};
  }
  render();
}
function subjectView(subject){
  const hasQuestions=subject.topics.some(topic=>topic.subtopics.some(sub=>sub.question_count>0));
  main.innerHTML=`<a class="back-link" href="#library">Back to library</a><div class="subject-title"><button type="button" class="subject-icon-button" id="edit-icon" aria-label="${subject.icon ? 'Edit subject icon' : 'Add subject icon'}" title="${subject.icon ? 'Edit icon' : 'Add icon'}">${subject.icon ? icon(subject.icon) : '<span aria-hidden="true">+</span>'}</button><h1>${escapeHTML(subject.name)}</h1><a class="primary" href="#practice/${subject.id}">Practice this subject</a></div><p class="intro">Your curriculum</p><div class="paths">${subject.topics.map(topic=>`<section class="practice-card"><div class="section-heading"><h2>${escapeHTML(topic.name)}</h2></div><ul class="subtopics">${topic.subtopics.map(sub=>`<li><span>${escapeHTML(sub.name)}</span><span class="stat-label">${sub.question_count} questions</span></li>`).join('')}</ul></section>`).join('') || '<p class="empty">No curriculum has been saved for this subject yet.</p>'}</div><div class="practice-actions">${!hasQuestions && subject.topics.length ? '<button class="secondary" id="generate-subject-questions">Generate questions</button>' : ''}</div><p id="subject-error" role="alert"></p>`;
  if(!isAdmin){
    document.querySelector('#edit-icon').remove();
    document.querySelector('#generate-subject-questions')?.remove();
    return;
  }
  document.querySelector('#edit-icon').onclick=()=>editIcon(subject.id,subject.icon);
  const generateButton=document.querySelector('#generate-subject-questions');
  if(generateButton)generateButton.onclick=async event=>{event.target.disabled=true;try{const {job_id}=await api(`/subjects/${subject.id}/generate-questions`,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});location.hash=`#review/${job_id}`;}catch(error){document.querySelector('#subject-error').textContent=error.message;event.target.disabled=false;}};
}
function practice(questions){
  let index=0,score=0,session=null;
  function render(){
    if(!questions.length){main.innerHTML='<h1>Practice</h1><p class="empty">No supported single-choice questions available yet.</p><a class="primary" href="#library">Open knowledge library</a>';return;}
    if(index===questions.length){main.innerHTML=`<h1>Practice complete!</h1><section class="practice-card"><h2>${score} of ${questions.length} correct</h2><p class="footnote">Results saved to your account.</p><button class="primary" id="restart">Practice again</button></section>`;document.querySelector('#restart').onclick=()=>{index=0;score=0;session=null;render();};return;}
    const q=questions[index];
    main.innerHTML=`<h1>Practice</h1><p class="intro">${escapeHTML(q.subject_name)} · ${escapeHTML(q.subtopic_name)}</p><section class="practice-card"><div class="practice-top">Question ${index+1} / ${questions.length}</div><h2>${escapeHTML(q.content)}</h2><div class="answers">${q.options.map((option,i)=>`<button class="answer" data-answer="${i}">${escapeHTML(option)}</button>`).join('')}</div><p class="feedback" id="feedback" aria-live="polite"></p><div class="practice-actions"><button class="primary" id="next" hidden>Continue</button></div></section><p class="footnote">Each answer is saved to your account.</p>`;
    document.querySelectorAll('[data-answer]').forEach(button=>button.onclick=async()=>{
      const selected=Number(button.dataset.answer);
      const answers=main.querySelectorAll('[data-answer]');
      const feedback=main.querySelector('#feedback');
      answers.forEach(b=>b.disabled=true);
      try{
        const result=await postJSON('/answers',{question:q.id,choice:selected,session,last:index===questions.length-1});
        if(!feedback.isConnected)return;
        session=result.session;
      }catch(error){
        feedback.textContent=error.message;
        answers.forEach(b=>b.disabled=false);
        return;
      }
      if(selected===q.correct_answer)score++;
      document.querySelectorAll('[data-answer]').forEach(b=>{b.disabled=true;if(Number(b.dataset.answer)===q.correct_answer)b.classList.add('correct');});
      if(selected!==q.correct_answer)button.classList.add('wrong');
      document.querySelector('#feedback').textContent=`${selected===q.correct_answer?'Correct!':'Not quite.'} ${q.explanation || ''}`;
      document.querySelector('#next').hidden=false;
    });
    document.querySelector('#next').onclick=()=>{index++;render();};
  }
  render();
}
async function route(){
  const version=++routeVersion;
  const [page,id]=location.hash.slice(1).split('/');
  const active=['subject','review'].includes(page)?'library':['library','practice'].includes(page)?page:'overview';
  document.querySelectorAll('[data-page]').forEach(link=>{if(link.dataset.page===active)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');});
  document.title=`${active==='library'?'Knowledge Library':active==='practice'?'Practice':'Overview'} · Recall Quest`;
  main.innerHTML='<p class="empty" role="status">Loading your knowledge…</p>';
  try{
    if(page==='users' && isAdmin){
      const result=await api('/users');
      if(version===routeVersion)userList(result.users);
    }else if(page==='review' && isAdmin){
      const job=await api(`/jobs/${encodeURIComponent(id)}`);
      if(version!==routeVersion)return;
      if(job.status==='curriculum_review') curriculumEditor(id,job);
      else if(job.status==='questions_review') questionEditor(id,job);
      else jobView(id,job);
    }else if(page==='subject'){
      const subject=await api(`/subjects/${encodeURIComponent(id)}`);
      if(version!==routeVersion)return;
      subjectView(subject);
    }else if(page==='practice'){
      const data=await api(`/questions${id?`?subject_id=${encodeURIComponent(id)}`:''}`);
      if(version!==routeVersion)return;
      practice(data.questions);
    }else{
      const [{subjects},{jobs},progress]=await Promise.all([api('/subjects'),isAdmin?api('/jobs'):{jobs:[]},api('/progress')]);
      if(version!==routeVersion)return;
      if(active==='library')library(subjects,jobs);else overview(subjects,progress);
    }
    paintIcons();
  }catch(error){
    if(version!==routeVersion)return;
    main.innerHTML=`<h1>Unable to load content</h1><p class="error-message" role="alert">${escapeHTML(error.message)}</p><button class="primary" id="retry">Retry</button>`;
    document.querySelector('#retry').onclick=route;
  }
}
function jobView(id, job){
  const running=['queued','running'].includes(job.status);
  const setup=job.status==='setup';
  const saved=job.status==='curriculum_saved';
  main.innerHTML=`<a class="back-link" href="#library">Back to library</a><h1>${escapeHTML(job.subject)}</h1><p class="intro">${setup?'Choose an icon for your subject.':saved?'Your approved curriculum is saved.':'Subject workflow'}</p><section class="practice-card"><p id="job-progress" role="status">${escapeHTML(job.message)}</p>${setup?iconPicker(job.icon):`<span class="subject-symbol">${icon(job.icon)}</span>`}${setup?'<p class="footnote">An icon was suggested from the subject name. You can choose another one.</p>':''}<div class="review-actions">${setup?'<button class="primary" id="start-stage">Generate curriculum</button>':saved?'<button class="primary" id="start-stage">Generate questions</button>':''}${job.subject_id?`<a class="secondary" href="#subject/${job.subject_id}">View saved subject</a>`:''}${!running&&!['completed','discarded'].includes(job.status)?'<button class="secondary" id="discard-job">Discard draft</button>':''}</div><p id="stage-error" role="alert"></p></section>`;
  const post=async(action,data={})=>api(`/jobs/${id}/${action}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  document.querySelectorAll('[data-icon-choice]').forEach(button=>button.onclick=async()=>{
    const buttons=[...document.querySelectorAll('[data-icon-choice],#start-stage')];buttons.forEach(b=>b.disabled=true);
    try{await post('icon',{icon:button.dataset.iconChoice});job.icon=button.dataset.iconChoice;document.querySelectorAll('[data-icon-choice]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));}
    catch(error){document.querySelector('#stage-error').textContent=error.message;}
    finally{buttons.forEach(b=>b.disabled=false);}
  });
  const start=document.querySelector('#start-stage');
  if(start)start.onclick=async()=>{start.disabled=true;try{await post(setup?'generate-curriculum':'generate-questions');await route();}catch(error){document.querySelector('#stage-error').textContent=error.message;start.disabled=false;}};
  const discard=document.querySelector('#discard-job');
  if(discard)discard.onclick=async()=>{try{await post('discard');clearPendingJob(id);location.hash='#library';}catch(error){document.querySelector('#stage-error').textContent=error.message;}};
  if(running)watchJob(id);
}

function questionEditor(jobId,job){
  const key=`questionDraft:${jobId}`;
  let groups=job.questions;
  try{groups=JSON.parse(sessionStorage.getItem(key))||groups;}catch{/* Use the saved draft. */}
  const remember=()=>sessionStorage.setItem(key,JSON.stringify(groups));
  function render(){
    main.innerHTML=`<a class="back-link" href="#library">Back to library</a><h1>Review questions</h1><p class="intro">${escapeHTML(job.subject)} · Edit questions, options, correct answers, and explanations before saving.</p><form id="questions-form"><div class="paths">${groups.map((group,g)=>{
      const topic=job.curriculum.topics[group.topic_index];
      return `<section class="practice-card"><h2>${escapeHTML(topic.name)} · ${escapeHTML(topic.subtopics[group.subtopic_index])}</h2>${group.questions.map((q,i)=>`<fieldset class="question-edit"><legend>Question ${i+1}</legend><label>Question<textarea required data-g="${g}" data-q="${i}" data-field="content">${escapeHTML(q.content)}</textarea></label>${q.options.map((option,o)=>`<label>Option ${o+1}<input required data-g="${g}" data-q="${i}" data-option="${o}" value="${escapeHTML(option)}"></label>`).join('')}<div class="editor-row"><label>Correct answer<select data-g="${g}" data-q="${i}" data-field="correct_answer">${q.options.map((_,o)=>`<option value="${o}" ${q.correct_answer===o?'selected':''}>Option ${o+1}</option>`).join('')}</select></label><label>Difficulty<select data-g="${g}" data-q="${i}" data-field="difficulty">${['easy','medium','hard'].map(d=>`<option ${q.difficulty===d?'selected':''}>${d}</option>`).join('')}</select></label></div><label>Explanation<textarea required data-g="${g}" data-q="${i}" data-field="explanation">${escapeHTML(q.explanation)}</textarea></label><button type="button" class="secondary remove" data-remove-question="${g}:${i}">Remove question</button></fieldset>`).join('')}<button type="button" class="secondary" data-add-question="${g}">+ Add question</button></section>`;
    }).join('')}</div><p id="question-feedback" role="status">${escapeHTML(job.message)}</p><div class="review-actions"><button type="button" class="secondary" id="discard-questions">Discard question draft</button><button type="button" class="secondary" id="save-question-draft">Save draft</button><button type="submit" class="primary">Approve &amp; save questions</button></div></form>`;
    document.querySelectorAll('[data-field],[data-option]').forEach(input=>input.oninput=()=>{const q=groups[Number(input.dataset.g)].questions[Number(input.dataset.q)];if(input.dataset.option!==undefined)q.options[Number(input.dataset.option)]=input.value;else q[input.dataset.field]=input.dataset.field==='correct_answer'?Number(input.value):input.value;remember();});
    document.querySelectorAll('[data-remove-question]').forEach(button=>button.onclick=()=>{const[g,i]=button.dataset.removeQuestion.split(':').map(Number);groups[g].questions.splice(i,1);remember();render();});
    document.querySelectorAll('[data-add-question]').forEach(button=>button.onclick=()=>{groups[Number(button.dataset.addQuestion)].questions.push({content:'',options:['','','',''],correct_answer:0,explanation:'',difficulty:'medium'});remember();render();});
    async function submit(action){
      const form=document.querySelector('#questions-form');if(action!=='discard'&&!form.reportValidity())return;
      const buttons=[...form.querySelectorAll('button')];buttons.forEach(b=>b.disabled=true);
      try{await api(`/jobs/${jobId}/${action}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({questions:groups})});
        if(action==='question-draft')document.querySelector('#question-feedback').textContent='Question draft saved.';
        else{sessionStorage.removeItem(key);clearPendingJob(jobId);location.hash=`#subject/${job.subject_id}`;}
      }catch(error){document.querySelector('#question-feedback').textContent=error.message;}
      finally{buttons.forEach(b=>b.disabled=false);}
    }
    addReviewJumpButton(document.querySelector('#questions-form'));
    document.querySelector('#questions-form').onsubmit=e=>{e.preventDefault();submit('save-questions');};
    document.querySelector('#save-question-draft').onclick=()=>submit('question-draft');
    document.querySelector('#discard-questions').onclick=()=>submit('discard');
  }
  render();
}


function addReviewJumpButton(form){
  const button=document.createElement('button');
  button.type='button';
  button.className='review-jump-button';
  button.textContent='Jump to bottom';
  button.setAttribute('aria-label','Jump to review actions at the bottom of the page');
  button.onclick=()=>{
    const actions=form.querySelector('.review-actions');
    actions.tabIndex=-1;
    actions.focus({preventScroll:true});
    main.scrollTo({top:main.scrollHeight,behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
  };
  main.append(button);
}


function deleteSubjectDialog(subject){
  const dialog=document.createElement('dialog');dialog.className='subject-dialog';
  dialog.innerHTML=`<h2>Delete subject?</h2><p class="lesson-text">Delete “${escapeHTML(subject.name)}”, its ${subject.topic_count} topics, ${subject.subtopic_count} subtopics, ${subject.question_count} questions, and related drafts? This cannot be undone.</p><p class="error-message" id="delete-subject-error" role="alert"></p><div class="dialog-actions"><button class="secondary" id="cancel-subject-delete">Cancel</button><button class="primary" id="confirm-subject-delete">Delete subject</button></div>`;
  document.body.append(dialog);dialog.onclose=()=>dialog.remove();
  dialog.querySelector('#cancel-subject-delete').onclick=()=>dialog.close();
  dialog.querySelector('#confirm-subject-delete').onclick=async()=>{
    const button=dialog.querySelector('#confirm-subject-delete');button.disabled=true;
    try{await api(`/subjects/${subject.id}/delete`,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});dialog.close();await route();}
    catch(error){dialog.querySelector('#delete-subject-error').textContent=error.message;button.disabled=false;}
  };
  dialog.showModal();dialog.querySelector('#cancel-subject-delete').focus();
}


function initializeSidebarToggle(){
  const button=document.querySelector('#sidebar-toggle');
  const sidebar=document.querySelector('#workspace-sidebar');
  const workspace=document.querySelector('.workspace');
  function setCollapsed(collapsed){
    sidebar.hidden=collapsed;
    workspace.classList.toggle('sidebar-collapsed',collapsed);
    button.setAttribute('aria-expanded',String(!collapsed));
    button.setAttribute('aria-label',collapsed?'Show sidebar':'Hide sidebar');
    button.title=collapsed?'Show sidebar':'Hide sidebar';
  }
  try{setCollapsed(localStorage.getItem('sidebarCollapsed')==='true');}
  catch{setCollapsed(false);}
  button.onclick=()=>{
    const collapsed=!sidebar.hidden;
    setCollapsed(collapsed);
    try{localStorage.setItem('sidebarCollapsed',String(collapsed));}catch{/* Navigation remains usable when storage is unavailable. */}
  };
}

function postJSON(path,data={}){
  return api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
}

function userList(users){
  document.title='Users · Recall Quest';
  main.innerHTML='<h1>Users</h1><p class="intro">Changing access signs the account out immediately.</p><div class="paths"></div><p role="alert"></p>';
  for(const user of users){
    const row=document.createElement('section');
    row.className='practice-card user-row';
    row.innerHTML=`<strong>${escapeHTML(user.email)}</strong><span>${user.role} · ${user.disabled?'Disabled':'Active'}</span>`;
    if(user.id!==account.id){
      const actions=[
        [user.role==='admin'?'Make user':'Make admin',{role:user.role==='admin'?'user':'admin'}],
        [user.disabled?'Enable':'Disable',{disabled:!user.disabled}]
      ];
      for(const [label,change] of actions){
        const button=document.createElement('button');
        button.className='secondary';
        button.textContent=label;
        button.onclick=async()=>{
          if(!confirm(`${label} — ${user.email}?`))return;
          button.disabled=true;
          try{
            await postJSON('/users',{id:user.id,role:user.role,disabled:user.disabled,...change});
            await route();
          }catch(error){
            row.parentElement?.parentElement.querySelector('[role=alert]').replaceChildren(error.message);
            button.disabled=false;
          }
        };
        row.append(button);
      }
    }
    main.querySelector('.paths').append(row);
  }
}

function signIn({clientId,nonce}){
  sessionStorage.clear();
  main.innerHTML=`<section class="practice-card login-card">
    <span class="brand-icon">${icon('brain')}</span><h1>Sign in to Recall Quest</h1>
    <p class="intro">Explore the library, practice and track your progress.</p>
    <div id="google-login"></div><p role="alert"></p>
    <button class="secondary" hidden>Try again</button></section>`;
  function fail(message){
    main.querySelector('[role=alert]').textContent=message;
    const retry=main.querySelector('.secondary');
    retry.hidden=false;
    retry.onclick=()=>location.reload();
  }
  if(!clientId)return fail('Google sign-in is not configured. Contact the administrator.');
  const script=document.createElement('script');
  script.src='https://accounts.google.com/gsi/client';
  script.onerror=()=>fail('Google sign-in could not load.');
  script.onload=()=>{
    google.accounts.id.initialize({client_id:clientId,nonce,callback:async({credential})=>{
      try{
        await postJSON('/login',{credential});
        const session=await api('/session');
        if(!session.user)return fail('Sign-in succeeded but the session was lost. Allow cookies for this site and try again.');
        await openWorkspace(session.user);
      }catch(error){fail(error.message);}
    }});
    google.accounts.id.renderButton(document.querySelector('#google-login'),{theme:'outline',size:'large',shape:'pill'});
  };
  document.head.append(script);
}

async function start(){
  paintIcons();
  const session=await api('/session');
  if(!session.user)return signIn(session);
  return openWorkspace(session.user);
}

async function openWorkspace(user){
  account=user;
  isAdmin=account.role==='admin';
  document.body.classList.remove('signed-out');
  const panel=document.querySelector('.account');
  panel.innerHTML=`<span>${escapeHTML(account.email)} · ${account.role}</span><button class="secondary">Sign out</button>`;
  panel.querySelector('button').onclick=async()=>{
    try{
      await postJSON('/logout');
      sessionStorage.clear();
      history.replaceState(null,"",location.pathname);
      location.reload();
    }catch(error){alert(error.message);}
  };
  if(isAdmin)document.querySelector('nav').insertAdjacentHTML('beforeend','<a href="#users" data-page="users"><span data-icon="grid"></span>Users</a>');
  initializeSidebarToggle();
  window.addEventListener('hashchange',()=>{route();main.focus({preventScroll:true});main.scrollTo(0,0);});
  await route();
  if(isAdmin)pollJob();
}
start().catch(error=>{main.textContent=error.message;});
