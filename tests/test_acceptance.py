import json,sys,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import acceptance,tracks,engine
from test_engine import sample,job

class Execution(unittest.TestCase):
    def test_custom(self):
        cfg,n=acceptance.configuration({'tests':[dict(call='foo.add',args=[1,2],expected=3)]},['foo.py'])
        self.assertEqual(acceptance.run(cfg,{'foo.py':'def add(a,b):return a+b'})['failures'],[])
        for bad in ['return 4','return open("/etc/hosts")','import os','return a+b+missing','while True:pass']:
            self.assertTrue(acceptance.run(cfg,{'foo.py':'def add(a,b):'+bad})['failures'])
    def test_no_fallback(self):
        with patch.object(acceptance.subprocess,'run',side_effect=OSError()):
            with self.assertRaises(RuntimeError):acceptance.run({}, {})
    def test_host_blocks_before_inference(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()/'project'
            root.mkdir()
            (root/'count.py').write_text('def count():return undefined')
            cfg,n=acceptance.configuration({'tests':[dict(call='count.count',args=[],expected=1)]},['count.py'])
            with patch.object(engine.station,'overview',return_value=sample()),patch.object(engine,'_completion') as send:
                t=job(role='review',gate=1,directory=str(root),files=n,suite=cfg)
                r=engine.run(t,lambda *a:None,lambda:False)
                self.assertTrue(r['ok'],r)
                self.assertIn('NameError',r['runtime']['failures'][0])
                send.assert_not_called()
    def test_dependency_sort(self):
        def lane(n,reads=[]):return (n,n,'build',[],'','',[n],reads)
        ls=tracks.order_lanes([lane('c',['b']),lane('b'),lane('a')],{'requires':{'b':['a']}})
        self.assertEqual([(l[0],l[3]) for l in ls],[('a',[]),('b',[1]),('c',[2])])
        with self.assertRaises(ValueError):tracks.order_lanes([lane('x',['y']),lane('y',['x'])],{})
    def test_full_repair(self):
        with tempfile.TemporaryDirectory() as td,patch.object(tracks,'ROOT',Path(td)):
            stop=threading.Event()
            req=dict(action='create',title='test',goal='Demo',machine='local',directory='/Users/test/Project',
                     budget=9,review=True,start=True,suite='fleet')
            self.assertNotIn('error',tracks.run(req))
            lanes=[dict(role='build',prompt='Build',title=f,files=[f]) for f in ('report.py','graph.py','scheduler.py','cases.json')]
            tracks.finish(tracks.claim(),dict(ok=True,summary=json.dumps(dict(lanes=lanes))),stop)
            ts=tracks.run({})['tasks']
            for i in (1,2):self.assertIn(ts[i]['id'],ts[i+1]['depends'])
            for _ in range(4):tracks.finish(tracks.claim(),dict(ok=True,summary='Written'),stop)
            for i in (1,2,3):
                review=tracks.claim()
                self.assertEqual(review['gate'],i)
                tracks.finish(review,dict(ok=True,summary='DESK_PASS',checks=dict.fromkeys(review['files'],''),
                    reads=review['files'],runtime=dict(count=27,failures=['scheduler.py — wrong timeline'])),stop)
                if i<3:
                    fix=tracks.claim()
                    self.assertEqual(fix['files'],['scheduler.py'])
                    self.assertIn('wrong timeline',tracks.prompt(fix))
                    tracks.finish(fix,dict(ok=True,summary='fixed'),stop)
            self.assertIsNone(tracks.claim())
            self.assertEqual(tracks.run({})['projects'][0]['status'],'blocked')
