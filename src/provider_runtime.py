"""OpenCode owns credentials. These functions also run on paired workers."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def provider_id(value):
    return (isinstance(value, str) and len(value) <= 240 and '..' not in value
            and not value.startswith('desk-')
            and bool(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]*/[a-zA-Z0-9][a-zA-Z0-9:_./-]*', value)))


def client():
    desktop = '/Applications/OpenCode.app/Contents/Resources/opencode-cli'
    return desktop if Path(desktop).is_file() else shutil.which('opencode')


def agent_env(temp, config):
    # Retain OpenCode's account store. Ignore project settings, custom agents,
    # plugins and provider overrides from the usual config directory.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('OPENCODE_')}
    env.update(XDG_CONFIG_HOME=temp, OPENCODE_CONFIG_CONTENT=json.dumps(config),
               OPENCODE_DISABLE_PROJECT_CONFIG='1', OPENCODE_CONFIG_PROJECT_DISABLE='1',
               OPENCODE_DISABLE_MODELS_FETCH='1', OPENCODE_DISABLE_AUTOUPDATE='1',
               OPENCODE_DISABLE_CLAUDE_CODE='1', OPENCODE_DISABLE_FREE_MODELS='1',
               DO_NOT_TRACK='1', NO_COLOR='1', NO_PROXY='127.0.0.1,localhost', no_proxy='127.0.0.1,localhost')
    return env


def available_models(cli, temp, env):
    if not cli:
        raise RuntimeError('Install OpenCode 2 on the workspace computer.')
    try:
        p = subprocess.run([cli, 'models', '--standalone'], cwd=temp, env=env,
                           capture_output=True, timeout=25)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError('Could not check the OpenCode account on the workspace computer.')
    if p.returncode:
        raise RuntimeError('OpenCode could not list models. Check /connect on the workspace computer.')
    return sorted({s for s in p.stdout.decode(errors='replace').splitlines() if provider_id(s)})


def catalog_for_agents():
    with tempfile.TemporaryDirectory() as temp:
        return dict(models=available_models(client(), temp, agent_env(temp, {})))


def provider_rules(writing, files):
    # Native providers use OpenCode's V2 permission engine. The edit action
    # controls write, patch and edit. Last matching resource rule wins.
    rules = [dict(action='*', resource='*', effect='deny')]
    rules.extend(dict(action=a, resource='*', effect='allow') for a in ('read', 'glob', 'grep'))
    if writing:
        for path in files or ['*']:
            rules.append(dict(action='edit', resource=path, effect='allow'))
    for name in ('.env*', '*.pem', '*.key', '.git/*', '.ssh/*', '.aws/*', '.gnupg/*',
                 '.opencode/*', 'auth.json', 'credentials.json', '.npmrc', 'id_ed25519', 'id_rsa'):
        for pattern in (name, '*/'+name):
            rules.extend(dict(action=a, resource=pattern, effect='deny') for a in ('read','edit'))
    for pattern in ('../*','*/../*','/*','?:/*'):
        rules.extend(dict(action=a, resource=pattern, effect='deny') for a in ('read','edit','glob'))
    for pattern in ('opencode.json*','*/opencode.json*'):
        rules.append(dict(action='edit',resource=pattern,effect='deny'))
    return rules
