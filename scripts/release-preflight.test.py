import sys
sys.dont_write_bytecode = True
import importlib.util
import base64
import copy
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
import zipfile

def denied(*args, **kwargs):
    raise AssertionError('Live services and processes prohibited in these tests')
socket.socket = denied
socket.create_connection = denied
spec = importlib.util.spec_from_file_location('preflight', Path(__file__).with_name('release-preflight.py'))
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)
p.subprocess.Popen = denied

def package(commit, count=172):
    files = {'app/index.html': b'example', 'app/staticwebapp.config.json': b'{}', 'api/contacts-create/index.js': b'mock'}
    files.update({f'app/{i}.html': b'fixture' for i in range(count-3)})
    manifest = json.dumps({'schemaVersion': 1, 'commit': commit,
        'files': [{'path': n, 'sha256': p.sha(b)} for n,b in files.items()]}).encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as z:
        for n,b in files.items(): z.writestr(n,b)
        z.writestr('manifest.json',manifest)
    return stream.getvalue(), p.sha(manifest)

class Fixture:
    def __init__(self):
        self.commit = 'a'*40
        self.archive, self.manifest = package(self.commit)
        self.rollback, self.rollback_manifest = package(p.BASELINE)
        self.data = {'commits/main': {'sha': self.commit}, 'actions/variables': {'variables': [
            {'name':'LITS_DEPLOYMENT_ENABLED','value':'false'},{'name':'LITS_PREVIEW_REHEARSAL_ENABLED','value':'false'},
            {'name':'LITS_PRODUCTION_RECOVERY_REHEARSAL_ENABLED','value':'false'}]}}
        for name,job,condition in [('production-outage-rehearsal.yml','rehearsal',p.PRODUCTION_REHEARSAL_CONDITION),
                ('production-recovery-rehearsal.yml','restore','false && '+p.PRODUCTION_REHEARSAL_CONDITION)]:
            self.data['contents/.github/workflows/'+name]={'content':base64.b64encode(
                f'jobs:\n  {job}:\n    if: {condition}\n'.encode()).decode()}
        for name,job in [('azure-static-web-apps.yml','close_preview'),('rollback.yml','rollback')]:
            condition="false && vars.LITS_DEPLOYMENT_ENABLED == 'true'"
            if job=='rollback': condition+=" && github.ref == 'refs/heads/main'"
            text=f"jobs:\n  {job}:\n    if: {condition}\n" + '# lits-production-bbf72c1 prepare-production-recovery.py\n'
            self.data['contents/.github/workflows/'+name]={'content':base64.b64encode(text.encode()).decode()}
        for e,branches in p.BRANCHES.items():
            self.data['environments/'+e] = {'name':e,'id':29526322689 if e=='lits-production' else 42,'can_admins_bypass':False,
                'deployment_branch_policy':{'protected_branches':False,'custom_branch_policies':True},
                'protection_rules':[{'type':'required_reviewers','prevent_self_review':False,
                    'reviewers':[{'type':'User','reviewer':{'login':'kbrindle2002','id':6154415}}]}]}
            self.data[f'environments/{e}/deployment-branch-policies'] = {'total_count':len(branches),
                'branch_policies':[{'name':b,'type':'branch'} for b in branches]}
            self.data[f'environments/{e}/secrets/LITS_SWA_DEPLOYMENT_TOKEN'] = {'name':'LITS_SWA_DEPLOYMENT_TOKEN'}
        self.data['actions/runs?per_page=100'] = {'total_count':1,'workflow_runs':[{'id':123,
            'head_sha':self.commit,'path':'.github/workflows/azure-static-web-apps.yml','event':'push',
            'head_branch':'main','status':'completed','conclusion':'success','run_attempt':1,'created_at':'2026-12-04T05:00:00Z'}]}
        self.data[f'actions/runs/{p.VALIDATION_RUN}']={'id':p.VALIDATION_RUN,'head_sha':p.BASELINE,'status':'completed','conclusion':'success','run_attempt':1}
        self.data[f'actions/runs/{p.DEPLOYMENT_RUN}']={'id':p.DEPLOYMENT_RUN,'head_sha':p.CONTROLLER,
            'path':'.github/workflows/deploy-validated.yml','event':'workflow_dispatch','head_branch':'main',
            'run_attempt':1,'status':'completed','conclusion':'success'}
        self.data[f'actions/runs/{p.DEPLOYMENT_RUN}/jobs']={'total_count':2,'jobs':[
            {'name':'verify','conclusion':'success'},{'name':'deploy','conclusion':'success'}]}
        self.data[f'actions/runs/{p.DEPLOYMENT_RUN}/approvals']=[{'state':'approved',
            'comment':f'APPROVE OWNER lits-production {p.BASELINE} {self.rollback_manifest} run:{p.DEPLOYMENT_RUN} attempt:1',
            'user':{'id':6154415,'login':'kbrindle2002'},'environments':[{'id':29526322689,'name':'lits-production'}]}]
        self.data[f'releases/tags/{p.RELEASE_TAG}']={'target_commitish':p.BASELINE,'assets':[
            {'name':p.ASSET_NAME,'digest':'sha256:'+p.sha(self.rollback)}]}
        self.data[f'actions/runs/{p.REHEARSAL_RUN}']={'id':p.REHEARSAL_RUN,'head_sha':p.REHEARSAL_CONTROLLER,
            'path':'.github/workflows/preview-recovery.yml','event':'workflow_dispatch','head_branch':'main',
            'run_attempt':1,'status':'completed','conclusion':'success'}
        self.data[f'actions/runs/{p.REHEARSAL_RUN}/jobs']={'total_count':2,'jobs':[
            {'name':'verify','conclusion':'success'},{'name':'rehearse','conclusion':'success'}]}
        self.data[f'actions/runs/{p.REHEARSAL_RUN}/approvals']=[{'state':'approved',
            'comment':f'APPROVE PREVIEW RECOVERY lits-production {p.PREVIEW_NAME} {p.BASELINE} {self.rollback_manifest} run:{p.REHEARSAL_RUN} attempt:1',
            'user':{'id':6154415,'login':'kbrindle2002'},'environments':[{'id':29526322689,'name':'lits-production'}]}]
        self.azure_environments=[{'name':'default','status':'Ready','hostname':p.PRODUCTION_HOST,'lastUpdatedOn':p.PRODUCTION_UPDATED}]
        self.data[f'actions/runs/{p.PRODUCTION_REHEARSAL_RUN}']={'id':p.PRODUCTION_REHEARSAL_RUN,
            'head_sha':p.PRODUCTION_REHEARSAL_CONTROLLER,'path':'.github/workflows/production-outage-rehearsal.yml',
            'event':'workflow_dispatch','head_branch':'main','run_attempt':1,'status':'completed','conclusion':'success'}
        self.data[f'actions/runs/{p.PRODUCTION_REHEARSAL_RUN}/jobs']={'total_count':1,'jobs':[
            {'name':'rehearsal','conclusion':'success','steps':[
                {'name':name,'status':'completed','conclusion':'success'} for name in p.PRODUCTION_REHEARSAL_STEPS]}]}
        self.data[f'actions/runs/{p.PRODUCTION_REHEARSAL_RUN}/approvals']=[{'state':'approved',
            'comment':f'APPROVE OWNER lits-production {p.BASELINE} {self.rollback_manifest} run:{p.PRODUCTION_REHEARSAL_RUN} attempt:1',
            'user':{'id':6154415,'login':'kbrindle2002'},'environments':[{'id':29526322689,'name':'lits-production'}]}]
    def environments(self): return copy.deepcopy(self.azure_environments)
    def read(self, endpoint): return copy.deepcopy(self.data[endpoint])
    def recovery(self): return self.rollback

class Tests(unittest.TestCase):
    def run_fixture(self, mutate=None, now=None):
        f=Fixture()
        if mutate: mutate(f)
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/'rollback.zip'; archive.write_bytes(f.rollback)
            with patch.object(p,'ROLLBACK_HASH',p.sha(f.rollback)), patch.object(p,'MANIFEST_HASH',f.rollback_manifest), \
                 patch.object(p.subprocess,'run',denied):
                return p.check(f,archive,now or datetime(2026,12,4,6,tzinfo=timezone.utc),azure=f)
    def test_stops_at_approval(self):
        r=self.run_fixture(); self.assertTrue(r['status'].startswith('PASS')); self.assertEqual(r['live_release'],p.BASELINE); self.assertNotEqual(r['repository_head'],r['live_release'])
        self.assertEqual(r['next_artifact_upload_after'],'2026-12-05T05:00:00+00:00')
    def test_rejects_unsafe_or_stale_states(self):
        changes = {
            'preview_flag':lambda f:f.data['actions/variables']['variables'][1].update(value='true'),
            'failed_rehearsal':lambda f:f.data[f'actions/runs/{p.REHEARSAL_RUN}'].update(conclusion='failure'),
            'wrong_rehearsal_source':lambda f:f.data[f'actions/runs/{p.REHEARSAL_RUN}'].update(head_sha='a'*40),
            'rehearsal_retry':lambda f:f.data[f'actions/runs/{p.REHEARSAL_RUN}'].update(run_attempt=2),
            'preview_still_exists':lambda f:f.azure_environments.append({'name':p.PREVIEW_NAME}),
            'production_changed':lambda f:f.azure_environments[0].update(lastUpdatedOn='2027-01-01'),
            'production_unhealthy':lambda f:f.azure_environments[0].update(status='Failed'),
            'missing_preview_approval':lambda f:f.data[f'actions/runs/{p.REHEARSAL_RUN}/approvals'].clear(),
            'wrong_preview_target':lambda f:f.data[f'actions/runs/{p.REHEARSAL_RUN}/approvals'][0].update(comment='wrong'),
            'failed_preview_verification':lambda f:f.data[f'actions/runs/{p.REHEARSAL_RUN}/jobs']['jobs'][1].update(conclusion='failure'),
            'enabled':lambda f:f.data['actions/variables']['variables'][0].update(value='true'),
            'temporary_exception':lambda f:f.data['actions/variables']['variables'].append({'name':'LITS_RELEASE_UPLOAD_TREE','value':'a'*40}),
            'missing_lock':lambda f:f.data['contents/.github/workflows/rollback.yml'].update(content=''),
            'failed_validation':lambda f:f.data[f'actions/runs/{p.VALIDATION_RUN}'].update(conclusion='failure'),
            'failed_deployment':lambda f:f.data[f'actions/runs/{p.DEPLOYMENT_RUN}'].update(conclusion='failure'),
            'wrong_controller':lambda f:f.data[f'actions/runs/{p.DEPLOYMENT_RUN}'].update(head_sha='c'*40),
            'active_run':lambda f:f.data['actions/runs?per_page=100']['workflow_runs'][0].update(status='in_progress'),
            'failed_job':lambda f:f.data[f'actions/runs/{p.DEPLOYMENT_RUN}/jobs']['jobs'][1].update(conclusion='failure'),
            'missing_approval':lambda f:f.data[f'actions/runs/{p.DEPLOYMENT_RUN}/approvals'].clear(),
            'wrong_approval':lambda f:f.data[f'actions/runs/{p.DEPLOYMENT_RUN}/approvals'][0].update(comment='APPROVE'),
            'wrong_owner':lambda f:f.data[f'actions/runs/{p.DEPLOYMENT_RUN}/approvals'][0]['user'].update(id=1),
            'wrong_environment':lambda f:f.data[f'actions/runs/{p.DEPLOYMENT_RUN}/approvals'][0]['environments'][0].update(id=1),
            'wrong_recovery':lambda f:f.data[f'releases/tags/{p.RELEASE_TAG}'].update(target_commitish='b'*40),
            'wrong_digest':lambda f:f.data[f'releases/tags/{p.RELEASE_TAG}']['assets'][0].update(digest='bad'),
            'altered_remote_zip':lambda f:setattr(f,'recovery',lambda:b'altered'),
            'missing_secret':lambda f:f.data['environments/lits-production/secrets/LITS_SWA_DEPLOYMENT_TOKEN'].update(name='wrong'),
            'broadened_branches':lambda f:f.data['environments/lits-production/deployment-branch-policies']['branch_policies'][0].update(name='*'),
            'bypass':lambda f:f.data['environments/lits-production'].update(can_admins_bypass=True),
        }
        for name,change in changes.items():
            with self.subTest(name=name), self.assertRaises(ValueError): self.run_fixture(change)
    def test_new_repository_head_does_not_change_live_identity(self):
        r=self.run_fixture(lambda f:f.data['commits/main'].update(sha='c'*40))
        self.assertEqual(r['live_release'],p.BASELINE)
        self.assertEqual(r['repository_head'],'c'*40)
    def test_no_expiring_actions_artifact_dependency(self):
        # Fixture provides no Actions artifact metadata/download endpoint at all.
        self.assertEqual(self.run_fixture(now=datetime(2030,1,1,tzinfo=timezone.utc))['recovery_source'],p.RELEASE_TAG+'/'+p.ASSET_NAME)
    def test_completed_evidence_is_reported_without_new_email(self):
        r=self.run_fixture()
        self.assertEqual(r['email_delivery']['request_id'],'57374797-fb9f-4cbf-97d8-e6512a638eb5')
        self.assertIn('owner-provided inbox screenshot',r['email_delivery']['status'])
        self.assertEqual(r['preview_recovery']['run'],47357320397)
        self.assertEqual(r['preview_recovery']['cleanup'],'preview absent')
        self.assertIn('not production-outage recovery',r['preview_recovery']['scope'])
        self.assertFalse(any('has not been retested' in gap or 'Azure recovery has not been executed' in gap for gap in r['remaining']))
        self.assertEqual(r['production_recovery']['run'],47394048616)
        self.assertEqual(r['production_recovery']['restored_last_updated'],'2026-12-04T18:07:52.681932+00:00')
        self.assertIn('not a broader Azure outage',r['production_recovery']['scope'])
        self.assertIn('all three flags disabled',r['status'])
    def test_production_rehearsal_failures_are_rejected(self):
        run=f'actions/runs/{p.PRODUCTION_REHEARSAL_RUN}'
        for key,value in [('id',47392451328),('head_sha','b'*40),('path','.github/workflows/preview-recovery.yml'),
                ('event','push'),('head_branch','other'),('run_attempt',2),('status','in_progress'),('conclusion','failure')]:
            with self.subTest(field=key),self.assertRaises(ValueError):
                self.run_fixture(lambda f:f.data[run].update({key:value}))
        for value in ['true','',None]:
            with self.subTest(flag=value),self.assertRaises(ValueError):
                self.run_fixture(lambda f:f.data['actions/variables']['variables'][2].update(value=value))
        with self.assertRaises(ValueError):
            self.run_fixture(lambda f:f.data['actions/variables']['variables'].pop())
        for i in range(len(p.PRODUCTION_REHEARSAL_STEPS)):
            for outcome in ['failure','skipped']:
                with self.subTest(step=i,outcome=outcome),self.assertRaises(ValueError):
                    self.run_fixture(lambda f:f.data[run+'/jobs']['jobs'][0]['steps'][i].update(conclusion=outcome))
        # A masked observation error must still be rejected through the final report.
        with self.assertRaises(ValueError):
            self.run_fixture(lambda f:f.data[run+'/jobs']['jobs'][0]['steps'][-1].update(conclusion='failure'))
        with self.assertRaises(ValueError):
            self.run_fixture(lambda f:f.data[run+'/jobs']['jobs'][0]['steps'].pop())
        with self.assertRaises(ValueError):
            self.run_fixture(lambda f:f.data[run+'/jobs']['jobs'].append(copy.deepcopy(f.data[run+'/jobs']['jobs'][0])))
        for mutate in [lambda f:f.data[run+'/approvals'].clear(),
                lambda f:f.data[run+'/approvals'][0].update(comment='wrong'),
                lambda f:f.data[run+'/approvals'][0]['user'].update(id=1),
                lambda f:f.data[run+'/approvals'][0]['environments'][0].update(id=1),
                lambda f:f.data[run+'/approvals'][0].update(state='rejected'),
                lambda f:f.azure_environments[0].update(lastUpdatedOn='2026-12-04T13:16:35.412272+00:00')]:
            with self.assertRaises(ValueError):self.run_fixture(mutate)
    def test_changed_rehearsal_gates_rejected(self):
        for name,job in [('production-outage-rehearsal.yml','rehearsal'),('production-recovery-rehearsal.yml','restore')]:
            with self.subTest(name=name),self.assertRaises(ValueError):
                self.run_fixture(lambda f:f.data['contents/.github/workflows/'+name].update(
                    content=base64.b64encode(f'jobs:\n  {job}:\n    if: true\n'.encode()).decode()))
    def test_azure_transport_is_only_fixed_environment_list(self):
        import types
        calls=[]
        def transport(args,**kwargs):
            calls.append(args);return types.SimpleNamespace(returncode=0,stdout=b'[]')
        with patch.object(p.subprocess,'run',transport):
            self.assertEqual(p.ReadOnlyAzure().environments(),[])
        self.assertIn('list',calls[0]);self.assertIn('11c0df7d-0040-485d-ad7f-1a48a8e0061f',calls[0])
        self.assertFalse(any(x in calls[0] for x in ['delete','set','secrets','deploy']))
    def test_comments_cannot_satisfy_lock(self):
        with self.assertRaises(ValueError):
            p.job_condition("# false && vars.LITS_DEPLOYMENT_ENABLED == 'true'",'rollback')
    def test_client_performs_only_explicit_get(self):
        import types
        calls=[]
        def transport(args,**kwargs):
            calls.append(args)
            return types.SimpleNamespace(returncode=0,stdout=b'{"sha":"fixture"}')
        with patch.object(p.subprocess,'run',transport):
            self.assertEqual(p.ReadOnlyGitHub().read('commits/main')['sha'],'fixture')
        self.assertEqual(calls,[['gh','api','--method','GET','repos/'+p.REPO+'/commits/main']])
    def test_new_evidence_endpoints_use_only_get(self):
        import types
        calls=[]
        endpoints=[f'actions/runs/{p.PRODUCTION_REHEARSAL_RUN}',
                   f'actions/runs/{p.PRODUCTION_REHEARSAL_RUN}/approvals',
                   f'actions/runs/{p.PRODUCTION_REHEARSAL_RUN}/jobs',
                   'contents/.github/workflows/production-outage-rehearsal.yml',
                   'contents/.github/workflows/production-recovery-rehearsal.yml']
        def transport(args,**kwargs):
            calls.append(args);return types.SimpleNamespace(returncode=0,stdout=b'{}')
        with patch.object(p.subprocess,'run',transport):
            for endpoint in endpoints:p.ReadOnlyGitHub().read(endpoint)
        self.assertEqual(calls,[['gh','api','--method','GET','repos/'+p.REPO+'/'+e] for e in endpoints])
    def test_client_rejects_write_endpoints_without_process(self):
        with patch.object(p.subprocess,'run',denied), self.assertRaises(ValueError):
            p.ReadOnlyGitHub().read('actions/secrets')

if __name__=='__main__': unittest.main()
