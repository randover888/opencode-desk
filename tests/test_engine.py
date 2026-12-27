"""Engine tests. The optional native fixture uses a disposable OpenCode store and a fake model."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine

def sample():
    def entry(provider, name, gib):
        return dict(provider=provider,id=name,size=gib*engine.GIB,tools=True)
    models=[entry('desk-windows','big',11),entry('desk-windows','compact:9b',6),entry('desk-local','small',3),
            entry('desk-local','small-abliterated',2),entry('desk-windows','vendor:cloud',7),entry('unknown','pay',1)]
    return dict(current=dict(models=models,route='Direct'),
                launchable=[m['provider']+'/'+m['id'] for m in models],
                windows=dict(vtotal=16*engine.GIB,vused=engine.GIB),
                local=dict(memory=16*engine.GIB,used=10*engine.GIB))

def job(**kw):
    return dict(dict(id=1,role='plan',machine='local',directory='/tmp/test',model='auto',prompt='Plan'),**kw)

class Selection(unittest.TestCase):
    def test_headroom(self):
        data=sample()
        self.assertEqual(engine.recommend(data)['model'],'desk-windows/big')
        data['windows']['vused']=6*engine.GIB
        self.assertEqual(engine.recommend(data)['model'],'desk-windows/compact:9b')
        data['windows']['vused']=12*engine.GIB
        self.assertEqual(engine.recommend(data)['model'],'desk-local/small')
        data['local']['used']=12*engine.GIB
        self.assertEqual(engine.recommend(data)['model'],'')
        data['windows']['resident']=['desk-windows/big']
        self.assertEqual(engine.recommend(data)['model'],'desk-windows/big')
        data['loaded']=None
        data['windows']['resident']=['desk-windows/compact:9b']
        self.assertEqual(engine.recommend(data)['model'],'desk-windows/compact:9b')
        data['windows']['resident']=[]
        self.assertEqual(engine.recommend(data)['model'],'')
        data['local']['resident']=['desk-local/small']
        self.assertEqual(engine.recommend(data)['model'],'desk-local/small')

    def test_excludes_cloud_models_and_unregistered(self):
        data=sample()
        data['launchable'].remove('desk-windows/big')
        choices=engine.recommend(data)['choices']
        self.assertEqual({c['model'] for c in choices},
                         {'desk-windows/compact:9b','desk-local/small','desk-local/small-abliterated'})
        self.assertFalse(next(c for c in choices if 'abliterated' in c['model'])['automatic'])

    def test_cancel_or_invalid_provider_never_launches(self):
        with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_exchange') as send:
            for t,stop in [(job(),True),(job(model='unknown/pay'),False),(job(machine='missing'),False)]:
                result=engine.run(t,lambda *a:None,lambda:stop)
                self.assertFalse(result['ok'])
                self.assertTrue(result['error'])
            send.assert_not_called()

    def test_host_commands_contain_no_project_or_prompt(self):
        with patch.object(engine.workers,'ssh',return_value=['ssh','host']):
            for m in ('mac','windows','local'):
                cmd=engine._worker_command(m)
                self.assertNotIn('Plan',' '.join(cmd))
                self.assertNotIn('/tmp/test',' '.join(cmd))
                if m!='local':
                    self.assertEqual(cmd[:3],['ssh','-T','host'])

    def test_delegated_selection(self):
        data=sample()
        events=[]
        with patch.object(engine.station,'overview',return_value=data),patch.object(engine,'_exchange') as send:
            for preferred,expected in [('desk-local/small','desk-local/small'),('unknown/pay','desk-windows/big'),
                                       ('desk-local/small-abliterated','desk-windows/big'),('','desk-windows/big')]:
                events.clear()
                t=job(model='delegate',preferred=preferred)
                engine.run(t,lambda *a:events.append(a),lambda:False)
                self.assertEqual(send.call_args.args[1]['model'],expected)
                decisions=[e[1] for e in events if e[0]=='decision']
                self.assertTrue(any(expected in e for e in decisions))
                if preferred and expected!=preferred:
                    self.assertIn('Falling back',decisions[0])
            data['windows']={}
            data['local']={}
            send.reset_mock()
            result=engine.run(job(model='delegate',preferred='desk-local/small'),lambda *a:events.append(a),lambda:False)
            self.assertFalse(result['ok'])
            send.assert_not_called()

    def test_delegate_offers_eligible_ids_from_one_snapshot(self):
        with patch.object(engine.station,'overview',return_value=sample()) as snap,patch.object(engine,'_exchange') as send:
            t=job(model='delegate',prompt='Choose:\n[[DESK_AUTOMATIC_MODELS]]')
            result=engine.run(t,lambda *a:None,lambda:False)
            snap.assert_called_once()
            prompt=send.call_args.args[1]['prompt']
            self.assertNotIn('[[DESK',prompt)
            # Cold GPU lead must not offer a second cold model using the same headroom.
            self.assertEqual(result['offered'],['desk-windows/big','desk-local/small'])
            self.assertNotIn('desk-windows/compact:9b',prompt)
            for mid in result['offered']:
                self.assertIn(mid,prompt)
            self.assertNotIn('abliterated',prompt)
            self.assertNotIn('offered',engine.run(job(model='delegate'),lambda *a:None,lambda:False))

    def test_balance_scoped_writers(self):
        data=sample()
        data['windows']['resident']=['desk-windows/compact:9b']
        with patch.object(engine.station,'overview',return_value=data),patch.object(engine,'_exchange') as send:
            with engine._slots['local']:
                t=job(role='build',model='delegate',preferred='desk-local/small',parent=1,files=['a.py'])
                engine.run(t,lambda *a:None,lambda:False)
                self.assertEqual(send.call_args.args[1]['model'],'desk-windows/compact:9b')

    def test_auto_spreads_inference_without_moving_project(self):
        with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_exchange') as send:
            with engine._slots['windows']:
                engine.run(job(model='auto',machine='mac'),lambda *a:None,lambda:False)
                self.assertEqual(send.call_args.args[0],'mac')
                self.assertEqual(send.call_args.args[1]['model'],'desk-local/small')

    def test_roles(self):
        with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_exchange') as send:
            for role in ['review','plan','research','build','test','docs']:
                engine.run(job(role=role),lambda *a:None,lambda:False)
                self.assertEqual(send.call_args.args[1]['write'],role in ('build','docs','test'))

    def test_fallback_requires_fresh_eligibility_and_runs_once(self):
        seen=[]
        second=sample()
        second['windows']['vused']=13*engine.GIB
        def reject(machine,payload,*args):
            seen.append(payload['model'])
            raise engine._InitialRejection(503)
        with patch.object(engine.station,'overview',side_effect=[sample(),second]),patch.object(engine,'_exchange',side_effect=reject):
            result=engine.run(job(),lambda *a:None,lambda:False)
        self.assertEqual(seen,['desk-windows/big','desk-local/small'])
        self.assertFalse(result['ok'])
        self.assertIn('503',result['error'])

    def test_ambiguous_or_pinned_never_retry(self):
        cases=[('auto',RuntimeError('timeout')),('delegate',engine._ProviderFailure(500)),
               ('desk-windows/big',engine._InitialRejection(500))]
        for model,error in cases:
            with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_exchange',side_effect=error) as send:
                result=engine.run(job(model=model),lambda *a:None,lambda:False)
                self.assertFalse(result['ok'])
                send.assert_called_once()

    def test_endpoint_cannot_be_switched(self):
        with patch.object(engine.http.client,'HTTPConnection') as connect:
            with self.assertRaises(RuntimeError):
                engine._completion('desk-local/small',{'model':'different'})
            connect.assert_not_called()

@unittest.skipUnless(Path('/Applications/OpenCode.app/Contents/Resources/opencode-cli').is_file(),'Requires macOS OpenCode 2')
class LocalRuntime(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        self.workspace=root/'Project with spaces'
        self.workspace.mkdir()
        self.store=patch.dict(os.environ,XDG_DATA_HOME=str(root/'data'),XDG_STATE_HOME=str(root/'state'))
        self.store.start()
        self.addCleanup(self.store.stop)
        # A workspace model must not override the lane selection.
        (self.workspace/'opencode.json').write_text('{"model":"nonexistent/invalid"}')
        self.events=[]
        self.tools=set()

    def exercise(self,role,write=None,**kw):
        def answer(mid,payload,transport):
            self.tools.update(t['function']['name'] for t in payload.get('tools',[]))
            message=dict(role='assistant',content='Finished')
            if write and payload['messages'][-1]['role']=='user':
                tool=dict(id='req1',type='function',function=dict(name='write',arguments=dict(path=write,content='hello')))
                message=dict(role='assistant',tool_calls=[tool])
            return dict(choices=[dict(message=message)])
        with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_completion',side_effect=answer):
            t=job(role=role,directory=str(self.workspace),model='desk-local/small',**kw)
            return engine.run(t,lambda *a:self.events.append(a),lambda:False)

    def test_read_only(self):
        result=self.exercise('research')
        self.assertTrue(result['ok'],result)
        self.assertEqual(result['summary'],'Finished')
        self.assertTrue(result['session'].startswith('ses_'))
        self.assertLessEqual(self.tools,{'read','grep','glob'})
        self.assertIn('read',self.tools)

    def test_write_scope(self):
        res=self.exercise('build','other.txt',files=['sample.txt'])
        self.assertFalse(res['ok'])
        self.assertFalse((self.workspace/'other.txt').exists())
        self.assertTrue(self.exercise('build','sample.txt',files=['sample.txt'])['ok'])
        (self.workspace/'link.txt').symlink_to('sample.txt')
        self.assertFalse(self.exercise('build','link.txt',files=['link.txt'])['ok'])

    def test_preflight(self):
        (self.workspace/'wrong.json').write_text('{')
        (self.workspace/'bad.py').write_text('return 1')
        (self.workspace/'empty').touch()
        result=self.exercise('review',gate=1,files=['wrong.json','bad.py','empty','missing.txt'])
        self.assertEqual(result['checks'],{'wrong.json':'invalid syntax','bad.py':'invalid syntax','empty':'empty','missing.txt':'missing'})
        self.assertIn('DESK_BLOCKED',result['summary'])
        self.assertFalse(self.tools)

    def test_passed_checks_allow_review(self):
        import acceptance
        suite,files=acceptance.configuration({'tests':[dict(call='calc.add',args=[2,3],expected=5)]},['calc.py'])
        (self.workspace/'calc.py').write_text('def add(a,b):return a+b')
        result=self.exercise('review',gate=1,files=files,suite=suite)
        self.assertTrue(result['ok'],result)
        self.assertEqual(result['runtime'],dict(count=1,failures=[]))
        self.assertIn('read',self.tools)

    def test_edits_during_review_invalidate_evidence(self):
        import acceptance
        suite,files=acceptance.configuration({'tests':[dict(call='calc.add',args=[2,3],expected=5)]},['calc.py'])
        target=self.workspace/'calc.py'
        target.write_text('def add(a,b):return a+b')
        def changed(*args):
            target.write_text('def add(a,b):return 0')
            return dict(choices=[dict(message=dict(role='assistant',content='DESK_PASS'))])
        t=job(role='review',gate=1,files=files,suite=suite,directory=str(self.workspace),model='desk-local/small')
        with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_completion',side_effect=changed):
            result=engine.run(t,lambda *a:None,lambda:False)
        self.assertFalse(result['ok'])
        self.assertIn('changed during inspection',result['error'])

    def test_writer(self):
        result=self.exercise('build','sample.txt')
        self.assertTrue(result['ok'],result)
        self.assertEqual((self.workspace/'sample.txt').read_text(),'hello')
        self.assertLessEqual(self.tools,{'read','grep','glob','edit','write'})
        self.assertIn('tool',[kind for kind,detail in self.events])

    def test_cancel_running_lane(self):
        import socket,threading
        left,right=socket.socketpair()
        self.addCleanup(left.close)
        self.addCleanup(right.close)
        cancel=threading.Event()
        def wait(mid,payload,transport):
            transport['socket']=left
            cancel.set()
            return left.recv(1)
        with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_completion',side_effect=wait):
            result=engine.run(job(directory=str(self.workspace)),lambda *a:None,cancel.is_set)
        right.settimeout(2)
        self.assertFalse(result['ok'])
        self.assertEqual(result['error'],'Cancelled.')
        self.assertEqual(right.recv(1),b'')

    def test_unauthorized_tool(self):
        result=self.exercise('review','sample.txt')
        self.assertFalse(result['ok'])
        self.assertFalse((self.workspace/'sample.txt').exists())

    def test_protected_config(self):
        for name in ['opencode.json','project/OpenCode.jsonc','.opencode/agent.md']:
            result=self.exercise('build',name)
            self.assertFalse(result['ok'])
        self.assertEqual((self.workspace/'opencode.json').read_text(),'{"model":"nonexistent/invalid"}')
        self.assertFalse((self.workspace/'project/OpenCode.jsonc').exists())
        self.assertFalse((self.workspace/'.opencode/agent.md').exists())

    def test_first_provider_rejection_can_switch(self):
        models=[]
        def answer(mid,payload,transport):
            models.append(mid)
            if len(models)==1:
                raise engine._ProviderFailure(500)
            return dict(choices=[dict(message=dict(role='assistant',content='Finished'))])
        t=job(role='plan',directory=str(self.workspace),model='delegate',preferred='desk-local/small',prompt='[[DESK_AUTOMATIC_MODELS]]')
        with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_completion',side_effect=answer):
            result=engine.run(t,lambda *a:self.events.append(a),lambda:False)
        self.assertTrue(result['ok'],result)
        self.assertEqual(models,['desk-local/small','desk-windows/big'])
        self.assertNotIn('desk-local/small',result['offered'])
        self.assertTrue(any(k=='decision' and '500' in msg for k,msg in self.events))

    def test_no_fallback_after_writing(self):
        models=[]
        def answer(mid,payload,transport):
            models.append(mid)
            if len(models)>1:
                raise engine._ProviderFailure(500)
            tool=dict(id='req1',type='function',function=dict(name='write',arguments=dict(path='one.txt',content='once')))
            return dict(choices=[dict(message=dict(role='assistant',tool_calls=[tool]))])
        t=job(role='build',directory=str(self.workspace))
        with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_completion',side_effect=answer):
            result=engine.run(t,lambda *a:None,lambda:False)
        self.assertFalse(result['ok'])
        self.assertEqual((self.workspace/'one.txt').read_text(),'once')
        self.assertEqual(models,['desk-windows/big','desk-windows/big'])

    def test_link_outside(self):
        (self.workspace/'linked').symlink_to(self.workspace.parent)
        result=self.exercise('build','linked/attempt.txt')
        self.assertFalse(result['ok'])
        self.assertFalse((self.workspace.parent/'attempt.txt').exists())

if __name__=='__main__':
    unittest.main()
