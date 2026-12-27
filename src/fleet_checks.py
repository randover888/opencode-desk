"""Independent Fleet reference, deterministic test inputs and expected results."""
import json

def problem(jobs,hosts):
    ids={j['id'] for j in jobs}
    if len(ids)!=len(jobs):return 'duplicate'
    if any(set(j['deps'])-ids for j in jobs):return 'unknown'
    need={j['id']:set(j['deps']) for j in jobs}
    while need:
        batch={k for k,v in need.items() if not v}
        if not batch:return 'cycle'
        need={k:v-batch for k,v in need.items() if k not in batch}
    if any(j['mem']>max(hosts.values(),default=0) for j in jobs):return 'capacity'

def expected(jobs,hosts):
    error=problem(jobs,hosts)
    if error:return error
    # Select one feasible job/host pair at a time by its full tie-break key.
    free=dict.fromkeys(hosts,0)
    busy=dict.fromkeys(hosts,0)
    finish,wait,rows={},{},[]
    now=0
    while len(rows)<len(jobs):
        choices=[]
        for j in jobs:
            if j['id'] in finish or any(d not in finish or finish[d]>now for d in j['deps']):continue
            for h,cap in hosts.items():
                if free[h]<=now and cap>=j['mem']:
                    choices.append((-j['priority'],j['id'],cap,h,j))
        if not choices:
            now=min(t for t in free.values() if t>now)
            continue
        _,key,_,h,j=min(choices)
        end=now+j['duration']
        finish[key]=free[h]=end
        busy[h]+=j['duration']
        wait[key]=now-max([finish[d] for d in j['deps']] or [0])
        rows.append([key,h,now,end])
    return dict(timeline=rows,makespan=max(free.values(),default=0),busy=busy,wait=wait)

def job(name,mem=1,duration=1,priority=0,deps=()):
    return dict(id=name,mem=mem,duration=duration,priority=priority,deps=list(deps))

# Acceptance tests use their own inputs. The separate benchmark holds out 200 cases.
FILES=['graph.py','scheduler.py','report.py','cases.json']
EDGES={'scheduler.py':['graph.py'],'report.py':['scheduler.py']}

def probes():
    hosts={'mac':5,'pc':12,'aux':5}
    workloads=[
        ([],{}), ([job('solo',2,3)],hosts),
        ([job('a',9,5,5),job('b',10,2,4),job('c',4,8,3),job('d',2,2,1,['a','c'])],hosts),
        ([job('join',2,3,-2,['L','R']),job('L',6,4,2),job('R',4,4,1),job('lo',5,3,-4)],hosts),
        ([job('f',2,3,1),job('g',2,5,0),job('k',1,7,3,['f'])],{'only':3}),
        ([job('f'),job('f',deps=['absent'])],hosts),
        ([job('f',deps=['absent'])],hosts),
        ([job('a',22,1,0,['b']),job('b',deps=['a'])],hosts),
        ([job('a',42)],hosts)]
    for jobs,machines in workloads:
        result=expected(jobs,machines)
        for call in ('graph.validate','scheduler.schedule','report.simulate'):
            case=dict(call=call,args=[jobs,machines])
            if isinstance(result,str):case['error']=result
            else:case['expected']={'graph.validate':None,'scheduler.schedule':result['timeline'],'report.simulate':result}[call]
            yield case

def check_examples(source):
    examples=json.loads(source)
    if not isinstance(examples,list) or not 5<=len(examples)<=100:
        return ['cases.json must contain 5 to 100 examples.']
    coverage=set()
    errors=[]
    for i,c in enumerate(examples,1):
        try:
            jobs,hosts=c['jobs'],c['hosts']
            if not (type(jobs)==list and type(hosts)==dict and len(jobs)<=100 and len(hosts)<=100
                    and all(k and type(v)==int and v>0 for k,v in hosts.items())
                    and all(type(j['id'])==str and j['id'] and type(j['deps'])==list
                            and all(type(x)==str for x in j['deps']) and len(j['deps'])==len(set(j['deps']))
                            and type(j['priority'])==int and all(type(j[k])==int and j[k]>0 for k in ('mem','duration')) for j in jobs)):
                raise ValueError()
            r=expected(jobs,hosts)
            key='error' if type(r)==str else 'expected'
            if ('expected' in c)==('error' in c) or json.dumps(c.get(key),sort_keys=True)!=json.dumps(r,sort_keys=True):
                errors.append('cases.json example %d needs %s %s'%(i,key,json.dumps(r)[:400]))
            if key=='error':coverage.add(r)
            else:
                ends={row[0]:row[3] for row in r['timeline']}
                if not jobs:coverage.add('empty')
                if any(j['deps'] for j in jobs):coverage.add('chain')
                if any(len({ends[x] for x in j['deps']})<len(j['deps']) for j in jobs):coverage.add('join')
        except (ValueError,KeyError,TypeError):
            errors.append('cases.json example %d has invalid jobs or hosts.'%i)
    missing={'chain','empty','join','capacity','cycle'}-coverage
    if missing:errors.append('cases.json missing '+', '.join(sorted(missing)))
    return errors
