"""Offline homepage-only fault preparation. No network, credentials or deployment."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('exact_recovery', Path(__file__).with_name('prepare-production-recovery.py'))
recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)
MARKER = 'LITS-CONTROLLED-HOMEPAGE-OUTAGE-BBF72C1'
MAINTENANCE = (f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Scheduled recovery rehearsal</title>'
    f'<h1>Scheduled recovery rehearsal</h1><p>{MARKER}</p><p>The homepage is temporarily unavailable.'
    ' Contact and support remain available.</p><a href="/contact/">Contact</a>'
    '<a href="/support/">Client support</a></html>').encode()

def sha(b): return hashlib.sha256(b).hexdigest()

def verify_fault(root):
    root=Path(root)
    original=(root/'manifest.json').read_bytes()
    if sha(original)!=recovery.MANIFEST: raise ValueError('Original recovery manifest changed')
    manifest=json.loads(original)
    expected={f['path'] for f in manifest['files']}|{'manifest.json','fault-identity.json'}
    actual=set()
    for p in root.rglob('*'):
        if p.is_symlink():raise ValueError('Symbolic links prohibited')
        if p.is_file():actual.add(p.relative_to(root).as_posix())
    if expected!=actual:raise ValueError('Fault file inventory changed')
    for f in manifest['files']:
        data=(root/f['path']).read_bytes()
        expected_hash=sha(MAINTENANCE) if f['path']=='app/index.html' else f['sha256']
        if sha(data)!=expected_hash:raise ValueError('Fault exceeds homepage-only scope')
    identity=json.loads((root/'fault-identity.json').read_text())
    if identity!={'kind':'homepage-only-functional-outage','originalArchiveSha256':recovery.ARCHIVE,
                  'originalManifestSha256':recovery.MANIFEST,'changedFile':'app/index.html',
                  'faultSha256':sha(MAINTENANCE),'httpStatus':200,'marker':MARKER}:
        raise ValueError('Fault identity mismatch')
    return len(manifest['files'])

def prepare_fault(archive,destination):
    recovery.prepare(archive,destination)
    root=Path(destination)
    # Only the fresh rehearsal copy is modified. The retained archive is never written.
    (root/'app/index.html').write_bytes(MAINTENANCE)
    identity={'kind':'homepage-only-functional-outage','originalArchiveSha256':recovery.ARCHIVE,
              'originalManifestSha256':recovery.MANIFEST,'changedFile':'app/index.html',
              'faultSha256':sha(MAINTENANCE),'httpStatus':200,'marker':MARKER}
    with (root/'fault-identity.json').open('x',encoding='utf-8') as f:json.dump(identity,f,indent=2)
    return verify_fault(root)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive');parser.add_argument('destination');args=parser.parse_args()
    print('Prepared',prepare_fault(args.archive,args.destination),'files; only homepage differs; NO UPLOAD.')
    print('This is a functional outage returning HTTP 200, not an HTTP/service outage.')
