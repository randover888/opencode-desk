"""Ollama calls run on the model host. No externally bound Ollama port needed."""
import contextlib
import http.client
import json
import re
import time


def call(path, body=None, transport=None):
    with contextlib.closing(http.client.HTTPConnection('127.0.0.1', 11434, timeout=4)) as conn:
        conn.connect()
        if path == '/v1/chat/completions':
            conn.sock.settimeout(890)
        if transport is not None:
            transport['socket'] = conn.sock
            if transport.get('cancelled'):
                raise RuntimeError('Cancelled.')
        conn.request('GET' if body is None else 'POST', path,
                     None if body is None else json.dumps(body).encode(),
                     {'Content-Type': 'application/json'})
        response = conn.getresponse()
        return dict(status=response.status, data=json.loads(response.read(4194304)) if response.status == 200 else {})


def details(name):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]*', name) or 'cloud' in name.lower():
        return {}
    data = call('/api/show', {'model': name})['data']
    if data.get('remote_model') or data.get('remote_host'):
        return {}
    return data


def complete(request, transport=None):
    if 'tools' not in details(request['model']).get('capabilities', []):
        raise RuntimeError('Check that the selected model is installed locally and supports tools.')
    return call('/v1/chat/completions', request, transport)


def sample(provider):
    start = time.monotonic()
    result = dict(models=[], resident=[], online=False)
    try:
        items = call('/api/tags')['data']['models']
        result.update(online=True, ms=round(1000*(time.monotonic()-start)))
        running = call('/api/ps')['data'].get('models', [])
        result['resident'] = [provider+'/'+r['name'] for r in running]
        for item in items:
            if time.monotonic()-start > 8:
                result['partial'] = True
                break
            name = item['name']
            info = details(name)
            if not info:
                continue
            context = next((v for k,v in info.get('model_info', {}).items() if k.endswith('.context_length')), None)
            result['models'].append(dict(provider=provider, id=name, size=item.get('size'),
                tools='tools' in info.get('capabilities', []), context=context,
                quant=(item.get('details') or {}).get('quantization_level')))
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
        result['partial'] = True
    return result
