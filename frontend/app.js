const icons = {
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
const icon = name => `<svg viewBox="0 0 24 24" aria-hidden="true">${icons[name] || icons.book}</svg>`;
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
let routeVersion = 0;
let pendingJob = sessionStorage.getItem('generationJob');
let polling = false;
let generationMessage = '';
let reviewReady = false;
function paintIcons(){ document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon)); }
async function api(path, options){
  const response = await fetch(`/api${path}`, options);
  const type = response.headers.get('content-type') || '';
  if (!type.includes('application/json')) throw new Error('Start the application with python -m backend.server to connect to the database.');
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || 'The request failed. Please retry.');
    error.status = response.status;
    throw error;
  }
  return data;
}
function paths(items){
  return items.map(s => `<a class="path" href="#subject/${s.id}" style="--accent:var(--purple)"><span class="path-icon">${icon('book')}</span><div class="path-body"><h3>${escapeHTML(s.name)}</h3><span class="stat-label">${s.topic_count} topics · ${s.subtopic_count} subtopics · ${s.question_count} questions</span></div></a>`).join('');
}
function emptyLibrary(){ return '<div class="empty">Your library is empty. Add a subject to generate its curriculum and questions.</div>'; }
function showGeneration(){
  const target = document.querySelector('#generation-status');
  if (target) {
    target.textContent = generationMessage;
    if (reviewReady && pendingJob) {
      const link = document.createElement('a');
      link.href = `#review/${pendingJob}`;
      link.className = 'review-link';
      link.textContent = 'Review curriculum';
      target.append(' ', link);
    }
  }
  const button = document.querySelector('#add-subject');
  if (button) button.disabled = Boolean(pendingJob);
}
async function pollJob(){
  if(polling || !pendingJob) return;
  polling = true;
  try {
    while(pendingJob){
      const job = await api(`/jobs/${pendingJob}`);
      generationMessage = job.message;
      showGeneration();
      if(job.status === 'review'){
        reviewReady = true;
        showGeneration();
        if(location.hash === '#library') location.hash = `#review/${pendingJob}`;
        break;
      }
      if(job.status === 'completed' || job.status === 'failed' || job.status === 'discarded'){
        reviewReady = false;
        pendingJob = null;
        sessionStorage.removeItem('generationJob');
        await route();
        break;
      }
      await new Promise(resolve => setTimeout(resolve, 1500));
    }
  } catch(error){
    if (error.status === 404) {
      pendingJob = null;
      sessionStorage.removeItem('generationJob');
    }
    generationMessage = `${error.message} Reload this page to refresh the library and generation status.`;
    showGeneration();
  } finally { polling = false; }
}
function openSubjectForm(){
  const dialog = document.createElement('dialog');
  dialog.className = 'subject-dialog';
  dialog.innerHTML = `<form id="subject-form"><h2>Add a subject</h2><p class="lesson-text">Enter what you want to learn. We’ll generate topics and subtopics for you to review and edit before creating any questions.</p><label for="subject-name">Subject name</label><input id="subject-name" name="subject" required maxlength="120" placeholder="e.g. Python programming" autocomplete="off"><p class="footnote">Generation may take several minutes. You can browse the library while it runs.</p><p id="form-error" class="error-message" role="alert"></p><div class="dialog-actions"><button type="button" class="secondary" id="cancel">Cancel</button><button class="primary" type="submit">Generate curriculum</button></div></form>`;
  document.body.append(dialog);
  dialog.addEventListener('close',()=>dialog.remove());
  dialog.querySelector('#cancel').onclick=()=>dialog.close();
  dialog.querySelector('form').onsubmit=async event=>{
    event.preventDefault();
    const button=dialog.querySelector('[type=submit]');
    button.disabled=true;
    try {
      const {job_id}=await api('/subjects',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({subject:dialog.querySelector('input').value.trim()})});
      pendingJob=job_id;
      sessionStorage.setItem('generationJob',job_id);
      generationMessage='Preparing subject';
      dialog.close();
      showGeneration();
      pollJob();
    } catch(error){ dialog.querySelector('#form-error').textContent=error.message; button.disabled=false; }
  };
  dialog.showModal();
}
function library(subjects){
  main.innerHTML=`<div class="section-heading"><h1>Knowledge Library</h1><button class="primary" id="add-subject">+ Add subject</button></div><p class="intro">Everything you’re learning, in one place.</p><p id="generation-status" role="status"></p><div class="library-toolbar"><label class="search-wrap"><span data-icon="search"></span><input type="search" placeholder="Search subjects…" aria-label="Search subjects"></label></div><div class="section-heading"><h2>Your subjects</h2><span id="subject-count" class="text-link">${subjects.length} subjects</span></div><div class="paths" id="library-results">${paths(subjects) || emptyLibrary()}</div>`;
  document.querySelector('#add-subject').onclick=openSubjectForm;
  document.querySelector('input').oninput=event=>{
    const filtered=subjects.filter(s=>s.name.toLowerCase().includes(event.target.value.trim().toLowerCase()));
    document.querySelector('#library-results').innerHTML=paths(filtered) || '<p class="empty">No matching subjects.</p>';
    document.querySelector('#subject-count').textContent=`${filtered.length} subjects`;
  };
  showGeneration();
}
function overview(subjects){
  const topics=subjects.reduce((total,s)=>total+s.topic_count,0);
  const questions=subjects.reduce((total,s)=>total+s.question_count,0);
  main.innerHTML=`<h1>Welcome back!</h1><p class="intro">Ready to level up your knowledge?</p><section class="continue-card"><p class="eyebrow">${icon('sparkles')} Master what you know</p><h2>Your next quest starts here.</h2><p class="topic">Build your library, then put your knowledge into practice.</p><div class="card-footer"><a class="primary" href="#library">Explore knowledge library</a></div></section><section class="stats">${[[subjects.length,'Subjects','book'],[topics,'Topics','network'],[questions,'Questions','check']].map(([value,label,symbol])=>`<div class="stat" style="--accent:var(--purple)"><span data-icon="${symbol}"></span><div class="stat-value">${value}</div><div class="stat-label">${label}</div></div>`).join('')}</section><div class="section-heading"><h2>Your subjects</h2><a class="text-link" href="#library">View library</a></div><div class="paths">${paths(subjects) || emptyLibrary()}</div>`;
}
function curriculumEditor(jobId, job){
  const storageKey = `curriculumDraft:${jobId}`;
  let draft = job.curriculum;
  try { draft = JSON.parse(sessionStorage.getItem(storageKey)) || draft; } catch { /* Use the server draft when local storage is invalid. */ }
  function remember(){sessionStorage.setItem(storageKey,JSON.stringify(draft));}
  function render(){
    main.innerHTML=`<a class="back-link" href="#library">Back to library</a><h1>Review curriculum</h1><p class="intro">${escapeHTML(job.subject)} · Add, remove, or rename topics and subtopics.</p><p class="review-notice">Questions will only be generated after you approve this curriculum.</p><form id="curriculum-form"><div id="topic-editor" class="paths">${draft.topics.map((topic,i)=>`<section class="practice-card"><div class="editor-row"><label class="editor-label">Topic ${i+1}<input required maxlength="200" data-topic="${i}" value="${escapeHTML(topic.name)}"></label><button type="button" class="secondary remove" data-remove-topic="${i}" aria-label="Remove topic ${i+1}">Remove topic</button></div><div class="editor-subtopics">${topic.subtopics.map((name,j)=>`<div class="editor-row"><label class="editor-label">Subtopic ${j+1}<input required maxlength="200" data-parent="${i}" data-subtopic="${j}" value="${escapeHTML(name)}"></label><button type="button" class="secondary remove" data-remove-subtopic="${i}:${j}" aria-label="Remove subtopic ${j+1} from topic ${i+1}">Remove</button></div>`).join('')}</div><button type="button" class="secondary" data-add-subtopic="${i}">+ Add subtopic</button></section>`).join('')}</div><button type="button" class="secondary add-topic" id="add-topic">+ Add topic</button><p id="review-feedback" role="status">${escapeHTML(job.message)}</p><div class="review-actions"><button type="button" class="secondary remove" id="discard-draft">Discard draft</button><button type="button" class="secondary" id="save-draft">Save draft</button><button type="submit" class="primary">Approve &amp; generate questions</button></div></form><p class="footnote">Drafts remain available during this server session. Keep the server running until you finish reviewing.</p>`;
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
          reviewReady=false;
          if(action==='discard'){
            pendingJob=null;
            sessionStorage.removeItem('generationJob');
            generationMessage='Curriculum draft discarded.';
          }else{
            pendingJob=jobId;
            sessionStorage.setItem('generationJob',jobId);
            generationMessage='Generating questions from your approved curriculum';
            pollJob();
          }
          location.hash='#library';
        }
      }catch(error){document.querySelector('#review-feedback').textContent=error.message;}
      finally{buttons.forEach(button=>button.disabled=false);}
    }
    document.querySelector('#save-draft').onclick=()=>submit('draft');
    document.querySelector('#discard-draft').onclick=()=>submit('discard');
    document.querySelector('#curriculum-form').onsubmit=event=>{event.preventDefault();submit('approve');};
  }
  render();
}
function subjectView(subject){
  main.innerHTML=`<a class="back-link" href="#library">Back to library</a><h1>${escapeHTML(subject.name)}</h1><p class="intro">Your curriculum</p><div class="paths">${subject.topics.map(topic=>`<section class="practice-card"><h2>${escapeHTML(topic.name)}</h2><ul class="subtopics">${topic.subtopics.map(sub=>`<li><span>${escapeHTML(sub.name)}</span><span class="stat-label">${sub.question_count} questions</span></li>`).join('')}</ul></section>`).join('') || '<p class="empty">No curriculum has been saved for this subject yet.</p>'}</div><div class="practice-actions"><a class="primary" href="#practice/${subject.id}">Practice this subject</a></div>`;
}
function practice(questions){
  let index=0,score=0;
  function render(){
    if(!questions.length){main.innerHTML='<h1>Practice</h1><p class="empty">No supported single-choice questions available yet. Add a subject to generate questions.</p><a class="primary" href="#library">Open knowledge library</a>';return;}
    if(index===questions.length){main.innerHTML=`<h1>Practice complete!</h1><section class="practice-card"><h2>${score} of ${questions.length} correct</h2><p class="footnote">Results are for this session only and are not saved.</p><button class="primary" id="restart">Practice again</button></section>`;document.querySelector('#restart').onclick=()=>{index=0;score=0;render();};return;}
    const q=questions[index];
    main.innerHTML=`<h1>Practice</h1><p class="intro">${escapeHTML(q.subject_name)} · ${escapeHTML(q.subtopic_name)}</p><section class="practice-card"><div class="practice-top">Question ${index+1} / ${questions.length}</div><h2>${escapeHTML(q.content)}</h2><div class="answers">${q.options.map((option,i)=>`<button class="answer" data-answer="${i}">${escapeHTML(option)}</button>`).join('')}</div><p class="feedback" id="feedback" aria-live="polite"></p><div class="practice-actions"><button class="primary" id="next" hidden>Continue</button></div></section><p class="footnote">Questions loaded from your library. Results are not saved.</p>`;
    document.querySelectorAll('[data-answer]').forEach(button=>button.onclick=()=>{
      const selected=Number(button.dataset.answer);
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
    if(page==='review'){
      const job=await api(`/jobs/${encodeURIComponent(id)}`);
      if(version!==routeVersion)return;
      if(job.status==='review') curriculumEditor(id,job);
      else main.innerHTML=`<h1>Curriculum review</h1><p class="intro">${escapeHTML(job.message)}</p><a class="primary" href="#library">Back to library</a>`;
    }else if(page==='subject'){
      const subject=await api(`/subjects/${encodeURIComponent(id)}`);
      if(version!==routeVersion)return;
      subjectView(subject);
    }else if(page==='practice'){
      const data=await api(`/questions${id?`?subject_id=${encodeURIComponent(id)}`:''}`);
      if(version!==routeVersion)return;
      practice(data.questions);
    }else{
      const {subjects}=await api('/subjects');
      if(version!==routeVersion)return;
      if(active==='library')library(subjects);else overview(subjects);
    }
    paintIcons();
  }catch(error){
    if(version!==routeVersion)return;
    main.innerHTML=`<h1>Unable to load content</h1><p class="error-message" role="alert">${escapeHTML(error.message)}</p><button class="primary" id="retry">Retry</button>`;
    document.querySelector('#retry').onclick=route;
  }
}
window.addEventListener('hashchange',()=>{route();main.focus();window.scrollTo(0,0);});
paintIcons();
route();
pollJob();
