"""Desk project editor. The operations up to the dispatcher run on the file host."""
import codecs
import contextlib
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import unicodedata

LIMIT = 512 * 1024
WINDOWS = os.name == 'nt'
DENIED = {'.git', '.hg', '.svn', '.ssh', '.gnupg', '.aws', '.kube', '.netrc',
          '.npmrc', '.pypirc', 'credentials.json', 'auth.json', '.ds_store'}
def check_name(name):
    if (not isinstance(name, str) or not name or name in ('.', '..')
            or any(ord(c)<32 or 0xd800<=ord(c)<=0xdfff for c in name)
            or re.search(r'[\\/:]', name)):
        raise ValueError('Choose a plain name within this folder.')
    if WINDOWS and (name.endswith((' ','.')) or re.search(r'["<>|?*]',name)
                    or re.match(r'^(con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)',name,re.I)):
        raise ValueError('Choose a valid Windows file name.')
    low=name.casefold()
    if (low in DENIED or (low.startswith('.env') and low not in ('.env.example','.env.sample'))
            or low.startswith(('id_rsa','id_ed25519','id_ecdsa','.desk-edit-'))
            or low.endswith(('.pem','.key','.p12','.pfx','.kdbx'))):
        raise ValueError('This file is excluded from the project editor.')

def info(path):
    s=path.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:
        raise ValueError('Links and redirected folders cannot be edited.')
    return s

def location(q):
    root,rel=q.get('directory'),q.get('path','')
    if not isinstance(root,str) or not isinstance(rel,str) or len(root)+len(rel)>4096:
        raise ValueError('Invalid project location.')
    if WINDOWS and (not re.match(r'^[a-zA-Z]:[\\/]',root) or ':' in root[2:]):
        raise ValueError('Choose a local drive on this machine.')
    p=Path(root)
    if not p.is_absolute() or '..' in p.parts or p.parent==p or p==Path.home():
        raise ValueError('Choose a project folder, not a drive or home folder.')
    if WINDOWS:
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2,3):
            raise ValueError('Choose a local drive on this machine.')
    for part in p.parts[1:]:
        check_name(part)
    for folder in (*reversed(p.parents),p):
        if not stat.S_ISDIR(info(folder).st_mode):
            raise ValueError('Choose an existing project folder.')
    if p.is_mount():
        raise ValueError('Choose a folder inside the drive.')
    if rel:
        parts=rel.split('/')
        for i,part in enumerate(parts):
            check_name(part)
            p=p/part
            if i<len(parts)-1 and not stat.S_ISDIR(info(p).st_mode):
                raise ValueError('Choose an existing folder.')
    elif q.get('action')!='list':
        raise ValueError('Choose a file to edit.')
    return p

def listing(p):
    if not stat.S_ISDIR(info(p).st_mode):
        raise ValueError('Choose an existing folder.')
    items=[]
    with os.scandir(p) as entries:
        for entry in entries:
            try:
                check_name(entry.name)
                s=info(p/entry.name)
                folder=stat.S_ISDIR(s.st_mode)
                if not folder and not stat.S_ISREG(s.st_mode):continue
                items.append(dict(name=entry.name,folder=folder,size=0 if folder else s.st_size))
            except (ValueError,OSError):
                continue
    items.sort(key=lambda x:(not x['folder'],x['name'].casefold()))
    return dict(items=items[:4000],truncated=len(items)>4000)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def get_file(p):
    try:s=info(p)
    except FileNotFoundError:return None
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:
        raise ValueError('Choose a regular file without links.')
    if s.st_size>LIMIT:
        raise ValueError('Choose a text file up to 512 KiB.')
    fd=os.open(p,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0)|getattr(os,'O_NONBLOCK',0))
    with os.fdopen(fd,'rb') as f:
        if not os.path.samestat(os.fstat(fd),s):
            raise ValueError('This file moved. Try again.')
        data=f.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError('Choose a text file up to 512 KiB.')
    try:text=data.decode('utf-8-sig')
    except UnicodeError:raise ValueError('Only UTF-8 text files can be opened.')
    if re.search('[\x00-\x08\x0b\x0e-\x1f]',text):
        raise ValueError('Binary files cannot be opened in this editor.')
    endings=set(re.findall(r'\r\n|\r|\n',text))
    if len(endings)>1:
        raise ValueError('This file mixes line endings. Normalize them before editing.')
    ending={'\r\n':'CRLF','\n':'LF','\r':'CR'}.get(next(iter(endings),os.linesep))
    return dict(text=text.replace('\r\n','\n').replace('\r','\n'),version=digest(data),
                bom=data.startswith(codecs.BOM_UTF8),eol=ending,size=len(data))

def encode(text,old):
    if not isinstance(text,str) or re.search('[\x00-\x08\x0b\x0d-\x1f]',text):
        raise ValueError('Use plain UTF-8 text.')
    eol={'CRLF':'\r\n','LF':'\n','CR':'\r'}[old['eol']] if old else os.linesep
    encoding='utf-8-sig' if old and old['bom'] else 'utf-8'
    data=text.replace('\n',eol).encode(encoding)
    if len(data)>LIMIT:raise ValueError('The draft exceeds 512 KiB.')
    return data

def compare(old,text):
    a=(old['text'] if old else '').splitlines(True)
    b=text.splitlines(True)
    if len(a)+len(b)>20000:
        raise ValueError('Inline comparison supports up to 20,000 combined lines.')
    changes=difflib.unified_diff(a,b,fromfile='Disk',tofile='Draft',lineterm='\n')
    lines=[]
    size=0
    for line in changes:
        size+=len(line)
        if len(lines)>=2000 or size>120000:
            return dict(lines=lines,truncated=True)
        lines.append(line[:-1] if line.endswith('\n') else line+' ↵ (no newline)')
    return dict(lines=lines,truncated=False)

@contextlib.contextmanager
def save_lock(p):
    # Serialize competing Desk writers on the owning machine.
    name=unicodedata.normalize('NFC',p.name.casefold())
    lock=p.parent/('.desk-edit-'+digest(name.encode())+'.lock')
    try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:raise ValueError('Another save is in progress. Try again shortly.')
    os.close(fd)
    try:yield
    finally:
        with contextlib.suppress(OSError):lock.unlink()

def replace_file(p,version,data):
    before=info(p) if version else None
    if before:
        if not os.access(p,os.W_OK) or not (before.st_mode&0o222):
            raise ValueError('This file is read-only.')
        if not WINDOWS and before.st_uid!=os.geteuid():
            raise ValueError('This file belongs to a different user.')
    fd,staged=tempfile.mkstemp(dir=p.parent,prefix='.desk-edit-')
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data)
            f.flush()
            if before and not WINDOWS:
                if os.fstat(fd).st_gid!=before.st_gid:os.fchown(fd,-1,before.st_gid)
                os.fchmod(fd,before.st_mode&0o777)
            os.fsync(fd)
        latest=get_file(p)
        if (latest and latest['version'])!=version:return False
        if before and not os.path.samestat(info(p),before):return False
        if not before:
            # Never replace a file created after the draft was opened.
            try:
                if WINDOWS:os.rename(staged,p)
                else:os.link(staged,p)
            except FileExistsError:return False
            except OSError:
                # exFAT lacks hard links. Reserve the name exclusively.
                try:f=open(p,'xb')
                except FileExistsError:return False
                with f:f.write(data);f.flush();os.fsync(f.fileno())
        elif WINDOWS:
            import ctypes
            if not ctypes.windll.kernel32.ReplaceFileW(str(p),staged,None,0,None,None):
                raise ctypes.WinError()
        else:
            os.replace(staged,p)
        return True
    finally:
        with contextlib.suppress(OSError):os.unlink(staged)

def operate(q):
    action=q.get('action')
    p=location(q)
    if action=='list':return listing(p)
    if action not in ('read','check','diff','save'):raise ValueError('Unknown editor operation.')
    version=q.get('version')
    with (save_lock(p) if action=='save' else contextlib.nullcontext()):
        old=get_file(p)
        current=old['version'] if old else None
        if action=='read':return old or dict(missing=True)
        if action=='check':return dict(version=current,changed=current!=version)
        data=encode(q.get('text'),old)
        if action=='diff':return dict(compare(old,q['text']),version=current)
        if 'version' not in q or current!=version or not replace_file(p,version,data):
            return dict(conflict=True,error='The file changed on disk. Compare the changes before saving.')
        return dict(saved=True,version=digest(data),size=len(data),
                    eol=old['eol'] if old else ('CRLF' if WINDOWS else 'LF'))

def local(q):
    try:return operate(q)
    except FileNotFoundError:return dict(error='This folder is no longer available.')
    except PermissionError:return dict(error='Permission denied. Check the file and folder permissions.')
    except OSError:return dict(error='File access failed. Check the drive, free space and permissions.')
    except UnicodeError:return dict(error='Only valid UTF-8 text is supported.')
    except ValueError as e:return dict(error=str(e))

# Dispatch from controller
def run(q):
    machine=q['machine']
    if machine=='local':return local(q)
    if machine not in ('windows','mac'):return dict(error='Unknown computer.')
    import workers
    code=Path(__file__).read_text().split('# Dispatch from controller')[0]
    # A JSON payload is serialized as a single Python string literal. No paths,
    # text or other project data are interpolated in shell commands.
    code+='\nprint(json.dumps(local(json.loads('+ascii(json.dumps(q))+')),ensure_ascii=True))\n'
    return workers.execute(machine,code,timeout=30)
