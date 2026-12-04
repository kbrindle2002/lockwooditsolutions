import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {rollbackPublicationException, isWaivedRollbackRun} from './rollback-upload-exception.mjs';
function fixture() {
  return {env:{LITS_ROLLBACK_UPLOAD_TREE:'a'.repeat(40),GITHUB_REPOSITORY:'kbrindle2002/lockwooditsolutions',GITHUB_EVENT_NAME:'push',GITHUB_REF:'refs/heads/main',GITHUB_RUN_ATTEMPT:'1',GITHUB_SHA:'b'.repeat(40)},
    identity:{tree:'a'.repeat(40),head:'b'.repeat(40),parents:['d999a6e1c4f3de9e17de8a7994b1ff9431d8cbb0'],parentTree:'a93049bb880f019538d6c02c90649039e410487b'}};
}
test('exact publication accepted',()=>{const f=fixture();assert.equal(rollbackPublicationException(f.env,f.identity),true);});
test('unset exception does not waive history',()=>{const f=fixture();delete f.env.LITS_ROLLBACK_UPLOAD_TREE;assert.equal(rollbackPublicationException(f.env,f.identity),false);});
test('other source tree does not waive history',()=>{const f=fixture();f.identity.tree='c'.repeat(40);assert.equal(rollbackPublicationException(f.env,f.identity),false);});
for (const [name,change] of Object.entries({
  repository:f=>f.env.GITHUB_REPOSITORY='other/repo',
  event:f=>f.env.GITHUB_EVENT_NAME='pull_request',
  branch:f=>f.env.GITHUB_REF='refs/heads/other',
  retry:f=>f.env.GITHUB_RUN_ATTEMPT='2',
  commit:f=>f.env.GITHUB_SHA='c'.repeat(40),
  parent:f=>f.identity.parents=['c'.repeat(40)],
  merge:f=>f.identity.parents.push('c'.repeat(40)),
  baseline:f=>f.identity.parentTree='c'.repeat(40),
  malformed:f=>f.env.LITS_ROLLBACK_UPLOAD_TREE='bad',
})) test(`rejects ${name}`,()=>{const f=fixture();change(f);assert.throws(()=>rollbackPublicationException(f.env,f.identity));});
const prior={id:47266649607,head_sha:'8940b7e6b6d44d04be8684def0057af0f722399e',head_branch:'main',event:'push',run_attempt:1,status:'completed',conclusion:'success'};
test('only exact previous run waived',()=>assert.equal(isWaivedRollbackRun(prior),true));
for (const [key,value] of Object.entries({id:47266649608,head_sha:'c'.repeat(40),head_branch:'other',event:'workflow_dispatch',run_attempt:2,status:'in_progress',conclusion:'failure'}))
  test(`rejects prior run with changed ${key}`,()=>assert.equal(isWaivedRollbackRun({...prior,[key]:value}),false));

function cli(mode) {
  const f=fixture();
  const program=`
    import cp from 'node:child_process';
    import {syncBuiltinESMExports} from 'node:module';
    const f=${JSON.stringify(f)};
    cp.execFileSync=(command,args)=>{
      if(command!=='git') throw Error('Unexpected command');
      if(args.join(' ')==='rev-parse HEAD') return f.identity.head;
      if(args.join(' ')==='rev-parse HEAD^{tree}') return f.identity.tree;
      if(args[0]==='cat-file') return 'tree '+f.identity.tree+'\\nparent '+f.identity.parents[0]+'\\n\\nmessage';
      if(args[1]==='d999a6e1c4f3de9e17de8a7994b1ff9431d8cbb0^{tree}') return f.identity.parentTree;
      throw Error('Unexpected git read');
    }; syncBuiltinESMExports();
    Object.assign(process.env,f.env,{GITHUB_TOKEN:'synthetic',GITHUB_RUN_ID:'999'});
    process.argv[2]='frequency';
    const now=Date.now();
    const own={id:999,created_at:new Date(now-1000).toISOString()};
    const prior={...${JSON.stringify(prior)},created_at:new Date(now-5000).toISOString()};
    let runs=[own,prior];
    const mode=${JSON.stringify(mode)};
    if(mode==='additional') runs.push({...prior,id:998});
    if(mode==='duplicate') runs.push(prior);
    if(mode==='missing-prior') runs=[own];
    if(mode==='missing-own') runs=[prior];
    if(mode==='failed-prior') prior.conclusion='failure';
    if(mode==='retry') process.env.GITHUB_RUN_ATTEMPT='2';
    globalThis.fetch=async(url,opts)=>{
      if(!url.startsWith('https://api.github.com/repos/kbrindle2002/lockwooditsolutions/actions/runs?')||opts.redirect!=='error'||!opts.signal) throw Error('Unexpected request');
      return {ok:mode!=='http-error',json:async()=>({total_count:runs.length+(mode==='incomplete'?1:0),workflow_runs:runs})};
    };
    await import('./check-artifact-limits.mjs');
  `;
  return spawnSync(process.execPath,['--input-type=module','-e',program],{cwd:new URL('.',import.meta.url),encoding:'utf8',timeout:10000,env:{}});
}
test('frequency CLI accepts exact exception with mocked git and history',()=>{const r=cli('ok');assert.equal(r.status,0,r.stderr);});
for(const mode of ['additional','duplicate','missing-prior','missing-own','failed-prior','retry','http-error','incomplete'])
  test(`frequency CLI rejects ${mode}`,()=>{const r=cli(mode);assert.notEqual(r.status,0);assert.doesNotMatch(r.stdout,/reservation passed/);});
