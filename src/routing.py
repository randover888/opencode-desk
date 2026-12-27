"""Consent belongs to a user-created task tree, never to an agent proposal."""
import json
import re
from provider_runtime import provider_id

SCOPES = {
    'all': {'plan','build','test','docs','research','review'},
    'plan': {'plan'},
    'work': {'build','test','docs','research'},
    'review': {'review'},
}


def local_id(value):
    return isinstance(value, str) and bool(re.fullmatch(
        r'auto|delegate|(?:desk-local|desk-mac(?:-[0-9a-f]{16})?|desk-windows)/[A-Za-z0-9._:-]+', value))


def authorize(q, params):
    machine, directory, local, _ = params
    if 'provider' not in q:
        return ''
    choice = q['provider']
    if (not isinstance(choice, dict) or choice.get('approved') is not True or
            choice.get('machine') != machine or choice.get('directory') != directory or
            not provider_id(choice.get('model')) or not isinstance(choice.get('scope'), str) or
            choice['scope'] not in SCOPES or not local_id(local)):
        raise ValueError('Confirm provider, scope and workspace before queueing external work.')
    if choice['scope'] != 'all' and not (q.get('action') == 'create' and q.get('autoplan', True)):
        raise ValueError('Choose one model for this agent and its follow-ups.')
    if not q.get('autoplan', True) and not q.get('role'):
        raise ValueError('Choose a provider when adding an agent to this manual project.')
    return json.dumps(dict(model=choice['model'], scope=choice['scope'], machine=machine,
                           directory=directory, local=local), sort_keys=True)


def selection(policy, machine, directory, role, default):
    if not policy:
        return default, False
    data = json.loads(policy)
    if (data['machine'] != machine or data['directory'] != directory or
            not provider_id(data['model']) or not local_id(data['local'])):
        raise ValueError('Provider approval does not match this workspace.')
    if role in SCOPES[data['scope']]:
        return data['model'], True
    return data['local'], False


def external(task):
    chosen, hosted = selection(task.get('policy'), task['machine'], task['directory'],
                               task['role'], task.get('model') or 'auto')
    if chosen != (task.get('model') or 'auto') or (not hosted and not local_id(chosen)):
        raise ValueError('No matching model authorization. Queue a new task with an explicit choice.')
    return hosted
