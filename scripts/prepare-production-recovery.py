"""Offline, exact-artifact recovery preparation. Never uploads or reads credentials."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile

COMMIT = 'bbf72c1930dff37a0b092710f1303152948f1940'
ARCHIVE = '5f1b4ce9a3275a72acfb23d13c96247b79d590f940042c930690d4013cf403b5'
MANIFEST = '5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde'
TARGET = '/subscriptions/11c0df7d-0040-485d-ad7f-1a48a8e0061f/resourceGroups/LockwoodITS-RG/providers/Microsoft.Web/staticSites/lits-website'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def inspect_archive(data):
    # Pin the outer archive before parsing any untrusted ZIP metadata.
    if sha(data) != ARCHIVE:
        raise ValueError('Rollback archive digest mismatch')
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries = z.infolist()
        names = [e.filename for e in entries]
        if len(names) != 173 or len(set(names)) != len(names):
            raise ValueError('Duplicate or unexpected entry count')
        for e in entries:
            p = PurePosixPath(e.filename)
            if (p.is_absolute() or '..' in p.parts or '\\' in e.filename or ':' in e.filename
                    or str(p) != e.filename or e.is_dir() or e.file_size > 10_000_000
                    or stat.S_ISLNK(e.external_attr >> 16)):
                raise ValueError('Unsafe ZIP entry')
        if sum(e.file_size for e in entries) > 10_000_000:
            raise ValueError('Expanded package too large')
        manifest_bytes = z.read('manifest.json')
        if sha(manifest_bytes) != MANIFEST:
            raise ValueError('Rollback manifest digest mismatch')
        m = json.loads(manifest_bytes)
        if m['schemaVersion'] != 1 or m['commit'] != COMMIT:
            raise ValueError('Rollback source identity mismatch')
        expected = {f['path'] for f in m['files']}
        if len(expected) != 172 or set(names) != expected | {'manifest.json'}:
            raise ValueError('Rollback inventory mismatch')
        payload = {n: z.read(n) for n in names}
        if any(sha(payload[f['path']]) != f['sha256'] for f in m['files']):
            raise ValueError('Rollback file hash mismatch')
        return payload

def prepare(archive, destination):
    archive, destination = Path(archive), Path(destination)
    if archive.is_symlink() or not archive.is_file():
        raise ValueError('Archive must be a regular file')
    if destination.exists() or destination.is_symlink():
        raise ValueError('Destination must not exist; originals are never overwritten')
    # Validate everything before creating a destination or writing payload bytes.
    payload = inspect_archive(archive.read_bytes())
    destination.mkdir()  # Parent must exist; no recursive traversal of unknown parents.
    for name, data in payload.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as f:
            f.write(data)
    return len(payload) - 1

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive')
    parser.add_argument('destination')
    args = parser.parse_args()
    count = prepare(args.archive, args.destination)
    print(f'Prepared {count} verified rollback payload files; no upload performed.')
    print(f'Baseline commit: {COMMIT}\nManifest SHA-256: {MANIFEST}\nAzure target: {TARGET}')
    print('Exact retained production ZIP; no reconstruction or rebuild performed.')
