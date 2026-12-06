const $ = (s,r=document) => r.querySelector(s);
const $$ = (s,r=document) => [...r.querySelectorAll(s)];
const esc = (s='') => String(s).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const main = $('#main');
const opts = {length:['Quick','Standard','Detailed'],level:['Beginner','Intermediate','Advanced'],difficulty:['Easy','Medium','Hard'],count:[5,10,15,20],labels:['Marks','Length']};
const tabNames = {overview:'Overview',summary:'Summary',concepts:'Key Concepts',glossary:'Glossary',cards:'Flashcards',quiz:'Quiz',exam:'Exam Questions',ask:'Ask My Lecture',sheet:'Revision Sheet'};
const state = {screen:'home', session:null, history:[], lecture:null, report:null, busy:'', error:'', sourceMode:'file', file:null, draft:'', title:'', code:'', settings:{length:'standard',level:'intermediate',difficulty:'medium',count:10,labels:'marks'}, tab:'overview', summary:'standard', card:0, order:[], flip:false, answers:{}, checks:{}, active:0, result:null, messages:[], pendingAsk:false, askDraft:'', askError:'', exam:{}, loadingExam:{}};
const anchor = id => document.getElementById(id);
let toastTimer;
function toast(message) {
  const box=$('#toast');box.textContent=message;box.hidden=false;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>box.hidden=true,4000);
}
async function call(path,{method='GET',body}={}) {
  const headers={};
  if(method!=='GET'){
    headers['X-Revision-Client']='1';
    if(state.code) headers['X-Access-Code']=state.code;
    if(!(body instanceof FormData)){
      headers['Content-Type']='application/json';
      body=JSON.stringify(body??{});
    }
  }
  const res=await fetch(path,{method,headers,body,credentials:'same-origin'});
  if(!res.ok){
    const data=await res.json().catch(()=>({}));
    const detail=typeof data.detail==='string'?data.detail:Array.isArray(data.detail)?data.detail.map(x=>x.msg).join(' '):'';
    throw new Error(detail || 'That request did not finish. Please try again.');
  }
  return res.status===204?null:res.json();
}
async function refreshHistory(){
  state.history=await call('/api/history');
}
function titleBlock(eyebrow,title,copy){
  return `<div class="section-head"><p class="eyebrow">${eyebrow}</p><h2>${title}</h2><p>${copy}</p></div>`;
}
function message(){
  return state.error?`<p class="alert danger" role="alert">${esc(state.error)}</p>`:'';
}
function accessField(){return state.session?.locked?`<label class="field" for="access-code">Deployment access code</label><input type="password" id="access-code" autocomplete="off" value="${esc(state.code)}" required>`:'';}
function disabled(condition){return condition?'disabled':'';}
function loading(label){return `<span class="spinner" aria-hidden="true"></span>${label}`;}
function button(label,action,klass='secondary'){
  return `<button type="button" class="button ${klass}" data-do="${action}">${label}</button>`;
}
function items(xs){return `<ul class="read-list">${xs.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`;}
function source(id){
  const label=state.report?.sources?.[id]||'Lecture';
  return `<span class="source-tag">${esc(label)} · Source ${id}</span>`;
}
function cleanStart(){
  Object.assign(state,{lecture:null,report:null,error:'',busy:'',file:null,draft:'',title:'',sourceMode:'file'});
}
function renderHome(){
  const library=state.history;
  return `<section class="hero">
    <div class="hero-copy"><p class="eyebrow"><i></i> YOUR LECTURE, MADE STUDYABLE</p>
      <h1>Lecture-to-Revision<br class="desktop"> Kit Generator<span>.</span></h1>
      <p class="tagline">Turn your lecture notes into a complete exam revision kit.</p>
      <div class="actions">${button('Create Revision Kit <span aria-hidden="true">↗</span>','start','primary')}${button('Try a sample lecture','sample','subtle')}</div>
      <p class="file-types"><span>PDF</span><span>DOCX</span><span>PPT / PPTX</span><span>TXT</span><span>PASTED TEXT</span></p>
    </div>
    <div class="hero-art" aria-hidden="true">
      <svg viewBox="0 0 420 320" fill="none">
        <defs><pattern id="grid" width="16" height="16" patternUnits="userSpaceOnUse"><path d="M16 0H0V16" stroke="#b8cdbd" stroke-width=".65"/></pattern></defs>
        <rect width="420" height="320" rx="24" fill="url(#grid)"/>
        <circle cx="216" cy="160" r="125" fill="#dbe9dc" stroke="#afc8b7" stroke-dasharray="3 5"/>
        <rect x="124" y="54" width="166" height="205" rx="14" transform="rotate(11 124 54)" fill="#7f9d82"/>
        <rect x="115" y="51" width="166" height="205" rx="14" transform="rotate(5 115 51)" fill="#a5bba3" stroke="#314f40"/>
        <g transform="rotate(-9 177 152)">
          <rect x="95" y="47" width="166" height="205" rx="14" fill="#fafbf4" stroke="#314f40" stroke-width="1.4"/>
          <path d="M123 48v204" stroke="#c7d5c9"/>
          <path d="M105 75h13m-13 29h13m-13 29h13m-13 29h13m-13 29h13m-13 29h13" stroke="#314f40" stroke-width="2" stroke-linecap="round"/>
          <path d="M141 112h88m-88 15h72m-72 15h79m-79 31h83m-83 15h67m-67 15h55" stroke="#b4c8bc" stroke-width="2.5" stroke-linecap="round"/>
          <rect x="140" y="78" width="54" height="17" rx="3" fill="#d0e7ae"/>
          <text x="145" y="90" fill="#214838" font-size="8" font-family="sans-serif" font-weight="700" letter-spacing="1">LECTURE</text>
        </g>
        <g transform="rotate(9 291 217)">
          <rect x="226" y="178" width="144" height="83" rx="12" fill="#f7d98e" stroke="#725829" stroke-width="1.3"/>
          <circle cx="250" cy="204" r="10" fill="#fae9b5" stroke="#725829"/>
          <path d="m245 204 3 3 6-6" stroke="#725829" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M267 202h75m-75 9h40m-61 21h79m-79 8h66" stroke="#a38346" stroke-width="2" stroke-linecap="round"/>
        </g>
        <path d="M327 58l4 12 12 4-12 4-4 12-4-12-12-4 12-4 4-12ZM72 232l3 8 8 3-8 3-3 8-3-8-8-3 8-3 3-8Z" fill="#416e57"/>
        <circle cx="349" cy="128" r="3" fill="#416e57"/><circle cx="69" cy="94" r="4" fill="#f0c76a"/>
      </svg>
      <span class="art-label">01 / FROM NOTES TO KNOWLEDGE</span>
    </div>
  </section>
  <section class="features" aria-label="Study tools">
    <article><span class="feature-icon">≡</span><h3>Make sense of it</h3><p>Summaries, key concepts and definitions in one place.</p></article>
    <article><span class="feature-icon">✓</span><h3>Find the weak spots</h3><p>Practice with flashcards and quizzes that show what to revisit.</p></article>
    <article><span class="feature-icon">◇</span><h3>Ask the source</h3><p>Get answers tied to your lecture, with excerpts you can check.</p></article>
  </section>
  ${library.length?`<section class="recent">${titleBlock('YOUR WORKSPACE','Recent lectures','Saved in this browser on this deployment.')}
    <div class="recent-list">${library.map(x=>`<div class="recent-row"><button class="row-open" data-open="${x.id}" data-kit="${x.kit_id||''}"><strong>${esc(x.title)}</strong><small>${x.kit_id?'Open revision kit':'Continue to generation'} · ${x.characters.toLocaleString()} characters</small></button><button type="button" class="icon remove" data-remove="${x.id}" aria-label="Delete ${esc(x.title)}">×</button></div>`).join('')}</div></section>`:''}
  ${message()}`;
}
function renderUpload(){
  const file = state.file;
  const isFile=state.sourceMode==='file';
  return `<section class="narrow">
    ${button('← Home','home','linklike')}
    ${titleBlock('STEP 01 / SOURCE','Upload your lecture','Start with a document or paste your typed notes.')}
    <div class="panel padded">
      <div class="segmented" aria-label="Source type">
        <button type="button" data-source="file" aria-pressed="${isFile}">Upload a file</button>
        <button type="button" data-source="text" aria-pressed="${!isFile}">Paste lecture text</button>
      </div>
      <form id="upload-form">
        ${isFile?`<div id="drop" class="drop"><span class="upload-icon" aria-hidden="true">↑</span>
        <strong>${file?esc(file.name):'Drag and drop your lecture here'}</strong><span>${file?`${(file.size/1024).toFixed(1)} KB · click to choose another file`:'PDF, DOCX, PPT, PPTX, or TXT · up to 12 MB'}</span>
        <label class="button secondary" for="lecture-file">Browse files</label><input id="lecture-file" type="file" accept=".pdf,.docx,.ppt,.pptx,.txt" aria-label="Choose lecture file">
        </div>`:`<label class="field" for="paste">Lecture text</label><textarea required id="paste" maxlength="220000" rows="9" placeholder="Paste your lecture material here…">${esc(state.draft)}</textarea>`}
        <label class="field" for="lecture-title">Lecture title <small>(optional)</small></label>
        <input id="lecture-title" maxlength="120" placeholder="e.g. Attention in Neural Networks" value="${esc(state.title)}">
        ${accessField()}
        ${message()}
        <div class="actions form-actions"><button class="button primary" ${disabled(!!state.busy)}>${state.busy?loading('Reading your lecture…'):'Process lecture →'}</button>${button('Use sample text','sample','subtle')}</div>
      </form>
    </div>
    <p class="privacy">The app stores extracted text and generated kits until you delete them. ${state.session?.mode==='api'?'AI mode sends lecture text and questions to the configured provider.':'Demo mode runs without an external AI provider.'} Scanned pages need OCR before upload.</p>
  </section>`;
}
function renderSettings(){
  const l=state.lecture;
  const choose=(key,label,caption)=>`<label class="setting"><strong>${label}</strong><span>${caption}</span><select name="${key}">${opts[key].map(x=>`<option value="${String(x).toLowerCase()}" ${String(x).toLowerCase()===String(state.settings[key])?'selected':''}>${key==='labels'?(x==='Marks'?'2, 5 and 10 marks':'Very short, short and long'):x}</option>`).join('')}</select></label>`;
  return `<section class="narrow">${button('← New upload','start','linklike')}
    ${titleBlock('STEP 02 / SETTINGS','Make it your revision kit','Pick how you want to study. You can switch between all three summary versions later.')}
    <div class="alert success"><strong>✓ Lecture processed successfully.</strong><span>${esc(l.title)} · ${l.chunks} source ${l.chunks===1?'chunk':'chunks'} · ${l.characters.toLocaleString()} extracted characters</span></div>
    ${l.warnings.map(w=>`<p class="alert caution">${esc(w)}</p>`).join('')}
    <form id="generate-form" class="panel padded">
      <div class="settings-grid">${choose('length','Summary length','Default summary in the kit and PDF.')}${choose('level','Study level','How technical to make explanations.')}${choose('difficulty','Quiz difficulty','How challenging the practice should be.')}${choose('count','Number of MCQs','Questions in this quiz.')}${choose('labels','Exam labels','Use marks or plain labels.')}</div>${accessField()}
      ${message()}
      <div class="actions form-actions"><button class="button primary" ${disabled(!!state.busy)}>${state.busy?loading('Building your kit…'):'✦ Generate Revision Kit'}</button></div>
      ${state.busy?'<p class="muted" role="status">Keep this tab open while the app works through the lecture.</p>':''}
    </form>
  </section>`;
}
function renderOverview(k){
  const banner=state.report.mode==='demo'?'This kit uses extractive demo mode. It quotes and rearranges source text; the API mode generates more natural explanations and questions.':'This kit uses AI. Check the source labels and verify material before an exam.';
  return `<div class="overview-callout"><p class="eyebrow">YOUR STUDY PLAN</p><h2>Ready for revision.</h2><p>Start with the summary, test what you remember, then revisit the topics you miss.</p>${button('Read the summary →','tab-summary','primary')}</div>
    <div class="tiles">${[['summary','03','Summary versions'],['cards',k.cards.length,'Flashcards'],['quiz',k.quiz.length,'Quiz questions'],['exam',k.exam.length,'Exam practice questions']].map(([tab,num,label])=>`<button class="tile" data-tab="${tab}"><strong>${num}</strong><span>${label}</span><i aria-hidden="true">↗</i></button>`).join('')}</div>
    <p class="privacy">${banner}</p>`;
}
function renderSummary(k){
  return `${titleBlock('01 / READ','Lecture summary','Choose how much detail you want for this review.')}
    <div class="segmented">${opts.length.map(x=>`<button type="button" data-summary="${x.toLowerCase()}" aria-pressed="${state.summary===x.toLowerCase()}">${x}</button>`).join('')}</div>
    <div class="panel padded summary-list">${items(k[state.summary])}</div>`;
}
function renderConcepts(k){
  return `${titleBlock('02 / UNDERSTAND','Key concepts','Core ideas and supporting points from the lecture.')}<div class="study-grid">${k.concepts.map(c=>`<article class="panel concept"><h3>${esc(c.topic)}</h3><p>${esc(c.definition)}</p>${items(c.points.filter(p=>p!==c.definition))}${c.example?`<p class="example"><strong>Example</strong> ${esc(c.example)}</p>`:''}${source(c.source)}</article>`).join('')}</div>`;
}
function renderGlossary(k){
  return `${titleBlock('03 / RECALL','Important definitions','A compact glossary of lecture terminology.')}<dl class="panel padded glossary">${k.definitions.map(x=>`<div><dt>${esc(x.term)}</dt><dd>${esc(x.meaning)} ${source(x.source)}</dd></div>`).join('')}</dl>`;
}
function renderCards(k){
  const index=state.order[state.card], c=k.cards[index];
  return `${titleBlock('04 / ACTIVE RECALL','Flashcards','Say the answer to yourself, then flip to check.')}
    <div class="card-count"><span>Card ${state.card+1} / ${k.cards.length}</span><button class="button small secondary" data-do="shuffle">Shuffle</button></div>
    <progress max="${k.cards.length}" value="${state.card+1}" aria-label="Flashcard progress"></progress>
    <button type="button" class="flashcard ${state.flip?'turned':''}" data-do="flip" aria-pressed="${state.flip}"><span>${state.flip?'ANSWER':'QUESTION'}</span><strong>${esc(state.flip?c.back:c.front)}</strong><small>${state.flip?'Click to see question':'Click to reveal answer'}</small></button>
    <div class="card-count"><button class="button secondary" data-do="prev" ${disabled(!state.card)}>← Previous</button>${state.flip?source(c.source):''}<button class="button secondary" data-do="next" ${disabled(state.card+1===k.cards.length)}>Next →</button></div>`;
}
function renderQuiz(k){
  const result=state.result;
  if(result){
    const colors=(xs,cls)=>xs.length?xs.map(t=>`<li><strong>${esc(t.topic)}</strong><span>${t.correct}/${t.total}</span></li>`).join(''):`<li class="muted">${cls}</li>`;
    return `${titleBlock('05 / CHECK','Quiz results','See what stuck and what to study next.')}
      <div class="quiz-score"><div><p class="eyebrow">YOUR SCORE</p><strong>${result.score}/${result.total}</strong></div><div><strong>${result.percent}%</strong><p>${result.score} correct · ${result.incorrect} incorrect</p></div></div>
      <div class="study-grid"><div class="panel concept"><h3>Strong topics</h3><ul class="topic-results">${colors(result.strong,'No topics fully correct yet.')}</ul></div><div class="panel concept"><h3>Needs revision</h3><ul class="topic-results">${colors(result.weak,'No weak topics in this attempt.')}</ul></div></div>
      <p class="alert success">${esc(result.recommendation)}</p>
      ${button('Try quiz again','retryQuiz','secondary')}
      <div class="exam-list">${result.review.map((r,i)=>`<details class="panel"><summary>${r.ok?'✓':'✕'} &nbsp; ${i+1}. ${esc(k.quiz[i].question)}</summary><p>Your answer: ${esc(k.quiz[i].options[r.selected])}</p><p><strong>Correct answer:</strong> ${esc(k.quiz[i].options[r.correct])}</p><p>${esc(r.explanation)}</p>${source(r.source)}</details>`).join('')}</div>`;
  }
  const q=k.quiz[state.active], prior=state.checks[q.id], current=state.answers[q.id];
  const n=Object.keys(state.answers).length;
  return `${titleBlock('05 / CHECK','Practice quiz','Choose one answer per question. Get feedback as you go.')}
    <div class="card-count"><span>Question ${state.active+1} of ${k.quiz.length}</span><span>${n} answered</span></div><progress max="${k.quiz.length}" value="${n}" aria-label="Quiz questions answered"></progress>
    <section class="panel padded quiz-card"><h3>${esc(q.question)}</h3><div class="options">${q.options.map((x,i)=>`<button type="button" class="option ${prior?(i===prior.correct?'correct':i===current?'incorrect':''):''}" data-option="${i}" ${disabled(!!prior||!!state.busy)}><span>${'ABCD'[i]}</span>${esc(x)}</button>`).join('')}</div>
    ${prior?`<p role="status" class="alert ${prior.ok?'success':'caution'}"><strong>${prior.ok?'Correct!':'Not quite.'}</strong> ${esc(prior.explanation)} ${source(prior.source)}</p>`:''}
    ${message()}
    <div class="actions form-actions"><button class="button secondary" data-do="prevQ" ${disabled(!state.active||!!state.busy)}>← Previous</button><button class="button secondary" data-do="nextQ" ${disabled(state.active===k.quiz.length-1||!!state.busy)}>Next →</button><button class="button primary push" data-do="submitQuiz" ${disabled(n!==k.quiz.length||!!state.busy)}>Submit quiz</button></div></section>`;
}
function renderExam(k){
  const labels=state.report.settings.labels==='marks'?{2:'2 marks / Very short',5:'5 marks / Short answer',10:'10 marks / Long answer'}:{2:'Very short questions',5:'Short-answer questions',10:'Long-answer questions'};
  return `${titleBlock('06 / WRITE','Exam questions','Try writing your answer before revealing the model answer.')}${[2,5,10].map(tier=>`<h3 class="group-head">${labels[tier]}</h3><div class="exam-list">${k.exam.filter(q=>q.tier===tier).map(q=>`<div class="panel exam-item"><h4>${esc(q.question)}</h4><button class="button small secondary" data-exam="${q.id}" aria-expanded="${state.exam[q.id]?.show||false}" ${disabled(state.loadingExam[q.id])}>${state.loadingExam[q.id]?'Loading…':state.exam[q.id]?.show?'Hide model answer':'Reveal model answer'}</button>${state.exam[q.id]?.show?`<p class="answer-text">${esc(state.exam[q.id].text)}</p>${source(q.source)}`:''}</div>`).join('')}</div>`).join('')}${message()}`;
}
function renderAsk(){
  return `${titleBlock('07 / ASK','Ask My Lecture','Get an answer from your uploaded lecture, not from general knowledge.')}
    <div class="panel chat">
      <div class="transcript" aria-live="polite">
        ${state.messages.length?state.messages.map(x=>`<div class="chat-pair"><div class="bubble student"><b>You</b><p>${esc(x.question)}</p></div><div class="bubble assistant"><b>Lecture assistant</b><p>${esc(x.answer)}</p>${x.sources.map(s=>`<details class="citation"><summary>${esc(s.label)} · Source ${s.id}</summary><blockquote>${esc(s.quote)}</blockquote></details>`).join('')}</div></div>`).join(''):`<div class="chat-empty"><span class="upload-icon">◇</span><h3>What would you like to understand?</h3><p>Ask about a definition, relationship, or example from this lecture.</p></div>`}
        ${state.pendingAsk?`<div class="bubble assistant">${loading('Looking through your lecture…')}</div>`:''}
      </div>
      ${accessField()}<form id="ask-form"><label class="sr-only" for="question">Ask a lecture question</label><input id="question" maxlength="800" minlength="3" required placeholder="Ask a lecture question…" value="${esc(state.askDraft)}"><button class="button primary" ${disabled(state.pendingAsk)}>Ask →</button></form>
      ${state.askError?`<p class="alert danger" role="alert">${esc(state.askError)}</p>`:''}
    </div>`;
}
function renderSheet(k){
  const groups=[['topics','Most important topics'],['points','Key points'],['formulas','Formulas and relationships'],['remember','Things to remember'],['questions','Potential exam questions']];
  return `${titleBlock('08 / REFRESH','Last-minute revision sheet','A short review before you walk into the exam.')}
    <div class="study-grid">${groups.map(([key,label])=>`<article class="panel concept"><h3>${label}</h3>${k.sheet[key].length?items(k.sheet[key]):'<p class="muted">No explicit formula was identified in this lecture.</p>'}</article>`).join('')}
    <article class="panel concept"><h3>Definitions</h3><dl class="compact">${k.definitions.slice(0,6).map(d=>`<dt>${esc(d.term)}</dt><dd>${esc(d.meaning)}</dd>`).join('')}</dl></article></div>`;
}
function renderDashboard(){
  const r=state.report,k=r.kit;
  const body={overview:renderOverview,summary:renderSummary,concepts:renderConcepts,glossary:renderGlossary,cards:renderCards,quiz:renderQuiz,exam:renderExam,ask:renderAsk,sheet:renderSheet}[state.tab](k);
  return `<section class="dashboard">
  <div class="dashboard-head"><div><p class="eyebrow">YOUR REVISION KIT</p><h1>${esc(r.title)}</h1><p>${r.mode==='demo'?'Extractive demo':'AI-generated'} · ${esc(r.settings.level)} level · ${Object.keys(r.sources).length} source chunks</p></div><a href="/api/kits/${r.id}/pdf" class="button primary">↓ Download PDF</a></div>
  <div class="dashboard-layout"><nav class="tabs" aria-label="Revision sections">${Object.entries(tabNames).map(([key,label],i)=>`<button type="button" data-tab="${key}" ${state.tab===key?'aria-current="page"':''}><span aria-hidden="true">${String(i+1).padStart(2,'0')}</span>${label}</button>`).join('')}</nav>
  <div id="tab-content" class="tab-content" tabindex="-1">${body}</div></div></section>`;
}
function paint({top=false}={}){
  $('#new').hidden=state.screen==='home';
  $('#mode').textContent=state.session?(state.session.mode==='api'?'AI mode':'No-key demo'):'Offline';
  main.innerHTML=({home:renderHome,upload:renderUpload,settings:renderSettings,dashboard:renderDashboard}[state.screen])();
  if(top){window.scrollTo(0,0);main.focus({preventScroll:true});}
}
function go(screen){state.screen=screen;state.error='';paint({top:true});}
function tab(key){if(!tabNames[key])return;state.tab=key;state.error='';paint();$('#tab-content')?.focus({preventScroll:true});}
function filePick(file){
  if(!file)return;
  state.error='';
  if(!/\.(pdf|docx|pptx?|txt)$/i.test(file.name))state.error='Choose a PDF, DOCX, PPT, PPTX, or TXT file.';
  else if(!file.size)state.error='That file is empty.';
  else if(file.size>12*1024*1024)state.error='Choose a file no larger than 12 MB.';
  state.file=state.error?null:file;paint();
}
function beginReport(report,result=null){
  Object.assign(state,{report,tab:'overview',summary:report.settings.length,card:0,order:report.kit.cards.map((_,i)=>i),flip:false,answers:{},checks:{},active:0,result,messages:[],pendingAsk:false,askDraft:'',askError:'',exam:{},loadingExam:{}});
  go('dashboard');
}
async function process(){
  if(state.busy)return;
  const form=new FormData();
  state.error='';
  if(state.sourceMode==='file'){
    if(!state.file){state.error='Choose a lecture file first.';paint();return;}
    form.append('file',state.file);
  }else{
    if(!state.draft.trim()){state.error='Paste lecture text first.';paint();return;}
    form.append('text',state.draft);
  }
  form.append('title',state.title.trim());
  state.busy='upload';paint();
  try {
    state.lecture=await call('/api/lectures',{method:'POST',body:form});
    state.busy='';go('settings');toast('Lecture processed successfully.');
    refreshHistory().catch(()=>{});
  }catch(e){state.error=e.message;state.busy='';paint();}
}
async function generate(){
  if(state.busy)return;
  state.busy='generate';state.error='';paint();
  try{
    const report=await call(`/api/lectures/${state.lecture.id}/generate`,{method:'POST',body:state.settings});
    state.busy='';beginReport(report);toast('Your revision kit is ready.');
    refreshHistory().catch(()=>{});
  }catch(e){state.error=e.message;state.busy='';paint();}
}
main.addEventListener('input',e=>{
  const x=e.target;
  if(x.id==='paste')state.draft=x.value;
  else if(x.id==='lecture-title')state.title=x.value;
  else if(x.id==='access-code')state.code=x.value;
  else if(x.id==='question')state.askDraft=x.value;
});
main.addEventListener('change',e=>{
  if(e.target.id==='lecture-file')filePick(e.target.files[0]);
  if(e.target.matches('#generate-form select'))state.settings[e.target.name]=e.target.name==='count'?Number(e.target.value):e.target.value;
});
for(const event of ['dragover','dragleave','drop']) main.addEventListener(event,e=>{
  const drop=e.target.closest('#drop');
  if(!drop)return;
  e.preventDefault();drop.classList.toggle('drag',event==='dragover');
  if(event==='drop'&&!state.busy)filePick(e.dataTransfer.files[0]);
});
main.addEventListener('submit',async e=>{
  e.preventDefault();
  if(e.target.id==='upload-form')return process();
  if(e.target.id==='generate-form')return generate();
  if(e.target.id==='ask-form'){
    if(state.pendingAsk)return;
    const question=state.askDraft.trim();
    if(!question)return;
    const lecture=state.report.lecture;
    state.pendingAsk=true;state.askError='';paint();
    try{
      const reply=await call(`/api/lectures/${lecture}/ask`,{method:'POST',body:{question}});
      if(state.report?.lecture!==lecture)return;
      state.messages.push({question,...reply});state.askDraft='';
    }catch(e){if(state.report?.lecture===lecture)state.askError=e.message;}
    if(state.report?.lecture===lecture){
      state.pendingAsk=false;
      if(state.tab==='ask'){
        paint();$('#question')?.focus({preventScroll:true});
        const transcript=$('.transcript');if(transcript)transcript.scrollTop=transcript.scrollHeight;
      }
    }
  }
});
main.addEventListener('click',async e=>{
  const b=e.target.closest('button');
  if(!b||b.disabled)return;
  const d=b.dataset;
  if(d.tab){tab(d.tab);return;}
  if(state.busy)return;
  if(d.source){state.sourceMode=d.source;state.error='';paint();return;}
  if(d.summary){state.summary=d.summary;paint();$('[data-summary="'+d.summary+'"]')?.focus();return;}
  if(d.open){
    try{
      if(d.kit){
        const [report,attempt]=await Promise.all([call('/api/kits/'+d.kit),call('/api/kits/'+d.kit+'/attempt')]);
        beginReport(report,attempt);
      }else{state.lecture=await call('/api/lectures/'+d.open);go('settings');}
    }catch(e){state.error=e.message;paint();}return;
  }
  if(d.remove){
    if(!confirm('Delete this lecture, its revision kits and quiz attempts?'))return;
    if(state.session.locked&&!state.code){state.code=prompt('Deployment access code')||'';if(!state.code)return;}
    try{await call('/api/lectures/'+d.remove,{method:'DELETE'});await refreshHistory();paint();toast('Lecture deleted.');}
    catch(e){state.error=e.message;paint();}return;
  }
  if(d.option!==undefined){
    const id=state.active, choice=Number(d.option);
    state.busy='quiz';state.error='';paint();
    try{state.checks[id]=await call(`/api/kits/${state.report.id}/check`,{method:'POST',body:{question:id,option:choice}});state.answers[id]=choice;}
    catch(e){state.error=e.message;}
    state.busy='';paint();return;
  }
  if(d.exam!==undefined){
    const i=d.exam, report=state.report.id;
    try{
      if(!state.exam[i]){
        state.loadingExam[i]=true;paint();
        const res=await call(`/api/kits/${report}/exam/${i}`);
        if(state.report?.id!==report)return;
        state.exam[i]={show:true,text:res.answer};
      }else state.exam[i].show=!state.exam[i].show;
    }catch(e){state.error=e.message;}
    delete state.loadingExam[i];paint();$('[data-exam="'+i+'"]')?.focus();return;
  }
  switch(d.do){
    case 'home':go('home');break;
    case 'start':cleanStart();go('upload');break;
    case 'sample':
      try{
        const res=await fetch('/sample');
        if(!res.ok) throw new Error();
        const sample=await res.text();
        cleanStart();state.title='Attention in Neural Networks';state.sourceMode='text';state.draft=sample;go('upload');
      }catch{state.error='The sample could not load. You can still paste your own notes.';paint();}
      break;
    case 'tab-summary':tab('summary');break;
    case 'flip':state.flip=!state.flip;paint();$('.flashcard')?.focus();break;
    case 'prev':state.card--;state.flip=false;paint();$('.flashcard')?.focus();break;
    case 'next':state.card++;state.flip=false;paint();$('.flashcard')?.focus();break;
    case 'shuffle':
      for(let i=state.order.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[state.order[i],state.order[j]]=[state.order[j],state.order[i]];}
      state.card=0;state.flip=false;paint();$('.flashcard')?.focus();break;
    case 'prevQ':state.active--;paint();$('.quiz-card')?.scrollIntoView({block:'nearest'});break;
    case 'nextQ':state.active++;paint();$('.quiz-card')?.scrollIntoView({block:'nearest'});break;
    case 'retryQuiz':Object.assign(state,{result:null,answers:{},checks:{},active:0,error:''});paint();break;
    case 'submitQuiz':
      state.busy='quiz';paint();
      try{
        const answers=state.report.kit.quiz.map(q=>state.answers[q.id]);
        state.result=await call(`/api/kits/${state.report.id}/submit`,{method:'POST',body:{answers}});
      }catch(e){state.error=e.message;}
      state.busy='';paint();break;
  }
});
$('#brand').addEventListener('click',()=>{if(!state.busy)go('home');});
$('#new').addEventListener('click',()=>{if(!state.busy){cleanStart();go('upload');}});
try{
  state.session=await call('/api/session');
  await refreshHistory();
}catch(e){state.error='Could not connect to the study server. Refresh to try again.';}
paint();
