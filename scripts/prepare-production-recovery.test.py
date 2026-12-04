"""Isolated filesystem tests; socket access is blocked before importing the subject."""
import socket
import sys
sys.dont_write_bytecode = True
def denied(*args, **kwargs):
    raise AssertionError('Network access prohibited in rollback tests')

import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

socket.socket = denied
socket.create_connection = denied

spec = importlib.util.spec_from_file_location('rollback', Path(__file__).with_name('prepare-production-recovery.py'))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)

class RecoveryTests(unittest.TestCase):
    def fixture(self, change=None):
        files = {f'app/file{i}.html': b'example' for i in range(172)}
        m = {'schemaVersion': 1, 'commit': r.COMMIT,
             'files': [{'path': n, 'sha256': r.sha(b)} for n, b in files.items()]}
        if change:
            change(files, m)
        manifest = json.dumps(m).encode()
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as z:
            for n, b in files.items():
                z.writestr(n, b)
            z.writestr('manifest.json', manifest)
        data = stream.getvalue()
        return data, r.sha(manifest)

    def check(self, change=None):
        data, manifest = self.fixture(change)
        with patch.object(r, 'ARCHIVE', r.sha(data)), patch.object(r, 'MANIFEST', manifest):
            return r.inspect_archive(data)

    def test_valid_inventory(self):
        self.assertEqual(len(self.check()), 173)

    def test_prepares_fresh_destination_and_preserves_archive(self):
        data, manifest = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); archive = p/'original.zip'; archive.write_bytes(data)
            dest = p/'release'
            with patch.object(r, 'ARCHIVE', r.sha(data)), patch.object(r, 'MANIFEST', manifest):
                self.assertEqual(r.prepare(archive, dest), 172)
            self.assertEqual(archive.read_bytes(), data)
            self.assertEqual((dest/'app/file0.html').read_bytes(), b'example')
            self.assertEqual(len([f for f in dest.rglob('*') if f.is_file()]), 173)

    def test_wrong_outer_digest(self):
        with self.assertRaises(ValueError):
            r.inspect_archive(b'not the retained artifact')

    def test_wrong_manifest_digest(self):
        data, _ = self.fixture()
        with patch.object(r, 'ARCHIVE', r.sha(data)), self.assertRaises(ValueError):
            r.inspect_archive(data)

    def test_wrong_commit(self):
        with self.assertRaises(ValueError):
            self.check(lambda f,m: m.update(commit='a'*40))

    def test_tampered_payload(self):
        with self.assertRaises(ValueError):
            self.check(lambda f,m: f.update({'app/file0.html': b'tampered'}))

    def test_missing_payload(self):
        with self.assertRaises(ValueError):
            self.check(lambda f,m: f.pop('app/file0.html'))

    def test_unlisted_payload(self):
        with self.assertRaises(ValueError):
            self.check(lambda f,m: f.update({'extra': b'x'}))

    def test_path_traversal(self):
        def change(f,m):
            f['../escape'] = f.pop('app/file0.html')
        with self.assertRaises(ValueError):
            self.check(change)

    def test_preserves_existing_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); archive = p/'bad.zip'; archive.write_bytes(b'bad')
            dest = p/'existing'; dest.mkdir(); original = dest/'original'; original.write_bytes(b'keep')
            with self.assertRaises(ValueError):
                r.prepare(archive, dest)
            self.assertEqual(original.read_bytes(), b'keep')

    def test_invalid_archive_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); archive = p/'bad.zip'; archive.write_bytes(b'bad'); dest = p/'new'
            with self.assertRaises(ValueError):
                r.prepare(archive, dest)
            self.assertFalse(dest.exists())

if __name__ == '__main__':
    unittest.main()
