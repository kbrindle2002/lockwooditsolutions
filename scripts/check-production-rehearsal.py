"""Offline checks of the dedicated locked production restoration path."""
import copy
from pathlib import Path
import socket
import yaml
def denied(*a,**k):raise AssertionError('Network prohibited')
socket.socket=denied;socket.create_connection=denied
def validate(w):
    assert set(w['on'])=={'workflow_dispatch'} and w['on']['workflow_dispatch']==''
    assert w['permissions']=={'contents':'read'}
    assert w['concurrency']=={'group':'lockwood-artifact-upload','cancel-in-progress':'false'}
    assert set(w['jobs'])=={'restore'}
    j=w['jobs']['restore']
    assert j['if']=="false && vars.LITS_PRODUCTION_RECOVERY_REHEARSAL_ENABLED == 'true' && vars.LITS_DEPLOYMENT_ENABLED == 'false' && vars.LITS_PREVIEW_REHEARSAL_ENABLED == 'false' && github.ref == 'refs/heads/main'"
    assert j['environment']=='lits-production' and j['permissions']=={'contents':'read','actions':'read'}
    steps=j['steps'];runs=[s.get('run') for s in steps if 'run' in s]
    assert runs==[
      'gh release download lits-production-bbf72c1 --repo kbrindle2002/lockwooditsolutions --pattern validated-site-47319023576-1.zip --dir rollback-input',
      'python scripts/prepare-production-recovery.py rollback-input/validated-site-47319023576-1.zip release',
      'node scripts/release-artifact.mjs verify',
      'env GITHUB_SHA=bbf72c1930dff37a0b092710f1303152948f1940 node scripts/check-deployment-gate.mjs',
      'node scripts/verify-production-recovery.mjs']
    verifier=next(s for s in steps if s.get('run')=='node scripts/release-artifact.mjs verify')
    assert verifier['env']=={'EXPECTED_COMMIT':'bbf72c1930dff37a0b092710f1303152948f1940','EXPECTED_MANIFEST_SHA256':'5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde'}
    upload=steps[-2];assert upload['uses']=='Azure/static-web-apps-deploy@4d27395796ac319302594769cfe812bd207490b1'
    assert upload['with']=={'azure_static_web_apps_api_token':'${{ secrets.LITS_SWA_DEPLOYMENT_TOKEN }}','action':'upload','app_location':'release/app','api_location':'release/api','output_location':'','skip_app_build':'true','skip_api_build':'true','production_branch':'main'}
    assert steps[-1]['run']=='node scripts/verify-production-recovery.mjs'
def main():
    root=Path(__file__).resolve().parents[1]/'.github/workflows'
    w=yaml.load((root/'production-recovery-rehearsal.yml').read_text(),Loader=yaml.BaseLoader);validate(w)
    for change in [lambda x:x['jobs']['restore'].update({'if':'true'}),lambda x:x['jobs']['restore'].update(environment='lits-preview'),lambda x:x['jobs']['restore']['steps'][-2]['with'].update(skip_api_build='false'),lambda x:x['on'].update(push={})]:
        bad=copy.deepcopy(w);change(bad)
        try:validate(bad)
        except (AssertionError,KeyError):continue
        raise AssertionError('Unsafe production restore accepted')
    for file,job in [('azure-static-web-apps.yml','close_preview'),('rollback.yml','rollback')]:
        old=yaml.load((root/file).read_text(),Loader=yaml.BaseLoader);assert old['jobs'][job]['if'].startswith('false &&')
    print('Dedicated production restore locked; four unsafe mutations rejected; cleanup/rollback locked.')
if __name__=='__main__':main()
