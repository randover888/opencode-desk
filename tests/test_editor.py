"""Project editor tests use only disposable workspace files."""
import codecs
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'src'))
import editor

class EditorTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve()/'sample'
        self.root.mkdir()

    def call(self,action,path='app.py',**data):
        return editor.run(dict(machine='local',directory=str(self.root),path=path,action=action,**data))

    def test_create_diff_and_save(self):
        self.assertTrue(self.call('read')['missing'])
        first=self.call('save',version=None,text="print('hello')\n")
        self.assertTrue(first['saved'])
        version=first['version']
        self.assertEqual(self.call('list','')['items'][0]['name'],'app.py')
        self.assertFalse(self.call('check',version=version)['changed'])
        changes=self.call('diff',text='hi\n')
        self.assertEqual(changes['version'],version)
        self.assertIn('+hi',changes['lines'])
        self.assertEqual(self.call('read')['text'],"print('hello')\n")
        self.assertTrue(self.call('save',version=version,text='hi\n')['saved'])
        self.assertEqual((self.root/'app.py').read_bytes(),b'hi\n')
        self.assertEqual(len(list(self.root.iterdir())),1)

    def test_conflicts(self):
        p=self.root/'app.py'
        p.write_text('a')
        version=self.call('read')['version']
        p.write_text('b')
        self.assertTrue(self.call('check',version=version)['changed'])
        for v in [None,version]:
            self.assertTrue(self.call('save',version=v,text='c')['conflict'])
            self.assertEqual(p.read_text(),'b')
        with editor.save_lock(p):
            self.assertIn('error',self.call('save',text='c',version=self.call('read')['version']))
        p.unlink()
        self.assertTrue(self.call('save',version=version,text='c')['conflict'])
        self.assertFalse(p.exists())

    def test_reject_escape_and_links(self):
        outside=self.root.parent/'other'
        outside.mkdir()
        (outside/'x').write_text('outside')
        (self.root/'link').symlink_to(outside,target_is_directory=True)
        (self.root/'pointer').symlink_to(outside/'x')
        for path in ['../other/x',str(outside/'x'),'link/x','pointer',r'..\other\x','app.py:stream','./x','.git/config','.env.local','a//b']:
            for operation in ['read','save']:
                self.assertIn('error',self.call(operation,path,version=None,text='attack'))
        self.assertEqual((outside/'x').read_text(),'outside')
        self.assertEqual(self.call('list','')['items'],[])

    def test_preserve_presentation(self):
        p=self.root/'app.py'
        p.write_bytes(codecs.BOM_UTF8+'π\r\n'.encode())
        p.chmod(0o750)
        read=self.call('read')
        self.assertEqual(read['text'],'π\n')
        self.assertEqual(read['eol'],'CRLF')
        self.assertTrue(self.call('save',version=read['version'],text='☀\n')['saved'])
        self.assertEqual(p.read_bytes(),codecs.BOM_UTF8+'☀\r\n'.encode())
        self.assertEqual(p.stat().st_mode&0o777,0o750)

    def test_size_and_encoding(self):
        p=self.root/'app.py'
        for content in [b'\0abc',b'\xff',b'a'*(editor.LIMIT+1),b'\r\n\n']:
            p.write_bytes(content)
            self.assertIn('error',self.call('read'))
            self.assertIn('error',self.call('save',text='',version=None))
            self.assertEqual(p.read_bytes(),content)
        p.unlink()
        self.assertIn('error',self.call('save',text='🧑'*200000,version=None))
        self.assertFalse(p.exists())

    def test_dispatch(self):
        def execute(machine,script,timeout):
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                exec(script,{})
            return json.loads(out.getvalue())
        with patch('workers.execute',side_effect=execute):
            for machine in ('mac','windows'):
                req=dict(machine=machine,path=machine+'.txt',directory=str(self.root))
                text="hello'); raise RuntimeError() #\n✮"
                self.assertTrue(editor.run(dict(req,action='save',text=text,version=None))['saved'])
                self.assertEqual(editor.run(dict(req,action='read'))['text'],text)
if __name__=='__main__':unittest.main()
