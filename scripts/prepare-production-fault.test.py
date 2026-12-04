import sys
sys.dont_write_bytecode=True
import importlib.util
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
import zipfile
def denied(*a,**k):raise AssertionError('Network prohibited')
socket.socket=denied
socket.create_connection=denied
spec=importlib.util.spec_from_file_location('fault',Path(__file__).with_name('prepare-production-fault.py'))
f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
class Tests(unittest.TestCase):
    def fixture(self):
        files={'app/index.html':b'healthy','app/contact/index.html':b'contact','api/contacts-create/index.js':b'unchanged-api'}
        files.update({f'app/{i}.txt':b'asset' for i in range(169)})
        manifest=json.dumps({'schemaVersion':1,'commit':f.recovery.COMMIT,'files':[{'path':n,'sha256':f.sha(b)} for n,b in files.items()]}).encode()
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as z:
            for n,b in files.items():z.writestr(n,b)
            z.writestr('manifest.json',manifest)
        return stream.getvalue(),f.sha(manifest)
    def exercise(self,change=None):
        data,manifest=self.fixture()
        with tempfile.TemporaryDirectory() as tmp,patch.object(f.recovery,'ARCHIVE',f.sha(data)),patch.object(f.recovery,'MANIFEST',manifest):
            root=Path(tmp);archive=root/'retained.zip';archive.write_bytes(data);dest=root/'fault'
            self.assertEqual(f.prepare_fault(archive,dest),172)
            self.assertEqual(archive.read_bytes(),data)
            self.assertEqual((dest/'app/contact/index.html').read_bytes(),b'contact')
            self.assertEqual((dest/'api/contacts-create/index.js').read_bytes(),b'unchanged-api')
            if change:change(dest)
            return f.verify_fault(dest)
    def test_only_homepage_changes(self):self.assertEqual(self.exercise(),172)
    def test_rejects_api_change(self):
        with self.assertRaises(ValueError):self.exercise(lambda p:(p/'api/contacts-create/index.js').write_bytes(b'changed'))
    def test_rejects_unreviewed_homepage(self):
        with self.assertRaises(ValueError):self.exercise(lambda p:(p/'app/index.html').write_bytes(b'changed'))
    def test_rejects_extra_file(self):
        with self.assertRaises(ValueError):self.exercise(lambda p:(p/'app/extra').write_bytes(b'changed'))
    def test_refuses_existing_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);a=p/'a.zip';a.write_bytes(b'bad');d=p/'existing';d.mkdir();keep=d/'keep';keep.write_bytes(b'preserve')
            with self.assertRaises(ValueError):f.prepare_fault(a,d)
            self.assertEqual(keep.read_bytes(),b'preserve')
if __name__=='__main__':unittest.main()
