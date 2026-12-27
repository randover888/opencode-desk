"""Desk transport. Pair only a same-account computer with an independently verified key."""
import fcntl
from concurrent.futures import ThreadPoolExecutor
import base64, hashlib, hmac, ipaddress, json, os, re, subprocess as sp, tempfile
from pathlib import Path

ROOT=Path.home()/'Library/Application Support/OpenCode Desk Community'
TS='/Applications/Tailscale.app/Contents/MacOS/Tailscale'
MAC_PATH='export PATH="/Applications/OpenCode Desk Community.app/Contents/Resources/Runtime/bin:$HOME/Applications/OpenCode Desk Community.app/Contents/Resources/Runtime/bin:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.opencode/bin:/Applications/OpenCode.app/Contents/Resources:$PATH"; '
MAC_PY=MAC_PATH+'exec /usr/bin/caffeinate -i python3 -IB -'
MAC_CLI=MAC_PATH+'if [ -x /Applications/OpenCode.app/Contents/Resources/opencode-cli ]; then cli=/Applications/OpenCode.app/Contents/Resources/opencode-cli; else cli=opencode; fi; '
def _state():
    try:
        s=json.loads(sp.check_output([TS,'status','--json'],timeout=6,stderr=sp.DEVNULL))
        if s['BackendState']=='Running':return s
    except (OSError,ValueError,KeyError,sp.SubprocessError):pass
    raise RuntimeError('Connect Tailscale on this Mac and retry.')
SYSTEMS={'mac':('macos','darwin'),'windows':('windows',)}
def is_mac(machine):
    return isinstance(machine,str) and bool(re.fullmatch(r'mac(?:-[0-9a-f]{16})?',machine))

def valid(machine):
    return machine in ('local','windows') or is_mac(machine)

def machines():
    # Preserve the original Mac slot, including saved tasks and model IDs.
    return [*SYSTEMS, *sorted(p.stem for p in ROOT.glob('mac-*.json') if is_mac(p.stem))]

def mac_slot(peer,ip):
    for slot in machines():
        if not is_mac(slot):continue
        saved=config(slot)
        if saved and saved['node']==peer['ID']:return slot
        if saved and saved['ip']==ip:
            raise RuntimeError('Another Mac was paired at this address. Check the old pairing first.')
    first=ROOT/'first-mac.node'
    if first.exists():
        if first.read_text()==peer['ID']:return 'mac'
    elif not (ROOT/'mac.json').exists() and not (ROOT/'mac.host').exists():
        return 'mac'
    return 'mac-'+hashlib.sha256(peer['ID'].encode()).hexdigest()[:16]

def _eligible(s,ip,node=None,machine='mac'):
    if is_mac(machine):machine='mac'
    if machine not in SYSTEMS:raise RuntimeError('Choose Mac or Windows.')
    try:
        if ipaddress.ip_address(ip) not in ipaddress.ip_network('100.64.0.0/10'):raise ValueError()
    except ValueError:raise RuntimeError('Use the worker’s Tailscale IPv4 address.')
    for peer in (s.get('Peer') or {}).values():
        if (peer.get('ID') and peer.get('Online') and peer.get('OS','').lower() in SYSTEMS[machine]
            and s['Self'].get('UserID') and peer.get('UserID')==s['Self']['UserID'] and ip in peer.get('TailscaleIPs',[])
            and (node is None or peer['ID']==node)):
            return peer
    raise RuntimeError('The worker is unavailable. Check power, the Tailscale account and the device pairing.')
def config(machine='mac'):
    if machine!='windows' and not is_mac(machine):return None
    try:
        d=json.loads((ROOT/(machine+'.json')).read_text())
        if not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9._-]{0,62}',d['user']) or not d['node']:return
        return d
    except (OSError,KeyError,ValueError,TypeError):return None

def _argv(d,known):
    import bridge
    return [*bridge.SSH,'-o','ConnectTimeout=7','-F','/dev/null','-i',str(Path.home()/'.ssh/id_ed25519_opencode_desk'),
            '-o','IdentitiesOnly=yes','-o','GlobalKnownHostsFile=/dev/null',
            '-o','UserKnownHostsFile="'+str(known)+'"','-o','UpdateHostKeys=no',
            '-p','22','-l',d['user'],d['ip']]
def ssh(machine):
    d=config(machine)
    if not d:raise RuntimeError('Pair this device in Workers first.')
    _eligible(_state(),d['ip'],d['node'],machine)
    return _argv(d,ROOT/(machine+'.host'))
def execute(machine,source,timeout=20):
    remote=ssh(machine)
    # A high-latency tailnet can need 25 seconds for a cold SSH handshake alone.
    if machine=='windows':timeout=max(timeout,45)
    cmd='python -IB -' if machine=='windows' else MAC_PY
    p=sp.run([*remote[:-1],'-T',remote[-1],cmd],input=source.encode(),capture_output=True,timeout=timeout)
    if p.returncode:raise RuntimeError('Worker command failed. Check SSH, the folder and Python 3.')
    try:return json.loads(p.stdout)
    except ValueError:raise RuntimeError('The worker returned an unreadable response.')

def _probe(argv,machine="mac"):
    cmd=MAC_CLI+'python3 -IB -c \'import sys; print("python",sys.version_info.major,sys.version_info.minor)\' && "$cli" --version'
    if machine=='windows':
        cmd='python -IB -c "import sys; print(\'python\',sys.version_info.major,sys.version_info.minor)" && opencode --version'
    p=sp.run([*argv,cmd],capture_output=True,timeout=18)
    lines=p.stdout.decode(errors='replace').strip().splitlines()
    if p.returncode==255:
        raise RuntimeError('SSH could not sign in to the worker. Verify the user, Tailscale and the Desk key.')
    py=next((x for x in lines if x.startswith('python ')), '')
    if not re.fullmatch(r'python 3 (?:9|[1-9]\d)',py):
        raise RuntimeError('The SSH session needs Python 3.9 or newer. Check Python on the worker.')
    version=re.fullmatch(r'(?:opencode\s+)?v?(2\.\d+(?:\.\d+)?(?:[-+][a-zA-Z0-9.-]+)?)',lines[-1],re.I)
    if p.returncode or not version:
        raise RuntimeError('Install OpenCode 2 on the worker on its SSH path.')
    return version.group(1)
def pair(q):
    machine=q.get('target','mac')
    if machine not in SYSTEMS:raise RuntimeError('Unknown device type.')
    parts=q.get('address','').strip().split('@')
    if len(parts)!=2 or not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9._-]{0,62}',parts[0]):raise RuntimeError('Enter username@100.x.y.z as shown on the worker.')
    user,ip=parts
    fp=q.get('fingerprint','').strip()
    if not re.fullmatch(r'SHA256:[A-Za-z0-9+/]{43}',fp):raise RuntimeError('Paste only the SHA256 fingerprint shown on the worker.')
    peer=_eligible(_state(),ip,machine=machine)
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (ROOT/'pair.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if machine=='mac':
            legacy=config('mac')
            marker=ROOT/'first-mac.node'
            if legacy and not marker.exists():marker.write_text(legacy['node'])
            machine=mac_slot(peer,ip)
        _save(machine,peer,user,ip,fp)
    return dict(status(machine),machine=machine)

def _save(machine,peer,user,ip,fp):
    prev=config(machine)
    if not prev and ((ROOT/(machine+'.json')).exists() or (ROOT/(machine+'.host')).exists()):
        raise RuntimeError('Incomplete pairing. Review the saved device files before pairing again.')
    if prev and (prev['node']!=peer['ID'] or prev['user']!=user or prev['fingerprint']!=fp):
        raise RuntimeError('A different device is already paired. Existing jobs are pinned to that account and host.')
    scan=sp.run(['/usr/bin/ssh-keyscan','-T','6','-t','ed25519','-p','22',ip],capture_output=True,timeout=12)
    if scan.returncode or not scan.stdout.strip():
        raise RuntimeError('The worker is on Tailscale but its SSH service did not answer on port 22. Check your SSH service and firewall.')
    found=None
    for line in scan.stdout.decode(errors='replace').splitlines():
        fields=line.split()
        if len(fields)!=3 or fields[1]!='ssh-ed25519':continue
        fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(base64.b64decode(fields[2],validate=True)).digest()).decode().rstrip('=')
        if hmac.compare_digest(fp,fingerprint):found=fields[2]
    if not found:raise RuntimeError('Could not verify this key on port 22. Recheck the worker’s fingerprint and SSH setup.')
    d=dict(ip=ip,user=user,fingerprint=fp,node=peer['ID'],name=peer['HostName'])
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        host=Path(tmp)/'known_hosts'
        host.write_text(f'{ip} ssh-ed25519 {found}\n')
        d['version']=_probe(_argv(d,host),machine)
        conf=Path(tmp)/'worker.json'
        conf.write_text(json.dumps(d))
        if machine=='mac':(ROOT/'first-mac.node').write_text(peer['ID'])
        os.replace(host,ROOT/(machine+'.host'))
        os.replace(conf,ROOT/(machine+'.json'))

def roster():
    devices={}
    for m in machines():
        d=config(m)
        if d:devices[m]=dict(paired=True,name=d['name'],address=d['user']+'@'+d['ip'],version=d['version'])
    return dict(devices=devices)

def status(machine=None):
    if machine is None:
        with ThreadPoolExecutor(max_workers=6) as pool:
            ids=machines()
            return dict(devices=dict(zip(ids,pool.map(status,ids))))
    d=config(machine)
    ret=dict(paired=bool(d),online=False)
    if d:
        ret.update(name=d['name'],address=d['user']+'@'+d['ip'],version=d['version'])
        try:
            ret.update(version=_probe(ssh(machine),machine),online=True)
        except (OSError,RuntimeError,sp.SubprocessError) as e:
            ret['reason']=str(e) if isinstance(e,RuntimeError) else 'Worker check timed out.'
    return ret
