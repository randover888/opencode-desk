'use strict';
(()=>{
// Keep each textarea alive as a tab. Navigation never serializes a draft to disk.
const root=document.createElement('div')
root.id='deskEditor'
const projects=[]
let project=null,changed=false
const el=id=>root.querySelector('#ed-'+id)
const here=()=>document.body.dataset.page==='editor'&&root.isConnected
const file=()=>project?.file
const dirty=d=>d&&(!d.version||d.base!==d.area.value)
const modified=p=>p.tabs.some(d=>dirty(d)||d.pending)
const label=p=>window.deskUI.hosts[p.machine]||p.machine
const esc=s=>html(s).replaceAll('"','&quot;').replaceAll("'","&#39;")
const base=s=>s.split(/[\\/]/).filter(Boolean).pop()
const dir=s=>s.split('/').slice(0,-1).join('/')
const button=(action,title,symbol,text='',cls='square')=>'<button type="button" data-ed="'+action+'" class="'+cls+'" title="'+esc(title)+'" aria-label="'+esc(title)+'">'+(symbol?icon(symbol):'')+text+'</button>'
const blank=(title,body,action='')=>'<div class="blank">'+icon('file-code-2')+'<b>'+html(title)+'</b><span>'+html(body)+'</span>'+action+'</div>'
const browse=()=>window.deskUI.browse(open)
const request=(p,action,path,data,callback)=>ask(p.machine,'editor',{action,directory:p.directory,path,...data},callback)
function noteDirty(){
 const next=projects.some(modified)
 if(changed!==next){
  changed=next
  post({job:'drafts',op:'editorDirty',dirty:next})
 }
}
function tabs(){
 noteDirty()
 if(!project||!el('tabs'))return
 const sel=el('project')
 sel.innerHTML=projects.map((p,i)=>'<option value="'+i+'" '+(p===project?'selected':'')+'>'+html((modified(p)?'● ':'')+label(p)+' / '+base(p.directory))+'</option>').join('')
 sel.title=project.directory
 const bar=el('tabs')
 bar.innerHTML=project.tabs.map((d,i)=>'<button data-ed="tab" data-idx="'+i+'" title="'+esc(d.path)+'" class="'+(d===file()?'ed-current':'')+'">'+(dirty(d)?'<i></i>':icon('file-text'))+'<span>'+html(base(d.path))+'</span></button>').join('')
 const current=bar.querySelector('.ed-current')
 if(current)bar.scrollLeft=Math.max(0,current.offsetLeft+current.offsetWidth-bar.clientWidth)
}
function refreshList(p=project){
 if(!p)return
 const serial=++p.serial
 p.loading=true;p.error=''
 listing()
 request(p,'list',p.path,{},r=>{
   if(serial!==p.serial)return
   p.loading=false;p.items=r.items||[];p.error=r.error||'';p.truncated=r.truncated
   if(project===p)listing()
 })
}
function listing(){
 if(!project||!el('items'))return
 const p=project
 el('folder').textContent=p.path||base(p.directory)
 el('folder').title=p.path||p.directory
 el('up').disabled=!p.path
 const filter=p.filter.toLowerCase()
 const visible=p.items.map((item,i)=>{
  if(!item.name.toLowerCase().includes(filter))return ''
  const name=p.path?p.path+'/'+item.name:item.name
  return '<button data-ed="item" data-idx="'+i+'" class="'+(file()?.path===name?'ed-picked':'')+'" title="'+esc(item.name)+'">'+icon(item.folder?'folder':'file-text')+'<span>'+html(item.name)+'</span>'+(item.folder?icon('chevron-right'):'')+'</button>'
 }).join('')
 el('items').innerHTML=p.loading?'<p>Reading folder…</p>':p.error?'<p class="ed-error">'+html(p.error)+'</p>':(visible||'<p>'+(filter?'No matching files':'No visible entries')+'</p>')+(p.truncated?'<p>Showing the first 4,000 entries.</p>':'')
}
function move(p,path){
 p.reading++
 p.path=path;p.filter='';p.items=[]
 if(p===project&&el('filter'))el('filter').value=''
 refreshList(p)
}
function render(){
 if(document.body.dataset.page!=='editor')return
 if(!root.isConnected)$('workspace').replaceChildren(root)
 if(!project){
  root.innerHTML=blank('Open a project folder','Edit UTF-8 text files on their original machine. Choose a folder to browse its files.',button('browse','Open folder','folder-open','Open folder','solid'))
  return
 }
 if(root.dataset.project===String(projects.indexOf(project)))return
 root.dataset.project=projects.indexOf(project)
 root.innerHTML='<div class="ed-top"><select id="ed-project" aria-label="Open project"></select><code id="ed-location"></code>'+
 button('browse','Choose another project','folder-open','Open folder','light')+'</div>'+
 '<div class="ed-split"><div class="ed-sidebar"><div class="ed-files"><b>Files</b><div class="grow"></div>'+
 button('refresh','Refresh folder and file','rotate-cw')+button('new','New file','file-plus-2')+'</div>'+
 '<div class="ed-folder"><button id="ed-up" class="square" data-ed="up" title="Parent folder">'+icon('arrow-up')+'</button><b id="ed-folder"></b></div>'+
 '<div class="ed-search">'+icon('search')+'<input id="ed-filter" aria-label="Filter folder" placeholder="Filter folder"></div>'+
 '<div id="ed-items"></div><div class="ed-help">UTF-8 · Up to 512 KiB<br>Links and sensitive paths excluded</div></div>'+
 '<div class="ed-panel"><div id="ed-tabs"></div><div id="ed-view"></div></div></div>'
 el('location').textContent=project.directory
 el('location').title=project.directory
 el('project').onchange=e=>select(projects[+e.target.value])
 el('filter').value=project.filter
 el('filter').oninput=e=>{project.filter=e.target.value;listing()}
 tabs();listing();show()
}
function select(p){
 project=p
 render()
 refreshList(p)
 check(file())
}
function open(machine,directory,relativePath=''){
 let p=projects.find(x=>x.machine===machine&&x.directory===directory)
 if(!p){
  p={machine,directory,path:'',filter:'',items:[],serial:0,tabs:[],reading:0,file:null}
  projects.push(p)
 }
 window.navigateDesk('editor')
 select(p)
 if(relativePath){
  const path=relativePath.replaceAll('\\','/')
  if(dir(path)!==p.path)move(p,dir(path))
  read(p,path)
 }
}
function warn(p,message){
 p.error=message
 if(project===p)listing()
}
function read(p,path,create=false,initial=''){
 const seq=++p.reading
 const previous=p.tabs.find(x=>x.path===path)
 if(previous){if(create)return warn(p,'That file already has an open tab.');activate(p,previous);return}
 p.error='Reading '+base(path)+'…'
 listing()
 request(p,'read',path,{},r=>{
   if(seq!==p.reading)return
   p.error=''
   if(r.error)return warn(p,r.error)
   if(r.missing&&!create)return warn(p,'The file was moved or deleted. Refresh this folder.')
   if(create&&!r.missing)return warn(p,'That file already exists. Open it from the list.')
   const area=document.createElement('textarea')
   area.wrap='off';area.spellcheck=false;area.autocorrect='off';area.autocapitalize='off'
   area.setAttribute('aria-label',path);area.value=r.text||initial
   const d={p,path,area,base:area.value,version:r.version||null,eol:r.eol||(p.machine==='windows'?'CRLF':'LF'),pending:false,conflict:false,rev:0,seq:0,msg:''}
   area.oninput=()=>{
    d.rev++;d.msg=''
    if(d===file()){display();tabs();position()}
   }
   area.onscroll=()=>{if(d===file()&&el('lines'))el('lines').scrollTop=area.scrollTop}
   area.onkeyup=area.onselect=area.onclick=()=>{if(d===file())position()}
   area.onkeydown=e=>{
    if(e.key==='Tab'&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey){
     e.preventDefault();document.execCommand('insertText',false,'  ')
    }
   }
   p.tabs.push(d);activate(p,d,false)
 })
}
function activate(p,d,inspect=true){
 p.reading++
 p.file=d;p.error=''
 if(project===p){tabs();listing();show();if(here())d?.area.focus()}
 if(d&&inspect)check(d)
}
function check(d,quiet=false){
 if(!d||d.pending||d.checking||(!d.version&&!d.conflict)||d.msg==='Comparing…')return
 d.checking=true
 const seq=++d.seq
 request(d.p,'check',d.path,{version:d.version},r=>{
   d.checking=false
   if(d.seq!==seq||d.pending)return
   if(r.error){if(!quiet)d.msg=r.error}
   else{d.conflict=r.changed;if(!quiet||d.conflict)d.msg=''}
   if(file()===d)display()
 })
}
function position(){
 const d=file()
 if(!d||!el('position'))return
 const before=d.area.value.slice(0,d.area.selectionStart)
 el('position').textContent='Ln '+(before.split('\n').length)+'  Col '+(before.length-before.lastIndexOf('\n'))
}
function display(){
 const d=file()
 if(!d||!el('save'))return
 const n=d.area.value.split('\n').length
 if(d.lines!==n||!el('lines').textContent){
  d.lines=n
  el('lines').textContent=n<16000?Array.from({length:n},(_,i)=>i+1).join('\n'):''
 }
 el('lines').scrollTop=d.area.scrollTop
 el('save').disabled=d.pending||d.conflict||!dirty(d)
 el('copy').disabled=el('reload').disabled=el('close').disabled=el('compare').disabled=d.pending
 el('task').disabled=d.pending||dirty(d)||d.conflict
 el('meta').textContent='UTF-8 · '+d.eol+' · '+n.toLocaleString()+(n===1?' line':' lines')
 el('status').textContent=d.pending?'Saving…':d.msg|| (d.conflict?'Changed on disk. Compare or reload.':dirty(d)?'Unsaved changes':'Saved')
 el('status').classList.toggle('ed-error',!!(d.conflict||d.msg))
}
function show(){
 const d=file(),v=el('view')
 if(!v)return
 if(!d){
  v.innerHTML=blank('Select a file','Choose a file on the left or create one in the current folder.',button('new','New file','file-plus-2','New file','light'))
  return
 }
 const tool=(id,symbol,title,text,cls)=>button(id,title,symbol,text,cls).replace('<button','<button id="ed-'+id+'"')
 v.innerHTML='<div class="ed-tools"><code title="'+esc(d.path)+'">'+html(d.path)+'</code>'+
 tool('task','bot','Start an agent task on this saved file','Agent','plain')+
 tool('find','search','Find or replace (⌘F)')+tool('reload','rotate-cw','Reload disk version')+
 tool('compare','git-compare','Compare draft with disk','Diff','plain')+
 tool('copy','copy-plus','Save a copy in this file’s folder')+tool('save','save','Save (⌘S)','Save','solid')+tool('close','x','Close file')+'</div>'+
 '<div id="ed-findbar" hidden><input id="ed-needle" placeholder="Find text" aria-label="Find text">'+
 button('next','Next match','arrow-down')+'<input id="ed-replacement" placeholder="Replace with" aria-label="Replace with">'+
 button('replace','Replace selection','','Replace','plain')+button('hideFind','Close find','x')+'</div>'+
 '<div id="ed-source"><pre id="ed-lines" aria-hidden="true"></pre></div>'+
 '<div class="ed-bottom"><span id="ed-status" role="status"></span><span id="ed-position"></span><span id="ed-meta"></span></div>'
 el('source').append(d.area)
 el('needle').onkeydown=e=>{if(e.key==='Enter')find(false)}
 display();position()
}
function save(d,expected=d.version,confirmed=false){
 if(!d||d.pending||(!confirmed&&(d.conflict||!dirty(d))))return
 const text=d.area.value
 d.pending=true;d.seq++;display();noteDirty()
 request(d.p,'save',d.path,{version:expected,text},r=>{
   d.pending=false
   if(r.saved){
     d.base=text;d.version=r.version;d.conflict=false;d.eol=r.eol;d.msg=''
     if(d.p===project&&dir(d.path)===d.p.path)refreshList()
   }else{d.msg=r.error||'Save failed. Refresh to check the file.';d.conflict=!!r.conflict}
   tabs()
   if(d===file())display()
 })
}
function modal(title,contents,accept,fn){
 const dialog=document.createElement('dialog')
 dialog.className='ed-modal'
 dialog.innerHTML='<form><h2>'+html(title)+'</h2>'+contents+'<div><button type="button">Cancel</button><button class="primary" type="submit">'+html(accept)+'</button></div></form>'
 dialog.querySelector('button').onclick=()=>dialog.close()
 dialog.querySelector('form').onsubmit=e=>{e.preventDefault();dialog.close();fn(dialog)}
 dialog.onclose=()=>dialog.remove()
 root.append(dialog)
 dialog.showModal()
 return dialog
}
function compare(d){
 if(!d||d.pending)return
 const rev=d.rev,seq=++d.seq
 d.msg='Comparing…';display()
 request(d.p,'diff',d.path,{text:d.area.value},r=>{
   if(seq!==d.seq||file()!==d||!here()||rev!==d.rev){if(d.msg==='Comparing…')d.msg='';if(d===file())display();return}
   d.msg=r.error||'';d.conflict=!r.error?r.version!==d.version:d.conflict;display()
   if(r.error)return
   const body=r.lines.map(line=>'<span class="'+(line.startsWith('+')?'ed-add':line.startsWith('-')?'ed-del':'')+'">'+html(line)+'</span>').join('')
   const changed=d.conflict
   const canSave=changed&&!r.truncated
   modal('Disk and draft','<p>'+html(d.path)+(changed?' · Changed on disk. Saving this draft replaces the displayed disk version.':'')+'</p><pre>'+(body||'No changes')+'</pre>'+(r.truncated?'<p>Partial comparison. Reload the file or save your draft in a new file.</p>':''),
     canSave?'Save over disk':'Done',()=>{if(canSave&&d.rev===rev)save(d,r.version,true)})
 })
}
function reload(d){
 if(d.pending)return
 const seq=++d.seq,rev=d.rev
 request(d.p,'read',d.path,{},r=>{
  if(seq!==d.seq||rev!==d.rev)return
  if(r.error||r.missing)d.msg=r.error||'The file was deleted. Your draft is still open.'
  else{
   d.area.value=r.text;d.version=r.version;d.base=r.text;d.eol=r.eol;d.rev++
   d.msg='';d.conflict=false
  }
  tabs()
  if(file()===d){display();position()}
 })
}
function find(replace){
 const d=file(),a=d.area,key=el('needle').value
 if(!key)return
 if(replace&&a.value.slice(a.selectionStart,a.selectionEnd)===key){
  a.focus()
  document.execCommand('insertText',false,el('replacement').value)
 }
 let index=a.value.indexOf(key,a.selectionEnd)
 if(index<0)index=a.value.indexOf(key)
 d.msg=index<0?'Text not found':''
 display()
 if(index>=0){
  a.focus()
  a.setSelectionRange(index,index+key.length)
  a.scrollTop=Math.max(0,(a.value.slice(0,index).split('\n').length-3)*20)
 }
}
function action(id,idx){
 const p=project,d=file()
 switch(id){
  case 'browse':browse();break
  case 'refresh':refresh();break
  case 'up':move(p,dir(p.path));break
  case 'item':{
   const item=p.items[idx],path=p.path?p.path+'/'+item.name:item.name
   if(item.folder)move(p,path);else read(p,path)
   break
  }
  case 'tab':activate(p,p.tabs[idx]);break
  case 'copy':case 'new':{
   const copy=id==='copy',folder=copy?dir(d.path):p.path
   modal(copy?'Copy to a new draft':'New file','<p>'+html(folder||p.directory)+'</p><input aria-label="File name" required maxlength="240" placeholder="File name" autofocus>','Create draft',dialog=>{
    const name=dialog.querySelector('input').value
    if(/[/\\]/.test(name))return warn(p,'Enter a file name without folders.')
    if(folder!==p.path)move(p,folder)
    read(p,folder?folder+'/'+name:name,true,copy?d.area.value:'')
   });break
  }
  case 'task':window.deskUI.task(p.machine,p.directory,d.path);break
  case 'save':save(d);break
  case 'compare':compare(d);break
  case 'close':case 'reload':{
    if(d.pending)return
    const proceed=()=>{
     if(id==='reload')return reload(d)
     const i=p.tabs.indexOf(d)
     p.tabs.splice(i,1)
     activate(p,p.tabs[Math.min(i,p.tabs.length-1)]||null)
    }
    if(dirty(d))modal('Discard unsaved changes?','<p>'+html(d.path)+'</p>','Discard changes',proceed)
    else proceed()
    break
  }
  case 'find':el('findbar').hidden=false;el('needle').focus();el('needle').select();break
  case 'hideFind':el('findbar').hidden=true;d.area.focus();break
  case 'next':case 'replace':find(id==='replace');break
 }
}
root.onclick=e=>{
 const b=e.target.closest('button[data-ed]')
 if(b&&!b.disabled)action(b.dataset.ed,+b.dataset.idx)
}
document.addEventListener('keydown',e=>{
 if(!here()||!file()||document.querySelector('dialog[open]'))return
 if(e.metaKey&&['f','s'].includes(e.key.toLowerCase())){
  e.preventDefault()
  action(e.key.toLowerCase()==='s'?'save':'find')
 }
 if(e.key==='Escape'&&!el('findbar').hidden)action('hideFind')
})
function refresh(){refreshList();check(file())}
window.addEventListener('focus',()=>{if(here())check(file())})
setInterval(()=>{if(here()&&document.visibilityState==='visible'&&!document.querySelector('dialog[open]'))check(file(),true)},20000)
window.deskEditor={open,render,refresh,leave(){return true},dirty:()=>changed}
})()
