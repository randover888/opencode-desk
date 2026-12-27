"""Offline regression checks. No SSH connections, prompts or settings changes."""
import sys,unittest,json,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'src'))
import bridge,station,computer

class Workstation(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home=Path(d.name).resolve()
        self.lab=self.home/'Example'
        self.lab.mkdir()
        self.model='provider/model'
        for call in [patch.object(Path,'home',return_value=self.home),patch.object(computer,'drives',return_value=[]),patch.object(bridge,'say')]:
            call.start()
            self.addCleanup(call.stop)

    def test_browse(self):
        self.assertFalse(computer.directories(str(self.home))['canOpen'])
        self.assertTrue(computer.directories(str(self.lab))['canOpen'])
        (self.home/'alias').symlink_to(self.lab)
        for path in [self.home/'alias',self.home/'..',self.home.parent]:
            self.assertIn('error',computer.directories(str(path)))

    def test_launch(self):
        q=dict(op='project',machine='local',directory=str(self.lab),model=self.model)
        with patch.object(bridge,'interact') as start,patch.object(bridge,'CLI',sys.executable):
            bridge.main(q)
            start.assert_called_once_with([bridge.CLI,'mini','--standalone','--model',self.model],str(self.lab),q)
            for mid in ['--option/qwen','invalid value','provider/../folder']:
                with self.assertRaises(RuntimeError):bridge.main(dict(q,model=mid))
            self.assertEqual(start.call_count,1)

    def test_windows_paths(self):
        def launch(folder):
            return bridge.command('windows',dict(gen='2',directory=folder,id=''),True)[0]
        with patch('workers.ssh',return_value=['ssh','StrictHostKeyChecking=yes','fixture']):cmd=launch(r'C:\Work Folder')
        self.assertIn('StrictHostKeyChecking=yes',cmd)
        self.assertTrue(cmd[-1].endswith(r'"C:\Work Folder"'))
        for x in ['%PATH%','a & b','a|b','a"b','$(test)']:
            with self.assertRaises(RuntimeError):launch('C:/'+x)

    def test_offline(self):
        with patch('inference.call',side_effect=OSError()),patch('workers.config',return_value=None),patch.object(computer,'hardware',return_value={'chip':'Local'}):
            info=station.overview()
            self.assertEqual(info['local']['chip'],'Local')
            self.assertNotIn('windows',info)
            self.assertEqual(info['routing']['choices'],[])

    def test_local_config(self):
        cfg=bridge.local_config('desk-local/test:4b')
        self.assertEqual(cfg['enabled_providers'],['desk-local'])
        self.assertEqual(cfg['providers']['desk-local']['settings']['baseURL'],'http://127.0.0.1:11434/v1')

    def test_remote_inference_over_verified_ssh(self):
        import engine
        response={'status':200,'data':{'choices':[{'finish_reason':'stop'}]}}
        with patch('workers.execute',return_value=response) as call:
            engine._completion('desk-windows/test',{'model':'test','messages':[{'content':'example'}]})
            self.assertEqual(call.call_args.args[0],'windows')
            compile(call.call_args.args[1],'remote','exec')

    def test_no_cloud_in_ollama(self):
        import inference
        for name in ['example:cloud','example-cloud','example:1b']:
            with patch('inference.call',return_value={'data':{'remote_host':'example.org','capabilities':['tools']}}) as send:
                with self.assertRaises(RuntimeError):inference.complete({'model':name})
                self.assertTrue(all(c.args[0]=='/api/show' for c in send.call_args_list))

if __name__=='__main__':unittest.main()
