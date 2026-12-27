"""Controller and worker setup. Only public SSH material crosses the UI bridge."""
import base64
import fcntl
import hashlib
import ipaddress
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import subprocess
import tempfile
import workers

HOST = Path('/etc/ssh/ssh_host_ed25519_key.pub')
TAIL = ipaddress.ip_network('100.64.0.0/10')


def address(node):
    for value in node.get('TailscaleIPs', []):
        if ipaddress.ip_address(value) in TAIL:
            return value
    return ''


def public(line):
    fields = line.strip().split()
    try:
        if fields[0] == 'ssh-ed25519' and len(fields[1]) == 68:
            raw = base64.b64decode(fields[1], validate=True)
            if len(raw) == 51 and raw.startswith(b'\0\0\0\x0bssh-ed25519\0\0\0\x20'):
                return fields[1]
    except (IndexError, ValueError):
        pass
    raise RuntimeError('Use the single ssh-ed25519 public line from the other computer.')


def fingerprint(line):
    raw = base64.b64decode(public(line))
    return 'SHA256:'+base64.b64encode(hashlib.sha256(raw).digest()).decode().rstrip('=')


def secure(path, folder=False):
    s = path.lstat()
    if (s.st_uid != os.getuid() or s.st_mode & 0o022 or
            not (stat.S_ISDIR(s.st_mode) if folder else stat.S_ISREG(s.st_mode) and s.st_nlink == 1)):
        raise RuntimeError('Check SSH file ownership and permissions in Finder. Links are unsupported.')


def setup_dir():
    folder = Path.home()/'.ssh'
    folder.mkdir(mode=0o700, exist_ok=True)
    secure(folder, True)
    return folder


def key(create=False):
    folder = setup_dir() if create else Path.home()/'.ssh'
    private = folder/'id_ed25519_opencode_desk'
    pub = private.with_suffix('.pub')
    if not private.exists() and not pub.exists():
        if not create:
            return ''
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            name = Path(tmp)/'desk'
            subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C',
                            'opencode-desk', '-f', str(name)], check=True, timeout=10,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            os.link(name, private)
            os.link(name.with_suffix('.pub'), pub)
    if not private.exists() or not pub.exists():
        raise RuntimeError('Incomplete Desk key pair. Check your .ssh folder before continuing.')
    secure(private)
    secure(pub)
    return 'ssh-ed25519 '+public(pub.read_text())+' opencode-desk'


def discover():
    state = workers._state()
    ip = address(state['Self'])
    if not ip:
        raise RuntimeError('Connect Tailscale with IPv4 on this Mac.')
    paired={d['node'] for m in workers.machines() if (d:=workers.config(m))}
    peers = []
    for node in (state.get('Peer') or {}).values():
        for machine in workers.SYSTEMS:
            try:
                host = address(node)
                workers._eligible(state, host, node.get('ID'), machine)
                peers.append(dict(machine=machine, name=node.get('HostName', host), ip=host, paired=node.get("ID") in paired))
            except (RuntimeError, ValueError):
                continue
    try:
        fp = fingerprint(HOST.read_text())
    except (OSError, RuntimeError):
        fp = ''
    line = key()
    return dict(ip=ip, peers=sorted(peers,key=lambda p:(p["paired"],p["name"])), fingerprint=fp, user=pwd.getpwuid(os.getuid()).pw_name,
                mac=('from="'+ip+'",restrict,pty '+line) if line else '', windows=line)


def authorize(line):
    match = re.fullmatch(r'from="([0-9.]{7,15})",restrict,pty (ssh-ed25519 [A-Za-z0-9+/]{68} opencode-desk)', line)
    if not match:
        raise RuntimeError('Paste the full restricted Mac line from your controller.')
    ip, auth = match.groups()
    public(auth)
    workers._eligible(workers._state(), ip, machine='mac')
    path = setup_dir()/'authorized_keys'
    if path.exists():
        secure(path)
    fd = os.open(path, os.O_APPEND | os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, 'a+b') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        secure(path)
        f.seek(0)
        previous = f.read().splitlines()
        if line.encode() not in previous:
            if any(public(auth).encode() in entry for entry in previous):
                raise RuntimeError('This key already has access with different settings. Review authorized_keys.')
            f.write(('\n'+line+'\n').encode())
    return dict(authorized=True)


def run(q):
    action = q.get('action')
    try:
        if action == 'key':
            workers._state()
            key(True)
        if action == 'discover' and q.get('worker') is True and not HOST.exists():
            # macOS may create the first public host key on demand.
            try:
                with socket.create_connection(('127.0.0.1',22), timeout=2) as sock:
                    sock.recv(256)
            except OSError:
                pass
        if action in ('discover', 'key'):
            return discover()
        if action == 'authorize':
            return authorize(q.get('line', '').strip())
        if action == 'pair':
            fp = q.get('fingerprint', '').strip()
            if fp.startswith('ssh-ed25519 '):
                fp = fingerprint(fp)
            return workers.pair(dict(q, fingerprint=fp))
    except (OSError, ValueError, subprocess.SubprocessError):
        raise RuntimeError('Check the device, SSH files and Tailscale, then retry.')
    raise RuntimeError('Unknown setup action.')
