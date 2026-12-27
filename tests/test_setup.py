import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import onboarding as setup
import pairing
import workers


class Setup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for p in (patch.dict(os.environ, HOME=tmp.name), patch.object(setup, 'ROOT', self.home/'Desk')):
            p.start()
            self.addCleanup(p.stop)
        self.choice = dict(mode='hybrid', account='example/reviewer', local='qwen3:4b')

    def test_hardware(self):
        self.assertEqual([setup.recommend(x) for x in [8,12,16,32]],
                         ['qwen3:1.7b','qwen3:4b','qwen3:8b','qwen3:14b'])

    def test_presets_cannot_authorize_or_store_credentials(self):
        self.assertIsNone(setup.load())
        setup.save(dict(self.choice, approved=True, token='never', directory='ignored'))
        self.assertEqual(setup.load(), self.choice)
        self.assertEqual(json.loads((setup.ROOT/'preset.json').read_text()), self.choice)
        self.assertFalse(setup.save(dict(self.choice, mode='local'))['account'])
        self.assertFalse(setup.save(dict(self.choice, mode='account'))['local'])
        (setup.ROOT/'preset.json').write_text('broken')
        self.assertIsNone(setup.load())

    def test_reject_bad_presets(self):
        for data in [dict(local='cloud:hosted'), dict(local='../../fake'), dict(mode='invalid'),
                     dict(account='desk-local/test'), dict(account='')]:
            with self.assertRaises(RuntimeError):
                setup.save({**self.choice, **data})

    def test_no_account_or_model_prompt_for_local_checks(self):
        with patch.object(setup,'inspect',return_value=dict(client='2.5.1', scheduler=True, online=True,
                models=['qwen3:4b'])), patch.object(setup.provider_runtime,'catalog_for_agents') as catalog, \
                patch.object(setup.workers,'config',return_value=None), patch.object(setup.inference,'complete') as prompt:
            rows = setup.check(dict(self.choice, mode='local'))['checks']
            self.assertTrue(all(r['ok'] for r in rows))
            catalog.assert_not_called()
            catalog.return_value=dict(models=[])
            self.assertFalse(setup.check(self.choice)['checks'][-1]['ok'])
            prompt.assert_not_called()

    def test_pull_loopback_only(self):
        with patch.object(setup.http.client,'HTTPConnection') as connect, \
                patch.object(setup.shutil,'disk_usage',return_value=Mock(free=20000000000)):
            conn=connect.return_value
            response=io.BytesIO(b'{"completed":7,"total":10}\n{"status":"success"}\n')
            response.status=200
            conn.getresponse.return_value=response
            progress=Mock()
            self.assertEqual(setup.pull('qwen3:4b',progress), {'downloaded':'qwen3:4b'})
            progress.assert_called_once_with(progress=70)
            self.assertEqual(connect.call_args.args, ('127.0.0.1',11434))
            self.assertEqual(conn.request.call_args.args[:2], ('POST','/api/pull'))
            with self.assertRaises(RuntimeError):
                setup.pull('qwen3:4b',progress)
            with self.assertRaises(RuntimeError):
                setup.pull('other.com/model',progress)
            self.assertEqual(connect.call_count,2)

    def test_space_check_before_pull(self):
        with patch.object(setup.shutil,'disk_usage',return_value=Mock(free=500)), \
                patch.object(setup.http.client,'HTTPConnection') as connect:
            with self.assertRaises(RuntimeError):
                setup.pull('qwen3:8b',Mock())
            connect.assert_not_called()

    def network(self):
        controller = dict(ID='control', UserID=1, HostName='Controller', TailscaleIPs=['100.90.0.1'], OS='macOS',Online=True)
        peer = dict(controller, ID='other', UserID=2, TailscaleIPs=['100.90.0.3'])
        self.state = dict(Self=dict(UserID=1,TailscaleIPs=['100.90.0.2']), Peer=dict(mac=controller,other=peer))
        p = patch.object(workers,'_state',return_value=self.state)
        p.start()
        self.addCleanup(p.stop)
        self.line = 'from="100.90.0.1",restrict,pty '+pairing.key(True)

    def test_discovery_and_real_key(self):
        self.network()
        self.assertEqual(len(pairing.discover()['peers']), 1)
        self.assertEqual(pairing.key(True), pairing.key())
        pub = self.home/'.ssh/id_ed25519_opencode_desk.pub'
        expected = subprocess.check_output(['/usr/bin/ssh-keygen','-lf',str(pub),'-E','sha256'],text=True).split()[1]
        self.assertEqual(pairing.fingerprint(pub.read_text()), expected)
        self.assertNotIn('PRIVATE', json.dumps(pairing.discover()))

    def test_worker_authorization_preserves_file(self):
        self.network()
        path=self.home/'.ssh/authorized_keys'
        path.write_text('preserve')
        pairing.authorize(self.line)
        pairing.authorize(self.line)
        self.assertEqual(path.read_text().splitlines(), ['preserve',self.line])

    def test_no_authorization_for_untrusted_source_or_options(self):
        self.network()
        for value in (self.line.replace('restrict,',''), self.line.replace('100.90.0.1','100.90.0.3'),
                      self.line+'\nsecond', self.line.replace('100.90.0.1','192.168.1.1')):
            with self.assertRaises(RuntimeError):
                pairing.authorize(value)
        self.assertFalse((self.home/'.ssh/authorized_keys').exists())

    def test_no_links_or_overwrites(self):
        self.network()
        target=self.home/'test'
        target.write_text('safe')
        (self.home/'.ssh/authorized_keys').symlink_to(target)
        with self.assertRaises(RuntimeError):
            pairing.authorize(self.line)
        (self.home/'.ssh/id_ed25519_opencode_desk.pub').unlink()
        with self.assertRaises(RuntimeError):
            pairing.key(True)
        self.assertEqual(target.read_text(),'safe')

    def test_windows_public_host_key(self):
        self.network()
        with patch.object(workers,'pair',return_value={'paired':True}) as pair:
            pairing.run(dict(action='pair',target='windows',fingerprint=pairing.key()))
            self.assertEqual(pair.call_args.args[0]['fingerprint'],pairing.fingerprint(pairing.key()))
