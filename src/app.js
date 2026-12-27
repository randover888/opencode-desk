'use strict';
const $=s=>document.getElementById(s);
const icon=n=>ICONS[n]||'';
function html(s){let t=document.createElement('div');t.textContent=String(s??'');return t.innerHTML}
for(const i of document.querySelectorAll('[data-i]'))i.outerHTML=icon(i.dataset.i)
const hosts={local:'This Mac'}, symbols={local:'laptop',windows:'monitor'};
function newState(){return {rows:[],err:'',ready:false,pending:false,selected:null,last:0,filter:'recent',search:'',view:null,cache:null}}
const S={};for(let m of Object.keys(hosts))S[m]=newState()
let host='local',req=0,version=0,running={}, callbacks={},notice='',current=null;
const state=()=>S[host];
const key=(m,r)=>m+'-'+r.gen+'-'+r.id;
const selected=()=>state().rows.find(r=>key(host,r)===state().selected);
const stamp=ms=>new Date(ms).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
const clock=ms=>new Date(ms).toLocaleTimeString(undefined,{hour:'numeric',minute:'2-digit'});
function ago(ms){const n=Math.floor(Math.max(Date.now()-ms,0)/60000);return n<1?'Now':n<60?n+'m':n<1440?Math.floor(n/60)+'h':n<10080?Math.floor(n/1440)+'d':new Date(ms).toLocaleDateString(undefined,{month:'short',day:'numeric'})}
function post(body){window.webkit.messageHandlers.desk.postMessage(body)}
function ask(machine,op,params,cb){
 const job='read-'+(++req);callbacks[job]={cb,done:false}
 post({job,machine,op,...params})
 return job
}
window.deliver=(job,result)=>{
 const rec=callbacks[job]
 if(rec){
   if(result.closed){if(!rec.done)rec.cb({error:'The reader closed. Try refreshing.'});delete callbacks[job]}
   else{rec.done=true;rec.cb(result)}
   return
 }
 const live=running[job];if(!live)return
 if(result.error)live.error=result.error
 if(result.started){live.started=true;if(live.div.offsetWidth)live.fit.fit();size(live);if(current===live&&document.body.dataset.page==='chats')live.term.focus();window.deskChanged?.('started',live.machine)}
 if(result.output){const data=Uint8Array.from(atob(result.output),x=>x.charCodeAt(0));live.term.write(data);live.received=true}
 if(result.closed){
    let active=current===live
    if(S[live.machine].view===job)S[live.machine].view=null
    live.term.dispose();live.div.remove();delete running[job]
    if(active){
       current=null;if(!selected())state().selected=null;notice=live.error||((result.code!==0||!live.received)&&!live.stopping?'OpenCode closed before the session was available. Check the connection and try again.':'')
       showPreview(true)
    }
    sidebar();refresh(live.machine);window.deskChanged?.('closed',live.machine)
 }
}
function filtered(m){
 const s=S[m],v=s.filter,needle=s.search.trim().toLocaleLowerCase();
 return s.rows.filter(r=>(v==='all'||(v==='recent'&&!r.temporary&&!r.archived)||(v==='archive'&&r.archived)||(v==='temp'&&r.temporary&&!r.archived))&&
   (!needle||(r.title+' '+r.directory).toLocaleLowerCase().includes(needle)))
}
function devices(){
 for(const [m,name] of Object.entries(hosts)){
   let x=$(m),s=S[m];x.className=(m===host?'active ':'')+(s.err?'offline':s.ready?'online':'')
   x.setAttribute('aria-pressed',m===host?'true':'false')
   x.querySelector('small').textContent=s.err?'Offline':s.ready?(m!=='local'?'Tailscale · SSH':'This Mac'):'Connecting…'
 }
 $('refresh').classList.toggle('spin',Object.values(S).some(s=>s.pending))
}
function sidebar(){
 devices();const s=state(),rows=filtered(host);
 $('total').textContent=rows.length
 $('status').textContent=s.err?'Connection unavailable':s.last?(host!=='local'?'Private SSH connection':'Local history'):'Connecting…'
 $('clock').textContent=s.last?clock(s.last):''
 let list=$('chats'),pos=list.scrollTop;list.replaceChildren()
 let bar=$('livebar');bar.replaceChildren()
 for(const live of Object.values(running).filter(x=>x.machine===host)){
   const b=document.createElement('button');b.className='liveitem'
   b.innerHTML=icon('square-terminal')+'<span>'+html(live.title)+'</span> Live'
   b.onclick=()=>activate(live);bar.append(b)
 }
 if(!rows.length){
   let text=s.err||(!s.ready?'Reading history…':s.search?'No chats match this search.':'No chats in this view.')
   list.innerHTML='<div class="info">'+html(text)+'</div>'
 }
 for(const row of rows){
   const b=document.createElement('button'),k=key(host,row);
   b.className=k===s.selected?'chosen':'';b.title=row.title+'\n'+row.directory
   b.innerHTML='<div class="label">'+(running['live-'+k]?'<b class="dot"></b>':'')+'<span>'+html(row.title)+'</span></div><div class="desc">'+icon(!row.exists?'circle-alert':row.archived?'archive':'folder')+'<span>'+html(row.project)+'</span><time>'+html(ago(row.updated))+'</time></div>'
   b.onclick=()=>{notice='';s.selected=k;s.view=null;if(running['live-'+k])activate(running['live-'+k]);else showPreview(true)}
   b.ondblclick=()=>{if(!current&&row.exists&&!s.err)start(false)}
   list.append(b)
 }
 list.scrollTop=pos
}
function header(row){
 $('device').innerHTML=icon(symbols[host])+html(hosts[host])
 $('project').textContent=row?row.project:''
 $('project').title=row?row.directory:''
 $('new').disabled=!row||!row.exists||!!state().err
 $('new').title=row?'Start a blank chat in '+row.directory:'Choose a chat first'
 $('close').classList.toggle('invisible',!current)
 $('subhead').classList.toggle('invisible',!current)
 $('foot').classList.toggle('invisible',!!current||!row)
 document.body.classList.toggle('live',!!current)
 if(row){
   $('runwhere').textContent='Runs on '+hosts[host]
   $('version').textContent=(!row.exists?'Project folder unavailable':state().err?'Reconnect to continue':'Saved with OpenCode '+row.version)
   $('start').disabled=!row.exists||!!state().err
 }
}
function refresh(m,force=false){
 let s=S[m];if(s.pending)return
 s.pending=true;devices()
 ask(m,'list',{},res=>{
   const old=s.rows.find(r=>key(m,r)===s.selected),prev=!!s.err
   s.pending=false;s.err=res.error||'';s.ready=true
   if(res.rows){s.rows=res.rows;s.last=Date.now()}
   if(!s.err&&(!s.selected||!s.rows.some(r=>key(m,r)===s.selected))&&!s.view){
      if(!filtered(m).length&&!s.search&&s.rows.length)s.filter='all'
      const first=filtered(m)[0];s.selected=first?key(m,first):null
   }
   devices()
   window.deskChanged?.('list',m)
   if(host===m){
      $('filter').value=s.filter;sidebar()
      const now=selected()
      if(!current){
         header(now)
         if(force||prev!==!!s.err||!old||!now||old.updated!==now.updated||old.exists!==now.exists){
            s.cache=null;showPreview(false)
         }
      }
   }
 })
}
const safeMarkdown=t=>DOMPurify.sanitize(marked.parse(t,{gfm:true,breaks:true}),{ALLOWED_TAGS:['p','br','ul','ol','li','em','strong','b','i','code','pre','blockquote','h1','h2','h3','h4','h5','h6','table','thead','tbody','tr','th','td','s','hr','del'],ALLOWED_ATTR:[],ALLOW_DATA_ATTR:false,ALLOW_ARIA_ATTR:false})
function previewItems(items){
 let markup=''
 for(const e of items){
   const user=e.role==='user'
   let body=html(e.text)
   if(!user){try{body=safeMarkdown(e.text)}catch{}}
   markup+='<section class="message '+(user?'user':'assistant')+'"><div class="by"><span class="avatar">'+icon(user?'user-round':'square-terminal')+'</span>'+(user?'You':'OpenCode')+'<time>'+html(stamp(e.time))+'</time></div><div class="prose">'+body+'</div></section>'
 }
 return markup||'<div class="info">No recent text to preview. Open the chat to see its full session.</div>'
}
function showPreview(reset){
 const seq=++version
 current=null;state().view=null
 for(const l of Object.values(running))if(!l.div.closest('.pane'))l.div.hidden=true
 const row=selected(),s=state(),container=$('content'),sc=$('scroll'),top=sc.scrollTop
 header(row);sidebar()
 if(!row){
   let err=s.err
   container.innerHTML='<div class="center">'+icon(err?'circle-alert':symbols[host])+'<h2>'+html(err?'Unable to connect':s.ready?'Choose a chat':'Connecting to '+hosts[host])+'</h2>'+html(err||(!s.ready?'Reading your OpenCode history…':'Start in Projects → Browse, or open a saved chat.'))+'</div>'
   return
 }
 const title='<h1>'+html(row.title)+'</h1><div class="path">'+icon('folder')+'<span>'+html(row.directory)+'</span></div>'
 const msg=notice||s.err||(!row.exists?'The original folder is unavailable. The saved preview is still readable.':(Date.now()-row.updated<90000?'This chat changed recently. Check for an active response before sending another prompt.':''))
 const start=title+'<div class="latest">Recent messages &nbsp;·&nbsp; '+html(stamp(row.updated))+'<button id="latest">Latest '+icon('arrow-down')+'</button></div>'+(msg?'<div class="alert">'+html(msg)+'</div>':'')
 const draw=res=>{
   if(seq!==version||current)return
   container.innerHTML=start+(res.error?'<div class="info">'+html(res.error)+'</div>':previewItems(res.items))
   const jump=$('latest')
   if(jump){
     jump.onclick=()=>sc.scrollTo({top:sc.scrollHeight,behavior:'smooth'})
     if(sc.scrollHeight<=sc.clientHeight)jump.style.display='none'
   }
   sc.scrollTop=reset?0:top
 }
 if(s.cache&&s.cache.key===s.selected&&s.cache.updated===row.updated){draw(s.cache.data);return}
 container.innerHTML=start+'<div class="info">Loading preview…</div>'
 if(reset)sc.scrollTop=0
 if(s.err)return
 ask(host,'preview',{gen:row.gen,id:row.id},res=>{
   if(seq!==version)return
   if(res.items)s.cache={key:s.selected,updated:row.updated,data:res}
   draw(res)
 })
}
function size(l){
 if(l.started)post({job:l.job,op:'size',cols:l.term.cols,height:l.term.rows})
}
function activate(live){
 version++;current=live
 const s=state();s.view=live.job;s.selected=key(host,live.row)
 for(const l of Object.values(running))l.div.hidden=l!==live
 header(live.row);sidebar()
 $('livetitle').textContent=live.title
 requestAnimationFrame(()=>{if(current===live&&document.body.dataset.page==='chats'){live.fit.fit();size(live);live.term.focus()}})
}
function start(fresh,folder=null){
 if(fresh&&!folder&&current?.row.id.startsWith('folder-'))folder=current.row
 const row=folder||selected();if(!row||!row.exists||(!folder&&state().err))return
 const job='live-'+(fresh?'new-'+(++req):key(host,row))
 if(running[job]){activate(running[job]);return}

 const div=document.createElement('div');div.className='termview';$('terms').append(div)
 const term=new Terminal({fontSize:13,fontFamily:"Menlo,monospace",lineHeight:1.12,cursorBlink:true,allowProposedApi:false,
    scrollback:3000,theme:{background:'#101215',foreground:'#e9e9ea',cursor:'#9ce2c8',selectionBackground:'#3c505e'}})
 const fit=new FitAddon.FitAddon();term.loadAddon(fit)
 const live={job,machine:host,title:folder?.model|| (fresh?'New chat · '+row.project:row.title),term,fit,div,row,started:false}
 running[job]=live;activate(live);term.open(div);fit.fit()
 term.parser.registerOscHandler(52,()=>true)
 term.attachCustomKeyEventHandler(e=>{if(!e.metaKey)return true;return false})
 term.onData(data=>{if(live.started&&(document.body.dataset.page==='chats'?current===live:document.body.dataset.page==='live'&&live.div.closest('.pane')))post({op:'type',job,data})})
 term.onResize(()=>size(live))
 term.writeln('\x1b[38;5;109mOpening OpenCode on '+hosts[host]+'…\x1b[0m')
 post({op:folder?'project':'open',job,machine:host,id:row.id,gen:row.gen,directory:row.directory,new:fresh,model:folder?.model||'',cols:term.cols,height:term.rows})
 window.deskChanged?.('opened',host)
}
function switchTo(m){
 if(!S[m]||host===m)return
 host=m;document.body.dataset.host=m;notice=''
 const s=state();$('query').value=s.search;$('filter').value=s.filter
 if(s.view&&running[s.view])activate(running[s.view]);else showPreview(true)
 if(!s.last||Date.now()-s.last>15000)refresh(m)
}
$('local').onclick=()=>switchTo('local')
$('query').oninput=e=>{state().search=e.target.value;$('chats').scrollTop=0;sidebar()}
$('filter').onchange=e=>{state().filter=e.target.value;$('chats').scrollTop=0;sidebar()}
$('refresh').onclick=()=>{notice='';for(const m of Object.keys(S))refresh(m,true)}
$('start').onclick=()=>start(false);$('new').onclick=()=>start(true)
$('close').onclick=()=>{if(current)$('dialog').showModal()}
$('cancel').onclick=()=>$('dialog').close()
$('stop').onclick=()=>{$('dialog').close();if(current){current.stopping=true;post({op:'stop',job:current.job})}}
window.addEventListener('resize',()=>{if(current&&current.div.offsetWidth)current.fit.fit()})
document.addEventListener('keydown',e=>{
 if(e.defaultPrevented||document.querySelector('dialog[open]'))return
 if(e.metaKey&&e.key==='3'&&S.mac){e.preventDefault();window.navigateDesk('chats');switchTo('mac');return}
 if(e.metaKey&&e.key==='0'){e.preventDefault();window.navigateDesk('overview');return}
 if(document.body.dataset.page!=='chats'){
    if(e.metaKey&&['1','2','k'].includes(e.key))window.navigateDesk('chats')
    else{if(e.metaKey&&e.key==='r'){e.preventDefault();$('sync').click()}return}
 }
 if(e.metaKey&&e.key==='Enter'&&!current&&selected()&&!$('start').disabled){e.preventDefault();start(false);return}
 if(e.metaKey&&['k','r','1','2'].includes(e.key.toLowerCase())){
   e.preventDefault()
   if(e.key==='k'){$('query').focus();$('query').select()}
   if(e.key==='r')$('refresh').click()
   if(e.key==='1'||e.key==='2')switchTo(e.key==='1'?'local':'windows')
 }
 if(e.key==='Escape'&&document.activeElement===$('query')){$('query').value='';state().search='';sidebar();if(current)current.term.focus()}
})
window.deskHealth=()=>JSON.stringify({mac:S.local.rows.length,devices:Object.keys(S).length,shown:$('chats').children.length,messages:document.querySelectorAll('.message').length,live:!!current})
showPreview(true);refresh('local')
setInterval(()=>{if(document.visibilityState==='visible'){refresh(host);for(const m of Object.keys(S))if(m!==host&&Date.now()-S[m].last>60000)refresh(m)}},25000)
window.addEventListener('focus',()=>{if(Date.now()-state().last>10000)refresh(host)})
