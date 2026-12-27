"""Standard-library device samples and folder browsing, executed on the owning host."""
import json, os, re, time, shutil, ctypes, subprocess, pathlib, sys, csv
from pathlib import Path
WIN=os.name=='nt'
def drives():
    if not WIN:
        for p in Path('/Volumes').glob('*'):
            if p.is_mount() and not p.is_symlink():yield p.name,p
        return
    api=ctypes.windll.kernel32
    for i in range(26):
        if not api.GetLogicalDrives() & (1<<i):continue
        path=chr(65+i)+':'+chr(92)
        if api.GetDriveTypeW(path) not in (2,3):continue
        label=ctypes.create_unicode_buffer(262)
        if api.GetVolumeInformationW(path,label,262,None,None,None,None,0):
            yield label.value or path[:2],Path(path)
def linked(p):
    return p.is_symlink() or getattr(p,'is_junction',lambda:False)()
def directories(path):
    home=Path.home()
    roots=[('Home',home),('Desktop',home/'Desktop'),('Documents',home/'Documents')]
    if WIN and os.environ.get('OneDrive'):
        roots.append(('OneDrive',Path(os.environ['OneDrive'])))
    roots.extend((label,p) for label,p in drives() if WIN or p.is_mount())
    if not path:
        return dict(roots=[dict(name=n,path=str(p)) for n,p in roots if p.is_dir() and not linked(p)])
    p=Path(path)
    if not p.is_absolute() or '..' in p.parts or (WIN and not re.fullmatch('[a-zA-Z]:',p.drive)) or not any(p==r or r in p.parents for _,r in roots):
        return dict(error='Choose a folder on this machine.')
    if any(linked(x) for x in (*p.parents,p)) or not p.is_dir():
        return dict(error='This folder is unavailable or is a link.')
    try:
        items=sorted((dict(name=d.name,path=str(d)) for d in p.iterdir()
                 if not d.name.startswith(('.','$')) and not linked(d) and d.is_dir()),key=lambda v:v['name'].casefold())
    except (OSError,PermissionError):return dict(error='The account cannot list this folder.')
    parent=str(p.parent) if p.parent!=p and any(p.parent==r or r in p.parent.parents for _,r in roots) else ''
    return dict(path=str(p),parent=parent,items=items,canOpen=p!=p.parent and p!=home and p not in [r for n,r in roots if n not in ('Documents','Desktop','OneDrive')])
def output(args):
    return subprocess.check_output(args,timeout=4,stderr=subprocess.DEVNULL,text=True).strip()
def ticks():
    if WIN:
        vals=[ctypes.c_ulonglong() for _ in range(3)]
        if not ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(i) for i in vals)): raise OSError()
        i,k,u=[x.value for x in vals]
        return i,k+u
    api=ctypes.CDLL('/usr/lib/libSystem.B.dylib')
    stats=(ctypes.c_uint32*4)()
    size=ctypes.c_uint32(4)
    if api.host_statistics(api.mach_host_self(),3,stats,ctypes.byref(size))!=0:raise OSError()
    return stats[2],sum(stats)
def hardware():
    r={'logical':os.cpu_count()}
    if sys.platform=='darwin':
        try:
            power=output(['/usr/bin/pmset','-g','batt'])
            r['power']='Plugged in' if 'AC Power' in power else 'On battery' if 'Battery Power' in power else 'Unknown'
            idle=re.search(r'(?m)^\s*sleep\s+(\d+)',output(['/usr/bin/pmset','-g','live']))
            if idle:r['sleepMinutes']=int(idle[1])
        except (OSError,subprocess.SubprocessError):pass
    try:
        a=ticks();time.sleep(.35);b=ticks()
        if b[1]>a[1]:r['cpu']=max(0,min(100,round(100*(1-(b[0]-a[0])/(b[1]-a[1])),1)))
    except Exception:pass
    try:
        if WIN:
            r['chip']=os.environ.get('PROCESSOR_IDENTIFIER','Windows')
            import winreg
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k:
                    r['chip']=winreg.QueryValueEx(k,'ProcessorNameString')[0].strip()
            except OSError:pass
            ram=(ctypes.c_ulonglong*8)();ram[0]=64
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ram)):
                r.update(memory=ram[1],used=ram[1]-ram[2])
        else:
            r['chip']=output(['/usr/sbin/sysctl','-n','machdep.cpu.brand_string'])
            r['memory']=int(output(['/usr/sbin/sysctl','-n','hw.memsize']))
            s=output(['/usr/bin/vm_stat'])
            page=int(re.search(r'page size of (\d+)',s)[1])
            data={k.strip():int(n) for k,n in re.findall(r'^([^:\n]+):\s+(\d+)\.',s,re.M)}
            r['used']=min(r['memory'],page*sum(data[k] for k in ['Pages wired down','Anonymous pages','Pages occupied by compressor']))
    except Exception:pass
    if WIN:
        try:
            exe=Path(os.environ['SYSTEMROOT'])/'System32/nvidia-smi.exe'
            line=output([str(exe),'--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu','--format=csv,noheader,nounits']).splitlines()[0]
            gpu,load,used,total,temp=next(csv.reader([line],skipinitialspace=True))
            r.update(gpu=gpu,gload=int(load),vused=int(used)*1048576,vtotal=int(total)*1048576,temp=int(temp))
        except Exception:pass
    try:r['disk']=dict(shutil.disk_usage(Path.home())._asdict())
    except OSError:pass
    r['t']=int(time.time())
    return r
