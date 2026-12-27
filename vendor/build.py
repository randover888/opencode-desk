from pathlib import Path
import json,re,sys,shutil
dest=Path(__file__).resolve().parent
lib=Path(sys.argv[1]).resolve()
source=dest.parent/'src'
for target,pkg,file in [('xterm.js','@xterm/xterm','lib/xterm.js'),('xterm.css','@xterm/xterm','css/xterm.css'),('addon-fit.js','@xterm/addon-fit','lib/addon-fit.js'),('marked.js','marked','lib/marked.umd.js'),('purify.js','dompurify','dist/purify.min.js'),('icons.js','lucide-static',None)]:
 shutil.copyfile(lib/pkg/'LICENSE',dest/(pkg.split('/')[-1]+'.LICENSE'))
 if file:shutil.copyfile(lib/pkg/file,dest/target)
icons={}
for name in set(re.findall(r'data-i="([a-z0-9-]+)"',(source/'index.html').read_text())+re.findall("'([a-z0-9-]+)'",''.join((source/f).read_text() for f in ('app.js','station.js','editor.js','studio.js')))):
 f=lib/'lucide-static/icons'/(name+'.svg')
 if f.exists():icons[name]=f.read_text()
(dest/'icons.js').write_text('const ICONS='+json.dumps(icons))
