export const RELEASE_PARENT = '50eabe90db8880f95517195635a87cea30ab583a';
export const RELEASE_PARENT_TREE = '2ef07196b77f850b2d68f4487497a31f0ae4cec2';
export const PRIOR_RUNS = Object.freeze([
  Object.freeze({id:47266649607,head_sha:'8940b7e6b6d44d04be8684def0057af0f722399e',conclusion:'success'}),
  Object.freeze({id:47275360930,head_sha:'0a815a67726e2da68e0da2b914233f5c493afa03',conclusion:'success'}),
  Object.freeze({id:47277565062,head_sha:RELEASE_PARENT,conclusion:'failure'}),
]);
export function releasePublicationException(env, identity) {
  const approved=env.LITS_RELEASE_UPLOAD_TREE || '';
  if (!approved) return false;
  if (!/^[a-f0-9]{40}$/.test(approved)) throw Error('Invalid release exception tree');
  if (identity.tree !== approved) return false;
  if (env.GITHUB_REPOSITORY !== 'kbrindle2002/lockwooditsolutions' ||
      env.GITHUB_EVENT_NAME !== 'push' || env.GITHUB_REF !== 'refs/heads/main' ||
      env.GITHUB_RUN_ATTEMPT !== '1' || identity.head !== env.GITHUB_SHA ||
      identity.parents.length !== 1 || identity.parents[0] !== RELEASE_PARENT ||
      identity.parentTree !== RELEASE_PARENT_TREE) throw Error('Release exception identity mismatch');
  return true;
}
export function waiveReleaseRun(run, seen) {
  const expected=PRIOR_RUNS.find(r=>r.id===run.id);
  if (!expected || Object.entries(expected).some(([k,v])=>run[k]!==v) ||
      run.head_branch!=='main' || run.event!=='push' || run.run_attempt!==1 ||
      run.status!=='completed' || seen.has(run.id)) throw Error('Unknown, changed, or duplicate prior run');
  seen.add(run.id);
}
export function completeReleaseHistory(seen) {
  if(seen.size!==PRIOR_RUNS.length || PRIOR_RUNS.some(r=>!seen.has(r.id))) throw Error('Incomplete release exception history');
}
