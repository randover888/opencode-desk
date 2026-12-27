"""First-run checks. No prompts, model inference, or provider credentials."""
import contextlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

import computer
import inference
import provider_runtime
import tracks
import workers

ROOT = workers.ROOT
PRESETS = ('local', 'account', 'hybrid')
SIZES = {'qwen3:1.7b': 1.4, 'qwen3:4b': 2.5, 'qwen3:8b': 5.2, 'qwen3:14b': 9.3}


def recommend(ram):
    return ('qwen3:14b' if ram >= 32 else 'qwen3:8b' if ram >= 16 else
            'qwen3:4b' if ram >= 12 else 'qwen3:1.7b')


def preference(data):
    mode = data.get('mode')
    local = data.get('local', '')
    account = data.get('account', '')
    if mode not in PRESETS or not isinstance(local, str):
        raise RuntimeError('Choose a setup preset.')
    if mode != 'account' and (not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,150}', local)
                              or 'cloud' in local.lower()):
        raise RuntimeError('Select a local model with tool support.')
    if mode != 'local' and not provider_runtime.provider_id(account):
        raise RuntimeError('Select a supported account model.')
    return dict(mode=mode, local=local if mode != 'account' else '',
                account=account if mode != 'local' else '')


def load():
    try:
        return preference(json.loads((ROOT/'preset.json').read_text()))
    except (OSError, ValueError, AttributeError, RuntimeError):
        return None


def save(data):
    value = preference(data)
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        path = Path(folder)/'preset'
        path.write_text(json.dumps(value))
        os.replace(path, ROOT/'preset.json')
    return value


def client_version():
    try:
        cli = provider_runtime.client()
        if cli:
            text = subprocess.check_output([cli, '--version'], timeout=8,
                                           stderr=subprocess.DEVNULL, text=True).strip()
            match = re.fullmatch(r'(?:opencode\s+)?v?(2\.\d+(?:\.\d+)?(?:[-+][\w.-]+)?)', text, re.I)
            if match:
                return match[1]
    except (OSError, subprocess.SubprocessError):
        pass
    return ''


def inspect():
    hw = computer.hardware()
    ram = round(hw.get('memory', 0)/2**30)
    service = inference.sample('desk-local')
    return dict(power=hw.get('power'), sleepMinutes=hw.get('sleepMinutes'), chip=hw.get('chip', 'Mac'), ram=ram, free=round(shutil.disk_usage(Path.home()).free/10**9, 1),
                sizes=SIZES, recommended=recommend(ram), client=client_version(), scheduler=tracks.online(),
                desktop=Path('/Applications/OpenCode.app').exists(), ollama=Path('/Applications/Ollama.app').exists(),
                tailscale=Path(workers.TS).exists(), online=service['online'],
                models=[m['id'] for m in service['models'] if m['tools']])


def check(data):
    preset = preference(data)
    state = inspect()
    rows = []
    def add(name, ok, success, failure):
        rows.append(dict(name=name, ok=bool(ok), detail=success if ok else failure))
    add('OpenCode 2', state['client'], state['client'], 'Install or update OpenCode in Applications.')
    add('Agent queue', state['scheduler'], 'Scheduler is running.', 'Quit other copies and reopen Desk.')
    if preset['mode'] != 'account':
        add('Ollama', state['online'], 'Responding on this Mac.', 'Open Ollama, then retry.')
        add('Local tools', preset['local'] in state['models'], preset['local'],
            'Download a model with tool support in Models.')
    if preset['mode'] != 'local':
        try:
            ids = provider_runtime.catalog_for_agents()['models'] if state['client'] else []
        except RuntimeError:
            ids = []
        add('Account catalog', preset['account'] in ids, preset['account'],
            'Reconnect in OpenCode and refresh models.')
    for name,status in workers.status()['devices'].items():
        if status['paired']:
            add(status.get('name', name), status['online'], 'Verified SSH, Python and OpenCode.',
                status.get('reason', 'Reconnect Tailscale on both devices.'))
    return dict(checks=rows)


def pull(name, progress):
    if not isinstance(name, str) or name not in SIZES:
        raise RuntimeError('Choose one of the suggested models.')
    if shutil.disk_usage(Path.home()).free < (SIZES[name]+1)*10**9:
        raise RuntimeError('Free up disk space before downloading this model.')
    try:
        with contextlib.closing(http.client.HTTPConnection('127.0.0.1', 11434, timeout=120)) as conn:
            conn.request('POST', '/api/pull', json.dumps(dict(model=name, stream=True)),
                         {'Content-Type': 'application/json'})
            r = conn.getresponse()
            last = None
            while r.status == 200:
                line = r.readline(65536)
                if not line:
                    break
                info = json.loads(line)
                if info.get('error'):
                    break
                if info.get('status') == 'success':
                    return dict(downloaded=name)
                if last is None or time.monotonic()-last > 0.4:
                    last = time.monotonic()
                    total = int(info.get('total', 0))
                    progress(progress=min(100, max(0, int(info.get('completed', 0))*100//total)) if total else -1)
    except (OSError, http.client.HTTPException, ValueError, TypeError):
        pass
    raise RuntimeError('Download interrupted. Check Ollama, internet and disk space, then retry to resume.')


def run(q, progress):
    action = q.get('action')
    if action == 'load':
        return dict(preset=load())
    if action == 'save':
        return dict(preset=save(q))
    if action == 'inspect':
        return inspect()
    if action == 'check':
        return check(q)
    if action == 'pull':
        return pull(q.get('model'), progress)
    import pairing
    return pairing.run(q)
