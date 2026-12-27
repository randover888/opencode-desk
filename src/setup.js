'use strict';
(()=>{
const dialog=$('setup')
const steps=['Start','Models','Devices','Test']
const modes=[
 ['local','Local','cpu','Keep every agent on this Mac with Ollama.'],
 ['account','Subscription or API','messages-square','Use a connected OpenCode model for all roles.'],
 ['hybrid','Hybrid','layers','Build locally and use your account for reviews.']
]
let pullJob='',step=0,pref={},state={},busy='',message='',accounts=[],results=[],net={},target='',peer='',user='',fp='',line='',download='',done=false
const button=(id,label,style='')=>'<button data-su="'+id+'" class="'+style+'"'+(busy?' disabled':'')+'>'+html(label)+'</button>'
const row=(title,detail,control='')=>'<div class="suRow"><div class="grow"><strong>'+html(title)+'</strong><small>'+html(detail)+'</small></div>'+control+'</div>'
const input=(id,label,value)=>'<label>'+html(label)+'<input autocomplete="off" id="su-'+id+'" value="'+html(value).replaceAll('"','&quot;')+'"></label>'
const options=(id,label,items,value)=>'<label>'+html(label)+'<select id="su-'+id+'">'+items.map(([key,text])=>'<option value="'+html(key).replaceAll('"','&quot;')+'"'+(key===value?' selected':'')+'>'+html(text)+'</option>').join('')+'</select></label>'
const link=(key,title)=>button('open-'+key,title)
const box=detail=>'<div class="suBox">'+detail+'</div>'
const title=(name,desc)=>'<h2 id="setupTitle">'+html(name)+'</h2><p>'+html(desc)+'</p>'
const call=(action,params={})=>new Promise(resolve=>{
 const id=ask('local','setup',{action,...params},r=>{
 if(action==='pull'&&r.error==='The reader closed. Try refreshing.')r.error='Download stopped. You can retry to resume.'
 if(r.progress!==undefined){$('suMessage').textContent='Downloading '+download+(r.progress<0?'…':' · layer '+r.progress+'%');return}
 if(action==='pull')pullJob=''
 resolve(r)
 })
 if(action==='pull')pullJob=id
})
const provider=()=>pref.mode!=='local'
const local=()=>pref.mode!=='account'
function first(){
 return '<div class="suLabel">OpenCode Desk · 1.8</div>'+title('How should your agents work?','Choose a starting point for new goals on this Mac. You can change it for each project.')+
 '<div class="suGrid">'+modes.map(([key,label,i,desc])=>'<button data-su="mode-'+key+'" aria-pressed="'+(key===pref.mode)+'"'+(busy?' disabled':'')+'>'+icon(i)+'<strong>'+label+'</strong><small>'+desc+'</small></button>').join('')+'</div>'+
 row('Setting up a spare Mac?','Skip model selection and connect to your main Mac.',button('worker','Use as worker'))+
 row(state.chip||'This Mac',state.chip?state.ram+' GB memory · '+state.free+' GB free storage':'Checking hardware…',button('refresh','Check again'))+
 row('OpenCode Desktop',state.client?'Version '+state.client+' detected':'Required. Download the Mac app, drag it into Applications, open it once and check again.',link('client',state.desktop?'Open OpenCode':'Get OpenCode'))+
 '<p>'+(provider()?'Desk asks for approval before starting external work. Provider limits and charges can apply.':'Setup contacts Ollama on this Mac. Model downloads require an internet connection.')+'</p>'
}
function models(){
 let body=title('Connect your models','Use the buttons below to install or open each app. Return here and refresh when ready.')+
 row(state.client?'OpenCode '+state.client:'Install OpenCode 2',provider()?'In OpenCode Desktop, choose Connect provider, select your account and complete sign-in.':'Move OpenCode to Applications and open it once.',link('client',state.desktop?'Open OpenCode':'Get OpenCode'))+
 '<div class="suRow">'+button('refresh','Refresh models')+(provider()?link('accounts','Account help'):'')+'</div>'
 if(provider()){
    body+=options('account','Connected account model',[['','Select a model'],...accounts.map(v=>[v,v])],pref.account)+
    '<small>Choose a tool-capable model your plan allows. A listing does not prove access. API use may cost extra.</small>'
 }
 if(local()){
    const rec=state.recommended
    body+=row('Ollama',state.online?'Connected on this Mac':'Install Ollama in Applications and launch it, then refresh.',link('ollama',state.ollama?'Open Ollama':'Get Ollama'))
    if(state.models?.length)body+=options('local','Installed models with tools',state.models.map(v=>[v,v]),pref.local)
    if(rec)body+=box('<b>Suggested for '+html(state.ram)+' GB of memory</b><small>Estimates depend on available memory and context. Smaller models can struggle with complex tasks.</small>'+
        options('download','Choose a download',Object.entries(state.sizes).map(([id,size])=>[id,id+' · ~'+size+' GB'+(id===rec?' · Recommended':'')]),download)+
        '<div class="suRow">'+(state.models?.includes(download)?'<span class="suGood">Already installed</span>':state.online?((state.sizes[download]+1>state.free)?'<small class="suHint">Free up space or choose a smaller download.</small>':button('pull','Download model')): '<small>Start Ollama to download.</small>')+link('models','Model details')+'</div>')
 }
 return body
}
function network(){
 let body=title('Connect your computers','Optional. Skip this step to work on one Mac. Pair only computers you control.')+
 row('Tailscale',net.ip?'This Mac · '+net.ip:'Sign in to the same Tailscale account on both computers. Install the standalone Mac app in Applications.',link('tailscale',state.tailscale?'Open Tailscale':'Get Tailscale'))+
 '<div class="suRow">'+button('discover','Find devices')+link('guide','Step-by-step guide')+button('worker',target==='worker'?'Use as controller':'Use this Mac as a worker')+'</div>'
 if(!net.ip)return body+(target==='worker'?'<p>Connect Tailscale and click Find devices to continue.</p>':'')
 if(target==='worker'){
   return body+row('OpenCode 2',state.client?'Detected · '+state.client:'Install in Applications and open once before pairing.',link('client',state.desktop?'Open OpenCode':'Get OpenCode'))+
   row([state.power,state.sleepMinutes===0?'Idle sleep off':state.sleepMinutes?'Idle sleep in '+state.sleepMinutes+' min':''].filter(Boolean).join(' · ')||'Keep this Mac reachable','Plug in, leave the lid open and prevent automatic sleep on power in Battery → Options. The display can sleep.',link('battery','Open Battery'))+
   box('<b>Set up this Mac as a worker</b><p>In Sharing, enable Remote Login for this standard user only. Limit SSH to your controller. Keep full disk access off. Then click Find devices.</p>'+
     link('sharing','Open Sharing')+input('line','Paste the restricted public line from your controller',line)+
     '<p>Access lets the controller run commands as you. Verify its address and key.</p>'+button('authorize','Review access'))+
     box('<strong>Give these to your controller</strong><code>'+html(net.user)+'@'+html(net.ip)+'</code><code>'+html(net.fingerprint||'Enable Remote Login, then find devices again.')+'</code>'+(net.fingerprint?button('copyfp','Copy pairing details'):''))
 }
 const peers=net.peers||[], selected=peers.find(p=>p.ip===peer)
 body+=options('peer','Online devices',[['','Choose a Mac or Windows PC'],...peers.map(p=>[p.ip,(p.paired?'Paired · ':'')+p.name+' · '+p.ip+' · '+(p.machine==='mac'?'Mac':'Windows')])],peer)
 if(!peers.length)body+='<p>Wake the other device, check its account and try Find devices again.</p>'
 if(!selected)return body
 const mac=selected.machine==='mac', key=net[selected.machine]
 body+=box('<b>1 · Authorize this Mac</b><p>'+(mac?'On the worker Mac, open Desk → Setup → Devices → Use this Mac as a worker. Transfer the public line privately.':'Follow the Windows guide to restrict the firewall to '+html(net.ip)+', then add the public line to the worker’s authorized_keys file.')+'</p>'+
     (key?'<code>'+html(key)+'</code>'+button('copykey','Copy public line'):button('key','Create Desk key')))
 return body+box('<b>2 · Verify '+html(selected.name)+'</b><small>Read the host identity directly from the worker. Only trust a device you control.</small>'+
    (mac?input('details','Paste pairing details from the worker to fill both fields',''):'')+
    input('user','Short username on the worker',user)+input('fp',mac?'Worker SHA256 fingerprint':'Worker SHA256 fingerprint or contents of ssh_host_ed25519_key.pub',fp)+
    '<div class="suRow">'+button('pair','Verify and pair')+'</div>')
}
function review(){
 const ready=results.length&&results.every(r=>r.ok)
 return title(done?'Your setup is saved':'Test your setup','Checks installed tools, agent scheduling, model availability and paired devices. No test prompt is sent.')+
 box('<strong>'+html(modes.find(m=>m[0]===pref.mode)[1])+'</strong>'+(local()?'<small>On this Mac · '+html(pref.local||'Choose a model')+'</small>':'')+
 (provider()?'<small>'+ (local()?'Reviewers':'All roles')+' · '+html(pref.account||'Choose an account model')+'</small>':''))+
 (done?'<div class="suRow">'+button('goal','Create a goal','primary')+(local()?button('chat','Local chat'):'')+(provider()?button('paid','Account chat'):'')+'</div>':button('check','Test my setup'))+
 results.map(r=>row(r.name,r.detail,'<span class="'+(r.ok?'suGood':'suHint')+'">'+(r.ok?'Passed':'Check')+'</span>')).join('')+
 (provider()?'<p>Sign-in, billing and actual model responses are verified only when you use the provider.</p>':'')+
 (results.length&&!ready?'<p>Review the items above. You can save a preset now and finish connecting later.</p>':'')
}
function render(keep=false){
 const y=keep?dialog.querySelector('section')?.scrollTop:0
 dialog.innerHTML='<header>'+steps.map((t,i)=>'<button data-su="step-'+i+'" '+(i===step?'aria-current="step"':'')+(busy?' disabled':'')+'><b>'+(i+1)+'</b>'+t+'</button>').join('')+
 '<span class="grow"></span>'+button('close',done?'Close':'Later')+'</header><section>'+[first,models,network,review][step]()+'</section><footer>'+
 (step&&!done?button('back','Back'):'')+'<span id="suMessage" role="status">'+html(busy||message)+'</span><span class="grow"></span>'+
 (busy==='Starting download…'?'<button data-su="stop">Stop download</button>':button(done||step===2&&target==='worker'?'close':'next',done||step===2&&target==='worker'?'Done':step===3?'Save preset':step===2?'Continue':step===1?'Next · Devices' :'Next · Models','primary'))+'</footer>'
 dialog.querySelector('section').scrollTop=y||0
 if(busy)dialog.querySelectorAll('select,input').forEach(el=>el.disabled=true)
}
async function inspect(){
 const r=await call('inspect')
 if(r.error){message=r.error;return}
 state=r
 download=download||state.recommended
 if(!state.models.includes(pref.local))pref.local=state.models.includes(state.recommended)?state.recommended:state.models[0]||''
 if(step===1&&provider()){
   const result=state.client?await new Promise(resolve=>ask('local','providers',{agents:true},resolve)):{}
   accounts=result.models||[]
   if(!accounts.includes(pref.account))pref.account=''
   if(!accounts.length)message=result.error||'Connect a provider in OpenCode, then refresh models.'
 }
}
function missing(){
 if(!state.client)return 'Install OpenCode 2, open it once and refresh.'
 if(provider()&&!pref.account)return 'Choose a connected account model.'
 if(local()&&!pref.local)return 'Install or choose a local model with tools.'
 return ''
}
async function discover(action='discover'){
 const r=await call(action,{worker:target==='worker'})
 if(r.error){net={};message=r.error;return}
 net=r
 if(!net.peers.some(p=>p.ip===peer)){
   peer=net.peers.find(p=>p.machine===target&&!p.paired)?.ip||''
   fp='';user=''
 }
}
async function go(n){
 step=n;message='';done=false
 busy=n===2?'Looking for devices…':n===3?'':'Checking your Mac…'
 render()
 if(n===2&&(state.tailscale||target))await discover()
 if(n<2)await inspect()
 busy='';render()
}
dialog.oncancel=e=>{if(busy)e.preventDefault()}
dialog.oninput=e=>{
 const id=e.target.id.slice(3),v=e.target.value
 if(id==='details'){
   const match=v.trim().match(/^([\w.-]+)@([\d.]+)\s+(SHA256:[a-zA-Z0-9+/]{43})$/)
   user=fp=''
   if(match&&match[2]===peer){user=match[1];fp=match[3]}
   $('su-user').value=user;$('su-fp').value=fp
   $('suMessage').textContent=!v?'':fp?'Check the identity before pairing.':'Details must match the selected Mac.'
 }
 if(id==='fp')fp=v
 if(id==='user')user=v
 if(id==='line')line=v
}
dialog.onchange=e=>{
 const id=e.target.id.slice(3),v=e.target.value
 if(['account','local'].includes(id)){pref[id]=v;results=[]}
 else if(id==='peer'){peer=v;fp='';user=''}
 else if(id==='download')download=v
 else return
 message='';render(true)
}
dialog.onclick=async e=>{
 const action=e.target.closest('button')?.dataset.su
 if(action==='stop'&&pullJob){post({job:pullJob,op:'stopDownload'});return}
 if(!action||busy)return
 message=''
 if(action==='close'){dialog.close();return}
 if(action.startsWith('open-')){post({job:'resource',op:'resource',key:action.slice(5)});return}
 if(action.startsWith('mode-')){pref.mode=action.slice(5);results=[];render();return}
 if(action.startsWith('step-'))return go(+action.slice(5))
 if(action==='back')return go(step-1)
 if(action==='next'&&step<3){
   if(step===1&&missing()){message=missing();render(true);return}
   return go(step+1)
 }
 if(action==='worker'){target=target==='worker'?'':'worker';return go(2)}
 if(action==='chat'||action==='paid'||action==='goal'){
   dialog.close()
   if(action==='goal'){window.navigateDesk('board');window.deskUI.goal('local','')}
   else window.setupChat(action==='paid'?pref.account:'desk-local/'+pref.local,action==='paid')
   return
 }
 if(action==='copykey'||action==='copyfp'){
   const value=action==='copyfp'?net.user+'@'+net.ip+' '+net.fingerprint:net[net.peers.find(p=>p.ip===peer)?.machine]
   if(value){post({job:'copy',op:'copy',value});message='Copied to the clipboard.'}
   render(true);return
 }
 if((action==='next'||action==='check')&&missing()){
   await go(1);message=missing()||'Check your model selections and continue.';render();return
 }
 busy=({pull:'Starting download…',pair:'Verifying the worker…',check:'Testing your setup…',refresh:'Checking installed apps and models…'})[action]||'Checking…'
 render(true)
 try {
   if(action==='refresh'){results=[];await inspect()}
   if(action==='pull'){
      const r=await call('pull',{model:download})
      if(r.downloaded){results=[];pref.local=download;await inspect();message=state.models.includes(download)?'Model installed.':'Refresh to check tool support.'}
      else message=r.error
   }
   if(action==='discover'||action==='key'){if(target==='worker')await inspect();await discover(action)}
   if(action==='authorize'){
      const r=await call('authorize',{line:line.trim()})
      message=r.authorized?'Access granted. Pair from your controller.':r.error
   }
   if(action==='pair'){
     const r=await call('pair',{target:net.peers.find(p=>p.ip===peer)?.machine,address:user.trim()+'@'+peer,fingerprint:fp.trim()})
     message=r.error||r.reason||(r.online?'Paired and verified.':'Check worker connectivity.')
     if(r.paired){
       window.deskUI.scanWorkers();results=[]
       if(r.online&&r.machine!=='windows'){
         const selected=net.peers.find(p=>p.ip===peer)
         selected.paired=true
         peer=user=fp=''
         message=selected.name+' verified. Choose another Mac above or finish setup.'
         dialog.querySelector('section').scrollTop=0
       }
     }
   }
   if(action==='check'){
     const r=await call('check',pref)
     results=r.checks||[];message=r.error||''
   }
   if(action==='next'){
     const r=await call('save',pref)
     if(r.preset){window.agentPreset=r.preset;done=true}
     else message=r.error
   }
 } finally {busy='';render(action!=='next')}
}
window.openSetup=async(n=0,worker='')=>{
 if(document.querySelector('dialog[open]'))return
 pref={mode:'local',local:'',account:'',...window.agentPreset}
 done=false;results=[];target=worker;peer='';user='';fp='';line='';net={}
 dialog.showModal()
 await go(0)
 if(n)await go(n)
}
$('setupButton').onclick=()=>window.openSetup()
call('load').then(r=>{
 if(r.preset)window.agentPreset=r.preset
 else if(!r.error)window.openSetup()
})
})()
