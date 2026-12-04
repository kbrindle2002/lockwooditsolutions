"""Parse workflow YAML and check recovery controls without contacting any service."""
import copy
from pathlib import Path
import socket
import yaml

def denied(*args, **kwargs):
    raise AssertionError('Network prohibited')
socket.socket = denied
socket.create_connection = denied

def validate(recovery, release, ci):
    assert set(recovery['on']) == {'workflow_dispatch'}
    assert recovery['permissions'] == {'contents': 'read'}
    assert recovery['concurrency'] == release['concurrency']
    assert set(recovery['jobs']) == {'rollback'}
    job = recovery['jobs']['rollback']
    assert job['if'] == "false && vars.LITS_DEPLOYMENT_ENABLED == 'true' && github.ref == 'refs/heads/main'"
    assert job['environment'] == 'lits-production'
    assert job['permissions'] == {'contents': 'read', 'actions': 'read'}
    production = "vars.LITS_DEPLOYMENT_ENABLED == 'true' && github.event_name == 'push' && github.ref == 'refs/heads/main'"
    deploy_condition = ' '.join(release['jobs']['deploy']['if'].split())
    assert deploy_condition == production or deploy_condition.startswith("false && vars.LITS_DEPLOYMENT_ENABLED == 'true'")
    assert release['jobs']['close_preview']['if'].startswith("false && vars.LITS_DEPLOYMENT_ENABLED == 'true'")
    steps = job['steps']
    assert steps[0]['with'] == {'persist-credentials': 'false', 'ref': '${{ github.sha }}'}
    runs = [s['run'] for s in steps if 'run' in s]
    assert runs == [
        'gh release download lits-production-bbf72c1 --repo kbrindle2002/lockwooditsolutions --pattern validated-site-47319023576-1.zip --dir rollback-input',
        'python scripts/prepare-production-recovery.py rollback-input/validated-site-47319023576-1.zip release',
        'node scripts/release-artifact.mjs verify',
        'env GITHUB_SHA=bbf72c1930dff37a0b092710f1303152948f1940 node scripts/check-deployment-gate.mjs',
    ]
    verifier = next(s for s in steps if s.get('run') == runs[2])
    assert verifier['env'] == {
        'EXPECTED_COMMIT': 'bbf72c1930dff37a0b092710f1303152948f1940',
        'EXPECTED_MANIFEST_SHA256': '5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde'}
    gate = next(s for s in steps if s.get('run') == runs[3])
    assert gate['env']['LITS_ENVIRONMENT'] == 'lits-production'
    assert gate['env']['LITS_MANIFEST_SHA256'] == verifier['env']['EXPECTED_MANIFEST_SHA256']
    upload = steps[-1]
    assert upload['uses'] == 'Azure/static-web-apps-deploy@4d27395796ac319302594769cfe812bd207490b1'
    assert upload['with'] == {'azure_static_web_apps_api_token': '${{ secrets.LITS_SWA_DEPLOYMENT_TOKEN }}',
        'action': 'upload', 'app_location': 'release/app', 'api_location': 'release/api',
        'output_location': '', 'skip_app_build': 'true', 'skip_api_build': 'true', 'production_branch': 'main'}
    assert ci['permissions'] == {'contents': 'read'}
    assert 'rollback-checks' in ci['jobs']
    assert ci['jobs']['validate']['needs'] == 'rollback-checks'
    assert 'environment' not in ci['jobs']['rollback-checks']
    ci_steps = ci['jobs']['rollback-checks']['steps']
    text = str(ci_steps)
    assert 'secrets.' not in text and 'upload-artifact' not in text and 'static-web-apps-deploy' not in text
    assert 'python scripts/check-rollback-ci.py' in text
    assert 'python scripts/prepare-rollback.test.py' in text
    assert '--network=none' in text and '--test deployment-policy.test.mjs' in text

def main():
    root = Path(__file__).resolve().parents[1] / '.github/workflows'
    # BaseLoader preserves GitHub's YAML `on` key and scalar spellings.
    load = lambda name: yaml.load((root/name).read_text(), Loader=yaml.BaseLoader)
    recovery, release = map(load, ['rollback.yml', 'azure-static-web-apps.yml'])
    ci = release
    validate(recovery, release, ci)
    # Mutation checks prove the checks reject consequential wiring regressions.
    mutations = [
        lambda r: r['jobs']['rollback'].update({'if': "vars.LITS_DEPLOYMENT_ENABLED == 'true'"}),
        lambda r: r['jobs']['rollback'].update(environment='lits-preview'),
        lambda r: r['jobs']['rollback']['steps'][-1]['with'].update(skip_app_build='false'),
        lambda r: r['jobs']['rollback']['steps'].reverse(),
        lambda r: r['permissions'].update(contents='write'),
    ]
    for change in mutations:
        mutated = copy.deepcopy(recovery); change(mutated)
        try:
            validate(mutated, release, ci)
        except (AssertionError, KeyError):
            continue
        raise AssertionError('Unsafe workflow mutation accepted')
    print('Both workflows parsed; recovery controls and five rejection mutations passed offline.')

if __name__ == '__main__':
    main()
