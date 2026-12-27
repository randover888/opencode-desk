"""An inventory of metadata, never a file or SQL gateway."""
import json, os, sqlite3, subprocess as sp, time, re
from contextlib import closing
from pathlib import Path, PureWindowsPath
from http.client import HTTPConnection

APP = Path(os.environ.get('APPDATA',str(Path.home()/'Library/Application Support')))
ZOT = 'obsidian-zotero-desktop-connector'
CITE = 'obsidian-citation-plugin'

def label(s):
    return ''.join(c for c in str(s) if c.isprintable())[:120]

def linked(p):
    return p.is_symlink() or getattr(p,'is_junction',lambda:False)()

def config(path):
    try:
        if not linked(path) and path.stat().st_size<2_000_000:
            return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):
        pass
    return None

def on_disk(p):
    if not p.is_absolute() or p==p.parent or '..' in p.parts:
        return False
    if os.name=='nt':
        import ctypes
        if not re.fullmatch(r'[A-Za-z]:',p.drive) or ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2,3):
            return False
    return not any(linked(x) for x in [*reversed(p.parents),p])

def vault(path):
    v=dict(name=label(path.name) or 'Vault',status='unavailable',notes=0,pdfs=0,modified=None,
           folders=[],plugins=[],exports=[],partial=False)
    if not on_disk(path) or not path.is_dir():
        return v
    base=path/'.obsidian'
    if not linked(base):
        enabled=config(base/'community-plugins.json')
        if isinstance(enabled,list):
            for plugin in enabled:
                if not isinstance(plugin,str):continue
                if plugin==ZOT or 'zotero' in plugin.lower():
                    v['plugins'].append('Zotero Integration' if plugin==ZOT else label(plugin))
                if plugin==CITE:
                    v['plugins'].append('Citations')
                    cfg=base/'plugins'/CITE/'data.json'
                    obj=config(cfg) if on_disk(cfg) else None
                    fn=obj.get('citationExportPath') if isinstance(obj,dict) else None
                    if isinstance(fn,str) and fn.strip():
                        v['exports'].append(label(PureWindowsPath(fn).name))
    v['status']='available'
    rows={}
    todo=[(path,None)]
    visited=0
    while todo:
        directory,key=todo.pop()
        try:
            with os.scandir(directory) as entries:
                for f in entries:
                    visited+=1
                    if visited>250000:
                        v['partial']=True
                        todo.clear()
                        break
                    if f.name.startswith('.') or f.is_symlink():continue
                    if f.is_dir(follow_symlinks=False):
                        if linked(Path(f.path)):continue
                        group=key or f.name
                        if group not in rows:
                            rows[group]=dict(name=label(group),notes=0,pdfs=0,modified=None)
                        todo.append((f.path,group))
                    elif f.name.lower().endswith(('.md','.pdf')) and f.is_file(follow_symlinks=False):
                        modified=int(f.stat(follow_symlinks=False).st_mtime)
                        kind='notes' if f.name.lower().endswith('.md') else 'pdfs'
                        if key is None and key not in rows:
                            rows[key]=dict(name='Vault root',notes=0,pdfs=0,modified=None)
                        for row in [v,rows[key]]:
                            row[kind]+=1
                            row['modified']=max(row['modified'] or 0,modified)
        except OSError:
            v['partial']=True
            if directory==path:v['status']='unavailable'
    v['folders']=sorted(rows.values(),key=lambda x:x['name'].casefold())[:250]
    v['partial']|=len(rows)>250
    return v

def obsidian(registry):
    data=config(registry)
    entries=data.get('vaults') if isinstance(data,dict) else None
    if not isinstance(entries,dict):
        return dict(status='unavailable',vaults=[])
    seen=set()
    vaults=[]
    for obj in entries.values():
        raw=obj.get('path') if isinstance(obj,dict) else None
        if not isinstance(raw,str) or not raw or raw in seen:continue
        seen.add(raw)
        try:vaults.append(vault(Path(raw)))
        except (ValueError,OSError):continue
    return dict(status='ok',vaults=sorted(vaults,key=lambda v:v['name'].casefold()))

def local_api(route, count=False):
    # A fixed local Zotero endpoint. Never forward responses or follow redirects.
    with closing(HTTPConnection('127.0.0.1',23119,timeout=2)) as client:
        client.request('GET','/api/'+route,headers={'Zotero-API-Version':'3'})
        r=client.getresponse()
        if r.status!=200:raise ValueError()
        total=r.getheader('Total-Results')
        if count:return int(total)
        items=json.loads(r.read(3000000))
        if not isinstance(items,list):raise ValueError()
        return items,int(total) if total else len(items)

def zotero_api():
    groups,_=local_api('users/0/groups?limit=100')
    sources=[('users/0','My Library')]
    for g in groups[:50]:
        ident=int(g.get('id') or g['data']['id'])
        sources.append(('groups/'+str(ident),label(g['data']['name'])))
    libraries=[]
    for key,name in sources:
        count=local_api(key+'/items/top?format=keys&limit=1',True)
        collections,n=local_api(key+'/collections?limit=100')
        libraries.append(dict(name=name,items=count,count=n,collections=[
            dict(name=label(c['data']['name']),items=c.get('meta',{}).get('numItems')) for c in collections]))
    return libraries

def zotero_db(path):
    # Mode ro rejects writes. A busy or incompatible database is an unavailable source.
    if not on_disk(path) or not path.is_file() or Path(str(path)+'-wal').exists():
        raise OSError()
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=0.4)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN')
        libs=db.execute("""SELECT l.libraryID,coalesce(g.name,'My Library') FROM libraries l
            LEFT JOIN groups g USING(libraryID) WHERE l.type IN ('user','group') ORDER BY l.libraryID""")
        result=[]
        for lid,name in libs:
            count=db.execute("""SELECT count(*) FROM items i WHERE libraryID=?
                AND NOT EXISTS (SELECT 1 FROM deletedItems d WHERE d.itemID=i.itemID)
                AND NOT EXISTS (SELECT 1 FROM itemAttachments a WHERE a.itemID=i.itemID AND a.parentItemID IS NOT NULL)
                AND NOT EXISTS (SELECT 1 FROM itemNotes n WHERE n.itemID=i.itemID AND n.parentItemID IS NOT NULL)
                AND NOT EXISTS (SELECT 1 FROM itemAnnotations z WHERE z.itemID=i.itemID)""",(lid,)).fetchone()[0]
            collections=db.execute("""SELECT collectionName,
                (SELECT count(*) FROM collectionItems ci LEFT JOIN deletedItems di USING(itemID)
                 WHERE ci.collectionID=c.collectionID AND di.itemID IS NULL)
                FROM collections c LEFT JOIN deletedCollections d ON d.collectionID=c.collectionID
                WHERE c.libraryID=? AND d.collectionID IS NULL ORDER BY collectionName""",(lid,)).fetchall()
            result.append(dict(name=label(name),items=count,count=len(collections),
                collections=[dict(name=label(k),items=n) for k,n in collections[:100]]))
        if not result:raise ValueError()
        return result

def zotero():
    try:return dict(status='api',libraries=zotero_api())
    except Exception:pass
    db=Path.home()/'Zotero/zotero.sqlite'
    try:return dict(status='database',libraries=zotero_db(db))
    except Exception:return dict(status='unavailable',libraries=[])

def scan():
    data=obsidian(APP/'obsidian/obsidian.json')
    running=None
    if os.name=='nt':
        try:
            task=Path(os.environ['SystemRoot'])/'System32/tasklist.exe'
            running=b'obsidian.exe' in sp.check_output([str(task),'/FI','IMAGENAME eq Obsidian.exe','/NH'],timeout=6).lower()
        except (OSError,sp.SubprocessError,KeyError):pass
    data.update(version=1,running=running,zotero=zotero(),scanned=int(time.time()))
    return data
