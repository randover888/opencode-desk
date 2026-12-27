"""Skill instructions and live connector health. Credentials stay with OpenCode."""
from pathlib import Path
import re,json,os,time,subprocess as sp
HERE=Path(__file__).resolve().parent
GLOBAL=Path.home()/'.config/opencode'
LAB=Path.home()
MCP={
 'github':('Look up repositories, issues and pull requests','External'),
 'context7':('Search public documentation for libraries','External'),
 'playwright':('Exercise a local app in an isolated browser','Browser'),
 'browse':('Inspect pages using the configured browser integration','Browser')}
def skills():
    entries={}
    for root in [HERE/'skills',GLOBAL/'skills']:
        for f in sorted(root.glob('*/SKILL.md')):
            slug=f.parent.name
            if not re.fullmatch('[a-z0-9][a-z0-9-]{0,63}',slug) or f.is_symlink() or f.parent.is_symlink():continue
            try:
                if f.stat().st_size>64000:continue
                parts=f.read_text().split('---',2)
                if len(parts)!=3:continue
                desc=re.search(r'(?m)^description: *(.*)',parts[1])
                entries[slug]=dict(id=slug,description=desc[1].strip('" ' )[:420] if desc else slug,
                    source='OpenCode' if root==GLOBAL/'skills' else 'Desk',body=parts[2].strip()[:9000])
            except (OSError,UnicodeError):pass
    return entries
def instructions(skill):
    if not skill:return ''
    if skill not in skills():raise RuntimeError('This skill is no longer installed on this Mac.')
    return skills()[skill]['body']
def inventory(check=False):
    try:
        cfg=json.loads((GLOBAL/'opencode.json').read_text())['mcp']['servers']
    except (ValueError,OSError,KeyError):cfg={}
    states={}
    error=''
    if check:
        import bridge
        try:
            env=dict(os.environ,NO_COLOR='1',PATH='/opt/homebrew/bin:/usr/local/bin:'+str(Path.home()/'.local/bin')+':/usr/bin:/bin:/usr/sbin:/sbin')
            p=sp.run([bridge.CLI,'mcp','list'],cwd=LAB,env=env,capture_output=True,timeout=28)
            if b'connecting' in (p.stdout+p.stderr).lower():
                time.sleep(1.6)
                p=sp.run([bridge.CLI,'mcp','list'],cwd=LAB,env=env,capture_output=True,timeout=18)
            lines=re.sub(r'\x1b\[[0-9;]*m','',(p.stdout+p.stderr).decode(errors='replace')).splitlines()
            for key in cfg:
                valid=any(re.search(r'(?<!\S)'+re.escape(key)+r'\s+connected\b',l) for l in lines)
                states[key]='Connected' if valid else 'Check connection'
            if p.returncode:error='OpenCode could not verify all integrations.'
        except (OSError,sp.SubprocessError):error='The OpenCode connection check timed out or was unavailable.'
    tools=[]
    for key in cfg:
        desc,scope=MCP.get(key,('Configured in OpenCode on this Mac','OpenCode'))
        tools.append(dict(id=key,description=desc,scope=scope,status=states.get(key,'Configured')))
    return dict(skills=list(skills().values()),tools=tools,warning=error)
