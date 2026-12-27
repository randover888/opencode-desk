"""User-selected function tests. Only the isolated child compiles submitted Python."""
import json
import re
import subprocess
import sys
from pathlib import Path
if __name__=="__main__":sys.path.insert(0,str(Path(__file__).resolve().parent))
import fleet_checks

def configuration(spec,required):
    if not spec:return {},required
    if spec=='fleet':
        if set(required)-set(fleet_checks.FILES):raise ValueError('Fleet checks require the four Fleet files only.')
        return dict(mode='fleet',requires=fleet_checks.EDGES),list(fleet_checks.FILES)
    if not isinstance(spec,dict) or set(spec)-{'tests','requires'}:
        raise ValueError('Provide tests and optional requires in JSON.')
    tests=spec.get('tests',[])
    edges=spec.get('requires',{})
    if (not required or not isinstance(edges,dict) or not isinstance(tests,list) or len(tests)>100
            or len(json.dumps(spec))>48000 or not (tests or edges)):
        raise ValueError('List required files and up to 100 tests or file dependencies.')
    for key,items in edges.items():
        if key not in required or not isinstance(items,list) or any(v not in required or v==key for v in items):
            raise ValueError('Each dependency must be another required output.')
    for test in tests:
        if (not isinstance(test,dict) or set(test)-{'call','args','expected','error'} or
                not isinstance(test.get('call'),str) or not re.fullmatch(r'[A-Za-z]\w*\.[A-Za-z]\w*',test['call'])
                or test['call'].split('.')[0]+'.py' not in required or not isinstance(test.get('args'),list)
                or ('expected' in test)==('error' in test) or ('error' in test and not isinstance(test['error'],str))):
            raise ValueError('Each test needs module.function, args and either expected or a ValueError message.')
    return dict(mode='functions' if tests else 'order',tests=tests,requires=edges),required

def run(spec,files):
    data=json.dumps(dict(spec=spec,files=files)).encode()
    if len(data)>2000000:raise RuntimeError('Test snapshot exceeds 2 MB.')
    try:
        result=subprocess.run([sys.executable,'-ISB',str(Path(__file__).resolve())],input=data,
                 capture_output=True,cwd='/',env={'PATH':'/usr/bin:/bin'},timeout=9)
        if result.returncode:raise ValueError()
        report=json.loads(result.stdout)
        if not isinstance(report.get('failures'),list) or type(report.get('count'))!=int or not report['count']:
            raise ValueError()
        return report
    except (OSError,subprocess.TimeoutExpired,ValueError,AttributeError):
        raise RuntimeError('Isolated test runner unavailable or resource limit reached. No pass recorded.')

def isolate():
    import ctypes,resource,signal,ast,types,copy,math,builtins
    resource.setrlimit(resource.RLIMIT_CPU,(4,5))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    lib=ctypes.CDLL('/usr/lib/libsandbox.dylib')
    err=ctypes.c_char_p()
    if lib.sandbox_init(b'(version 1)(deny default)',0,ctypes.byref(err))!=0:
        raise RuntimeError('Cannot start sandbox.')
    # Verify denial in the child before receiving project code.
    try:open(__file__,'rb')
    except PermissionError:pass
    else:raise RuntimeError('Isolation failed.')
    signal.alarm(6)

def exercise(spec,files):
    import ast,builtins,types,copy,signal
    allowed='abs all any bool dict enumerate filter float frozenset int isinstance len list map max min next range reversed set sorted str sum tuple zip iter ValueError KeyError Exception RuntimeError TypeError IndexError StopIteration round pow divmod ord chr bin hex repr slice bytes'.split()
    modules={}
    def load(name,globals=None,locals=None,fromlist=(),level=0):
        if level or name+'.py' not in files:raise ImportError('Only declared project modules allowed: '+name)
        if name in modules:return modules[name]
        key=name+'.py'
        tree=ast.parse(files[key],key)
        for node in ast.walk(tree):
            if ((isinstance(node,ast.Attribute) and node.attr.startswith('_')) or
                (isinstance(node,ast.Name) and node.id.startswith('__')) or
                (isinstance(node,ast.alias) and node.name.startswith('_')) or
                isinstance(node,(ast.ClassDef,ast.AsyncFunctionDef))):
                raise ValueError('Only pure functions and public names are supported in '+key)
        mod=types.ModuleType(name)
        ns={k:getattr(builtins,k) for k in allowed}
        ns['__import__']=load
        mod.__dict__['__builtins__']=ns
        modules[name]=mod
        try:exec(compile(tree,key,'exec'),mod.__dict__)
        except BaseException:
            modules.pop(name,None)
            raise
        return mod

    class Limit(BaseException):pass
    def expired(*args):raise Limit()
    signal.signal(signal.SIGALRM,expired)
    def same(a,b):
        if type(a)!=type(b):return False
        if type(a)==list:return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
        if type(a)==dict:return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
        return a==b

    fleet=spec['mode']=='fleet'
    tests=list(fleet_checks.probes()) if fleet else spec['tests']
    failures={}
    for i,test in enumerate(tests,1):
        name,fn=test['call'].split('.')
        args=copy.deepcopy(test['args'])
        key=name+'.py'
        signal.setitimer(signal.ITIMER_REAL,.12)
        try:
            function=getattr(load(name),fn)
            try:got=function(*args)
            except ValueError as e:
                if 'error' not in test or str(e)!=test['error']:raise
            else:
                if 'expected' not in test or not same(got,test['expected']):
                    want=test.get('expected') if 'expected' in test else 'ValueError '+test['error']
                    failures.setdefault(key,'test %d %s %s expected %s, got %s'%(i,test['call'],str(test['args'])[:200],repr(want)[:220],repr(got)[:220]))
            if not same(args,test['args']):failures.setdefault(key,test['call']+' changed its inputs')
        except Limit:
            failures.setdefault(key,test['call']+' exceeded the per-call time limit')
        except Exception as ex:
            tb=ex.__traceback__
            while tb:
                src=tb.tb_frame.f_code.co_filename
                if src in files:key=src+':'+str(tb.tb_lineno)
                tb=tb.tb_next
            failures.setdefault(key.split(':')[0],'%s in %s (test %s): %s'%(type(ex).__name__,key,i,str(ex)[:240]))
        finally:signal.setitimer(signal.ITIMER_REAL,0)
    messages=[k+' — '+v for k,v in failures.items()]
    if fleet:messages.extend(fleet_checks.check_examples(files['cases.json']))
    return dict(count=len(tests),failures=messages[:10])

if __name__=='__main__':
    isolate()
    payload=json.load(sys.stdin)
    print(json.dumps(exercise(**payload)))
