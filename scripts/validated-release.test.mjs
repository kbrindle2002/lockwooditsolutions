import test from 'node:test';
import assert from 'node:assert/strict';
import {RELEASE as R,validateMetadata} from './validated-release.mjs';
import {OWNER,approvalComment,validateOwnerApproval} from './deployment-policy.mjs';
function fixture(){return {
  run:{id:R.run,head_sha:R.commit,run_attempt:1,repository:{full_name:R.repository},head_repository:{full_name:R.repository},head_branch:'main',event:'push',status:'completed',conclusion:'success',path:'.github/workflows/azure-static-web-apps.yml'},
  artifact:{id:R.artifact,name:`validated-site-${R.run}-1`,digest:R.archive,expired:false,expires_at:'2026-12-07T10:47:18Z',workflow_run:{id:R.run,head_sha:R.commit}},
  jobs:{total_count:4,jobs:[{name:'rollback-checks',conclusion:'success'},{name:'Validate website and API',conclusion:'success'},{name:'deploy',conclusion:'skipped'},{name:'close_preview',conclusion:'skipped'}]}};}
const now=Date.parse('2026-12-04T06:00:00Z');
const check=f=>validateMetadata(f.run,f.artifact,f.jobs,now);
test('owner approval binds original artifact to current deployment run and attempt',()=>{
  const c={environment:'lits-production',repository:R.repository,commit:R.commit,digest:R.manifest,run:'999',attempt:'1'};
  const settings={name:'lits-production',id:29526322689,can_admins_bypass:false,
    deployment_branch_policy:{protected_branches:false,custom_branch_policies:true},
    protection_rules:[{type:'required_reviewers',prevent_self_review:false,reviewers:[{type:'User',reviewer:{...OWNER}}]}]};
  const policies={total_count:1,branch_policies:[{name:'main',type:'branch'}]};
  const reviews=[{state:'approved',comment:approvalComment(c),user:{type:'User',...OWNER},environments:[{id:settings.id,name:c.environment}]}];
  assert.doesNotThrow(()=>validateOwnerApproval(c,settings,policies,reviews));
  for(const changed of [{commit:'a'.repeat(40)},{digest:'b'.repeat(64)},{run:String(R.run)},{attempt:'2'}])
    assert.throws(()=>validateOwnerApproval({...c,...changed},settings,policies,reviews));
});
test('exact validated artifact accepted without networking',()=>assert.match(check(fixture()),/verified/));
for(const [name,mutate] of Object.entries({
  commit:f=>f.run.head_sha='a'.repeat(40), run:f=>f.run.id++, attempt:f=>f.run.run_attempt++,
  repository:f=>f.run.repository.full_name='other/repo', fork:f=>f.run.head_repository.full_name='other/repo',
  branch:f=>f.run.head_branch='other', event:f=>f.run.event='pull_request', failed:f=>f.run.conclusion='failure',
  workflow:f=>f.run.path='other.yml', artifact:f=>f.artifact.id++, name:f=>f.artifact.name='other',
  digest:f=>f.artifact.digest='sha256:'+'a'.repeat(64), expired:f=>f.artifact.expired=true,
  expiry:f=>f.artifact.expires_at='2026-12-04T05:00:00Z', malformedExpiry:f=>f.artifact.expires_at='bad',
  artifactCommit:f=>f.artifact.workflow_run.head_sha='a'.repeat(40), artifactRun:f=>f.artifact.workflow_run.id++,
  incompleteJobs:f=>f.jobs.total_count++, deployed:f=>f.jobs.jobs[2].conclusion='success',
  failedTests:f=>f.jobs.jobs[0].conclusion='failure',
}))test(`rejects ${name}`,()=>{const f=fixture();mutate(f);assert.throws(()=>check(f));});

test('rejects retired 3da400e artifact identity',()=>{
  const f=fixture();f.run.head_sha='3da400e54ad3304f0cbb8ad467d5e3d7d75d69d3';f.run.id=47277990103;
  f.artifact.id=15814074458;assert.throws(()=>check(f));
});
