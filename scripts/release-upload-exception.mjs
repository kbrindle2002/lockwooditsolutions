export const RELEASE_PARENT = '11cad8e443bf50e41d1a3213ddb868d261c8a875';
export const RELEASE_PARENT_TREE = '77579ba2ed65af77e836ee11ffee160f14849a6a';
export const PRIOR_RUNS = Object.freeze([
  Object.freeze({"id":47266649607,"head_sha":"8940b7e6b6d44d04be8684def0057af0f722399e","event":"push","conclusion":"success"}),
  Object.freeze({"id":47275360930,"head_sha":"0a815a67726e2da68e0da2b914233f5c493afa03","event":"push","conclusion":"success"}),
  Object.freeze({"id":47277565062,"head_sha":"50eabe90db8880f95517195635a87cea30ab583a","event":"push","conclusion":"failure"}),
  Object.freeze({"id":47277990103,"head_sha":"3da400e54ad3304f0cbb8ad467d5e3d7d75d69d3","event":"push","conclusion":"success"}),
  Object.freeze({"id":47279663019,"head_sha":"c6b59fbda2c81f2aec06536aa91ebd8863f2f041","event":"push","conclusion":"failure"}),
  Object.freeze({"id":47279663430,"head_sha":"c6b59fbda2c81f2aec06536aa91ebd8863f2f041","event":"workflow_dispatch","conclusion":"success"}),
  Object.freeze({"id":47280432150,"head_sha":"c6b59fbda2c81f2aec06536aa91ebd8863f2f041","event":"workflow_dispatch","conclusion":"failure"}),
  Object.freeze({"id":47318598767,"head_sha":"11cad8e443bf50e41d1a3213ddb868d261c8a875","event":"push","conclusion":"failure"}),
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
      run.head_branch!=='main' || run.run_attempt!==1 ||
      run.status!=='completed' || seen.has(run.id)) throw Error('Unknown, changed, or duplicate prior run');
  seen.add(run.id);
}
export function completeReleaseHistory(seen) {
  if(seen.size!==PRIOR_RUNS.length || PRIOR_RUNS.some(r=>!seen.has(r.id))) throw Error('Incomplete release exception history');
}
