"""Offline condition matrix for the isolated enabling candidate."""
import itertools
from pathlib import Path
import socket
import yaml
def denied(*args,**kwargs):raise AssertionError('Network prohibited')
socket.socket=denied
socket.create_connection=denied
w=yaml.load((Path(__file__).resolve().parents[1]/'.github/workflows/preview-recovery.yml').read_text(),Loader=yaml.BaseLoader)
expected="vars.LITS_PREVIEW_REHEARSAL_ENABLED == 'true' && vars.LITS_DEPLOYMENT_ENABLED == 'false' && github.ref == 'refs/heads/main'"
expression=w['jobs']['rehearse']['if'];assert expression==expected
assert set(w['on'])=={'workflow_dispatch'}
count=0
for preview,production,ref in itertools.product(['true','false','',None],['true','false','',None],['refs/heads/main','refs/heads/other','refs/pull/1/merge']):
    translated=expression.replace('vars.LITS_PREVIEW_REHEARSAL_ENABLED',repr(preview)).replace('vars.LITS_DEPLOYMENT_ENABLED',repr(production)).replace('github.ref',repr(ref)).replace('&&','and')
    actual=eval(translated,{'__builtins__':{}},{})
    assert actual==(preview=='true' and production=='false' and ref=='refs/heads/main')
    if production!='false' or preview!='true':assert actual is False
    count+=1
print(f'{count} enabling-condition cases passed; only explicit preview enable + production false + main accepted.')
