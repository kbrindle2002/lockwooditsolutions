"""On-demand, read-only release preflight. Always stops before approval/deployment."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

REPO = 'kbrindle2002/lockwooditsolutions'
BASELINE = 'bbf72c1930dff37a0b092710f1303152948f1940'
VALIDATION_RUN = 47319023576
DEPLOYMENT_RUN = 47322052593
CONTROLLER = '71940d561a420b4d4381a67f59c2144b672989c9'
REHEARSAL_RUN = 47357320397
REHEARSAL_CONTROLLER = 'cfaef9cbbcd246bd4818ea2cd8214b30b4703a61'
PREVIEW_NAME = 'recoverybbf72c1'
PRODUCTION_HOST = 'wonderful-pebble-079a29c10.2.azurestaticapps.net'
PRODUCTION_UPDATED = '2026-12-04T13:16:35.412272+00:00'
EMAIL_CONFIRMATION = {
    'status': 'confirmed by owner-provided inbox screenshot',
    'request_id': '57374797-fb9f-4cbf-97d8-e6512a638eb5',
    'marker': 'LITS-LIVE-BBF72C1-20261204-ONE',
    'submitted_at': '2026-12-04T14:02:30.047Z',
    'scope': 'one post-deployment production contact-form message; no new email sent by checker',
}
RELEASE_TAG = 'lits-production-bbf72c1'
ASSET_NAME = 'validated-site-47319023576-1.zip'
ROLLBACK_HASH = '5f1b4ce9a3275a72acfb23d13c96247b79d590f940042c930690d4013cf403b5'
MANIFEST_HASH = '5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde'
BRANCHES = {'lits-production': ['main'], 'lits-preview': ['refs/pull/*/merge'],
            'lits-preview-cleanup': ['main', 'refs/pull/*/merge']}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

class ReadOnlyGitHub:
    def read(self, endpoint):
        # Only repository metadata/content GETs. No generic command or write mode.
        allowed = ['commits/main', 'actions/variables', 'actions/runs?per_page=100',
                   f'releases/tags/{RELEASE_TAG}', f'actions/runs/{DEPLOYMENT_RUN}',
                   f'actions/runs/{DEPLOYMENT_RUN}/approvals', f'actions/runs/{VALIDATION_RUN}',
                   f'actions/runs/{REHEARSAL_RUN}', f'actions/runs/{REHEARSAL_RUN}/approvals',
                   'contents/.github/workflows/azure-static-web-apps.yml',
                   'contents/.github/workflows/rollback.yml']
        allowed += [f'environments/{e}{suffix}' for e in BRANCHES
                    for suffix in ['', '/deployment-branch-policies', '/secrets/LITS_SWA_DEPLOYMENT_TOKEN']]
        import re
        require(endpoint in allowed or re.fullmatch(r'actions/runs/[1-9]\d*/(jobs|artifacts)', endpoint),
                'Endpoint outside read-only allowlist')
        result = subprocess.run(['gh', 'api', '--method', 'GET', f'repos/{REPO}/{endpoint}'],
                                capture_output=True, timeout=60)
        require(result.returncode == 0, f'Cannot read GitHub metadata: {endpoint}')
        return json.loads(result.stdout)

    def recovery(self):
        result = subprocess.run(['gh', 'release', 'download', RELEASE_TAG,
            '--repo', REPO, '--pattern', ASSET_NAME, '--output', '-'],
            capture_output=True, timeout=60)
        require(result.returncode == 0, 'Cannot download retained recovery ZIP')
        return result.stdout

class ReadOnlyAzure:
    def environments(self):
        import os
        command = ([r'C:/Program Files/Microsoft SDKs/Azure/CLI2/python.exe', '-IBm', 'azure.cli']
                   if os.name == 'nt' else ['az'])
        result = subprocess.run(command + ['staticwebapp','environment','list','--name','lits-website',
            '--resource-group','LockwoodITS-RG','--subscription','11c0df7d-0040-485d-ad7f-1a48a8e0061f',
            '--output','json'], capture_output=True, timeout=60)
        require(result.returncode == 0, 'Cannot verify Azure cleanup/runtime metadata')
        return json.loads(result.stdout)

def verify_package(data, commit):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), 'Duplicate artifact entries')
        require('manifest.json' in names, 'Artifact manifest missing')
        m = json.loads(z.read('manifest.json'))
        require(m['schemaVersion'] == 1 and m['commit'] == commit, 'Artifact source mismatch')
        expected = {f['path'] for f in m['files']}
        require(len(expected) == len(m['files']) and set(names) == expected | {'manifest.json'},
                'Artifact inventory mismatch')
        require({'app/index.html', 'app/staticwebapp.config.json', 'api/contacts-create/index.js'} <= expected,
                'Essential payload missing')
        require(all(sha(z.read(f['path'])) == f['sha256'] for f in m['files']), 'Artifact payload hash mismatch')
        return sha(z.read('manifest.json')), len(expected)

def job_condition(workflow, job):
    import re
    match = re.search(r'^  ' + re.escape(job) + r':\s*$', workflow, re.M)
    require(match is not None, 'Required workflow job missing')
    block = re.split(r'\n  [A-Za-z_][\w-]*:', workflow[match.end():], maxsplit=1)[0]
    lines = block.splitlines()
    for i,line in enumerate(lines):
        if line.startswith('    if: '):
            value = line[len('    if: '):]
            if value in ['>-','>','|','|-']:
                parts=[]
                for continuation in lines[i+1:]:
                    if not continuation.startswith('      '): break
                    parts.append(continuation.strip())
                value=' '.join(parts)
            return ' '.join(value.split())
    raise ValueError('Required job condition missing')

def check(github, local_zip, now=None, azure=None):
    now = now or datetime.now(timezone.utc)
    head = github.read('commits/main')['sha']
    variables = {v['name']: v['value'] for v in github.read('actions/variables')['variables']}
    require(variables.get('LITS_DEPLOYMENT_ENABLED') == 'false', 'Deployment variable must remain false')
    require(variables.get('LITS_PREVIEW_REHEARSAL_ENABLED') == 'false', 'Rehearsal flag must remain false')
    require(not any(k in variables for k in ['LITS_ROLLBACK_UPLOAD_TREE','LITS_RELEASE_UPLOAD_TREE']), 'Temporary upload exception still present')
    release_workflow = base64.b64decode(github.read('contents/.github/workflows/azure-static-web-apps.yml')['content']).decode()
    recovery_workflow = base64.b64decode(github.read('contents/.github/workflows/rollback.yml')['content']).decode()
    require(job_condition(release_workflow, 'close_preview').startswith("false && vars.LITS_DEPLOYMENT_ENABLED == 'true'"), 'Cleanup lock missing')
    require(job_condition(recovery_workflow, 'rollback') == "false && vars.LITS_DEPLOYMENT_ENABLED == 'true' && github.ref == 'refs/heads/main'", 'Recovery lock missing')
    require('lits-production-bbf72c1' in recovery_workflow and 'prepare-production-recovery.py' in recovery_workflow, 'Exact-production recovery binding missing')
    for e, branches in BRANCHES.items():
        d = github.read(f'environments/{e}')
        if e == 'lits-production':
            production_id = d['id']
            require(production_id == 29526322689, 'Production environment ID mismatch')
        rules = [r for r in d['protection_rules'] if r['type'] == 'required_reviewers']
        require(d['name'] == e and d['can_admins_bypass'] is False and len(rules) == 1,
                'Environment protection mismatch')
        require(rules[0]['prevent_self_review'] is False and len(rules[0]['reviewers']) == 1,
                'Solo-owner protection mismatch')
        owner = rules[0]['reviewers'][0]
        require(owner['type'] == 'User' and owner['reviewer']['login'] == 'kbrindle2002'
                and owner['reviewer']['id'] == 6154415, 'Owner identity mismatch')
        require(d['deployment_branch_policy'] == {'protected_branches': False, 'custom_branch_policies': True},
                'Branch protection mode mismatch')
        p = github.read(f'environments/{e}/deployment-branch-policies')
        require(p['total_count'] == len(branches) and sorted((x['name'], x['type']) for x in p['branch_policies'])
                == sorted((b, 'branch') for b in branches), 'Branch restriction mismatch')
        require(github.read(f'environments/{e}/secrets/LITS_SWA_DEPLOYMENT_TOKEN')['name']
                == 'LITS_SWA_DEPLOYMENT_TOKEN', 'Deployment secret metadata missing')
    history = github.read('actions/runs?per_page=100')
    runs = history['workflow_runs']
    require(not any(r['status'] != 'completed' for r in runs), 'A repository run is still active')
    validation = github.read(f'actions/runs/{VALIDATION_RUN}')
    require(validation['id'] == VALIDATION_RUN and validation['head_sha'] == BASELINE
            and validation['conclusion'] == 'success' and validation['status'] == 'completed'
            and validation['run_attempt'] == 1, 'Production validation identity mismatch')
    deployed = github.read(f'actions/runs/{DEPLOYMENT_RUN}')
    require(deployed['id'] == DEPLOYMENT_RUN and deployed['head_sha'] == CONTROLLER
            and deployed['path'] == '.github/workflows/deploy-validated.yml'
            and deployed['event'] == 'workflow_dispatch' and deployed['head_branch'] == 'main'
            and deployed['run_attempt'] == 1 and deployed['status'] == 'completed'
            and deployed['conclusion'] == 'success', 'Recorded deployment mismatch')
    jobs = github.read(f'actions/runs/{DEPLOYMENT_RUN}/jobs')
    require(jobs['total_count'] == len(jobs['jobs']) == 2
            and {j['name']: j['conclusion'] for j in jobs['jobs']} == {'verify':'success','deploy':'success'},
            'Recorded deployment jobs mismatch')
    approvals = github.read(f'actions/runs/{DEPLOYMENT_RUN}/approvals')
    comment = f'APPROVE OWNER lits-production {BASELINE} {MANIFEST_HASH} run:{DEPLOYMENT_RUN} attempt:1'
    def production_environment(r):
        return any(e.get('id') == production_id and e.get('name') == 'lits-production' for e in r.get('environments',[]))
    require(isinstance(approvals,list) and not any(r.get('state') == 'rejected' and production_environment(r) for r in approvals)
            and any(r.get('state') == 'approved' and r.get('comment','').strip() == comment
                    and r.get('user',{}).get('id') == 6154415 and r.get('user',{}).get('login') == 'kbrindle2002'
                    and production_environment(r) for r in approvals), 'Recorded owner approval mismatch')
    release = github.read(f'releases/tags/{RELEASE_TAG}')
    assets = [a for a in release['assets'] if a['name'] == ASSET_NAME]
    require(release['target_commitish'] == BASELINE and len(assets) == 1
            and assets[0]['digest'] == 'sha256:' + ROLLBACK_HASH, 'Recovery release metadata mismatch')
    local_bytes = Path(local_zip).read_bytes()
    require(sha(local_bytes) == ROLLBACK_HASH and sha(github.recovery()) == ROLLBACK_HASH,
            'Local or hosted production recovery ZIP differs')
    manifest, count = verify_package(local_bytes, BASELINE)
    require(manifest == MANIFEST_HASH and count == 172, 'Production recovery manifest mismatch')
    rehearsal = github.read(f'actions/runs/{REHEARSAL_RUN}')
    require(rehearsal['id'] == REHEARSAL_RUN and rehearsal['head_sha'] == REHEARSAL_CONTROLLER
            and rehearsal['path'] == '.github/workflows/preview-recovery.yml'
            and rehearsal['event'] == 'workflow_dispatch' and rehearsal['head_branch'] == 'main'
            and rehearsal['run_attempt'] == 1 and rehearsal['status'] == 'completed'
            and rehearsal['conclusion'] == 'success', 'Preview rehearsal run mismatch')
    rehearsal_jobs = github.read(f'actions/runs/{REHEARSAL_RUN}/jobs')
    require(rehearsal_jobs['total_count'] == len(rehearsal_jobs['jobs']) == 2
            and {j['name']:j['conclusion'] for j in rehearsal_jobs['jobs']} == {'verify':'success','rehearse':'success'},
            'Preview rehearsal verification incomplete')
    reviews = github.read(f'actions/runs/{REHEARSAL_RUN}/approvals')
    preview_comment = f'APPROVE PREVIEW RECOVERY lits-production {PREVIEW_NAME} {BASELINE} {MANIFEST_HASH} run:{REHEARSAL_RUN} attempt:1'
    require(isinstance(reviews,list) and not any(r.get('state') == 'rejected' and production_environment(r) for r in reviews)
            and any(r.get('state') == 'approved' and r.get('comment','').strip() == preview_comment
                    and r.get('user',{}).get('id') == 6154415 and r.get('user',{}).get('login') == 'kbrindle2002'
                    and production_environment(r) for r in reviews), 'Preview owner approval mismatch')
    require(azure is not None, 'Read-only Azure environment evidence required')
    environments = azure.environments()
    require(isinstance(environments,list) and not any(e.get('name') == PREVIEW_NAME for e in environments),
            'Rehearsal preview still exists; cleanup incomplete')
    production = [e for e in environments if e.get('name') == 'default']
    require(len(production) == 1 and production[0].get('status') == 'Ready'
            and production[0].get('hostname') == PRODUCTION_HOST
            and production[0].get('lastUpdatedOn') == PRODUCTION_UPDATED,
            'Production metadata differs from verified post-rehearsal baseline')
    recent = [r for r in runs if stamp(r['created_at']) >= now - timedelta(days=1)]
    require(history['total_count'] <= len(runs) or (runs and stamp(runs[-1]['created_at']) < now-timedelta(days=1)),
            'Incomplete 24-hour run history')
    clear = max((stamp(r['created_at']) + timedelta(days=1) for r in recent), default=now)
    return {'repository_head': head, 'live_release': BASELINE, 'validation_run': VALIDATION_RUN,
            'deployment_run': DEPLOYMENT_RUN, 'manifest': manifest, 'payload_files': count,
            'recovery_source': RELEASE_TAG + '/' + ASSET_NAME,
            'next_artifact_upload_after': clear.isoformat(),
            'status': 'PASS — production, retained recovery, preview rehearsal and cleanup verified; both flags disabled',
            'email_delivery': dict(EMAIL_CONFIRMATION),
            'preview_recovery': {'run': REHEARSAL_RUN, 'target': PREVIEW_NAME, 'result': 'success', 'cleanup': 'preview absent',
                                 'scope': 'Azure preview restoration; not production-outage recovery'},
            'remaining': ['Recovery from an actual production outage remains outside the proven preview-rehearsal scope.',
                          'Azure metadata is checked; current public page bytes and inbox delivery are not re-tested by this command.']}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rollback-zip', required=True)
    args = parser.parse_args()
    try:
        result = check(ReadOnlyGitHub(), args.rollback_zip, azure=ReadOnlyAzure())
        print(json.dumps(result, indent=2))
    except Exception as error:
        print('BLOCKED: ' + str(error), file=sys.stderr)
        sys.exit(1)
