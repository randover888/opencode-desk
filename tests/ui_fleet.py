"""Run on macOS after ./build.sh. The disposable WebKit fixture uses no live peers."""
from pathlib import Path
import shutil, subprocess, tempfile, json

js = r"""
const fleet = {}, readings={local:{chip:'M2'}}
for(let i=1;i<=7;i++){
 const m=i===1?'mac':'mac-'+String(i).padStart(16,'0')
 fleet[m]={name:'Workshop-MacBook-Air',address:'desk@100.90.1.'+i,paired:true}
 if(i!==7)readings[m]={chip:'M1',memory:8*2**30,power:'Plugged in',sleepMinutes:0}
}
post=q=>{
 const result=({
   workers:{devices:fleet},list:{rows:[]},observatory:{...readings,current:{models:[]}},
   tracks:{projects:[],tasks:[],events:[]},capabilities:{skills:[],tools:[]},
   setup:{preset:{mode:'local'},models:[],tailscale:true,ip:'100.90.1.20',
          peers:[{machine:'mac',name:'New Mac',ip:'100.90.1.8'}]}
 })[q.op]||{}
 setTimeout(()=>window.deliver(q.job,result),0)
}
window.addEventListener('load',()=>{
 const report={}
 window.stationHealth=()=>JSON.stringify(report)
 setTimeout(()=>{
   window.navigateDesk('workers')
   setTimeout(()=>{
     const cards=[...document.querySelectorAll('.workerGrid .deviceCard')]
     report.cards=cards.length
     report.awake=cards.filter(c=>c.textContent.includes('Idle sleep off')).length
     report.offline=cards.filter(c=>c.textContent.includes('Unavailable')).length
     report.overflow=cards.filter(c=>c.scrollWidth>c.clientWidth+1).length
     document.querySelector('[data-do="pair"][data-n="mac"]').click()
     setTimeout(()=>{
       const field=$('su-details')
       field.value='desk@100.90.1.8 SHA256:'+'a'.repeat(43)
       field.dispatchEvent(new Event('input',{bubbles:true}))
       report.paste=$('su-user').value==='desk'&&$('su-fp').value.length===50
       field.value=field.value.replace('.8 ','.9 ')
       field.dispatchEvent(new Event('input',{bubbles:true}))
       report.mismatch=!$('su-user').value&&!$('su-fp').value
     },600)
   },400)
 },500)
})
"""
with tempfile.TemporaryDirectory() as tmp:
    app=Path(tmp)/'Fixture.app'
    shutil.copytree('OpenCode Desk.app',app)
    root=app/'Contents/Resources'
    path=root/'app.js'
    source=path.read_text().replace('function ask(',js+'\nfunction ask(')
    path.write_text(source)
    subprocess.run(['codesign','--force','--sign','-',str(app)],check=True)
    out=subprocess.check_output([str(app/'Contents/MacOS/Desk'),'--self-test'],timeout=30)
    print(out)
    assert json.loads(out)==dict(cards=8,awake=6,offline=1,overflow=0,paste=True,mismatch=True)
