// Node 20+ optional client logic check against a running LOCAL server.
// No browser shim can validate visual layout; use browser_smoke.py for that.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const url=process.argv[2]||'http://127.0.0.1:8765';
const app=fs.readFileSync('frontend/src/app.js','utf8');
const nodes=new Map();
const node=(id)=>{
  if(!nodes.has(id)) nodes.set(id,{
    textContent:'',innerHTML:'',hidden:false,dataset:{},focus(){},scrollIntoView(){},addEventListener(n,f){this[n]=f;}
  });
  return nodes.get(id);
};
let cookie='';
const network=async(path,opts={})=>{
  const headers=new Headers(opts.headers);
  if(cookie)headers.set('Cookie',cookie);
  const res=await fetch(url+path,{...opts,headers});
  if(res.headers.get('set-cookie'))cookie=res.headers.get('set-cookie').split(';')[0];
  return res;
};
const c=vm.createContext({console,document:{querySelector:node,getElementById:node},window:{scrollTo(){}},fetch:network,setTimeout:()=>1,clearTimeout(){},FormData});
const run=vm.runInContext(`(async()=>{${app};return {state,go,process,generate,tab,paint};})()`,c);
const {state,go,process:processLecture,generate,tab}=await run;
const main=node('#main');
const press=async d=>main.click({target:{closest:()=>({dataset:d,disabled:false})}});
assert.match(main.innerHTML,/Lecture-to-Revision/);
await press({do:'sample'});
assert.equal(state.screen,'upload');
assert.match(state.draft,/Causal masking/);
await processLecture();
assert.equal(state.screen,'settings',state.error);
state.settings.count=5;
await generate();
assert.equal(state.screen,'dashboard',state.error);
for(const key of ['summary','concepts','glossary','cards','quiz','exam','ask','sheet']){
  tab(key);
  assert.ok(main.innerHTML.length>1500);
}
tab('cards');await press({do:'flip'});assert.equal(state.flip,true);
tab('exam');await press({exam:'0'});assert.match(main.innerHTML,/Hide model answer/);
tab('quiz');
for(let i=0;i<5;i++){
  await press({option:'0'});
  assert.ok(state.checks[i]);if(i<4) await press({do:'nextQ'});
}
await press({do:'submitQuiz'});
assert.equal(state.result.total,5);
assert.match(main.innerHTML,/Quiz results/);
tab('ask');
for(const [question,answer] of [
  ['What is the difference between soft and hard attention?',/weighted combination/],
  ['What is the capital of France?',/not found in the uploaded lecture material/]
]){
  state.askDraft=question;
  await main.submit({preventDefault(){},target:{id:'ask-form'}});
  assert.match(state.messages.at(-1).answer,answer);
}
const pdf=await network('/api/kits/'+state.report.id+'/pdf');
assert.equal(pdf.headers.get('content-type'),'application/pdf');
assert.equal(Buffer.from(await pdf.arrayBuffer()).subarray(0,4).toString(),'%PDF');
go('home');
assert.match(main.innerHTML,/Recent lectures/);
console.log('Client workflow passed against the running FastAPI server');
