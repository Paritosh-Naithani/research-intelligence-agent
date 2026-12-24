"use strict";
const $ = id=>document.getElementById(id);
const paths={
 plus:'M12 5v14M5 12h14',up:'M12 20V4m-7 7 7-7 7 7',right:'M4 12h16m-6-6 6 6-6 6',
 panel:'M3 5h18v14H3zM9 5v14',down:'m6 9 6 6 6-6',x:'M6 6l12 12M6 18 18 6',
 spark:'M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3ZM19 2v6M16 5h6',
 home:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 book:'M4 4v16M8 4v16M13 4v16M16 5l5 15',
 save:'M5 4Q5 3 7 3H17Q19 3 19 5V21L12 16L5 21Z',
 trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7',
 gear:'M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7zM13 15h4v4h-4z',
 moon:'M21 13A9 9 0 1 1 11 3A8 8 0 0 0 21 13Z',
 sun:'M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2v2M12 20v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
 go:'M5 19 19 5M6 5h13v13',paper:'M6 2h8l5 5v15H5V2h1M14 2v6h5M9 12h6M9 16h5',
 layers:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
 graph:'M5 16l6-9m2 0 6 9M7 18h10M15 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M7 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0M23 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l4 2',
 copy:'M8 8h12v13H8zM15 5V3H4v13h1',download:'M12 2v13m-5-5 5 5 5-5M4 16v5h16v-5'
};
function icon(i,n=18){return '<svg aria-hidden="true" width="'+n+'" height="'+n+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round"><path d="'+paths[i]+'"/></svg>'}
document.querySelectorAll('[data-i]').forEach(el=>el.innerHTML=icon(el.dataset.i));
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
function read(key,def){try{return JSON.parse(localStorage.getItem('folio.'+key))??def}catch{return def}}
function write(key,value){try{localStorage.setItem('folio.'+key,JSON.stringify(value))}catch{notify('Browser storage full. Changes are temporary.')}}
function notify(text){$('message').textContent=text}
let papers=[],saved=read('saved',[]),recent=read('recent',[]),remember=read('remember',true);
let tab='home', current=null, pending=null, inflight=null, ready=false, elapsedTimer;
const modes={auto:['Auto','spark'],hybrid:['Library search','book'],graph:['Graph','graph'],graphrag:['GraphRAG','layers'],external:['arXiv','globe']};
const tabs={home:['Workspace','home'],library:['Paper library','book'],saved:['Saved papers','save']};
const suggestions=[
 ['layers','','How can transformers be compressed?','hybrid'],
 ['graph','green','How does retrieval-augmented generation work?','auto'],
 ['globe','orange','Find recent papers on efficient LLM inference.','external']
];
function wave(){
 const c=$('wave'),w=c.clientWidth,h=c.clientHeight;if(!w||!h)return;
 const scale=Math.min(2,devicePixelRatio);c.width=w*scale;c.height=h*scale;
 const ctx=c.getContext('2d');ctx.scale(scale,scale);
 for(let i=0;i<55;i++){
  const u=i/54;ctx.beginPath();
  for(let j=0;j<=200;j++){
   const x=j/200,y=.54+.235*Math.sin(7.6*x-1.7+u*2.15)+.104*Math.sin(13*x+1-u*2.3)+(u-.5)*.21;
   ctx.lineTo(x*w,h*y);
  }
  ctx.strokeStyle='hsla('+(252-u*52)+',89%,'+(62+7*u)+'%,'+(.23+.27*(1-u))+')';ctx.lineWidth=.85;ctx.stroke();
 }
}
new ResizeObserver(wave).observe($('wave'));
function theme(dark){document.documentElement.classList.toggle('dark',dark);$('theme').innerHTML=icon(dark?'sun':'moon')+(dark?'Light mode':'Dark mode')}
theme(read('dark',false));
$('theme').onclick=()=>{const d=!document.documentElement.classList.contains('dark');theme(d);write('dark',d)};
function sidebar(open){document.body.classList.toggle('open',open);$('shade').hidden=!open}
$('toggle').onclick=()=>innerWidth<=900?sidebar(true):document.body.classList.toggle('collapsed');
$('shade').onclick=()=>sidebar(false);
window.onresize=()=>{if(innerWidth>900)sidebar(false)};
function nav(){
 $('running').hidden=!inflight;
 $('nav').innerHTML=Object.entries(tabs).map(([id,[name,i]])=>'<button data-nav="'+id+'" class="'+(tab===id?'active':'')+'">'+icon(i)+name+(id==='home'?'':'<span class="count">'+(id==='library'?papers:saved).length+'</span>')+'</button>').join('');
 $('clear').hidden=!recent.length;
 $('recent').innerHTML=recent.map((r,i)=>'<button data-history="'+i+'" title="'+esc(r.q)+'" class="'+(current===r?'active':'')+'">'+icon('clock',15)+'<span class="cut">'+esc(r.q)+'</span></button>').join('')||'<div class="empty">'+(remember?'Your searches will appear here.':'History is off.')+'</div>';
}
function isSaved(p){return saved.some(x=>x.title===p.title)}
function bookmark(p){
 if(isSaved(p))saved=saved.filter(x=>x.title!==p.title);
 else saved.unshift(papers.find(x=>x.title===p.title)||p);
 write('saved',saved);nav();listing()
}
let selected=[],scope=[],turns=[],revision=-1,hiddenJob=false;
function link(p){
 if(/^\/api\/pdf\/[a-f0-9]{64}$/.test(p.url))return '<a target="_blank" rel="noopener" href="'+p.url+(/^\d+$/.test(p.page)?'#page='+p.page:'')+'">Open PDF '+icon('go',15)+'</a>';
 try{const u=new URL(p.url);if(!['http:','https:'].includes(u.protocol))return '';
 if(u.hostname==='arxiv.org')u.protocol='https:';
 if(/^\d+$/.test(p.page))u.hash='page='+p.page;
 return '<a target="_blank" rel="noopener noreferrer" href="'+esc(u.href)+'">Open PDF '+icon('go',15)+'</a>'}catch{return ''}
}
function modal(title,html){$('dialogTitle').textContent=title;$('content').innerHTML=html;$('dialog').showModal()}
$('close').onclick=()=>$('dialog').close();
$('dialog').onclick=e=>{if(e.target===$('dialog'))$('dialog').close()};
function inspect(p){
 modal(p.title,'<p>'+esc([p.authors,p.year].filter(Boolean).join(' · '))+'</p><p>'+esc(p.text||'No abstract available.')+'</p><div class="line">'+link(p)+'<button id="savePaper">'+icon('save')+(isSaved(p)?'Unsave':'Save paper')+'</button></div>');
 if(p.indexed){
  $('content').insertAdjacentHTML('beforeend','<div class="paperActions"><button class="primary" id="askOne">Ask this paper</button><button id="pickTwo">Select for comparison</button>'+(p.kind!=='Original'?'<button id="remove">Remove</button>':'')+'</div>');
  $('askOne').onclick=()=>{$('dialog').close();askPapers([p])};
  $('pickTwo').onclick=()=>{$('dialog').close();show('library');pick(p,true)};
  if($('remove'))$('remove').onclick=async()=>{
   if(!confirm('Remove this V6 paper and its index? Saved answers may still contain excerpts.'))return;
   try{await manage('remove?name='+encodeURIComponent(p.id));saved=saved.filter(x=>x.id!==p.id);write('saved',saved);selected=selected.filter(x=>x.id!==p.id);$('dialog').close();await refreshLibrary()}catch(err){alert(err.message)}
  }
 }
 $('savePaper').onclick=()=>{bookmark(p);$('dialog').close()}
}
let visible=[];
function listing(){
 const home=tab==='home', pool=tab==='saved'?saved:papers;
 $('list').hidden=home&&!!current;
 $('listTitle').textContent=home?'From your library':tabs[tab][0]+' ('+pool.length+')';
 $('tools').hidden=!home?false:true;$('all').hidden=!home;
 const term=$('search').value.trim().toLowerCase();
 visible=home?pool.slice(0,3):pool.filter(p=>(p.title+' '+p.authors+' '+p.text).toLowerCase().includes(term));
 if(!home&&$('sort').value==='year')visible.sort((a,b)=>b.year.localeCompare(a.year));
 if(!home&&$('sort').value==='title')visible.sort((a,b)=>a.title.localeCompare(b.title));
 $('compareBar').hidden=home||tab==='saved';
 $('selection').textContent=selected.length?selected.length+' of 2 selected':'Select two papers to compare';
 $('resetSelection').hidden=!selected.length;$('compare').disabled=selected.length!==2;
 $('papers').innerHTML=visible.map((p,i)=>'<div class="row">'+(tab==='library'&&p.indexed?'<input type="checkbox" aria-label="Select '+esc(p.title)+'" data-pick="'+i+'" '+(selected.some(v=>v.id===p.id)?'checked':'')+'>':'')+'<span class="tile">'+icon('paper',20)+'</span><button class="paper" data-open="'+i+'"><strong class="cut">'+esc(p.title)+'</strong><small class="cut">'+esc([p.kind==='Original'?(p.indexed===false?'Metadata only':''):p.kind,p.authors].filter(Boolean).join(' · '))+'</small></button><span class="year">'+esc(p.year)+'</span><button class="'+(isSaved(p)?'saved':'')+'" data-save="'+i+'" aria-label="'+(isSaved(p)?'Unsave':'Save')+' paper">'+icon('save')+'</button></div>').join('')||'<div class="empty">'+(term?'No matches. Try a different search.':tab==='saved'?'Use the bookmark beside a paper to save it here.':'No metadata found in data/metadata/papers.json.')+'</div>';
}
$('papers').onclick=e=>{if(e.target.dataset.pick){pick(visible[e.target.dataset.pick]);return}const b=e.target.closest('button');if(!b)return;'open' in b.dataset?inspect(visible[b.dataset.open]):bookmark(visible[b.dataset.save])};
$('search').oninput=listing;$('sort').onchange=listing;
function changeMode(m){$('mode').value=m;$('modeName').textContent=modes[m][0];$('modeIcon').innerHTML=icon(modes[m][1],16)}
$('mode').innerHTML=Object.keys(modes).map(m=>'<option value="'+m+'">'+modes[m][0]+'</option>').join('');
$('mode').onchange=()=>changeMode($('mode').value);
function show(id,entry=null){
 sidebar(false);tab=id;current=entry;scope=entry?.scope||[];turns=entry?.turns||[];$('brief').setAttribute('aria-pressed',String(!!entry?.report));focusInfo();notify('');$('section').textContent=tabs[id][0];
 $('home').hidden=id!=='home';$('search').value='';$('sort').value='original';
 $('explore').hidden=!!entry;$('result').hidden=!entry;document.body.classList.toggle('viewing',!!entry);
 $('question').value=entry?.q||'';$('question').style.height='';changeMode(entry?.mode||'auto');
 nav();listing();controls();if(entry)render();window.scrollTo(0,0)
}
$('nav').onclick=e=>{const b=e.target.closest('button');if(b)show(b.dataset.nav)};
$('all').onclick=()=>show('library');
$('running').onclick=()=>{if(inflight)show('home',inflight)};
$('new').onclick=()=>{show('home');$('question').focus()};
$('recent').onclick=e=>{const b=e.target.closest('button');if(b)show('home',recent[b.dataset.history])};
$('clear').onclick=()=>{if(confirm('Clear your recent research on this browser?')){recent=[];write('recent',recent);nav()}};
$('settings').onclick=()=>{
 modal('Preferences','<label><input type="checkbox" id="remember" '+(remember?'checked':'')+'> Remember the last 20 answers on this browser</label><p>Saved papers and history stay in this browser. Clearing history removes prior answers. Your configured LLM receives the question and retrieved passages. External search sends a query to arXiv.</p><h3>Search modes</h3><p>Auto uses your V4 router. Library search combines semantic and keyword results. Graph and GraphRAG request Neo4j and may fall back to library search. arXiv searches external abstracts.</p><button id="clearData">Clear saved papers and history</button>');
 $('remember').onchange=e=>{remember=e.target.checked;write('remember',remember);nav()};
 $('clearData').onclick=()=>{if(confirm('Remove all saved papers and past answers?')){recent=[];saved=[];write('recent',[]);write('saved',[]);$('dialog').close();show('home')}}
};
$('suggestions').innerHTML=suggestions.map(([i,c,q],n)=>'<button class="suggest" data-n="'+n+'"><span class="tile '+c+'">'+icon(i,19)+'</span>'+esc(q)+'<span class="go">'+icon('go',16)+'</span></button>').join('');
$('suggestions').onclick=e=>{const b=e.target.closest('button');if(b){const s=suggestions[b.dataset.n];$('question').value=s[2];changeMode(s[3]);$('question').focus()}};
function inline(value){
 return esc(value).replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>').replace(/\x60([^\x60\n]+)\x60/g,'<code>$1</code>').replace(/\[(\d+)\]/g,(m,n)=>current.sources?.[+n-1]?'<button class="cite" data-cite="'+n+'">'+m+'</button>':m);
}
function markdown(text){
 const lines=text.split(/\r?\n/),cells=s=>s.trim().replace(/^\||\|$/g,'').split('|');
 let out='';
 for(let i=0;i<lines.length;i++){
  const s=lines[i].trim();
  if(s.includes('|')&&lines[i+1]?.includes('|')&&/^[\s|:-]+$/.test(lines[i+1])){
   out+='<table><thead><tr>'+cells(s).map(x=>'<th>'+inline(x)+'</th>').join('')+'</tr></thead><tbody>';i++;
   while(lines[i+1]?.includes('|'))out+='<tr>'+cells(lines[++i]).map(x=>'<td>'+inline(x)+'</td>').join('')+'</tr>';
   out+='</tbody></table>'
  }else if(/^#{1,6} /.test(s))out+='<h3>'+inline(s.replace(/^#+ /,''))+'</h3>';
  else if(/^[-*] /.test(s))out+='<ul><li>'+inline(s.slice(2))+'</li></ul>';
  else if(s)out+='<p>'+inline(s)+'</p>'
 }
 return out;
}
function render(){
 const r=current;if(!r)return;
 const sources=r.sources||[],done=r.stage==='done',error=r.stage==='error';
 const route=m=>modes[m]?.[0]||m;
 const tags=[r.report&&'Research brief',r.trace?.includes('cache_hit')&&'Retrieval cache',r.requested&&route(r.requested),r.route&&r.route!==r.requested&&'Switched to '+route(r.route),r.retrieval_ms!=null&&r.retrieval_ms+' ms retrieval',r.total_ms!=null&&(r.total_ms/1000).toFixed(2)+' s total'];
 let html='<h2>'+esc(r.q)+'</h2><div class="meta">'+tags.filter(Boolean).map(t=>'<span>'+esc(t)+'</span>').join('')+
 (done&&sources.length?'<span title="Checks citation numbers and format only" class="'+(r.validation?.valid?'':'warn')+'">'+(r.validation?.valid?'Citation numbers in range':'Review citation format')+'</span>':'')+'</div>';
 if(error)html+='<p>'+esc(r.message)+'</p><button id="retry">Retry</button>';
 else if(done)html+='<article class="answer">'+markdown(r.answer)+'</article>';
 else html+='<div class="loading">'+({start:'Selecting a search route',search:'Finding relevant papers',evidence:'Reading the evidence'}[r.stage]||'Working')+' <span id="elapsed"></span></div>';
 if(done&&sources.length)html+='<button class="follow" id="follow">'+icon('right')+'Ask a follow-up</button>';
 if(sources.length){
 html+='<div class="line"><h2>Evidence ('+sources.length+')</h2>'+(done?'<div class="meta"><button id="copy">'+icon('copy',16)+' Copy</button><button id="export">'+icon('download',16)+' Markdown</button></div>':'')+'</div>';
 html+=sources.map((p,i)=>'<details id="s'+(i+1)+'"><summary>['+(i+1)+'] '+esc(p.title)+' · '+esc(p.page==='Abstract'?'Abstract':'p. '+p.page)+'</summary><p>'+esc(p.authors)+'</p><p>'+esc(p.text)+'</p><div class="line">'+link(p)+'<button data-bookmark="'+i+'">'+icon('save',16)+(isSaved(p)?'Unsave':'Save paper')+'</button></div></details>').join('')
 }
 if(r.trace?.length)html+='<details><summary>Workflow details</summary><p>'+esc(r.trace.join(' → '))+'</p><p>Generation took '+esc(r.generation_ms)+' ms. Citation checks cover number ranges and formatting. Verify claims against the source text.</p></details>';
 $('result').innerHTML=html;
}
$('result').onclick=async e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.cite){const el=$('s'+Number(b.dataset.cite));el.open=true;el.scrollIntoView({behavior:'smooth',block:'center'})}
 if(b.dataset.bookmark){
  const p=current.sources[b.dataset.bookmark];bookmark(p);
  $('result').querySelectorAll('[data-bookmark]').forEach(btn=>{btn.innerHTML=icon('save',16)+(isSaved(current.sources[btn.dataset.bookmark])?'Unsave':'Save paper')})
 }
 if(b.id==='follow'){
  const old=current;show('home');scope=old.scope||[];
  turns=[...(old.turns||[]),{q:old.q.slice(0,420),a:old.answer.slice(0,750)}].slice(-3);
  changeMode('hybrid');focusInfo();$('question').focus()
 }
 if(b.id==='retry')$('composer').requestSubmit();
 if(['copy','export'].includes(b.id)){
  const text='# '+current.q+'\n\n'+current.answer+'\n\n## Sources\n\n'+current.sources.map((p,i)=>'['+(i+1)+'] '+p.title+' · '+p.page+' '+p.url).join('\n\n');
  if(b.id==='copy'){try{await navigator.clipboard.writeText(text);b.textContent='Copied'}catch{notify('Copy unavailable. Use Markdown export.')}}
  else{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/markdown'}));a.download='folio-research.md';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)}
 }
};
function controls(){
 $('send').disabled=!ready&&!pending;
 $('send').innerHTML=pending?(current===inflight?'Stop '+icon('x',16):'View search'):'Ask '+icon('up');
}
async function status(){
 try{
  const res=await fetch('/api/status');const data=await res.json();
  if(data.revision!==revision){await refreshLibrary();revision=data.revision}
  updateJob(data.job);
  ready=data.status==='ready'&&!data.busy;
  $('status').className=ready?'ready':'';
  $('status').textContent=ready?data.device+' ready':data.busy?(data.job?.active?'Indexing':'Working'):data.status==='failed'?'Engine unavailable':'Loading models';
  if(data.status==='failed'&&!pending)notify('Model startup failed. Close other agent terminals, check your local index and restart this server.')
 }catch{ready=false;$('status').textContent='Server offline';$('status').className=''}
 controls();setTimeout(status,ready?4000:1200)
}
$('composer').onsubmit=async e=>{
 e.preventDefault();
 if(pending){if(current===inflight)pending.abort();else show('home',inflight);return}
 const q=$('question').value.trim();if(!q){$('question').focus();return}
 if(!ready){notify('Wait for the engine to finish loading or handling the previous request.');return}
 const r={q,scope,turns,report:$('brief').getAttribute('aria-pressed')==='true',mode:$('mode').value,stage:'start'};pending=new AbortController();inflight=r;
 show('home',r);controls();const start=Date.now();
 elapsedTimer=setInterval(()=>{if($('elapsed'))$('elapsed').textContent=Math.floor((Date.now()-start)/1000)+'s'},1000);
 try{
  const resp=await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q,mode:r.mode,ids:r.scope.map(x=>x.id),turns:r.turns,report:r.report}),signal:pending.signal});
  if(!resp.ok)throw Error((await resp.json()).message);
  const reader=resp.body.getReader(),decoder=new TextDecoder();let buffer='';
  while(true){
   const part=await reader.read();if(part.done)break;
   buffer+=decoder.decode(part.value,{stream:true});const items=buffer.split('\n');buffer=items.pop();
   for(const line of items){if(!line)continue;Object.assign(r,JSON.parse(line));if(current===r)render()}
  }
  if(r.stage==='done'&&remember){recent=[r,...recent.filter(a=>a.q!==q||a.mode!==r.mode||a.scope?.[0]?.id!==r.scope[0]?.id||a.scope?.[1]?.id!==r.scope[1]?.id)].slice(0,20);write('recent',recent);nav()}
  else if(r.stage!=='error'&&r.stage!=='done')throw Error('Response interrupted.')
 }catch(err){r.stage='error';r.message=pending.signal.aborted?'Stopped. An active model call may still need time to finish.':err.message;if(current===r)render()}
 finally{clearInterval(elapsedTimer);pending=null;inflight=null;ready=true;nav();controls()}
};
$('question').oninput=e=>{e.target.style.height='auto';e.target.style.height=Math.min(200,Math.max(70,e.target.scrollHeight))+'px'};
$('question').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(!pending)$('send').click()}};
window.onkeydown=e=>{if(e.key==='Escape')sidebar(false);if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!$('dialog').open){e.preventDefault();$('new').click()}};
function focusInfo(){
 const label=scope.map(p=>p.title).join('  /  ');
 $('focus').hidden=!turns.length&&!scope.length;
 $('focus').innerHTML='<span>'+esc([turns.length?'Following up · '+turns[turns.length-1]?.q:'',label].filter(Boolean).join(' · '))+'</span><button type="button" id="exitFocus" aria-label="Clear paper and conversation context">'+icon('x')+'</button>';
 $('exitFocus').onclick=()=>{scope=[];turns=[];focusInfo()};
 $('mode').disabled=!!scope.length;
 $('question').placeholder=turns.length?'Ask a follow-up…':scope.length?'Ask about your selection…':'Ask a research question…'
}
function pick(p,forced=false){
 if(selected.some(x=>x.id===p.id)){if(!forced)selected=selected.filter(x=>x.id!==p.id)}
 else if(selected.length<2)selected.push(p);
 else alert('Choose two papers at a time.');
 listing()
}
function askPapers(rows){
 show('home');scope=rows.map(p=>({id:p.id,title:p.title}));focusInfo();changeMode('hybrid');
 $('question').value=rows.length===2?'Compare the main contributions, methods, evidence and limitations of these two papers.':'';
 $('question').focus()
}
$('resetSelection').onclick=()=>{selected=[];listing()};
$('compare').onclick=()=>{if(selected.length===2)askPapers(selected)};
$('brief').onclick=()=>{$('brief').setAttribute('aria-pressed',String($('brief').getAttribute('aria-pressed')!=='true'))};
async function refreshLibrary(){
 const response=await fetch('/api/papers');if(!response.ok)throw Error('Library unavailable');
 papers=await response.json();selected=selected.filter(s=>papers.some(p=>p.id===s.id));
 saved=saved.map(s=>papers.find(p=>p.title===s.title)||s);
 nav();listing()
}
async function manage(path,body=null){
 const resp=await fetch('/api/library/'+path,{method:'POST',headers:{'X-Folio':'6'},body});
 const data=await resp.json();if(!resp.ok)throw Error(data.message||'Please retry.');return data.message
}
function updateJob(job){
 if(!job?.label||hiddenJob){$('progress').hidden=true;return}
 $('progress').hidden=false;
 $('progressLabel').textContent=job.label+' · '+job.total+' papers · '+job.upgraded+' PDF upgrades'+(job.errors?' · '+job.errors+' skipped ('+job.last_error+')':'');
 $('pause').textContent=job.active?'Pause':'Dismiss';
 $('pause').onclick=async()=>{if(job.active){try{await manage('pause');$('pause').textContent='Stopping…'}catch(e){alert(e.message)}}else{hiddenJob=true;$('progress').hidden=true}}
}
$('import').onclick=()=>{
 modal('Add papers','<div class="tabs"><button id="manual">Upload PDFs</button><button id="expand">Expand library</button></div><div id="addForm"></div><p role="status" id="feedback"></p>');
 let working=false;
 function busy(b){working=b;$('manual').disabled=b;$('expand').disabled=b;$('apply').disabled=b}
 function openTab(auto){
  if(working)return;
  $('feedback').textContent='';
  $('manual').className=auto?'':'chosen';$('expand').className=auto?'chosen':'';
  $('addForm').innerHTML=auto?
   '<p>Bring in foundational and recent AI research from arXiv. The target includes your existing collection.</p><label>Target size <select id="target"><option>50</option><option>100</option><option selected>250</option></select></label><label><input id="full" type="checkbox"> Download and index full PDFs too</label><p>Abstracts are indexed first. Full text can take a long time and use significant bandwidth. Collection occupies the search worker. Pause and resume at any point.</p><button class="primary" id="apply">Start collection</button>':
   '<p>Add up to ten text-based PDFs at a time, each under 24 MiB and 150 pages. Files are stored locally. When you ask questions, relevant text may be sent to your LLM provider.</p><input id="files" type="file" multiple accept="application/pdf,.pdf"><button class="primary" id="apply">Index selected PDFs</button>';
  $('apply').onclick=async()=>{
   const feedback=$('feedback');
   if(!ready){feedback.textContent='Wait until the engine is ready.';return}
   busy(true);
   try{
    if(auto){
     await manage('collect?target='+$('target').value+'&full='+Number($('full').checked));
     hiddenJob=false;ready=false;controls();$('dialog').close();show('library');
     updateJob((await (await fetch('/api/status')).json()).job)
    }else{
     const files=Array.from($('files').files);
     if(!files.length||files.length>10)throw Error('Select one to ten PDFs.');
     const issues=[];let count=0;
     for(const file of files){
      feedback.textContent='Indexing '+file.name+'…';
      try{if(file.size>24*1024*1024)throw Error('Over 24 MiB');
       await manage('upload?name='+encodeURIComponent(file.name),file);count++
      }catch(e){issues.push(file.name+' · '+e.message)}
     }
     await refreshLibrary();
     feedback.textContent=[count+' added',...issues].join('\n');
     if(!issues.length){$('dialog').close();show('library')}
    }
   }catch(e){feedback.textContent=e.message}finally{if(feedback.isConnected)busy(false)}
  }
 }
 $('manual').onclick=()=>openTab(false);$('expand').onclick=()=>openTab(true);openTab(false)
};
show('home');controls();status();
