"""Offline structure/mutation checks for the locked named-preview rehearsal."""
import copy
from pathlib import Path
import socket
import yaml
def denied(*args,**kwargs): raise AssertionError('Network prohibited')
socket.socket=denied
socket.create_connection=denied
COMMIT='bbf72c1930dff37a0b092710f1303152948f1940'
DIGEST='5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde'
def validate(w):
    assert set(w['on'])=={'workflow_dispatch'} and w['on']['workflow_dispatch']==''
    assert w['permissions']=={'contents':'read'}
    assert w['concurrency']=={'group':'lockwood-artifact-upload','cancel-in-progress':'false'}
    assert set(w['jobs'])=={'verify','rehearse'}
    assert 'environment' not in w['jobs']['verify']
    j=w['jobs']['rehearse']
    enabled="vars.LITS_PREVIEW_REHEARSAL_ENABLED == 'true' && vars.LITS_DEPLOYMENT_ENABLED == 'false' && github.ref == 'refs/heads/main'"
    assert j['if'] in [enabled, 'false && '+enabled]
    assert j['needs']=='verify' and j['environment']=='lits-production'
    assert j['permissions']=={'contents':'read','actions':'read'}
    assert w['jobs']['verify']['permissions']=={'contents':'read'}
    for job in w['jobs'].values():
        steps=job['steps']
        assert steps[0]['with']=={'persist-credentials':'false','ref':'${{ github.sha }}'}
        runs=[s['run'] for s in steps if 'run' in s]
        download='gh release download lits-production-bbf72c1 --repo kbrindle2002/lockwooditsolutions --pattern validated-site-47319023576-1.zip --dir recovery-input'
        prepare='python scripts/prepare-production-recovery.py recovery-input/validated-site-47319023576-1.zip release'
        assert download in runs and prepare in runs and runs.index(download)<runs.index(prepare)
        assert 'node scripts/release-artifact.mjs verify' in runs
        verifier=next(s for s in steps if s.get('run')=='node scripts/release-artifact.mjs verify')
        assert verifier['env']=={'EXPECTED_COMMIT':COMMIT,'EXPECTED_MANIFEST_SHA256':DIGEST}
        assert not any('npm ' in r or 'pip ' in r or 'az ' in r for r in runs)
        assert not any('upload-artifact' in s.get('uses','') for s in steps)
    steps=j['steps'];gate=next(s for s in steps if s.get('run')=='node scripts/preview-recovery-policy.mjs')
    assert gate['env']=={'GH_TOKEN':'${{ github.token }}','LITS_DEPLOYMENT_ENABLED':'${{ vars.LITS_DEPLOYMENT_ENABLED }}','LITS_PREVIEW_REHEARSAL_ENABLED':'${{ vars.LITS_PREVIEW_REHEARSAL_ENABLED }}'}
    upload=steps[-2]
    assert upload['uses']=='Azure/static-web-apps-deploy@4d27395796ac319302594769cfe812bd207490b1'
    assert upload['with']=={'azure_static_web_apps_api_token':'${{ secrets.LITS_SWA_DEPLOYMENT_TOKEN }}','action':'upload',
        'deployment_environment':'recoverybbf72c1','app_location':'release/app','api_location':'release/api','output_location':'',
        'skip_app_build':'true','skip_api_build':'true'}
    assert steps.index(gate)<steps.index(upload)
    assert steps[-1]['run']=='node scripts/verify-preview-recovery.mjs'
    assert steps[-1]['env']=={'PREVIEW_URL':'${{ steps.restore.outputs.static_web_app_url }}'}
    assert not any('static-web-apps-deploy' in s.get('uses','') or 'secrets.' in str(s) for s in w['jobs']['verify']['steps'])
def main():
    root=Path(__file__).resolve().parents[1]/'.github/workflows'
    w=yaml.load((root/'preview-recovery.yml').read_text(),Loader=yaml.BaseLoader);validate(w)
    changes=[lambda x:x['jobs']['rehearse'].update({'if':"vars.LITS_PREVIEW_REHEARSAL_ENABLED == 'true'"}),
             lambda x:x['jobs']['rehearse'].update(environment='lits-preview'),
             lambda x:x['jobs']['rehearse']['steps'][-2]['with'].update(deployment_environment='production'),
             lambda x:x['jobs']['rehearse']['steps'][-2]['with'].pop('deployment_environment'),
             lambda x:x['on'].update(push={}),
             lambda x:x['jobs']['rehearse']['steps'].reverse()]
    for change in changes:
        bad=copy.deepcopy(w);change(bad)
        try:validate(bad)
        except (AssertionError,KeyError,StopIteration):continue
        raise AssertionError('Unsafe rehearsal workflow accepted')
    for f,j in [('azure-static-web-apps.yml','close_preview'),('rollback.yml','rollback')]:
        other=yaml.load((root/f).read_text(),Loader=yaml.BaseLoader)
        assert other['jobs'][j]['if'].startswith('false &&')
    print('Named-preview workflow and six unsafe mutations passed; existing cleanup and rollback locked.')
if __name__=='__main__':main()
