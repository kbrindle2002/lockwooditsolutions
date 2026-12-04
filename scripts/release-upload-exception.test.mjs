import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {RELEASE_PARENT,RELEASE_PARENT_TREE,PRIOR_RUNS,releasePublicationException,waiveReleaseRun,completeReleaseHistory} from './release-upload-exception.mjs';
function fixture() {
  return {env:{LITS_RELEASE_UPLOAD_TREE:'a'.repeat(40),GITHUB_REPOSITORY:'kbrindle2002/lockwooditsolutions',GITHUB_EVENT_NAME:'push',GITHUB_REF:'refs/heads/main',GITHUB_RUN_ATTEMPT:'1',GITHUB_SHA:'b'.repeat(40)},
    identity:{tree:'a'.repeat(40),head:'b'.repeat(40),parents:[RELEASE_PARENT],parentTree:RELEASE_PARENT_TREE}};
}
const prior=()=>PRIOR_RUNS.map(r=>({...r,head_branch:'main',event:'push',run_attempt:1,status:'completed'}));
test('exact publication and three exact prior runs accepted',()=>{
  const f=fixture();assert.equal(releasePublicationException(f.env,f.identity),true);
  const seen=new Set();for(const r of prior()) waiveReleaseRun(r,seen);completeReleaseHistory(seen);
});
for(const [name,mutate] of Object.entries({retry:f=>f.env.GITHUB_RUN_ATTEMPT='2',parent:f=>f.identity.parents=['c'.repeat(40)],
  merge:f=>f.identity.parents.push('c'.repeat(40)),tree:f=>f.identity.parentTree='c'.repeat(40),
  event:f=>f.env.GITHUB_EVENT_NAME='pull_request',branch:f=>f.env.GITHUB_REF='refs/heads/other',
  repository:f=>f.env.GITHUB_REPOSITORY='other/repo',commit:f=>f.env.GITHUB_SHA='c'.repeat(40)}))
  test(`rejects changed ${name}`,()=>{const f=fixture();mutate(f);assert.throws(()=>releasePublicationException(f.env,f.identity));});
test('unset or different approved tree grants no exception',()=>{
  const f=fixture();f.env.LITS_RELEASE_UPLOAD_TREE='c'.repeat(40);assert.equal(releasePublicationException(f.env,f.identity),false);
  delete f.env.LITS_RELEASE_UPLOAD_TREE;assert.equal(releasePublicationException(f.env,f.identity),false);
});
for(const [key,value] of Object.entries({id:123,head_sha:'c'.repeat(40),head_branch:'other',event:'pull_request',run_attempt:2,status:'in_progress',conclusion:'cancelled'}))
  test(`rejects changed prior ${key}`,()=>assert.throws(()=>waiveReleaseRun({...prior()[0],[key]:value},new Set())));
test('rejects duplicate and missing prior runs',()=>{
  const seen=new Set();waiveReleaseRun(prior()[0],seen);assert.throws(()=>waiveReleaseRun(prior()[0],seen));assert.throws(()=>completeReleaseHistory(seen));
});
function cli(mode) {
  const f=fixture();
  const program=`
    import cp from 'node:child_process';import {syncBuiltinESMExports} from 'node:module';
    const f=${JSON.stringify(f)};
    cp.execFileSync=(command,args)=>{
      if(command!=='git') throw Error('Unexpected process');
      if(args.join(' ')==='rev-parse HEAD') return f.identity.head;
      if(args.join(' ')==='rev-parse HEAD^{tree}') return f.identity.tree;
      if(args[0]==='cat-file') return 'tree '+f.identity.tree+'\\nparent '+f.identity.parents[0]+'\\n\\nmessage';
      if(args[1]===f.identity.parents[0]+'^{tree}') return f.identity.parentTree;
      throw Error('Unexpected git read');
    };syncBuiltinESMExports();
    Object.assign(process.env,f.env,{GITHUB_TOKEN:'synthetic',GITHUB_RUN_ID:'999'});process.argv[2]='frequency';
    const created_at=new Date(Date.now()-1000).toISOString();
    let runs=[{id:999,created_at},...${JSON.stringify(prior())}.map(r=>({...r,created_at}))];
    const mode=${JSON.stringify(mode)};
    if(mode==='additional') runs.push({...runs[1],id:998});
    if(mode==='missing') runs.pop();
    if(mode==='duplicate') runs.push(runs[1]);
    if(mode==='retry') process.env.GITHUB_RUN_ATTEMPT='2';
    globalThis.fetch=async(url,options)=>{
      if(!url.startsWith('https://api.github.com/repos/kbrindle2002/lockwooditsolutions/actions/runs?')||options.redirect!=='error') throw Error('Unexpected request');
      return {ok:mode!=='http-error',json:async()=>({total_count:runs.length+(mode==='incomplete'?1:0),workflow_runs:runs})};
    };await import('./check-artifact-limits.mjs');
  `;
  return spawnSync(process.execPath,['--input-type=module','-e',program],{cwd:new URL('.',import.meta.url),encoding:'utf8',timeout:10000,env:{}});
}
test('frequency CLI accepts exact release exception offline',()=>{const r=cli('ok');assert.equal(r.status,0,r.stderr);});
for(const mode of ['additional','missing','duplicate','retry','http-error','incomplete'])
  test(`frequency CLI rejects ${mode}`,()=>assert.notEqual(cli(mode).status,0));
