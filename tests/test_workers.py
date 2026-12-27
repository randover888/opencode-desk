"""Mac pairing, trusted transport and launch regression tests without any other computers."""
from pathlib import Path
import sys, json, unittest, tempfile, base64, hashlib, subprocess
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'src'))
import workers,bridge,station
originalRun=subprocess.run
class Pairing(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir=Path(temp.name)/'Desk space'
        self.peer=dict(ID='mac-id',HostName='Office Mac',TailscaleIPs=['100.99.3.2'],OS='macOS',UserID=1,Online=True)
        self.tail=dict(Self=dict(UserID=1),Peer={'abc':self.peer})
        key=b'synthetic ed25519 fixture'
        self.request=dict(address='desk@100.99.3.2',fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(key).digest()).decode().rstrip('='))
        cert=b'[100.99.3.2]:22 ssh-ed25519 '+base64.b64encode(key)
        result=subprocess.CompletedProcess([],0,cert)
        for m in [patch.object(workers,'ROOT',self.dir),patch.object(workers,'_state',return_value=self.tail),patch.object(workers,'_probe',return_value='2.5.1'),patch.object(workers.sp,'run',return_value=result)]:
            m.start()
            self.addCleanup(m.stop)
    def test_reject_wrong_account_and_unverified(self):
        for key,value in [('OS','windows'),('UserID',5),('Online',False)]:
            with patch.dict(self.peer,{key:value}),self.assertRaises(RuntimeError):workers.pair(self.request)
        with self.assertRaises(RuntimeError):workers.pair(dict(self.request,fingerprint='SHA256:'+'a'*43))
        with self.assertRaises(RuntimeError):workers.pair(dict(self.request,address='desk@192.168.1.2'))
        self.assertIsNone(workers.config())
    def test_windows_pairing(self):
        with patch.dict(self.peer,OS='windows'):
            self.assertTrue(workers.pair(dict(self.request,target='windows'))['online'])
            self.assertIsNone(workers.config('mac'))
            self.assertTrue(workers.config('windows'))

    def test_changed_device_at_same_address(self):
        self.assertTrue(workers.pair(self.request)['online'])
        self.peer['ID']='different-Mac'
        with self.assertRaises(RuntimeError):workers.ssh('mac')
    def test_stable_transport(self):
        self.assertTrue(workers.pair(self.request)['paired'])
        args=workers.ssh('mac')
        self.assertEqual(args[-1],'100.99.3.2')
        self.assertIn('StrictHostKeyChecking=yes',args)
        self.assertIn('ClearAllForwardings=yes',args)
        # Ask ssh itself to parse the config. -G only prints settings.
        result=originalRun([*args[:-1],'-G',args[-1]],capture_output=True,text=True,check=True).stdout
        self.assertIn('port 22',result)
        self.assertIn('user desk',result)
        self.assertIn(str(self.dir/'mac.host'),result)
        cmd,cwd=bridge.command('mac',{'gen':'2','directory':'/Users/desk/Test & More','id':'ses_1'},False)
        self.assertTrue(cmd[-1].endswith("--session ses_1 '/Users/desk/Test & More'"))
    def test_many_macs(self):
        import engine, tracks, routing, editor
        first=workers.pair(self.request)
        self.assertEqual(first['machine'],'mac')
        original=(self.dir/'mac.json').read_bytes()
        ids=['mac']
        for i in range(3,9):
            ip='100.99.3.'+str(i)
            self.tail['Peer'][ip]=dict(self.peer,ID='node-'+str(i),TailscaleIPs=[ip])
            q=dict(self.request,address='desk@'+ip)
            m=workers.pair(q)['machine']
            self.assertNotIn(m,ids)
            ids.append(m)
            self.assertEqual(workers.pair(q)['machine'],m)
            cmd,_=bridge.command(m,dict(gen='2',directory='/Users/desk/Test',id='ses_1'),False)
            self.assertEqual(cmd[-2],ip)
            self.assertIn('caffeinate',cmd[-1])
            self.assertIn(m+'.host',' '.join(cmd))
            self.assertEqual(tracks.location(m,'/Users/desk/Test')[0],m)
            mid='desk-'+m+'/model:1'
            self.assertTrue(routing.local_id(mid))
            self.assertEqual(engine.device(mid),m)
            self.assertIsNot(engine._slots[m],engine._slots['mac'])
            with patch.object(workers,'execute',return_value={}) as call:
                editor.run(dict(machine=m))
                self.assertEqual(call.call_args.args[0],m)
        self.assertEqual(original,(self.dir/'mac.json').read_bytes())
        self.assertEqual(set(workers.roster()['devices']),set(ids))
        self.peer['Online']=False
        status=workers.status()['devices']
        self.assertFalse(status['mac']['online'])
        self.assertTrue(all(status[m]['online'] for m in ids[1:]))
        self.peer['Online']=True
        self.assertTrue(workers.status('mac')['online'])
        with self.assertRaises(RuntimeError):
            workers.pair(dict(q,address='other@'+ip))
        self.tail['Peer'][ip]['ID']='replacement'
        with self.assertRaises(RuntimeError):workers.pair(q)
        with self.assertRaises(RuntimeError):workers.ssh(m)
        for bad in ('mac-../windows','mac-*','mac-123','mac-0123456789abcdef/','mac-123456789abcdefg'):
            self.assertFalse(workers.valid(bad))
            self.assertIsNone(workers.config(bad))

    def test_folders(self):
        with patch.object(workers,'execute',return_value={'roots':[]}) as call:
            self.assertEqual(station.folders('mac',''),{'roots':[]})
            self.assertEqual(call.call_args[0][0],'mac')

class MacRuntime(unittest.TestCase):
    def test_mac_version_output(self):
        for line in ('opencode v2.5.1','v2.4.3','2.4.3','OpenCode 2.5.1-beta.1'):
            completed=subprocess.CompletedProcess([],0,('python 3 9\n'+line+'\n').encode())
            with patch.object(workers.sp,'run',return_value=completed):
                self.assertTrue(workers._probe(['ssh','fixture']).startswith('2.'))
        for result in [b'python 3 8\nopencode v2.5.1',b'python 3 10\nv1.4.11',b'python 3 10\n',b'',b'python 3 9\nunsupported']:
            with patch.object(workers.sp,'run',return_value=subprocess.CompletedProcess([],0,result)),self.assertRaises(RuntimeError):
                workers._probe(['ssh','fixture'])

    @unittest.skipUnless(sys.platform=='darwin' and Path(bridge.CLI).is_file(),'Needs the Mac OpenCode client')
    def test_native_probe(self):
        version=workers._probe(['/bin/zsh','-c'])
        self.assertRegex(version,r'^2\.')

    def test_no_chats_on_new_worker(self):
        with tempfile.TemporaryDirectory() as d,patch.object(Path,'home',return_value=Path(d)):
            self.assertEqual(bridge.catalog({}),{'rows':[]})
            self.assertEqual(list(Path(d).iterdir()),[])
