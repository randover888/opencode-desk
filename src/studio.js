'use strict';
(()=>{
const W=$('workspace'),modal=$('deskModal'),picker=$('pathModal')
const B={project:0,filter:'all',devices:{},skills:[],tools:[],q:{projects:[],tasks:[],events:[]},snap:null,chosen:'',busy:false,stamp:0,seq:0,initialized:false}
const here=()=>document.body.dataset.page
const pages=['board','queue','workers','skills','editor']
const txt=x=>html(x).replaceAll('"','&quot;').replaceAll("'","&#39;")
const attr=(k,x)=>' '+k+'="'+txt(x)+'"'
const btn=(a,t,i,style='light',id='',extra='')=>'<button type="button" class="'+style+'" data-do="'+a+'"'+attr('data-n',id)+' '+extra+'>'+(i?icon(i):'')+html(t)+'</button>'
const sq=(a,t,i,id)=>btn(a,'',i,'square',id,attr('title',t)+attr('aria-label',t))
const opt=(n,label,v)=>'<option'+attr('value',n)+(v===n?' selected':'')+'>'+html(label)+'</option>'
const badge=(s,label)=>'<span class="sbadge '+txt(s)+'">'+html(label||s)+'</span>'
const head=(t,s,cmd='')=>'<div class="whead"><div><h1>'+t+'</h1><div class="intro">'+s+'</div></div><div class="right">'+cmd+'</div></div>'
const card=(s,c='')=>'<article class="card '+c+'">'+s+'</article>'
const cap=(t,i,right='')=>'<div class="cap">'+icon(i)+'<h2>'+html(t)+'</h2><div class="grow"></div>'+right+'</div>'
const modelLabel=id=>String(id||'').replace(/^desk-(mac(?:-[0-9a-f]{16})?)(?=\/)/,(_,m)=>hosts[m]||m)
const machine=m=>'<span class="machine '+txt(m)+'">'+icon(symbols[m]||'laptop')+html(hosts[m]||'Worker')+'</span>'
const code=x=>'<code>'+html(x)+'</code>'
const warn=s=>s?'<div class="warning">'+icon('circle-alert')+html(s)+'</div>':''
const request=(m,op,args={})=>new Promise(resolve=>ask(m,op,args,resolve))
const choose=(list,v)=>list.map(r=>opt(r[0],r[1],v)).join('')
const getP=id=>B.q.projects.find(p=>p.id===+id)
const tasks=id=>B.q.tasks.filter(t=>t.project===+id)
const counts=ts=>['running','queued','done','attention'].map(s=>ts.filter(t=>s==='attention'?['failed','blocked','interrupted','cancelled'].includes(t.status):t.status===s).length)
const roleNames={plan:'Planner',build:'Builder',review:'Reviewer',test:'Test engineer',research:'Researcher',docs:'Writer'}
const roles=Object.entries(roleNames)
const scopes={all:'Entire workflow',plan:'Planner only',work:'Builders, testers, writers & researchers',review:'Reviewers only'}
function providerDescription(raw){
 const policy=JSON.parse(raw)
 return policy.model+' · '+scopes[policy.scope]+' · '+(hosts[policy.machine]||policy.machine)
}
const feedback=s=>{if(!s)return;$('toast').textContent=s;$('toast').hidden=false;clearTimeout(B.toast);B.toast=setTimeout(()=>$('toast').hidden=true,4200)}
const time=t=>t?stamp(t*1000):'—'
const isBoard=()=>['board','queue'].includes(here())
const running=()=>B.q.tasks.some(t=>t.status==='running')
function updateCount(){
 const [a,b]=counts(B.q.tasks)
 $('workCount').hidden=!a&&!b;$('workCount').textContent=String(a+b)
 const active=running()||(!B.q.paused&&B.q.projects.some(p=>!p.paused&&tasks(p.id).some(t=>t.status==='queued')))
 if(B.active!==active){B.active=active;post({job:'agents',op:'agentStatus',active})}
}
function replace(content){
 const old=W.scrollTop,open=[...W.querySelectorAll('details[open]')].map(x=>x.id)
 const wrap='<div class="wrap studio">'+content+'</div>'
 if(W.firstChild?.classList.contains('studio')&&wrap===B.last)return
 B.last=wrap;W.innerHTML=wrap
 open.forEach(id=>{if(id&&$(id))$(id).open=true})
 W.scrollTop=old
}
async function refreshQueue(){
 if(B.poll||B.busy)return
 B.poll=true
 const seq=B.seq,p=B.project,r=await request('local','tracks',p?{action:'detail',project:p}:{action:'list'})
 B.poll=false
 if(seq!==B.seq||B.busy)return
 if(r.projects){B.q=r;B.initialized=true;updateCount()}
 B.err=r.error||''
 B.stamp=Date.now()
 if(isBoard()){render();$('syncStamp').textContent='Updated '+clock(B.stamp)}
}
async function mutate(action,args={},m='local',go=false){
 if(B.busy)return false
 B.busy=true;B.seq++
 const r=await request(m,'tracks',{action,...args})
 B.busy=false
 if(r.error||!r.projects){let problem=r.error||'Queue unavailable.';if(modal.open&&$('formErr'))$('formErr').textContent=problem;else feedback(problem);return false}
 B.q=r;B.err='';B.stamp=Date.now();updateCount()
 if(go){B.project=r.project;window.navigateDesk('board');W.scrollTop=0}
 if(isBoard())render()
 return true
}
function enableWorker(m){
 if(S[m])return
 const mac=m!=='windows', d=B.devices[m]
 const name=(d.name||'Mac').replace(/[^a-zA-Z0-9 ._-]/g,'').trim()||'Mac'
 hosts[m]=mac?name+' · '+d.address.split('.').slice(-2).join('.'):'Windows'
 window.registerDeskHost(m,hosts[m])
 symbols[m]=mac?'laptop':'monitor'
 S[m]=newState()
 const b=document.createElement('button');b.id=m;b.title=hosts[m]+(m==='mac'?' (⌘3)':mac?'':' (⌘2)');b.dataset.h=m
 b.innerHTML='<span>'+icon(symbols[m])+'<b class="dot"></b></span>'+hosts[m]+'<small>Connecting</small>'
 b.onclick=()=>switchTo(m)
 document.querySelector('.hosts').append(b)
 refresh(m)
}
async function scanWorkers(){
 if(B.checking){B.rescan=true;return}
 B.checking=true
 const response=await request('local','workers',{action:'list'})
 B.checking=false
 if(B.rescan){B.rescan=false;return scanWorkers()}
 if(response.devices){
   B.devices=response.devices
   for(const [m,d] of Object.entries(B.devices))if(d.paired)enableWorker(m)
 }
 if(here()==='workers')render()
}
async function inventory(check=false){
 if(B.toolsBusy){if(check)B.checkNext=true;return}
 B.toolsBusy=true
 if(here()==='skills')render()
 const r=await request('local','capabilities',{check})
 B.toolsBusy=false
 B.skills=r.skills||[];B.tools=r.tools||[];B.toolError=r.warning||r.error
 if(here()==='skills')render()
 if(B.checkNext){B.checkNext=false;inventory(true)}
}
function snapshot(s){
 B.snap=s
 if(here()==='workers')render()
}
function sync(force){
 if(isBoard())refreshQueue()
 if(here()==='workers')scanWorkers()
 if(here()==='skills'&&force)inventory(false)
 if(here()==='editor'&&force)window.deskEditor.refresh()
}
function render(){
 if(here()==='editor'){window.deskEditor.render();return}
 if(!pages.includes(here()))return
 if(isBoard()){
  const p=getP(B.project)
  const info=warn(B.err||(!B.initialized?'Connecting to the queue…':!B.q.online?'Scheduler offline. Tasks will stay here until Desk reconnects.':B.q.paused?'Queue paused. Running tasks can finish.':''))
  replace(info+(here()==='queue'?queue():p?project(p):board()))
 }else replace(here()==='workers'?workers():skills())
}
function empty(i,title,copy,action=''){
 return '<div class="blank splash">'+icon(i)+'<b>'+html(title)+'</b><span>'+html(copy)+'</span>'+action+'</div>'
}
const progress=ts=>{
 const done=ts.filter(t=>t.status==='done').length
 return '<div class="progress">'+ts.map(t=>'<i class="s-'+t.status+'"'+attr('title',t.title+' · '+t.status)+'></i>').join('')+'</div><small>'+done+' of '+ts.length+' complete</small>'
}
function board(){
 const rows=B.q.projects.map(p=>{
  const ts=tasks(p.id),[a,b,,c]=counts(ts)
  return '<button data-do="goal" data-n="'+p.id+'" class="goalCard"><span class="row">'+machine(p.machine)+badge(p.status)+'</span><strong>'+html(p.title)+'</strong><span class="excerpt">'+html(p.goal)+'</span><span class="spacer"></span>'+progress(ts)+'<span class="row"><span>'+a+' running · '+b+' queued'+(c?' · '+c+' need review':'')+'</span>'+icon('arrow-up-right')+'</span></button>'
 }).join('')
 return head('Project goals','Describe an outcome and let OpenCode plan work across agents.',btn('queue','Queue','list-checks')+btn('create','New goal','plus','solid'))+
 (rows?'<div class="goalGrid">'+rows+'</div>':card(empty('panels-top-left','What do you want to build?','Pick a workspace and describe the result. Start with a planner or assign a single agent. You choose how many follow-up lanes it can create.',btn('create','Create your first goal','plus','solid'))))+
 '<div class="fine">Agents use saved files on each assigned machine. A project can include tasks on separate computers. Desk does not sync their folders.</div>'
}
function project(p){
 const ts=tasks(p.id),eventList=B.q.events.filter(e=>e.project===p.id)
 const route=ts[0]?.policy?ts[0]:null
 const ds=(B.q.decisions||eventList).filter(e=>e.kind==='decision'&&e.project===p.id)
 return '<div class="row">'+btn('home','All goals','arrow-left','plain')+'<span class="grow"></span>'+badge(p.status)+btn(p.paused?'resume':'pause',p.paused?'Start lanes':'Pause starts',p.paused?'play':'pause','light',p.id)+btn('add','Add agent','plus','solid',p.id)+'</div>'+
 card('<div class="row">'+machine(p.machine)+code(p.directory)+'<span class="grow"></span>'+sq('edit','Open files','file-code-2',p.id)+'</div><h1>'+html(p.title)+'</h1><p class="goalText">'+html(p.goal)+'</p>'+(p.suite&&p.suite!=='{}'?'<small>'+html(({fleet:'Fleet tests · 27 calls and example validation',functions:'Python function tests',order:'File prerequisites'})[JSON.parse(p.suite).mode]||'')+'</small>':'')+progress(ts)+
 '<div class="row"><small>'+p.used+' / '+p.budget+' automatic lanes used · '+html(route?providerDescription(route.policy):p.model==='delegate'?'Lead assigns models · '+(p.lead==='auto'?'Best fit':p.lead):p.model==='auto'?'Auto model':p.model)+(p.skill?' · '+html(p.skill):'')+'</small>'+btn('decision','Log decision','notebook-pen','plain',p.id)+'</div>','goalDetail')+
 cap('Agent lanes','git-fork',btn('queue','All tasks','arrow-up-right','plain'))+
 (ts.length?card(ts.map(t=>taskRow(t,false)).join(''),'taskList'):empty('bot','No lanes yet','Add an agent and give it a task.'))+
 '<div class="twocol records">'+card(cap('Decisions','notebook-pen',sq('decision','Log decision','plus',p.id))+(ds.length?ds.map(logRow).join(''):'<p class="fine">Project decisions and concise agent rationales will appear here.</p>'))+
 card(cap('Run history','history')+eventList.filter(e=>e.kind!=='decision').map(logRow).join(''))+'</div>'
}
function logRow(e){
 return '<div class="logItem"><small>'+html(e.kind)+(e.task?' · #'+e.task:'')+' · '+time(e.created)+'</small><div>'+html(e.detail)+'</div></div>'
}
function taskRow(t,global){
 const parent=getP(t.project)
 const info=(global?parent.title+'  ·  ':'')+(t.parent?'From #'+t.parent+'  ·  ':'')+roleNames[t.role]+(t.hosted?' · Provider':' · Ollama')+(t.skill?'  ·  '+t.skill:'')+'  ·  '+(t.selected||t.preferred||(t.model==='delegate'?'Lead assigns model':t.model))
 const tag=t.stopping?'stopping':t.status
 const action=['queued','blocked','running'].includes(t.status)?btn('cancel','Cancel','square','plain',t.id,t.stopping?'disabled':''):
 ['failed','cancelled','interrupted'].includes(t.status)?btn('retry','Retry','rotate-cw','light',t.id):''
 const meta=[t.attempt?'Attempt '+t.attempt:'Awaiting dispatch',t.started?'Started '+time(t.started):'Created '+time(t.created),t.finished?'Finished '+time(t.finished):''].filter(Boolean).join(' · ')
 const log=B.q.events.filter(e=>e.task===t.id&&['model','route','routing','reason','decision','check'].includes(e.kind))
 return '<details class="lane" id="lane-'+t.id+'"><summary>'+icon('chevron-right')+'<div class="laneName"><b>#'+t.id+'  '+html(t.title)+'</b><small>'+html(info)+'</small></div>'+machine(t.machine)+badge(tag)+'</summary>'+
 '<div class="taskBody"><div class="row">'+code(t.directory)+sq('file','Open workspace in Editor','file-code-2',t.id)+'</div><small>'+html(meta)+'</small>'+
 (t.policy?'<small>Approved routing · '+html(providerDescription(t.policy))+'</small>':'')+
 (t.files?.length?'<small>'+(t.gate>0?'Verify':'Write scope')+' · '+html(t.files.join(', '))+'</small>':'')+'<p>'+html(t.prompt)+'</p><div class="row">'+icon('cpu')+code(t.selected||t.preferred||t.model)+(t.session?sq('session','Copy OpenCode session ID','copy',t.id):'')+'</div>'+
 (t.depends.length?'<small>Requires '+t.depends.map(x=>'#'+x).join(', ')+'</small>':'')+
 log.map(logRow).join('')+warn(t.error)+(t.summary?'<div class="answer">'+safeMarkdown(t.summary)+'</div>':'')+
 '<div class="row">'+(global?btn('goal','View goal','arrow-up-right','plain',t.project):'')+btn('decisionTask','Log decision','notebook-pen','plain',t.id)+'<div class="grow"></div>'+action+'</div></div></details>'
}
function queue(){
 const q=B.q,ts=q.tasks,[a,b,c,d]=counts(ts)
 const filters=[['all','All tasks',ts.length],['running','Running',a],['queued','Queued',b],['attention','Needs review',d],['done','Done',c]]
 const filtered=ts.filter(t=>B.filter==='all'||(B.filter==='attention'?['failed','blocked','interrupted','cancelled'].includes(t.status):t.status===B.filter))
 const rank=t=>t.status==='running'?0:t.status==='queued'?1:2
 filtered.sort((x,y)=>rank(x)-rank(y)||(rank(x)===2?y.id-x.id:x.id-y.id))
 const stop=q.paused?'resumeAll':'pauseAll'
 return head('Task queue','Up to three agents. Conflicting edits wait for the workspace to clear.',btn(stop,q.paused?'Resume queue':'Pause queue',q.paused?'play':'pause')+btn('single','New task','plus','solid'))+
 '<div class="pills">'+filters.map(([key,label,n])=>btn('filter',label+'  '+n,'',key===B.filter?'on':'',key)).join('')+'</div>'+
 (filtered.length?card(filtered.map(t=>taskRow(t,true)).join(''),'taskList'):card(empty('list-checks','No tasks in this view','Start a task directly or create a goal to plan multiple lanes.',btn('home','Project goals','panels-top-left'))))+
 '<div class="fine">Pausing prevents new starts. Quitting Desk interrupts active jobs. Review partial changes before retrying.</div>'
}
function workers(){
 const s=B.snap,r=s?.routing
 const tiles=Object.keys(S).map(m=>{
   const hw=s?.[m],connected=!!hw||(!s&&S[m].ready&&!S[m].err)
   const readings=[hw?.power,hw?.sleepMinutes===0?'Idle sleep off':hw?.sleepMinutes?'Sleep after '+hw.sleepMinutes+' min':'',hw?.memory?Math.round(hw.memory/2**30)+' GB RAM':''].filter(Boolean)
   const detail=hw?readings.join(' · '):S[m].err||(s?'Check power, Tailscale and Remote Login.':'Waiting for a fresh reading')
   return card('<div class="row">'+machine(m)+badge(connected?'done':'paused',connected?'Online':s||S[m].ready?'Unavailable':'Checking')+'</div><p>'+html(hw?.chip||'Awaiting device readings')+'</p><small>'+html(m==='local'?'Local execution':(B.devices[m]?.address||'')+' · SSH')+'</small>'+
    '<small>'+html(detail)+'</small><div class="row">'+btn('workerGoal','Goal','plus','plain',m)+btn('workspace','Files','folder-open','plain',m)+btn('chats','Chats','messages-square','plain',m)+'</div>','deviceCard '+m)
 }).join('')
 const pairing=card(cap('Headless Mac setup','network')+
 '<p>Use the same Tailscale account on every Mac. Pair each worker once, then keep it powered with its lid open. Desk checks for returning workers automatically.</p>'+
 (B.devices.windows?.paired?'':btn('pair','Pair Windows PC','monitor','light','windows')))
 const choices=(r?.choices||[]).map(c=>'<div class="choice"><div>'+code(modelLabel(c.model))+'<small>'+html(c.reason)+'</small></div>'+badge(c.automatic?'done':'manual',c.automatic?'Auto eligible':'Manual')+'</div>').join('')
 return head('Workers','Choose where files and tools run independently of the inference host.',btn('pair','Add Mac','plus','solid','mac')+btn('refresh','Check workers','rotate-cw'))+
 '<div class="workerGrid">'+tiles+'</div>'+card(cap('Automatic model selection','cpu',btn('single','New task','plus','light'))+
 '<div class="modelPick">'+html(modelLabel(r?.model)||(!s?'Checking available memory…':'No automatic fit'))+'</div><p>'+html(r?.reason||'Waiting for a fresh hardware sample.')+'</p>'+
 '<small>Lead agents can assign eligible models to their own follow-up tasks. Desk checks memory again at dispatch. Fit estimates include model weights and runtime headroom. Available memory can change between requests.</small>'+
 (choices?'<details id="allFits"><summary>Compare local models</summary>'+choices+'</details>':''))+pairing
}
function skills(){
 return head('Skills & integrations','Choose a skill to guide an agent, or check the connections available on this Mac.',btn('check',B.toolsBusy?'Checking…':'Check integrations','rotate-cw','light','',B.toolsBusy?'disabled':''))+
 warn(B.toolError)+card(cap('OpenCode MCP servers','blocks','<small>Interactive chats on this Mac</small>')+
 B.tools.map(t=>'<div class="choice"><div><b>'+html(t.id)+'</b><small>'+html(t.description+' · '+t.scope)+'</small></div>'+badge(t.status==='Connected'?'done':'manual',t.status)+'</div>').join('')+
 '<p class="fine">External integrations may send requests outside your network. Queued agents use restricted tools and the model route you approve.</p>')+
 cap('Skills','book-open','<small>'+B.skills.length+' available</small>')+'<div class="skillGrid">'+B.skills.map(s=>card('<h2>'+html(s.id)+'</h2><p>'+html(s.description)+'</p><details id="skill-'+s.id+'"><summary>Instructions</summary><div class="answer">'+safeMarkdown(s.body)+'</div></details>'+btn('use','Use for task','arrow-up-right','plain',s.id))).join('')+'</div>'
}
function browse(cb,start='local'){
 let seq=0,where=null
 async function read(m,path=''){
   const n=++seq
   const base='<div class="row"><h2>Choose a workspace</h2>'+sq('dismiss','Close','x')+'</div><div class="pills">'+Object.keys(S).map(x=>btn('machine',hosts[x],symbols[x],m===x?'on':'',x)).join('')+'</div>'
   picker.innerHTML=base+'<p>Reading folders…</p>'
   const data=await request(m,'folders',{path})
   if(n!==seq||!picker.open)return
   const rows=data.items||data.roots||[]
   where={m,path,rows,...data}
   picker.innerHTML=base+'<div class="breadcrumb">'+btn('up','','arrow-up','square','',!path?'disabled':'title="Parent"')+code(path||hosts[m])+btn('select','Choose folder','check','solid','',!where.canOpen?'disabled':'')+'</div>'+
    warn(data.error)+'<input placeholder="Filter folders" id="pathQuery" autocomplete="off"><div class="folderScroll">'+rows.map((f,i)=>btn('open',f.name,'folder','fileChoice',i,attr('title',f.path))).join('')+(rows.length?'':'<p>No subfolders found.</p>')+'</div>'
   $('pathQuery').oninput=e=>picker.querySelectorAll('.fileChoice').forEach(b=>b.hidden=!b.textContent.toLowerCase().includes(e.target.value.toLowerCase()))
 }
 picker.onclick=e=>{
  const b=e.target.closest('button[data-do]');if(!b||b.disabled)return
  const {do:a,n}=b.dataset
  if(a==='machine')read(n)
  if(a==='dismiss')picker.close()
  if(a==='up')read(where.m,where.parent)
  if(a==='open')read(where.m,where.rows[n].path)
  if(a==='select'&&where.canOpen){picker.close();cb(where.m,where.path)}
 }
 picker.showModal();read(S[start]?start:'local')
}
function form(title,content,action,accept){
 modal.innerHTML='<form id="studioForm"><div class="row"><h2>'+html(title)+'</h2>'+sq('dismiss','Close','x')+'</div>'+content+
 '<div role="alert" id="formErr"></div><div class="row"><span class="grow"></span>'+btn('dismiss','Cancel','','plain')+'<button type="submit" class="solid" id="commitGoal">'+html(action)+'</button></div></form>'
 modal.querySelectorAll('[data-do=dismiss]').forEach(b=>b.onclick=()=>modal.close())
 $('studioForm').onsubmit=async e=>{
   e.preventDefault();let b=$('commitGoal');if(b.disabled)return
   b.disabled=true
   try{if(await accept(new FormData(e.target)))modal.close()}finally{b.disabled=false}
 }
 modal.showModal()
}
const input=(label,id,placeholder,max,def='',area=false)=>'<label>'+html(label)+(area?'<textarea rows="4"':'<input type="text"'+attr('value',def))+attr('name',id)+attr('placeholder',placeholder)+' required maxlength="'+max+'">'+(area?html(def)+'</textarea>':'')+'</label>'
const select=(label,id,options,value)=>'<label>'+html(label)+'<select'+attr('name',id)+attr('id','field-'+id)+'>'+choose(options,value)+'</select></label>'
function newJob(kind,init={}){
 const preset=window.agentPreset
 if(preset&&!init.model&&!init.provider&&!init.project&&(!init.machine||init.machine==='local')){
   if(preset.mode==='account'||(preset.mode==='hybrid'&&kind==='goal')){
     init={...init,provider:preset.account,scope:preset.mode==='hybrid'?'review':'all'}
   }
   if(preset.local)init={...init,model:'desk-local/'+preset.local}
 }
 const add=kind==='add',goal=kind==='goal',p=add?getP(init.project):null
 let m=init.machine||p?.machine||'local',dir=init.directory||p?.directory||''
 const opts=B.snap?.routing?.choices||[]
 const models=opts.filter(x=>x.tools).map(x=>[x.model,modelLabel(x.model)+(!x.automatic?' · Manual':'')])
 const primary='auto'
 const leads=opts.filter(x=>x.automatic&&x.model!==primary).map(x=>[x.model,modelLabel(x.model)])
 const pin=init.model||p?.model||(goal||init.role==='plan'?'delegate':'auto')
 if(!['auto','delegate'].includes(pin)&&!models.some(x=>x[0]===pin))models.unshift([pin,pin+' · check availability'])
 const slots=goal?'<div class="formGrid">'+select('First step','plan',[['plan','Plan and assign lanes'],['manual','Let me add agents']],'plan')+
 '<label>Automatic lane limit<input type="number" name="budget" min="1" max="24" value="6" required></label></div><label class="ck" id="reviewOpt"><input type="checkbox" name="review" checked>Verify outputs with an independent reviewer</label><div id="checksOpt">'+select('Acceptance checks','suite',[['none','Review and syntax only'],['custom','Python function tests or file dependencies'],['fleet','Fleet · Python simulation and example checks']],'none')+'<label id="testsField" hidden>JSON test plan<textarea name="testPlan" rows="5" maxlength="48000" placeholder=\'{"tests":[{"call":"calc.add","args":[1,2],"expected":3}],"requires":{}}\'></textarea></label><small id="suiteHelp"></small><label id="requiredField">Required files (optional)<textarea name="required" rows="2" maxlength="7800" placeholder="One relative path per line"></textarea></label><small id="checkHint"></small></div>':
 '<div class="formGrid">'+select('Agent role','role',roles,init.role||'build')+select('Skill','skill',[['','Role defaults'],...B.skills.map(x=>[x.id,x.id])],init.skill||p?.skill||'')+'</div>'
 const seed=init.file?'Work with the saved file '+init.file+'.\n':''
 const deps=add&&tasks(p.id).length?'<details><summary>Wait for earlier tasks</summary><div class="depList">'+tasks(p.id).map(t=>'<label class="ck"><input type="checkbox" name="dep" value="'+t.id+'">#'+t.id+' '+html(t.title)+'</label>').join('')+'</div></details>':''
 const providerFields=select('Model source','source',[['local','Open models · Ollama'],['account','Subscription or API · OpenCode']],init.provider?'account':'local')+
 '<div id="accountFields" hidden><div class="row"><b id="accountHost"></b>'+btn('reloadModels','Refresh','rotate-cw','plain')+'</div>'+
 '<small id="providerStatus" role="status"></small>'+
 select('Connected provider model','accountModel',[['','Select a model']],'')+
 (goal?select('Use provider for','scope',Object.entries(scopes),init.scope||'all'):'')+
 '<small id="providerCost"></small><label class="ck"><input type="checkbox" name="approve" id="accountOK">I authorize this provider for the selected work, including automatic follow-ups within scope.</label></div>'
 const content=input(goal?'Project name':'Task name','title',goal?'Offline reading list':'Add a search field',goal?160:200)+
 input(goal?'What should the agents accomplish?':'Instructions','prompt',goal?'Describe the outcome, constraints and how to verify the result.':'Include the desired change and a way to check it.',goal?12000:16000,seed,true)+
 '<div id="jobPath" class="row"><span id="where"></span>'+btn('choose','Change','folder-open','light')+'</div>'+slots+providerFields+
 select('Ollama routing','model',[['delegate','Lead model assigns each lane'],['auto','Auto · available memory'],...models],pin)+
 select('Lead model','lead',[['auto','Best current fit'],...leads],p?.lead||primary)+
 '<small id="routeHint"></small>'+deps+
 (add?'<small>'+(p.paused?'This goal is paused. Start it when ready.':'This agent can start as soon as its dependencies finish.')+'</small>':
 '<label class="ck"><input type="checkbox" name="start" checked>Start when queued</label>')+
 '<small id="authority"></small>'
 form(goal?'New project goal':add?'Add an agent':'New task',content,goal?'Create goal':add?'Add agent':'Queue task',f=>{
  if(!dir){$('formErr').textContent='Use Change to select a project folder.';return false}
  const spec={directory:dir,title:f.get('title'),model:f.get('model'),skill:f.get('skill')||''}
  if(!manualOnly()&&f.get('source')==='account'){
    if(!f.has('approve')||!dir||!f.get('accountModel')||!catalog.includes(f.get('accountModel'))||loadedFor!==m){
      $('formErr').textContent='Choose an available model and authorize its use for this workspace.'
      return false
    }
    spec.provider={approved:true,model:f.get('accountModel'),scope:f.get('scope')||'all',machine:m,directory:dir}
    spec.model=spec.provider.scope==='all'||spec.model==='delegate'?'auto':spec.model
  }
  if(spec.model==='delegate')spec.lead=f.get('lead')
  if(goal&&f.has('review')&&f.get('plan')==='plan'){
    if(f.get('suite')==='fleet')spec.suite='fleet'
    if(f.get('suite')==='custom'){
      try{spec.suite=JSON.parse(f.get('testPlan'))}catch{ $('formErr').textContent='Enter valid JSON for the test plan.';return false }
      if(!spec.suite||typeof spec.suite!=='object'||Array.isArray(spec.suite)||!Object.keys(spec.suite).length){ $('formErr').textContent='Provide a tests or requires object.';return false }
    }
  }
  if(!goal)spec.role=f.get('role')
  if(add)return mutate('add',{...spec,project:p.id,prompt:f.get('prompt'),depends:f.getAll('dep').map(Number)},m,true)
  return mutate('create',{...spec,goal:f.get('prompt'),autoplan:goal&&f.get('plan')==='plan',start:f.has('start'),required:goal&&f.has('review')&&spec.suite!=='fleet'?String(f.get('required')||'').split(/\r?\n/).map(x=>x.trim()).filter(Boolean):[],review:goal&&f.get('plan')==='plan'&&f.has('review'),budget:goal?+f.get('budget'):1},m,true)
 })
 let catalog=[],loadedFor='',loadID=0
 const manualOnly=()=>goal&&$('field-plan').value==='manual'
 const usesProvider=()=>!manualOnly()&&$('field-source').value==='account'
 const resetConsent=()=>{$('accountOK').checked=false;$('formErr').textContent=''}
 async function listAccounts(preferred=''){
   const seq=++loadID,host=m,select=$('field-accountModel')
   resetConsent();catalog=[];loadedFor=''
   select.innerHTML=opt('','Checking models…','')
   $('providerStatus').textContent='Checking OpenCode on '+hosts[m]+'…'
   hints()
   const result=await request(host,'providers',{agents:true})
   if(loadID!==seq||host!==m||!select.isConnected||!modal.open)return
   catalog=result.models||[];loadedFor=host
   select.innerHTML=choose([['','Select an available model'],...catalog.map(id=>[id,id])],catalog.includes(preferred)?preferred:'')
   $('providerStatus').textContent=result.error||(catalog.length?
     (preferred&&!catalog.includes(preferred)?'That chat model is unavailable to automated agents. ':'')+'Use a tool-capable model. Confirm the account in OpenCode Desktop.':
     'No connected models found. Connect a provider in OpenCode Desktop on this device, then refresh.')
   hints()
 }
 function where(){ $('where').innerHTML=machine(m)+code(dir||'Select a trusted project folder') }
 function hints(){
   const manual=manualOnly(),external=usesProvider()
   if(external&&$('field-model').value==='delegate')$('field-model').value='auto'
   const model=$('field-model').value,lead=model==='delegate'
   if(goal){
     const off=manual||+modal.querySelector('[name=budget]').value<2
     $('reviewOpt').hidden=off
     const review=$('reviewOpt').querySelector('input')
     review.disabled=off
     $('checksOpt').hidden=off||!review.checked
     const mode=$('field-suite').value,limit=+modal.querySelector('[name=budget]').value
     $('testsField').hidden=mode!=='custom'
     $('requiredField').hidden=mode==='fleet'
     $('suiteHelp').textContent=mode==='none'?'':(mode==='fleet'?'Checks graph.py, scheduler.py, report.py and cases.json. ':'List top-level Python files below. Use tests for pure functions or requires for file prerequisites. ')+'Declared Python and Fleet data are copied to an isolated process on this Mac. No shell commands.'
     $('checkHint').textContent=limit>=9&&mode!=='none'?'Executable checks can trigger two repair and review cycles within this limit.':limit>=5?'Desk reserves two slots for one scoped repair and a fresh review. Missing files and syntax errors block completion.':'Use a limit of five or more to reserve a repair and a fresh review. Failed checks block completion.'
   }
   const scope=goal?$('field-scope').value:'all',all=external&&scope==='all'
   $('field-source').parentElement.hidden=manual
   $('accountFields').hidden=!external
   $('accountHost').textContent='OpenCode on '+hosts[m]
   $('field-model').parentElement.hidden=all||manual
   $('field-model').querySelector('[value=delegate]').disabled=external
   $('field-lead').parentElement.hidden=!lead||manual||external
   $('routeHint').hidden=all||manual
   $('accountOK').disabled=!external||!dir||!$('field-accountModel').value
   const limit=goal?Number(modal.querySelector('[name=budget]').value):add?Math.max(0,p.budget-p.used):1
   $('providerCost').textContent=(dir?'':'Choose a folder using Change. ')+
     'Prompts, files and tool results may leave this device. OpenCode uses its active sign-in or API key. Plan limits and charges may apply. '+
     (goal?'One planner and up to '+limit+' automatic lanes. ':'This agent and up to '+limit+' additional lanes. ')+
     'Each lane may make multiple requests. '+(all?'':'All other roles use Ollama.')
   $('commitGoal').disabled=external&&(!$('accountOK').checked||$('accountOK').disabled)
   const reason=opts.find(x=>x.model===model)?.reason||B.snap?.routing?.reason||'Fit is checked at dispatch.'
   $('routeHint').textContent=lead?'The lead chooses each agent’s model. If unavailable, Desk logs a private fallback.':model==='auto'?'Current estimate · '+(B.snap?.routing?.model||'Pending')+' · '+reason:'Pinned for this lane and its follow-ups. '+reason
   $('authority').textContent=(manual?'You will add tasks manually. ':goal?'Agents may edit files in this folder. ':['review','research'].includes($('field-role').value)?'This agent can inspect files. ':'This task can lead to edits in this folder. ')+(goal?'':'Follow-up work uses the project’s remaining lane budget. ')+(manual?'Choose a model when adding each agent.':external?'The provider runs under the workspace computer’s OpenCode account.':'Context goes to Ollama on this Mac or paired devices.')
 }
 where();hints();if(goal){$('field-suite').addEventListener('change',()=>{if($('field-suite').value==='fleet'&&+modal.querySelector('[name=budget]').value===6)modal.querySelector('[name=budget]').value=9;hints()});modal.querySelector('[name=budget]').oninput=hints;$('reviewOpt').querySelector('input').onchange=hints}
 modal.querySelector('[data-do=choose]').onclick=()=>browse((host,path)=>{
   const changed=host!==m
   m=host;dir=path;resetConsent();where()
   if(changed&&usesProvider())listAccounts();else hints()
 },m)
 modal.querySelectorAll('select').forEach(el=>el.onchange=()=>{
    resetConsent()
    if(usesProvider()&&(el.id==='field-source'||el.id==='field-plan'))listAccounts()
    else hints()
 })
 modal.querySelector('[data-do=reloadModels]').onclick=()=>listAccounts($('field-accountModel').value)
 $('accountOK').onchange=hints
 modal.querySelectorAll('input:not(#accountOK),textarea').forEach(el=>el.addEventListener('input',()=>{resetConsent();hints()}))
 if(usesProvider())listAccounts(init.provider||'')
}

function record(project,task){
 form('Log a decision',input('Decision and rationale','detail','What did you decide, and what evidence led to it?',4000,'',true),'Save decision',f=>mutate('decision',{project,task,detail:f.get('detail')}))
}
W.addEventListener('click',e=>{
 const b=e.target.closest('button[data-do]');if(!b||b.disabled||!pages.includes(here()))return
 const {do:a,n}=b.dataset,t=B.q.tasks.find(x=>x.id===+n),p=getP(n)
 switch(a){
 case 'goal':case 'home':B.project=a==='home'?0:+n;window.navigateDesk('board');W.scrollTop=0;refreshQueue();break
 case 'queue':B.filter='all';window.navigateDesk('queue');break
 case 'single':newJob('single');break
 case 'create':newJob('goal');break
 case 'add':newJob('add',{project:+n});break
 case 'decision':record(+n);break
 case 'decisionTask':record(t.project,t.id);break
 case 'retry':case 'cancel':
   form(a==='retry'?'Retry this agent?':'Cancel this task?','<p>'+html(t.title)+'</p>'+(a==='retry'&&t.policy?warn('Retry uses the existing approval for '+providerDescription(t.policy)+'. External requests may consume quota or incur charges.'):'')+'<small>Any existing edits will remain on '+html(hosts[t.machine])+'. Review partial changes before running the task again.</small>',a==='retry'?'Retry':'Cancel task',()=>mutate(a,{task:+n,confirmPolicy:t.policy}));break
 case 'resume':case 'pause':mutate(a,{project:+n});break
 case 'pauseAll':case 'resumeAll':mutate(a);break
 case 'filter':B.filter=n;render();break
 case 'edit':window.deskEditor.open(p.machine,p.directory);break
 case 'file':window.deskEditor.open(t.machine,t.directory);break
 case 'session':post({op:'copy',job:'clip',value:t.session});feedback('Session ID copied');break
 case 'workerGoal':browse((machine,directory)=>newJob('goal',{machine,directory}),n);break
 case 'workspace':browse(window.deskEditor.open,n);break
 case 'chats':window.navigateDesk('chats');switchTo(n);break
 case 'refresh':$('sync').click();break
 case 'pair':window.openSetup(2,n);break
 case 'check':inventory(true);break
 case 'use':newJob('single',{skill:n,role:({'reviewer':'review','architect':'plan','researcher':'research','desk-ui-audit':'review','quality-assurance':'test','desk-release-check':'review','desk-local-inference':'research','desk-handoff':'docs'})[n]||'build'});break
 }
})
window.deskUI={scanWorkers,get machines(){return Object.keys(S)},hosts,browse,withProvider:provider=>newJob('goal',{provider}),withModel:model=>newJob('goal',{model}),task:(machine,directory,file)=>newJob('single',{machine,directory,file}),goal:(machine,directory)=>newJob('goal',{machine,directory})}
window.studio={render,sync,snapshot,pages,enter(p){
 if(pages.includes(p))sync(false)

},get stamp(){return B.stamp}}
setInterval(()=>{if((isBoard()||B.active)&&!modal.open&&!picker.open)refreshQueue()},2800)
setInterval(()=>{if(!isBoard()&&!B.active&&document.visibilityState==='visible')refreshQueue()},20000)
setTimeout(()=>{scanWorkers();refreshQueue();inventory()},0)
})()
