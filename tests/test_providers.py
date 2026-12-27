"""No outside inference. Use a synthetic provider and disposable OpenCode store."""
import inspect
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine, provider_runtime, routing, tracks
from test_tracks import plan, lane


def approval(directory,scope='all',model='fixture/demo'):
    return dict(model=model,scope=scope,approved=True,directory=str(directory),machine='local')


class Policies(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        mock=patch.object(tracks,'ROOT',self.root/'state')
        mock.start()
        self.addCleanup(mock.stop)
        self.stop=threading.Event()

    def create(self,**kw):
        args=dict(action='create',title='Example',goal='Do work',machine='local',directory=str(self.root),
                  model='auto',start=True,review=True,budget=5)
        return tracks.run(dict(args,**kw))

    def finish(self,task,summary,**kw):
        tracks.finish(task,dict(ok=True,summary=summary,**kw),self.stop)

    def test_explicit_approval_bound_to_device_and_folder(self):
        for bad in [dict(approved=False),dict(approved=1),dict(machine='mac'),dict(scope='other'),
                    dict(directory='/other'),dict(model='--flag/model'),dict(model='desk-local/model')]:
            self.assertIn('error',self.create(provider=dict(approval(self.root),**bad)))
        self.assertIn('error',self.create(model='fixture/demo'))
        self.assertFalse(tracks.run({})['projects'])

    def test_local_planner_cannot_enable_provider(self):
        self.create(model='delegate')
        task=tracks.claim()
        self.finish(task,plan(lane(model='fixture/demo',provider=approval(self.root))),offered=['fixture/demo'])
        self.assertFalse(any(t['policy'] or t['hosted'] for t in tracks.run({})['tasks']))

    def test_reviewer_only_including_repairs(self):
        self.create(provider=approval(self.root,'review'))
        planner=tracks.claim()
        self.assertFalse(routing.external(planner))
        self.finish(planner,plan(lane(files=['file.txt'],model='fixture/other')))
        builder=tracks.claim()
        self.assertEqual(builder['model'],'auto')
        self.finish(builder,'Saved')
        reviewer=tracks.claim()
        self.assertTrue(routing.external(reviewer))
        self.assertEqual(reviewer['model'],'fixture/demo')
        self.finish(reviewer,'DESK_BLOCKED',checks={'file.txt':'missing'})
        repair=tracks.claim()
        self.assertFalse(routing.external(repair))
        self.finish(repair,'Fixed')
        recheck=tracks.claim()
        self.assertTrue(routing.external(recheck))
        self.finish(recheck,'DESK_PASS',checks={'file.txt':''},reads=['file.txt'])
        self.assertEqual('done',tracks.run({})['projects'][0]['status'])

    def test_planner_only(self):
        self.create(provider=approval(self.root,'plan'))
        task=tracks.claim()
        self.assertTrue(routing.external(task))
        self.finish(task,plan(lane(model='fixture/other')))
        self.assertEqual([t['hosted'] for t in tracks.run({})['tasks']],[True,False,False])

    def test_worker_only(self):
        self.create(provider=approval(self.root,'work'))
        self.finish(tracks.claim(),plan(lane(model='fixture/other')))
        self.assertEqual([t['hosted'] for t in tracks.run({})['tasks']],[False,True,False])

    def test_scope_survives_queue_and_retry(self):
        result=self.create(provider=approval(self.root))
        first=tracks.claim()
        self.finish(first,plan(lane(files=['file.txt'],model='fixture/other')))
        child=tracks.claim()
        self.assertTrue(routing.external(child))
        self.assertEqual(child['model'],'fixture/demo')
        tracks.finish(child,dict(error='failed'),self.stop)
        retry=dict(action='retry',task=child['id'])
        self.assertIn('error',tracks.run(retry))
        self.assertNotIn('error',tracks.run(dict(retry,confirmPolicy=child['policy'])))
        self.assertTrue(routing.external(tracks.claim()))
        other=dict(action='add',project=result['project'],role='docs',title='Separate agent',prompt='Write')
        self.assertFalse(tracks.run(other)['tasks'][-1]['hosted'])
        self.assertTrue(tracks.run(dict(other,provider=approval(self.root)))['tasks'][-1]['hosted'])

    def test_no_paid_fallback_or_unapproved_dispatch(self):
        self.create(provider=approval(self.root))
        task=tracks.claim()
        with patch.object(engine,'recommend') as local,patch.object(engine,'_exchange',side_effect=engine._InitialRejection(503)) as send:
            for variant in [dict(task,policy=''),dict(task,model='fixture/other'),dict(task,machine='mac'),task]:
                result=engine.run(variant,lambda *a:None,lambda:False)
                self.assertFalse(result['ok'])
            send.assert_called_once()
            local.assert_not_called()

    def test_standalone_task_and_follow_up(self):
        self.create(autoplan=False,review=False,role='build',provider=approval(self.root))
        task=tracks.claim()
        self.finish(task,'Done\nDESK_FOLLOWUP\n'+plan(lane('docs',model='fixture/other')))
        self.assertEqual(tracks.claim()['model'],'fixture/demo')

    def test_disconnected_model_stops_before_prompt(self):
        self.create(provider=approval(self.root))
        with patch.object(provider_runtime,'client',return_value='fixture'),patch.object(provider_runtime.subprocess,'run') as check:
            check.return_value.returncode=0
            check.return_value.stdout=b'fixture/another\n'
            self.assertNotIn('fixture/demo',provider_runtime.catalog_for_agents()['models'])
            self.assertEqual(check.call_args.args[0][1:],['models','--standalone'])


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.calls.append(body['model'])
        answer=dict(role='assistant',content=getattr(self.server,'message','Verified\nDESK_PASS'))
        end='stop'
        if len(self.server.calls)==1 and self.server.tool:
            tool,args=self.server.tool
            call=dict(id='call_one',type='function',function=dict(name=tool,arguments=json.dumps(args)))
            answer=dict(role='assistant',tool_calls=[call])
            end='tool_calls'
        self.send_response(200)
        if body.get('stream'):
            for call in answer.get('tool_calls',[]):call['index']=0
            self.send_header('Content-Type','text/event-stream')
            data=''.join('data: '+json.dumps(dict(id='test',object='chat.completion.chunk',model='demo',
                choices=[dict(index=0,delta=msg,finish_reason=finish)]))+'\n\n'
                for msg,finish in [(answer,None),({},end)])+'data: [DONE]\n\n'
        else:
            self.send_header('Content-Type','application/json')
            data=json.dumps(dict(choices=[dict(message=answer,finish_reason=end)]))
        self.end_headers()
        self.wfile.write(data.encode())


@unittest.skipUnless(Path('/Applications/OpenCode.app/Contents/Resources/opencode-cli').is_file(),'Needs OpenCode 2')
class Native(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.project=self.root/'Demo'
        self.project.mkdir()
        self.server=HTTPServer(('127.0.0.1',0),Endpoint)
        self.server.calls=[]
        self.server.tool=None
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def run_task(self,role='build',tool=None,queued=None,**extra):
        self.server.tool=tool
        # Inject a test-only provider into the serialized worker, never into the installed app.
        source=inspect.getsource(provider_runtime)
        source+="""
original_env=agent_env
def agent_env(temp, config):
    assert 'providers' not in config and config['enabled_providers']==['fixture']
    config['providers']={'fixture':dict(package='@opencode/ai/providers/openai-compatible',
        settings=dict(baseURL='http://127.0.0.1:%d/v1',apiKey='unused'),
        models={'demo':dict(name='demo',limit=dict(context=16384,output=4096),capabilities=dict(tools=True))})}
    return original_env(temp,config)
""" % self.server.server_port
        getsource=inspect.getsource
        policy=routing.authorize(dict(provider=approval(self.project)),('local',str(self.project),'auto',''))
        task=dict(id=1,machine='local',directory=str(self.project),model='fixture/demo',policy=policy,role=role,prompt='Inspect project',**extra)
        self.events=[]
        with patch.object(engine.inspect,'getsource',side_effect=lambda obj:source if obj is provider_runtime else getsource(obj)),patch.dict(
                os.environ,HOME=str(self.root),XDG_DATA_HOME=str(self.root/'data'),XDG_STATE_HOME=str(self.root/'state'),
                XDG_CACHE_HOME=str(self.root/'cache'),PATH=os.environ['PATH'],clear=True):
            if queued is not None:
                return tracks.work(queued,threading.Event(),engine.run)
            return engine.run(task,lambda *a:self.events.append(a),lambda:False)

    def test_end_to_end_automated_workflow(self):
        with patch.object(tracks,'ROOT',self.root/'queue'):
            result=tracks.run(dict(action='create',machine='local',directory=str(self.project),
                title='Demo',goal='Create out.txt and verify',provider=approval(self.project),
                autoplan=True,review=True,start=True,budget=3,required=['out.txt']))
            self.assertNotIn('error',result)
            for role,message,tool in [
                ('plan',plan(lane(files=['out.txt'],model='other/unsafe')),None),
                ('build','Saved',('write',dict(path='out.txt',content='ok'))),
                ('review','Verified\nDESK_PASS',('read',dict(path='out.txt')))]:
                task=tracks.claim()
                self.assertEqual(task['role'],role)
                self.server.calls.clear()
                self.server.message=message
                self.run_task(queued=task,tool=tool)
                self.assertEqual(set(self.server.calls),{'demo'})
                state=tracks.run({})
                actual=next(t for t in state['tasks'] if t['id']==task['id'])
                self.assertEqual(actual['status'],'done',actual.get('error'))
                self.assertEqual(actual['selected'],'fixture/demo')
            self.assertEqual(state['projects'][0]['status'],'done')
            self.assertEqual((self.project/'out.txt').read_text(),'ok')

    def test_scoped_write(self):
        result=self.run_task(tool=('write',dict(path='out.txt',content='ok')),files=['out.txt'])
        self.assertTrue(result['ok'],(result,self.events))
        self.assertEqual((self.project/'out.txt').read_text(),'ok')
        self.assertEqual(set(self.server.calls),{'demo'})

    def test_outside_scope(self):
        result=self.run_task(tool=('write',dict(path='wrong.txt',content='bad')),files=['out.txt'])
        self.assertTrue(self.server.calls)
        self.assertFalse((self.project/'wrong.txt').exists(),(result,self.events))
        self.assertFalse(result['ok'],(result,self.events))

    def test_review_read_evidence(self):
        (self.project/'out.txt').write_text('ok')
        result=self.run_task('review',('read',dict(path='out.txt')),files=['out.txt'],gate=1)
        self.assertTrue(result['ok'],(result,self.events))
        self.assertEqual(result['reads'],['out.txt'])

    def test_read_only(self):
        self.run_task('research',('write',dict(path='bad.txt',content='bad')))
        self.assertTrue(self.server.calls)
        self.assertFalse((self.project/'bad.txt').exists())
