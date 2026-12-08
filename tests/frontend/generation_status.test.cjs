const {test}=require('node:test');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const source=readFileSync('frontend/app.js','utf8');
const functions=source.slice(source.indexOf('function clearPendingJob'),source.indexOf('function iconPicker'));

test('discard clears tracked jobs and ignores a late generation response',async()=>{
  let resolveResponse;
  let renders=0;
  let progressWrites=0;
  const stored=new Map([['generationJob','discarded-job']]);
  const context=vm.createContext({
    sessionStorage:{removeItem:key=>stored.delete(key),setItem:(key,value)=>stored.set(key,value)},
    api:()=>new Promise(resolve=>{resolveResponse=resolve;}),
    document:{querySelector:()=>({set textContent(value){progressWrites++;}})},
    location:{hash:'#library'},route:async()=>{renders++;},setTimeout,
  });
  vm.runInContext("let pendingJob='discarded-job';let polling=false;"+functions,context);
  const poll=vm.runInContext('pollJob()',context);
  vm.runInContext("clearPendingJob('discarded-job')",context);
  resolveResponse({status:'setup',message:'Generation was interrupted. You can start it again.'});
  await poll;
  assert.equal(stored.has('generationJob'),false);
  assert.equal(progressWrites,0);
  assert.equal(renders,0);
});

test('clearing another draft preserves the active generation',()=>{
  const context=vm.createContext({sessionStorage:{removeItem:()=>assert.fail('Wrong job cleared')}});
  vm.runInContext("let pendingJob='active-job';"+functions,context);
  vm.runInContext("clearPendingJob('other-job')",context);
  assert.equal(vm.runInContext('pendingJob',context),'active-job');
});
