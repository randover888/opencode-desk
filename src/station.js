'use strict';
(()=>{
const D={page:'overview',snapshot:null,query:'',source:'',chosen:'local',pending:{},err:{},history:[],events:[],probe:null,info:null,report:null,stamp:0,auth:0,pane:{},from:null,browse:null,folderSeq:0,span:60,openProject:null}
const tabs={board:'Project goals',editor:'File editor',queue:'Task queue',workers:'Workers',skills:'Skills & integrations',overview:'Observatory',chats:'Chats',projects:'Projects',live:'Live terminals',models:'Model library',research:'Research',activity:'Activity'}
const names={'desk-local':'This Mac','desk-mac':'Remote Mac','desk-windows':'Windows'}
const owner={'desk-local':'local','desk-mac':'mac','desk-windows':'windows'}
window.registerDeskHost=(id,label)=>{names['desk-'+id]=label;owner['desk-'+id]=id}
const system=()=>D.snapshot?.current||{}
const count=n=>Number.isFinite(n)?n.toLocaleString():'—'
const gb=(n,k=1)=>Number.isFinite(n)?(n/1e9).toFixed(k)+' GB':'—'
const gib=n=>Number.isFinite(n)?(n/1073741824).toFixed(1)+' GiB':'—'
const pct=n=>Number.isFinite(n)?Math.round(n)+'%':'—'
const ms=n=>Number.isFinite(n)?Math.round(n)+' ms':'—'
const timeOf=t=>t?clock(t*1000):'—'
const whole=(a,b)=>Number.isFinite(a)&&b>0?100*a/b:null
const amt=(a,b)=>Number.isFinite(a)&&b>0?gib(a).replace(' GiB','')+' / '+gib(b):'Unavailable'
const bar=(val)=>'<div class="meter"><i style="width:'+Math.min(100,Math.max(0,val||0))+'%"></i></div>'
const listRows=m=>S[m].rows.filter(r=>!r.archived&&!r.temporary)
const mid=m=>m.provider+'/'+m.id
const liveList=m=>Object.values(running).filter(l=>!m||l.machine===m)
const btn=(a,t,i,style='',extra='')=>'<button class="'+style+'" data-act="'+a+'" '+extra+'>'+(i?icon(i):'')+t+'</button>'
const machine=(m)=>'<span class="machine '+m+'">'+icon(symbols[m])+html(hosts[m])+'</span>'
const head=(title,sub,buttons='')=>'<div class="whead"><div><h1>'+title+'</h1><div class="intro">'+sub+'</div></div>'+buttons+'</div>'
const cap=(name,i,more='')=>'<div class="cap">'+icon(i)+'<h2>'+name+'</h2><div class="grow"></div>'+more+'</div>'
const card=(c,cls='')=>'<article class="card '+cls+'">'+c+'</article>'
const empty=(t,desc,i='inbox')=>'<div class="blank">'+icon(i)+'<b>'+html(t)+'</b><span>'+html(desc)+'</span></div>'
const alertBox=s=>s?'<div class="warning">'+icon('circle-alert')+html(s)+'</div>':''
const signal=(ok,text)=>'<span class="signal '+(ok?'ok':'')+'"><i></i>'+html(text)+'</span>'
const rowStat=(l,t)=>'<div class="statline"><span>'+html(l)+'</span><strong>'+html(t)+'</strong></div>'
const escAttr=s=>html(s).replaceAll('"','&quot;').replaceAll("'","&#39;")
const W=$('workspace')
let toastTimer
function toast(message){
 $('toast').textContent=message;$('toast').hidden=false;clearTimeout(toastTimer)
 toastTimer=setTimeout(()=>$('toast').hidden=true,3700)
}
function event(title,detail,ok=true){
 D.events.unshift({title,detail,ok,t:Math.floor(Date.now()/1000)})
 D.events.length=Math.min(D.events.length,100)
}
function updateStrip(){
 const busy=Object.values(D.pending).some(Boolean)||D.browse?.loading
 const when=['board','queue'].includes(D.page)?studio.stamp:D.page==='research'?D.infoAt:['projects','live'].includes(D.page)?Math.max(...Object.values(S).map(s=>s.last)):D.stamp
 $('sync').classList.toggle('spin',!!busy)
 $('syncStamp').textContent=busy?'Updating…':when?'Updated '+clock(when):'Waiting for data'
 $('sectionName').textContent=tabs[D.page]
 $('livecount').textContent=liveList().length||''
 $('livecount').hidden=!liveList().length
}
function load(op,force=false){
 if(D.pending[op])return
 if(!force&&op==='research'&&D.info&&Date.now()-D.infoAt<60000)return
 D.pending[op]=true;updateStrip()
 ask('local',op,{},res=>{
   D.pending[op]=false;D.err[op]=res.error||''
   if(!res.error){
    if(op==='observatory'){
      const old=system();D.snapshot=res;studio.snapshot(res)
      const data=system();D.stamp=Date.now()
      const samples=new Map(D.history)
      for(const [t,v] of (res.history||[]))samples.set(t,v)
      if(Number.isFinite(data.t))samples.set(data.t,data.ms)
      D.history=[...samples].filter(pt=>Date.now()/1000-pt[0]<3600).sort((a,b)=>a[0]-b[0]).slice(-300)
      if(!old.t)event('Monitor connected',res.source)
      if(old.t&&!!old.local!==!!data.local)event('Local Ollama',data.local?'Connected':'Unavailable',!!data.local)
    }
    if(op==='research'){D.info=res;D.infoAt=Date.now()}
   }
   if(op==='research'&&res.error)D.info=null
   if(op==='observatory'&&res.error){D.snapshot=null;studio.snapshot(null);D.stamp=0}
   updateStrip()
   if((['overview','models','activity'].includes(D.page)&&op==='observatory')||(D.page==='research'&&op==='research'))render()
 })
}
function sync(force=false){
 if(force){for(const m of Object.keys(S))refresh(m,true);if(D.page==='live')for(const l of liveList())snap(l)}
 if(studio.pages.includes(D.page))studio.sync(force)
 if(['overview','models','activity','workers','board','queue','skills','editor'].includes(D.page)&&(!D.snapshot||force||Date.now()-D.stamp>11000))load('observatory')
 if(D.page==='research')load('research',force)
 if(D.page==='projects'&&force&&D.browse)browse(D.browse.m,D.browse.path)
}
function unmount(){
 for(const l of liveList())if(l.div.closest('.pane')){
   $('terms').append(l.div);l.div.hidden=l!==current
 }
}
function page(p){
 if(!tabs[p])return
 const change=D.page!==p
 unmount()
 if(change){D.query='';D.source='';D.browse=null;D.folderSeq++;W.scrollTop=0;D.openProject=null}
 D.page=p;document.body.dataset.page=p
 document.querySelectorAll('#dock button').forEach(b=>{b.classList.toggle('picked',b.dataset.page===p);b.setAttribute('aria-pressed',b.dataset.page===p?'true':'false')})
 updateStrip()
 if(p==='chats'){
   W.replaceChildren()
   if(current){const l=current;requestAnimationFrame(()=>{if(current===l&&D.page==='chats'){l.fit.fit();size(l);l.term.focus()}})}
   return
 }
 render()
 if(studio.pages.includes(p)||!D.snapshot||Date.now()-D.stamp>12000||p==='research'||p==='activity')sync()
}
window.navigateDesk=page
function showChat(m,r){
 page('chats');switchTo(m);notice=''
 if(r){const s=S[m];s.search='';s.filter=r.temporary||r.archived?'all':'recent';$('filter').value=s.filter;$('query').value='';s.selected=key(m,r);s.view=null
   if(running['live-'+s.selected])activate(running['live-'+s.selected]);else showPreview(true)
   $('chats').querySelector('.chosen')?.scrollIntoView({block:'nearest'})
 }
}
window.deskChanged=(kind,m)=>{
 if(kind==='opened')D.pane[m]=S[m].view
 if(kind==='opened'||kind==='closed')event(hosts[m],kind==='closed'?'Terminal disconnected':'Terminal opening')
 updateStrip()
 if(kind==='list'&&['projects','overview'].includes(D.page)&&!D.browse)render()
 if(D.page==='live'&&kind==='closed')render()
}
function openLive(l){
 page('chats');switchTo(l.machine);activate(l)
}
function launch(m,path,model=''){
 const proj=path.split(/[\\/]/).filter(Boolean).pop()
 const row={id:'folder-'+(++req),gen:'2',title:'New chat',exists:true,project:proj,directory:path,model}
 page('chats');switchTo(m);notice='';start(true,row)
}
function confirm(title,body,action,proceed){
 $('launchTitle').textContent=title;$('launchBody').innerHTML=body;$('accept').textContent=action
 $('launchForm').onsubmit=e=>{e.preventDefault();$('launchDialog').close();proceed()}
 $('launchDialog').showModal()
}
$('dismiss').onclick=()=>$('launchDialog').close()
function history(){
 const samples=D.history.slice(-D.span).filter(x=>Number.isFinite(x[1]))
 if(!samples.length)return empty('Waiting for the catalog','Latency samples appear when the Ollama catalog responds.','chart-spline')
 const nums=samples.map(p=>p[1]),max=Math.max(...nums,1),min=Math.min(...nums)
 const median=[...nums].sort((a,b)=>a-b)[Math.floor(nums.length/2)]
 const v=nums.map((v,i)=>[5+590*i/Math.max(1,nums.length-1),115-98*v/(max*1.1)])
 const path=v.map(([x,y],i)=>(i?'L':'M')+x.toFixed(2)+' '+y.toFixed(2)).join(' ')
 const end=v.at(-1)
 return '<div class="plotstats"><strong>'+ms(system().ms)+'</strong><span>Median '+ms(median)+'</span><span>Peak '+ms(max)+'</span></div>'+
 '<svg class="trace" role="img" aria-label="Ollama catalog response times in milliseconds" viewBox="0 0 600 120" preserveAspectRatio="none"><defs><linearGradient id="glow" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#95dac1" stop-opacity=".22"/><stop offset="100%" stop-color="#95dac1" stop-opacity=".015"/></linearGradient></defs>'+
 [12,46,80,115].map(y=>'<path d="M0 '+y+'H600" stroke="#2e343c" stroke-dasharray="3 6"/>').join('')+'<path fill="url(#glow)" d="'+path+'L'+end[0]+' 118 L5 118Z"/><path fill="none" stroke="#91e5c4" stroke-width="2" vector-effect="non-scaling-stroke" d="'+path+'"/>'+
 v.map(([x,y],i)=>'<circle cx="'+x+'" cy="'+y+'" r="'+(i===v.length-1?4:6)+'" fill="'+(i===v.length-1?'#a8f1d6':'transparent')+'"><title>'+timeOf(samples[i][0])+' · '+ms(nums[i])+'</title></circle>').join('')+'</svg>'+
 '<div class="chartfoot"><span>'+timeOf(samples[0][0])+'</span><span>'+samples.length+' samples · catalog requests</span><span>'+timeOf(samples.at(-1)[0])+'</span></div>'
}
function machineTile(m){
 const d=D.snapshot?.[m],s=S[m],ok=s.ready&&!s.err,pc=m==='windows'
 const stat=(n,t,x)=>'<div class="gauge">'+rowStat(n,t)+bar(x)+'</div>'
 let info=d?'<div class="spec">'+html(d.chip||'CPU')+'</div><div class="gauges">'+stat('CPU',pct(d.cpu),d.cpu)+stat('Memory',amt(d.used,d.memory),whole(d.used,d.memory))+'</div>':'<div class="offlineMsg">'+html(s.err||(D.snapshot?'Device metrics unavailable':'Waiting for telemetry…'))+'</div>'
 if(d&&pc)info+='<div class="addon">'+icon('cpu')+'<div><b>'+html((d.gpu||'GPU unavailable').replace('NVIDIA GeForce ',''))+'</b><small>'+amt(d.vused,d.vtotal)+' VRAM</small></div><span>'+pct(d.gload)+(Number.isFinite(d.temp)?' · '+d.temp+'°C':'')+'</span></div>'
 if(d)info+='<div class="addon">'+icon('layers')+'<div><b>Ollama</b><small>'+count((system().models||[]).filter(x=>owner[x.provider]===m).length)+' local models</small></div>'+signal(d.ollama,d.ollama?'Online':'Optional')+'</div>'
 return card('<div class="machTop">'+machine(m)+signal(ok,ok?(m==='local'?'Local':'SSH online'):s.err?'Offline':'Checking')+'</div>'+info+
 '<div class="machAction">'+btn('machine',listRows(m).length+' recent chats','messages-square','plain','data-m="'+m+'"')+btn('browse','Open folder','folder-open','plain','data-m="'+m+'"')+'</div>','deviceCard '+m)
}
function latencyCard(){
 return card(cap('API latency','chart-spline','<select aria-label="Sample count" id="sampleSpan">'+[12,60,180].map(n=>'<option '+(D.span===n?'selected':'')+' value="'+n+'">Last '+n+'</option>').join('')+'</select>')+history())
}
function overview(){
 const rows=recentEntries().slice(0,4)
 return head('AI workstation','Choose a workspace, open a chat or plan a project.','<div class="right">'+btn('models','Choose model','boxes','light')+btn('newGoal','New goal','plus','solid')+'</div>')+
 alertBox(D.err.observatory)+
 '<div class="twocol">'+Object.keys(S).map(machineTile).join('')+
 card(cap('Get started','square-terminal')+'<p class="fine">Open Setup to connect OpenCode, download a model or test your workstation. Choose local, subscription or hybrid agents.</p><p class="fine">Goals can use Ollama, a connected provider or both. Pair a Mac or Windows PC to share compute over Tailscale.</p><div class="machAction">'+btn('browse','Open project','folder-open','plain','data-m="local"')+btn('workers','Pair device','network','plain')+'</div>')+'</div>'+
 card(cap('Resume work','history',btn('projects','All projects','arrow-up-right','plain'))+(rows.length?rows.map(chatLine).join(''):empty('No recent chats','Choose Open project to start your first session.')))
}
function recentEntries(){
 return Object.keys(S).flatMap(m=>listRows(m).map(r=>({m,r}))).sort((a,b)=>b.r.updated-a.r.updated)
}
function chatLine({m,r}){
 return '<button class="chatLine" data-act="row" data-m="'+m+'" data-id="'+escAttr(key(m,r))+'">'+machine(m)+'<b>'+html(r.title)+'</b><span>'+html(r.project)+'</span><time>'+ago(r.updated)+'</time>'+icon('arrow-up-right')+'</button>'
}
function filterBox(place,options){
 return '<div class="toolbar"><label>'+icon('search')+'<input id="stationSearch" autocomplete="off" placeholder="'+place+'" value="'+escAttr(D.query)+'"></label><select id="stationSource" aria-label="Filter sources">'+Object.entries(options).map(([key,name])=>'<option value="'+key+'" '+(D.source===key?'selected':'')+'>'+html(name)+'</option>').join('')+'</select></div>'
}
function matches(v){return v.toLowerCase().includes(D.query.trim().toLowerCase())}
function models(){
 const d=system(),all=d.models||[],rows=all.filter(m=>(!D.source||m.provider===D.source)&&matches(mid(m)+' '+(m.quant||'')+' '+names[m.provider]))
 const total=head('Models','Pick the service that will receive your prompt and project context.')+
 card(cap('Subscriptions & API providers','messages-square',btn('providers',D.pending.providers?'Loading…':'Choose provider model','boxes','light'))+
 '<p class="fine">Connect a supported plan such as ChatGPT Plus, Pro or GitHub Copilot in OpenCode Desktop → Connect provider. Use /models to switch. Paid chats can send files to a provider and consume plan limits or API credits. Catalog listings do not guarantee access.</p>'+
 (D.providers?'<div class="toolbar"><label><input id="paidModel" list="paidChoices" placeholder="Type or select a provider/model ID" autocomplete="off"></label><datalist id="paidChoices">'+D.providers.map(x=>'<option value="'+escAttr(x)+'"></option>').join('')+'</datalist>'+btn('paid','Chat','messages-square','light')+btn('providerGoal','Goal','plus','solid')+'</div>':'')+alertBox(D.err.providers))+
 head('Open models','Ollama models on this Mac and paired devices. Goals only use models that support tools.')+
 filterBox('Search model name or quantization',{'':'All devices',...names})
 const items=rows.map(m=>{
 const idx=all.indexOf(m),loaded=D.snapshot[owner[m.provider]]?.resident?.includes(mid(m))
 const data='data-index="'+idx+'"'
 return '<div class="modelrow"><div><b title="'+escAttr(m.id)+'">'+html(m.id)+'</b><small>'+html(names[m.provider])+(loaded?' · Loaded':'')+'</small></div><span>'+html(m.quant||'—')+'</span><span>'+gb(m.size)+'</span><span>'+count(m.context)+'</span><span>'+(m.tools?'Yes':'No')+'</span><div class="right">'+(m.provider==='desk-local'?btn('modelchat','Chat','','newmodel',data):'')+(m.tools?btn('pin','Goal','','newmodel',data):'')+'</div></div>'
 }).join('')
 return total+alertBox(D.err.observatory)+card('<div class="modelrow headings"><span>Model · '+rows.length+'</span><span>Quant</span><span>Size</span><span>Context</span><span>Tools</span><span></span></div>'+(items||empty('No matching models','Open Setup → Models to choose and download an Ollama model.')),'modeltable')
}
window.setupChat=(model,external)=>modelChat(model,external)
function modelChat(name,external){
 window.deskUI.browse((m,path)=>{
   if(m!=='local'){toast('For remote chats, use Projects and choose /models on that device.');return}
   confirm('Open a chat on this Mac','<p>'+html(name)+'</p><p>'+html(path)+'</p><p>'+(external?'This provider may receive project content and charge your account.':'Uses Ollama on this Mac.')+' OpenCode may load tools and settings. Choose a trusted folder and verify the model before prompting.</p>','Open chat',()=>launch(m,path,name))
 })
}
function projectGroups(){
 const groups=new Map()
 for(const {m,r} of recentEntries()){
  const id=m+'|'+r.directory
  if(!groups.has(id))groups.set(id,{m,r,rows:[]})
  groups.get(id).rows.push(r)
 }
 return [...groups.values()]
}
function projects(){
 const target=D.source||D.chosen
 const h=head('Projects','Choose a saved workspace or browse a machine for a new one.',btn('browse','Browse '+hosts[target],'folder-open','solid','data-m="'+target+'"'))
 if(D.browse){
  const b=D.browse,m=b.m
  const rows=b.items||b.roots||[]
  const listing=rows.map((item,i)=>matches(item.name)?btn('enter','<b>'+html(item.name)+'</b><span>'+html(item.path)+'</span>'+icon('chevron-right'),'folder','folderLine','data-index="'+i+'"'):'').join('')
  return head('Open folder','Start a new OpenCode chat on the machine that owns the files.',btn('backlist','All projects','move-left','light'))+
   '<div class="pills">'+Object.keys(S).map(x=>btn('browse',hosts[x],symbols[x],x===m?'on '+m:'','data-m="'+x+'"')).join('')+'</div>'+
   card('<div class="breadcrumb">'+btn('parent','','arrow-up','square',!b.path?'disabled':'title="Parent folder"')+'<code>'+html(b.path||hosts[m])+'</code>'+btn('editDir','Edit','file-code-2','light',!b.canOpen?'disabled':'')+btn('planDir','Goal','plus','light',!b.canOpen?'disabled':'')+btn('choose','New chat','square-pen','solid',!b.canOpen||b.loading?'disabled':'')+'</div>'+
   (b.loading?empty('Reading folders…',hosts[m],'folder-open'):b.error?alertBox(b.error):'<div class="toolbar"><label>'+icon('search')+'<input id="stationSearch" placeholder="Filter folders" value="'+escAttr(D.query)+'"></label></div>'+(listing||empty('No subfolders','Select New chat to use this directory.'))))
 }
 const groups=projectGroups()
 const list=groups.map(({m,r,rows},i)=>{
   if((D.source&&D.source!==m)||!matches(hosts[m]+' '+r.directory+' '+rows.map(x=>x.title).join(' ')))return ''
   const open=D.openProject===m+'|'+r.directory
   return card('<div class="projectRow"><div class="projectDetails">'+machine(m)+'<h2>'+html(r.project)+'</h2><code>'+html(r.directory)+'</code></div><div class="right">'+
    btn('expand',rows.length+(rows.length===1?' chat':' chats'),'chevron-down',open?'on':'plain','data-index="'+i+'"')+
    btn('projectEdit','Files','file-code-2','light','data-index="'+i+'" '+(!r.exists?'disabled':''))+
    btn('projectPlan','Goal','plus','light','data-index="'+i+'" '+(!r.exists?'disabled':''))+
    btn('projectNew','New chat','square-pen','light','data-index="'+i+'" '+(!r.exists||S[m].err?'disabled':''))+'</div></div>'+
    (open?rows.map(v=>chatLine({m,r:v})).join(''):chatLine({m,r})))
 }).join('')
 return h+filterBox('Find a project or conversation',{'':'All machines',...hosts})+alertBox(S[target]?.err)+(list||empty('No matching projects','Use Open folder to start a new project chat.','folder'))
}
function browse(m,path=''){
 const seq=++D.folderSeq;D.browse={m,path,loading:true};D.chosen=m;D.query='';render()
 ask(m,'folders',{path},r=>{
    if(seq!==D.folderSeq)return
    D.browse={m,path,...r};render()
 })
}
function library(){
 const data=D.info
 const h=head('Research','Obsidian and Zotero on this Mac. Only library metadata is shown.',btn('scan',D.pending.research?'Reading…':'Refresh inventory','rotate-cw','light',D.pending.research?'disabled':''))
 if(!data||data.connection!=='connected')return h+alertBox(D.err.research)+card(empty(D.pending.research?'Reading the inventory…':'Inventory unavailable',D.pending.research?'Checking local libraries.':'Check local library permissions and retry.','library'))
 const z=data.zotero,v=data.vaults,libs=z.libraries
 const totals=[['Vaults',v.length],['Notes',v.reduce((t,f)=>t+f.notes,0)],['PDFs',v.reduce((t,f)=>t+f.pdfs,0)],['Zotero items',z.status!=='unavailable'?libs.reduce((t,f)=>t+f.items,0):null]]
 const vaultItems=v.map((item,i)=>{
    let rows=item.folders.filter(d=>matches(d.name)||matches(item.name))
    if(!rows.length&&!matches(item.name))return ''
    return '<details id="v'+i+'" '+(D.query||i===0?'open':'')+'><summary>'+html(item.name)+' <small>'+html(item.status!=='available'?'Unavailable':count(item.notes)+' notes · '+count(item.pdfs)+' PDFs'+(item.partial?' · Partial':''))+'</small></summary>'+
    (item.modified?'<div class="fine">Latest change · '+stamp(item.modified*1000)+'</div>':'')+
    (item.plugins.length||item.exports.length?'<p>'+html([...item.plugins,...item.exports].join(' · '))+'</p>':'')+
    rows.map(f=>'<div class="qrow">'+icon('folder')+'<span>'+html(f.name)+'</span><small>'+count(f.notes)+' notes · '+count(f.pdfs)+' PDFs</small></div>').join('')+'</details>'
 }).join('')
 const collections=libs.map((lib,i)=>{
   const rows=lib.collections.filter(d=>matches(lib.name)||matches(d.name))
   if(!rows.length&&!matches(lib.name))return ''
   return '<details id="lib'+i+'" open><summary>'+html(lib.name)+' <small>'+count(lib.items)+' items · '+count(lib.count)+' collections</small></summary>'+
    rows.map(r=>rowStat(r.name,count(r.items))).join('')+'</details>'
 }).join('')
 return h+'<div class="totals">'+totals.map(([k,n])=>'<div><span>'+k+'</span><b>'+count(n)+'</b></div>').join('')+'</div>'+
 filterBox('Filter vaults, folders and collections',{'':'All libraries',vaults:'Obsidian',zotero:'Zotero'})+
 '<div class="twocol research '+(D.source?'single':'')+'">'+(D.source!=='zotero'?card(cap('Obsidian','book-open',signal(data.running,data.running===true?'Running':data.running===false?'Closed':'Unknown'))+(vaultItems||empty('No matching vaults','Registered Obsidian vaults appear here.'))):'')+
 (D.source!=='vaults'?card(cap('Zotero','library')+(collections||empty(z.status==='unavailable'?'No Zotero library available':'No matches',z.status==='unavailable'?'No local API or readable default Zotero database was found for this user.':'Check the filter.','library'))):'')+
 '</div><div class="fine">'+html(data.via)+' · Scanned '+stamp(data.scanned*1000)+'</div>'
}
function activity(){
 const sorted=[...(D.snapshot?.events||[]),...D.events].sort((a,b)=>b.t-a.t).slice(0,60)
 const log=sorted.map(e=>'<div class="eventline"><span class="signal '+(e.ok?'ok':'')+'"><i></i></span><div><b>'+html(e.title)+'</b><small>'+html(e.detail)+'</small></div><time>'+timeOf(e.t)+'</time></div>').join('')
 return head('Activity','Local Ollama response times and events during this session.')+'<div class="twocol">'+latencyCard()+card(cap('Event log','activity')+'<div class="log" id="eventsList">'+log+'</div>')+'</div>'
}
function snap(l){if(l.div.offsetWidth){l.fit.fit();size(l)}}
function split(){
 unmount()
 const panes=Object.keys(S).map(m=>{
  const options=liveList(m),chosen=options.find(x=>x.job===D.pane[m])||options.find(x=>x.job===S[m].view)||options[0]
  if(chosen)D.pane[m]=chosen.job
  return '<div class="pane '+m+'" id="pane-'+m+'"><div class="paneHead">'+machine(m)+(chosen?'<select aria-label="'+escAttr(hosts[m])+' active chats" data-pane="'+m+'">'+options.map(l=>'<option value="'+l.job+'" '+(chosen===l?'selected':'')+'>'+html(l.title)+'</option>').join('')+'</select>'+btn('expandLive','','arrow-up-right','square','data-job="'+chosen.job+'" title="Open full terminal"'):'')+'</div>'+
  (chosen?'':empty('No live terminal','Continue a chat or start one in a project.','square-terminal')+'<div class="centerBtn">'+btn('machine','Choose a chat','messages-square','light','data-m="'+m+'"')+'</div>')+'</div>'
 }).join('')
 W.innerHTML='<div class="panes '+(Object.keys(S).length===3?'trio':Object.keys(S).length===1?'solo':'')+'">'+panes+'</div>'
 for(const m of Object.keys(S)){
   const l=running[D.pane[m]]
   if(!l)continue
   const pane=$('pane-'+m)
   pane.append(l.div);l.div.hidden=false
   requestAnimationFrame(()=>snap(l))
 }
}
function render(){
 updateStrip()
 if(D.page==='chats')return
 if(studio.pages.includes(D.page)){studio.render();return}
 if(D.page==='live'){split();return}
 const el=document.activeElement,focus=el?.id==='stationSearch',cursor=focus?el.selectionStart:0
 const typed=$('paidModel')?.value
 const oldTop=W.scrollTop,expanded=new Map([...W.querySelectorAll('details')].map(x=>[x.id,x.open])),evt=$('eventsList')?.scrollTop
 const renderers={overview,models,research:library,activity,projects}
 W.innerHTML='<div class="wrap">'+renderers[D.page]()+'</div>'
 if(typed&&$('paidModel'))$('paidModel').value=typed
 if(el?.id==='paidModel')$('paidModel')?.focus()
 expanded.forEach((open,id)=>{if($(id)&&!(D.page==='research'&&D.query))$(id).open=open})
 if(evt&&$('eventsList'))$('eventsList').scrollTop=evt
 if(focus&&$('stationSearch')){$('stationSearch').focus({preventScroll:true});$('stationSearch').setSelectionRange(cursor,cursor)}
 W.scrollTop=oldTop
}
$('dock').onclick=e=>{const p=e.target.closest('button')?.dataset.page;if(p)page(p)}
$('sync').onclick=()=>sync(true)
W.addEventListener('input',e=>{if(e.target.id==='stationSearch'){D.query=e.target.value;render()}})
W.addEventListener('change',e=>{
 if(e.target.id==='stationSource'){D.source=e.target.value;render()}
 if(e.target.id==='sampleSpan'){D.span=+e.target.value;render()}
 if(e.target.dataset.pane){D.pane[e.target.dataset.pane]=e.target.value;split()}
})
W.onclick=e=>{
 const b=e.target.closest('button[data-act]');if(!b||b.disabled)return
 const {act,m,id,index:i,job,src}=b.dataset
 switch(act){
  case 'newGoal':window.deskUI.goal();break
  case 'machine':showChat(m);break
  case 'row':showChat(m,S[m].rows.find(r=>key(m,r)===id));break
  case 'workers':case 'projects':case 'models':page(act);break
  case 'scan':load('research',true);render();break
  case 'source':D.source=D.source===src?'':src;render();break
  case 'providers':
   if(D.pending.providers)break
   D.pending.providers=true;render()
   ask('local','providers',{},r=>{
    D.pending.providers=false;D.err.providers=r.error||''
    D.providers=r.models||[]
    if(D.page==='models')render()
   });break
  case 'providerGoal':case 'paid':{
   const name=$('paidModel').value.trim()
   if(!D.providers.includes(name)||name.startsWith('desk-')){toast('Choose a provider/model from the OpenCode catalog.');break}
   if(act==='providerGoal')window.deskUI.withProvider(name);else modelChat(name,true);break
  }
  case 'pin':window.deskUI.withModel(mid(system().models[i]));break
  case 'modelchat':modelChat(mid(system().models[i]),false);break
  case 'browse':if(D.page!=='projects')page('projects');browse(m);break
  case 'parent':browse(D.browse.m,D.browse.parent);break
  case 'backlist':D.folderSeq++;D.browse=null;D.query='';D.source='';render();break
  case 'enter':browse(D.browse.m,(D.browse.items||D.browse.roots)[i].path);break
  case 'projectEdit':case 'projectPlan':{
   const g=projectGroups()[i];if(!g)break
   if(act==='projectEdit')window.deskEditor.open(g.m,g.r.directory);else window.deskUI.goal(g.m,g.r.directory)
   break}
  case 'editDir':window.deskEditor.open(D.browse.m,D.browse.path);break
  case 'planDir':window.deskUI.goal(D.browse.m,D.browse.path);break
  case 'choose':{
   const {m:target,path}=D.browse
   confirm('Open on '+hosts[target],'<p>'+html(path)+'</p><p>OpenCode can load project settings and tools. Only open folders you trust. Check the provider before sending a prompt. Charges may apply.</p>','Start chat',()=>launch(target,path));break
  }
  case 'expand':{const {m:source,r}=projectGroups()[i],ref=source+'|'+r.directory;D.openProject=D.openProject===ref?null:ref;render();break}
  case 'projectNew':{const {m:source,r}=projectGroups()[i];showChat(source,r);start(true);break}
  case 'expandLive':if(running[job])openLive(running[job]);break
 }
}
window.addEventListener('resize',()=>{if(D.page==='live')for(const l of liveList())snap(l)})
window.addEventListener('focus',()=>{if(Date.now()-D.stamp>16000)sync()})
setInterval(()=>{if(document.visibilityState==='visible'&&!document.querySelector('dialog[open]'))sync()},15000)
window.stationHealth=()=>JSON.stringify({desk:JSON.parse(window.deskHealth()),source:D.snapshot?.source||D.err.observatory,models:system().models?.length,pc:!!D.snapshot?.windows,mac:!!D.snapshot?.local,ui:W.querySelectorAll('article').length,setup:!!document.querySelector('#setup[open] .suGrid')})
page('overview')
})()
