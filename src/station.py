"""Collect local and paired worker status without opening a service."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
import computer
import inference
import workers

BASE=Path(__file__).resolve().parent


def folders(m,path):
    if not isinstance(path,str) or len(path)>1800 or any(ord(x)<32 for x in path):
        return dict(error='Invalid folder.')
    if m=='local':
        return computer.directories(path)
    source=(BASE/'computer.py').read_text()+'\nprint(json.dumps(directories('+ascii(path)+')))\n'
    return workers.execute(m,source)


def sample(machine,provider):
    if machine=='local':
        return computer.hardware(),inference.sample(provider)
    try:
        source=(BASE/'computer.py').read_text()+'\n'+(BASE/'inference.py').read_text()
        source+='\nprint(json.dumps([hardware(),sample('+repr(provider)+')]))\n'
        return workers.execute(machine,source,timeout=25)
    except Exception:
        return None,{}


def overview():
    import engine
    data=dict(source='Desk monitor',launchable=[],current=dict(t=int(time.time()),models=[]))
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs={m:pool.submit(sample,m,p) for p,m in engine.hosts().items() if m=='local' or workers.config(m)}
        for machine,job in jobs.items():
            hw,service=job.result()
            if not hw:
                continue
            hw.update(resident=service.get('resident',[]),ollama=service.get('online',False),partial=service.get('partial',False))
            data[machine]=hw
            if machine=='local':
                data['current'].update(ms=service.get('ms'),local=hw['ollama'])
            for row in service.get('models',[]):
                data['current']['models'].append(row)
                data['launchable'].append(row['provider']+'/'+row['id'])
    data['routing']=engine.recommend(snapshot=data)
    return data


def run(op,q):
    if op=='observatory':
        return overview()
    if op=='research':
        import library
        return dict(library.scan(),connection='connected',via='Local inventory')
    if op=='folders':
        return folders(q['machine'],q.get('path',''))
    raise ValueError()
