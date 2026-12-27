"""Exercise the real HTTP adapter against an ephemeral loopback fixture."""
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import bridge, engine, inference, station


class OllamaStub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == '/api/tags':
            return self.reply(models=[dict(name='demo:4b',size=1000),dict(name='skip:cloud')])
        if self.path == '/api/ps':
            return self.reply(models=[dict(name='demo:4b')])
        self.send_error(404)

    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if data['model']!='demo:4b':
            return self.send_error(400)
        if self.path == '/api/show':
            return self.reply(capabilities=['tools'])
        if self.path == '/v1/chat/completions':
            self.server.inferences+=1
            return self.reply(choices=[dict(message=dict(role='assistant',content='Fixture succeeded'),finish_reason='stop')])
        self.send_error(404)

    def reply(self, **data):
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


class LocalOllama(unittest.TestCase):
    def setUp(self):
        server=self.server=HTTPServer(('127.0.0.1',0),OllamaStub)
        server.inferences=0
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        def connect(host,port,**kwargs):
            self.assertEqual((host,port),('127.0.0.1',11434))
            return HTTPConnection(host,server.server_port,**kwargs)
        for mock in (patch('http.client.HTTPConnection',side_effect=connect),patch('workers.config',return_value=None)):
            mock.start()
            self.addCleanup(mock.stop)

    def test_snapshot_and_completion(self):
        s=station.overview()
        self.assertEqual(s['launchable'],['desk-local/demo:4b'])
        self.assertEqual(s['routing']['model'],'desk-local/demo:4b')
        self.assertEqual(self.server.inferences,0)
        response=engine._completion('desk-local/demo:4b',{'model':'demo:4b','messages':[]})
        self.assertEqual(response['choices'][0]['message']['content'],'Fixture succeeded')
        self.assertEqual(self.server.inferences,1)

    @unittest.skipUnless(Path(bridge.CLI).is_file(),'Requires OpenCode 2')
    def test_opencode_to_ollama(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            project=root/'project'
            project.mkdir()
            task=dict(id=1,machine='local',directory=str(project),role='research',model='auto',prompt='Read-only test')
            with patch.dict(os.environ,XDG_DATA_HOME=str(root/'data'),XDG_STATE_HOME=str(root/'state')):
                result=engine.run(task,lambda *a:None,lambda:False)
            self.assertTrue(result['ok'],result)
            self.assertIn('Fixture succeeded',result['summary'])
            self.assertGreater(self.server.inferences,0)
