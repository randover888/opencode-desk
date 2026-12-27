"""JSON bridge for one metadata request or one interactive OpenCode terminal."""
from pathlib import Path
import sys,os,re,json,subprocess as sp,base64,select,signal,struct,pty,termios,fcntl,time,shutil
from catalog import catalog
BASE=Path(__file__).resolve().parent
CLI='/Applications/OpenCode.app/Contents/Resources/opencode-cli'
if not Path(CLI).is_file():CLI=shutil.which('opencode') or 'opencode'
SSH=['/usr/bin/ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
     '-o','ConnectionAttempts=1','-o','ForwardAgent=no','-o','ClearAllForwardings=yes',
     '-o','ServerAliveInterval=20','-o','ServerAliveCountMax=4']
def say(**obj):
    print(json.dumps(obj,ensure_ascii=True,separators=(',',':')),flush=True)
def read(machine,q):
    if machine=='local':return catalog(q)
    import workers
    source=(BASE/'catalog.py').read_text().split("if __name__==")[0]
    source+="\nprint(json.dumps(catalog("+repr(q)+"),ensure_ascii=True))\n"
    return workers.execute(machine,source,timeout=24)

def command(machine,row,new):
    gen=row['gen'];folder=row['directory'];sid=row['id']
    if machine not in ('local','mac','windows'):raise RuntimeError('Unknown worker.')
    args=[] if new else ['--session',sid]
    if machine=='local':
        if gen!='2':raise RuntimeError('Start a new chat for legacy sessions.')
        if not Path(CLI).is_file():raise RuntimeError('Install OpenCode 2. See the setup guide.')
        return [CLI,*args,folder],folder
    if machine=='mac':
        import workers,shlex
        if gen!='2' or not folder.startswith('/') or '..' in Path(folder).parts:raise RuntimeError('Choose a current OpenCode 2 project on the remote Mac.')
        ssh=workers.ssh('mac')
        remote=workers.MAC_CLI+'exec "$cli" '+shlex.join([*args,folder])
        return [*ssh[:-1],'-tt',ssh[-1],remote],str(Path.home())
    # Only OpenCode session IDs and paths just re-read from that PC are used.
    if not re.fullmatch(r'[a-zA-Z]:[\\/][^"\r\n&|%<>^!$`]*',folder):
        raise RuntimeError('This Windows path needs to be opened directly in OpenCode.')
    import workers
    if gen!='2':raise RuntimeError('Start a new chat for legacy sessions.')
    ssh=workers.ssh(machine)
    remote='opencode '+(' '.join(args)+' ' if args else '')+'"'+folder.rstrip(chr(92)+'/')+'"'
    return [*ssh[:-1],'-tt',ssh[-1],remote],str(Path.home())
def resize(fd,d):
    cols=max(35,min(500,int(d.get('cols',100))))
    rows=max(10,min(220,int(d.get('height',32))))
    fcntl.ioctl(fd,termios.TIOCSWINSZ,struct.pack('HHHH',rows,cols,0,0))
def interact(cmd,cwd,q):
    # On EOF (window closed), shut down this terminal only.
    pid,fd=pty.fork()
    if pid==0:
        os.chdir(cwd)
        env=dict(os.environ,TERM='xterm-256color',COLORTERM='truecolor',LANG='en_US.UTF-8')
        env['PATH']='/opt/homebrew/bin:/usr/local/bin:'+str(Path.home()/'.local/bin')+':'+env.get('PATH','/usr/bin:/bin:/usr/sbin:/sbin')
        if q.get('model','').startswith('desk-local/') and cmd[0]==CLI:
            env['OPENCODE_CONFIG_CONTENT']=json.dumps(local_config(q['model']))
            env['OPENCODE_DISABLE_PROJECT_CONFIG']='1'
            env['OPENCODE_CONFIG_PROJECT_DISABLE']='1'
        os.execvpe(cmd[0],cmd,env)
    resize(fd,q)
    buf=b''
    try:
        while True:
            active,_,_=select.select([fd,0],[],[],1)
            if fd in active:
                try:data=os.read(fd,32768)
                except OSError:break
                if not data:break
                say(output=base64.b64encode(data).decode())
            if 0 in active:
                chunk=os.read(0,65536)
                if not chunk:break
                buf+=chunk
                while b'\n' in buf:
                    ln,buf=buf.split(b'\n',1)
                    event=json.loads(ln)
                    if event.get('op')=='size':resize(fd,event)
                    if event.get('op')=='type':
                        b=event['data'].encode()
                        while b:b=b[os.write(fd,b):]
                    if event.get('op')=='stop':return
    finally:
        os.close(fd)
        try:os.kill(pid,signal.SIGHUP)
        except ProcessLookupError:pass
        for _ in range(22):
            if os.waitpid(pid,os.WNOHANG)[0]:break
            time.sleep(.04)
        else:
            try:os.kill(pid,signal.SIGTERM)
            except ProcessLookupError:pass

def local_config(mid):
    provider,name=mid.split('/',1)
    entry=dict(package='@opencode/ai/providers/openai-compatible',
               settings=dict(baseURL='http://127.0.0.1:11434/v1',apiKey='local'),
               models={name:dict(name=name,limit=dict(context=16384,output=4096))})
    return dict(model=mid,small_model=mid,providers={provider:entry},enabled_providers=[provider],share='disabled')

def model_id(value):
    return isinstance(value,str) and len(value)<=240 and bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9:_./-]*',value)) and '..' not in value

def main(q):
    m=q['machine']
    if m not in ('local','windows','mac'):raise RuntimeError('Unknown worker.')
    if q['op']=='setup' and m=='local':
        import onboarding
        say(**onboarding.run(q, say));return
    if q['op']=='tracks':
        import tracks
        say(**tracks.run(q));return
    if q['op']=='editor':
        import editor
        say(**editor.run(q));return
    if q['op']=='workers':
        import workers
        say(**(workers.pair(q) if q.get('action')=='pair' else workers.status()));return
    if q['op']=='capabilities':
        import capabilities
        say(**capabilities.inventory(q.get('check') is True));return
    if q['op']=='recommend':
        import engine
        say(**engine.recommend(machine=m));return
    if q['op']=='providers' and q.get('agents') is True:
        import provider_runtime
        if m=='local':
            say(**provider_runtime.catalog_for_agents())
        else:
            import workers
            source=(BASE/'provider_runtime.py').read_text()+'\nprint(json.dumps(catalog_for_agents()))\n'
            say(**workers.execute(m,source,timeout=40))
        return
    if q['op']=='providers':
        if not Path(CLI).is_file():raise RuntimeError('Install OpenCode 2 before listing provider models.')
        env=dict(os.environ,NO_COLOR='1')
        p=sp.run([CLI,'models','--standalone'],capture_output=True,timeout=30,env=env,cwd=BASE)
        if p.returncode:raise RuntimeError('Run opencode models to check provider access.')
        say(models=sorted({line for line in p.stdout.decode(errors='replace').splitlines() if model_id(line)}));return
    if q['op']=='list':say(**read(m,{}));return
    if q['op'] in ('observatory','research','folders'):
        import station
        say(**station.run(q['op'],q));return
    if q['op']=='project':
        import station
        path=q.get('directory','')
        data=station.folders(m,path)
        if not data.get('canOpen') or data.get('path')!=path:
            raise RuntimeError('Choose an available project folder.')
        row={'gen':'2','id':'','directory':path}
        cmd,cwd=command(m,row,True)
        model=q.get('model')
        if model:
            if m!='local' or not model_id(model):
                raise RuntimeError('Choose a valid provider/model ID on this Mac.')
            if model.startswith('desk-local/'):
                import inference
                if not inference.details(model.split('/',1)[1]):
                    raise RuntimeError('Select an installed local Ollama model.')
            cmd=[CLI,'mini','--standalone','--model',model]
        say(started=True)
        interact(cmd,cwd,q);return
    ident={'gen':q['gen'],'id':q['id']}
    if ident['gen'] not in ('1','2') or not re.fullmatch('ses_[a-zA-Z0-9_-]+',ident['id']):raise ValueError()
    if q['op']=='preview':say(**read(m,ident));return
    if q['op']!='open':return
    row=next((r for r in read(m,{})['rows'] if r['id']==ident['id'] and r['gen']==ident['gen']),None)
    if not row or not row['exists']:raise RuntimeError('The original project folder is unavailable.')
    if row['directory']!=q['directory']:raise RuntimeError('Project location changed. Refresh before reopening.')
    if q.get('new'):row['gen']='2'
    cmd,cwd=command(m,row,bool(q.get('new')))
    say(started=True)
    interact(cmd,cwd,q)
if __name__=='__main__':
    try:main(json.loads(sys.stdin.buffer.readline()))
    except (BrokenPipeError,KeyboardInterrupt):pass
    except RuntimeError as e:say(error=str(e)[:180])
    except sp.TimeoutExpired:say(error='Connection timed out. Check Tailscale and retry.')
    except Exception as e:say(error='Could not open the OpenCode session ('+type(e).__name__+').')
