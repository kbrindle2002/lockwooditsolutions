"""Offline YAML checks for the pinned, manual deployment path."""
import copy
from pathlib import Path
import socket
import yaml
def denied(*args,**kwargs): raise AssertionError('Network prohibited')
socket.socket=denied
socket.create_connection=denied
COMMIT='3da400e54ad3304f0cbb8ad467d5e3d7d75d69d3'
MANIFEST='913410b85a726b0b109510cca1bdf340cef9160e398691df93399c459a4f0602'
def validate(w):
    assert set(w['on'])=={'workflow_dispatch'}
    assert w['permissions']=={'contents':'read'}
    assert w['concurrency']=={'group':'lockwood-artifact-upload','cancel-in-progress':'false'}
    assert set(w['jobs'])=={'verify','deploy'}
    assert 'environment' not in w['jobs']['verify']
    d=w['jobs']['deploy']
    assert d['if']=="false && vars.LITS_DEPLOYMENT_ENABLED == 'true' && github.ref == 'refs/heads/main'"
    assert d['needs']=='verify' and d['environment']=='lits-production'
    for job in w['jobs'].values():
        assert job['permissions']=={'contents':'read','actions':'read'}
        steps=job['steps']
        assert steps[0]['with']=={'persist-credentials':'false','ref':'${{ github.sha }}'}
        download=next(s for s in steps if s.get('uses')=='actions/download-artifact@v4')
        assert download['with']=={'github-token':'${{ github.token }}','repository':'kbrindle2002/lockwooditsolutions',
            'run-id':'47277990103','artifact-ids':'15814074458','path':'release','merge-multiple':'true'}
        verifier=next(s for s in steps if s.get('run')=='node scripts/release-artifact.mjs verify')
        assert verifier['env']=={'EXPECTED_COMMIT':COMMIT,'EXPECTED_MANIFEST_SHA256':MANIFEST}
        assert steps.index(download)<steps.index(verifier)
        assert any(s.get('run')=='node scripts/validated-release.mjs' for s in steps)
        assert not any('upload-artifact' in s.get('uses','') or 'npm ' in s.get('run','') for s in steps)
    steps=d['steps']
    gate=next(s for s in steps if s.get('run')==f'env GITHUB_SHA={COMMIT} node scripts/check-deployment-gate.mjs')
    assert gate['env']=={'GH_TOKEN':'${{ github.token }}','LITS_ENVIRONMENT':'lits-production','LITS_MANIFEST_SHA256':MANIFEST}
    assert steps.index(gate)<next(i for i,s in enumerate(steps) if s.get('run')=='node scripts/validated-release.mjs')
    assert steps[-1]['uses']=='Azure/static-web-apps-deploy@4d27395796ac319302594769cfe812bd207490b1'
    assert steps[-1]['with']=={'azure_static_web_apps_api_token':'${{ secrets.LITS_SWA_DEPLOYMENT_TOKEN }}',
        'action':'upload','app_location':'release/app','api_location':'release/api','output_location':'',
        'skip_app_build':'true','skip_api_build':'true','production_branch':'main'}
def main():
    root=Path(__file__).resolve().parents[1]/'.github/workflows'
    w=yaml.load((root/'deploy-validated.yml').read_text(),Loader=yaml.BaseLoader);validate(w)
    for change in [lambda x:x['jobs']['deploy'].update({'if':"github.ref == 'refs/heads/main'"}),
                   lambda x:x['jobs']['deploy'].update(environment='lits-preview'),
                   lambda x:x['jobs']['deploy']['steps'][-1]['with'].update(skip_app_build='false'),
                   lambda x:x['on'].update(push={}),
                   lambda x:x['jobs']['deploy']['steps'].reverse()]:
        bad=copy.deepcopy(w);change(bad)
        try:validate(bad)
        except (AssertionError,StopIteration):continue
        raise AssertionError('Unsafe workflow mutation accepted')
    for file,job in [('azure-static-web-apps.yml','close_preview'),('rollback.yml','rollback')]:
        other=yaml.load((root/file).read_text(),Loader=yaml.BaseLoader)
        assert other['jobs'][job]['if'].startswith('false &&')
    print('Deployment-only workflow and five unsafe mutations checked; cleanup and rollback locked.')
if __name__=='__main__':main()
