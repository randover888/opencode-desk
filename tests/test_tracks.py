"""Local queue integration tests use isolated databases and disposable mock agents."""
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parent.parent/'src'
sys.path.insert(0,str(SRC))
import tracks

def plan(*lanes):
    return json.dumps({'decision':'Separate work and verification.','lanes':list(lanes)})

def lane(role='build',deps=None,**kw):
    return dict(role=role,title=role.capitalize(),prompt='Write '+role,depends=deps or [],**kw)

class Tracks(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = patch.object(tracks,'ROOT',Path(d.name))
        root.start()
        self.addCleanup(root.stop)
        self.stop = threading.Event()

    def api(self,action='list',**params):
        result = tracks.run(dict(action=action,**params))
        self.assertNotIn('error',result)
        return result

    def create(self,**kwargs):
        p = dict(goal='Goal',title='Project',machine='local',directory='/Users/test/Workspace')
        return self.api('create',**dict(p,**kwargs))['project']

    def add(self,project,**kwargs):
        return self.api('add',project=project,**dict(dict(title='Task',prompt='Task description'),**kwargs))['task']

    def poll(self,predicate):
        until = time.monotonic()+6
        while time.monotonic()<until:
            state = self.api()
            if predicate(state):
                return state
            time.sleep(.04)
        self.fail('Timed out: '+repr(state))

    def gated(self,budget=5,required=None):
        self.create(start=True,budget=budget,review=True,required=required or [])
        root=tracks.claim()
        self.assertEqual(root['preferred'],'')  # No pinned lead in automatic mode
        self.assertIn('Use 2 to 3 lanes',tracks.prompt(root))
        proposal=plan(lane(files=['solution.py']),lane(files=['cases.json']),lane('review'))
        tracks.finish(root,dict(ok=True,summary=proposal),self.stop)
        a,b=tracks.claim(),tracks.claim()
        self.assertIsNotNone(b)
        self.assertIsNone(tracks.claim())
        for t in (a,b):
            tracks.finish(t,dict(ok=True,summary='Created.'),self.stop)
        return tracks.claim()

    def test_repair_rechecks_and_stops(self):
        review=self.gated(required=['cases.json'])
        checks={'solution.py':'','cases.json':'missing'}
        tracks.finish(review,dict(ok=True,summary='DESK_PASS',checks=checks),self.stop)
        fix=tracks.claim()
        self.assertEqual(fix['gate'],-1)
        self.assertEqual(fix['preferred'],'')
        self.assertIsNone(tracks.claim())
        tracks.finish(fix,dict(ok=True,summary='Fixed'),self.stop)
        verify=tracks.claim()
        self.assertEqual(verify['gate'],2)
        tracks.finish(verify,dict(ok=True,summary='DESK_BLOCKED',checks=checks),self.stop)
        s=self.api()
        self.assertEqual(s['projects'][0]['used'],5)
        self.assertEqual(s['projects'][0]['status'],'blocked')
        self.assertIsNone(tracks.claim())

    def test_review_can_request_semantic_repair(self):
        review=self.gated()
        checks={x:'' for x in review['files']}
        tracks.finish(review,dict(ok=True,summary='Wrong totals.\nDESK_BLOCKED',checks=checks),self.stop)
        fix=tracks.claim()
        self.assertIn('Wrong totals',tracks.prompt(fix))
        tracks.finish(fix,dict(ok=True,summary='Fixed'),self.stop)
        verify=tracks.claim()
        tracks.finish(verify,dict(ok=True,summary='Verified.\nDESK_PASS',checks=checks,reads=list(checks)),self.stop)
        self.assertEqual(self.api()['projects'][0]['status'],'done')

    def test_insufficient_budget_and_false_pass(self):
        t=self.gated(3)
        for summary in ['Looks good','DESK_BLOCKED','DESK_PASS','DESK_BLOCKED\nDESK_PASS']:
            tracks.finish(t,dict(ok=True,summary=summary,checks={x:'' for x in t['files']}),self.stop)
            self.assertEqual(self.api()['projects'][0]['status'],'blocked')
            self.api('retry',task=t['id'])
            t=tracks.claim()

    def test_verdict_format(self):
        self.assertEqual(tracks.review_verdict('**Decision:** DESK_PASS because both files are valid.'),'DESK_PASS')
        self.assertEqual(tracks.review_verdict('### Final verdict: **DESK_BLOCKED**'),'DESK_BLOCKED')
        for s in ['Do not use DESK_PASS','DESK_BLOCKED\nDESK_PASS','DESK_PASS if correct','']:
            self.assertIsNone(tracks.review_verdict(s))

    def test_output_restrictions(self):
        for raw in ['../output','C:/temp','tmp//file','/innocent','.ssh/test','app/.env','CON','a.pem','dir/../file']:
            with self.assertRaises(ValueError):
                tracks.outputs([raw])
        base=dict(machine='windows',directory='C:/Work',role='build',files='["A/file.py"]')
        for names in [[],['a/File.py'],['A']]:
            self.assertTrue(tracks.conflict(base,dict(base,files=json.dumps(names))))
        self.assertFalse(tracks.conflict(base,dict(base,files='["a/other.py"]')))

    def test_require_independent_review(self):
        p=self.create(start=True,review=True,model='delegate',budget=2)
        def planner(t,emit,cancel):
            return dict(ok=True,summary=plan(lane(model='desk-local/first')),offered=['desk-local/first','desk-windows/second'])
        tracks.work(tracks.claim(),self.stop,planner)
        s=self.api('detail',project=p)
        a,b,c=s['tasks']
        self.assertEqual(c['role'],'review')
        self.assertEqual(c['preferred'],'desk-windows/second')
        self.assertEqual(c['depends'],[a['id'],b['id']])
        self.assertEqual(s['projects'][0]['used'],2)

    def test_user_launch_and_project_pause_survive_global_resume(self):
        one = self.create()
        two = self.create(start=True)
        self.api('pauseAll')
        self.assertIsNone(tracks.claim())
        self.api('resumeAll')
        t = tracks.claim()
        self.assertEqual(t['project'],two)
        self.assertIsNone(tracks.claim())
        self.api('resume',project=one)
        self.assertEqual(tracks.claim()['project'],one)
        self.api('pause',project=one)
        self.assertEqual(self.api()['tasks'][0]['status'],'running')

    def test_budget_scope_decisions_and_dependency_context(self):
        p = self.create(start=True,budget=3,skill='unit-testing')
        self.api('decision',project=p,detail='Keep changes offline')
        def planner(t,emit,cancel):
            self.assertIn('Keep changes offline',t['prompt'])
            self.assertIn('Use 1 to 3 lanes',t['prompt'])
            emit('reasoning','Private reasoning')
            emit('model','desk-local/fixture')
            emit('session','ses_test')
            emit('decision','Fixture fits available memory')
            return dict(ok=True,summary=plan(lane(machine='windows',directory='/bad',model='bad'),lane('test',[1])))
        tracks.work(tracks.claim(),self.stop,planner)
        s = self.api('detail',project=p)
        self.assertNotIn('Private reasoning',str(s))
        self.assertIn('Fixture fits available memory',str(s))
        self.assertIn('Separate work and verification',str(s))
        a,b,c = s['tasks']
        self.assertEqual(a['session'],'ses_test')
        self.assertEqual(a['selected'],'desk-local/fixture')
        self.assertEqual(b['depends'],[a['id']])
        self.assertEqual(c['depends'],[a['id'],b['id']])
        for key in ['machine','directory','model','skill']:
            self.assertEqual(a[key],b[key])
        followup = 'Built successfully.\nDESK_FOLLOWUP\n'+plan(lane('review'))
        tracks.finish(tracks.claim(),dict(ok=True,summary=followup),self.stop)
        t = tracks.claim()
        self.assertEqual(t['role'],'test')
        self.assertIn('Built successfully',tracks.prompt(t))
        self.assertIn('Perform only your assigned lane',tracks.prompt(t))
        tracks.finish(t,dict(ok=True,summary=followup),self.stop)
        r = tracks.claim()
        self.assertEqual(r['role'],'review')
        self.assertNotIn('DESK_FOLLOWUP',tracks.prompt(r))
        tracks.finish(r,dict(ok=True,summary=followup),self.stop)
        s = self.api()
        self.assertEqual(len(s['tasks']),4)
        self.assertEqual(s['projects'][0]['used'],3)
        self.assertEqual(s['projects'][0]['status'],'done')
        self.assertIsNone(tracks.claim())

    def test_direct_lane_input_limits(self):
        p = self.create(start=True,autoplan=False,role='review',title='A'*200,goal='B'*16000)
        task = tracks.claim()
        self.assertEqual(task['project'],p)
        self.assertEqual(len(task['prompt']),16000)

    def test_direct_agent_and_full_decision_log(self):
        p = self.create(start=True,autoplan=False,role='research')
        self.api('decision',project=p,detail='User decision')
        task = tracks.claim()
        self.assertEqual(task['role'],'research')
        def runner(t,emit,cancelled):
            for i in range(110):
                emit('status',str(i))
            return dict(ok=True,summary='Decision: Keep sample small because time is limited.')
        tracks.work(task,self.stop,runner)
        s = self.api('detail',project=p)
        self.assertEqual(len(s['events']),100)
        self.assertEqual([entry['detail'] for entry in s['decisions']],
                         ['Keep sample small because time is limited.','User decision'])

    def test_delegate_validates_menu_at_every_generation(self):
        lead = 'desk-windows/qwen3.5:4b'
        prefer = 'desk-local/test'
        p = self.create(model='delegate',lead=lead,start=True)
        root = tracks.claim()
        self.assertEqual(root['preferred'],lead)
        self.assertIn('[[DESK_AUTOMATIC_MODELS]]',tracks.prompt(root))
        s = plan(lane(model=prefer,reason='Small model fits.'),
                 lane('review',[1],model='desk-windows/unlisted'),lane('docs'))
        tracks.finish(root,dict(ok=True,summary=s,offered=[prefer]),self.stop)
        state = self.api('detail',project=p)
        self.assertEqual(state['projects'][0]['lead'],lead)
        self.assertEqual([t['preferred'] for t in state['tasks']],[lead,prefer,'',''])
        self.assertIn('Small model fits.',str(state['decisions']))
        self.assertIn('unavailable or ineligible',str(state['decisions']))
        self.assertIn('supplied no model ID',str(state['decisions']))
        child = tracks.claim()
        self.assertEqual(child['model'],'delegate')
        self.assertEqual(child['preferred'],prefer)
        self.assertIn('[[DESK_AUTOMATIC_MODELS]]',tracks.prompt(child))
        follow = 'Built.\nDESK_FOLLOWUP\n'+plan(lane('test',model=lead))
        tracks.finish(child,dict(ok=True,summary=follow,offered=[lead]),self.stop)
        grandchild = self.api()['tasks'][-1]
        self.assertEqual(grandchild['preferred'],lead)
        self.assertEqual(grandchild['model'],'delegate')
        self.assertEqual(grandchild['depends'],[child['id']])

    def test_no_preference_without_delegate_and_offer(self):
        for model in ['auto','desk-local/fixed','delegate']:
            p = self.create(model=model,start=True)
            task = tracks.claim()
            response = dict(ok=True,summary=plan(lane(model='desk-local/choice')))
            if model!='delegate':
                response.update(offered=['desk-local/choice'])
                self.assertNotIn('[[DESK_AUTOMATIC_MODELS]]',tracks.prompt(task))
            tracks.finish(task,response,self.stop)
            child = tracks.claim()
            self.assertEqual(child['model'],model)
            self.assertEqual(child['preferred'],'')
            tracks.finish(child,dict(ok=True,summary='Done'),self.stop)

    def test_preserves_older_queue_and_history(self):
        path = tracks.ROOT/'tracks.sqlite3'
        db = sqlite3.connect(path)
        db.executescript(tracks.SCHEMA + """
            INSERT INTO projects(id,title,goal,paused) VALUES(5,'Existing','Goal',0);
            INSERT INTO tasks(id,project,depends,status,summary) VALUES(7,5,'[]','done','Saved');
            INSERT INTO events(project,task,kind,detail) VALUES(5,7,'decision','Old choice');
            PRAGMA user_version=1;
        """)
        db.close()
        for _ in range(2):
            snapshot = self.api('detail',project=5)
            self.assertEqual(snapshot['projects'][0]['lead'],'auto')
            self.assertEqual(snapshot['tasks'][0]['preferred'],'')
            self.assertFalse(snapshot['tasks'][0]['policy'])
            self.assertFalse(snapshot['tasks'][0]['hosted'])
            self.assertEqual(snapshot['tasks'][0]['summary'],'Saved')
            self.assertEqual(snapshot['decisions'][0]['detail'],'Old choice')

    def test_complete_lanes_with_missing_outer_brace(self):
        full = plan(lane(),lane('review',[1]))
        self.assertEqual(tracks.proposal(full,2),tracks.proposal(full[:-1],2))
        with self.assertRaises(ValueError):
            tracks.proposal(full[:-2],2)

    def test_invalid_plans_are_atomic(self):
        p = self.create(start=True,budget=2)
        for value in ['not json',plan(lane(),lane('test',[2])),plan(lane(),lane('invalid')),
                      plan(lane(),lane(),lane()),plan(lane('plan')),plan(lane('test',[True]))]:
            t = tracks.claim()
            tracks.finish(t,dict(ok=True,summary=value),self.stop)
            s = self.api()
            self.assertEqual(len(s['tasks']),1)
            self.assertEqual(s['projects'][0]['used'],0)
            self.assertEqual(s['tasks'][0]['status'],'failed')
            self.api('retry',task=t['id'])
        self.api('cancel',task=t['id'])
        key = self.add(p)
        self.assertEqual(tracks.claim()['id'],key)

    def test_claims_are_exclusive_and_recoverable(self):
        p = self.create(start=True,autoplan=False)
        a = self.add(p)
        b = self.add(p,depends=[a])
        c = self.add(p,depends=[b])
        task = tracks.claim()
        self.assertIsNone(tracks.claim())
        tracks.recover()
        self.assertEqual([x['status'] for x in self.api()['tasks']],['interrupted','blocked','blocked'])
        self.api('retry',task=a)
        retry = tracks.claim()
        tracks.finish(task,dict(ok=True,summary='stale result'),self.stop)
        self.assertEqual(self.api()['tasks'][0]['status'],'running')
        self.assertEqual(retry['attempt'],2)
        tracks.finish(retry,dict(ok=True,summary='new result'),self.stop)
        self.api('cancel',task=b)
        self.assertEqual(self.api()['tasks'][2]['status'],'blocked')
        self.api('retry',task=b)
        tracks.finish(tracks.claim(),dict(ok=True,summary='done'),self.stop)
        self.assertEqual(tracks.claim()['id'],c)

    def test_parallel_readers_exclude_overlapping_writers(self):
        p = self.create(start=True,autoplan=False)
        r = self.add(p,role='review')
        w = self.add(p,directory='/Users/test/workspace/src')
        s = self.add(p,role='research')
        d = self.add(p,machine='windows',directory=r'C:\Users\test\Project')
        a = self.add(p,machine='mac')
        live = [tracks.claim() for _ in range(3)]
        self.assertEqual([t['id'] for t in live],[r,s,d])
        self.assertIsNone(tracks.claim())
        tracks.finish(live[0],dict(ok=True),self.stop)
        self.assertEqual(tracks.claim()['id'],a)
        tracks.finish(live[1],dict(ok=True),self.stop)
        self.assertEqual(tracks.claim()['id'],w)

    def test_scoping(self):
        p,q = self.create(),self.create()
        k = self.add(p)
        for config in [dict(directory='/Users/test/../foo'),dict(directory='/'),dict(directory='.'),dict(machine='windows'),
                       dict(directory='C:/folder%PATH%',machine='windows'),dict(depends=[k])]:
            result = tracks.run(dict(action='add',title='Test',prompt='test',project=q,**config))
            self.assertIn('error',result)
        self.assertEqual(len(self.api()['tasks']),3)

    def test_running_cancel_stops_followups(self):
        p = self.create(start=True)
        def runner(task,emit,cancel):
            self.api('cancel',task=task['id'])
            self.assertTrue(cancel())
            return dict(ok=True,summary=plan(lane()))
        tracks.work(tracks.claim(),self.stop,runner)
        s = self.api('detail',project=p)
        self.assertEqual(len(s['tasks']),1)
        self.assertEqual(s['tasks'][0]['status'],'cancelled')

    def test_native_pipe_lifetime_and_scheduler_handoff(self):
        # The subprocess uses the same stdin contract as the Mac app. No model runs.
        program = """
import sys,time,types,pathlib
sys.path.insert(0,sys.argv[1])
import tracks
tracks.ROOT=pathlib.Path(sys.argv[2])
def run(task,emit,cancelled):
    while not cancelled():
        time.sleep(.05)
    return {'ok':False}
sys.modules['engine']=types.SimpleNamespace(run=run)
tracks.serve()
"""
        p = self.create(start=True,autoplan=False)
        self.add(p)
        self.add(p,directory='/Users/test/Other')
        self.add(p,machine='mac')
        def start():
            proc = subprocess.Popen([sys.executable,'-B','-c',program,str(SRC),str(tracks.ROOT)],stdin=subprocess.PIPE)
            def shutdown():
                proc.stdin.close()
                proc.wait(timeout=6)
            self.addCleanup(shutdown)
            return proc
        a = start()
        self.poll(lambda s:s['online'] and all(x['status']=='running' for x in s['tasks']))
        b = start()
        time.sleep(.6)
        self.assertIsNone(b.poll())
        self.assertTrue(all(x['status']=='running' for x in self.api()['tasks']))
        a.stdin.close()
        self.assertEqual(a.wait(timeout=6),0)
        self.poll(lambda s:s['online'] and all(x['status']=='interrupted' for x in s['tasks']))
        b.stdin.close()
        self.assertEqual(b.wait(timeout=6),0)
        self.assertFalse(self.api()['online'])

if __name__ == '__main__':
    unittest.main()
