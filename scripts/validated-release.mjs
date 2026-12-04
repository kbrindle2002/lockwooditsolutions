import {pathToFileURL} from 'node:url';
export const RELEASE = Object.freeze({
  repository:'kbrindle2002/lockwooditsolutions',
  commit:'bbf72c1930dff37a0b092710f1303152948f1940',
  run:47319023576, attempt:1, artifact:15830574934,
  archive:'sha256:5f1b4ce9a3275a72acfb23d13c96247b79d590f940042c930690d4013cf403b5',
  manifest:'5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde',
});
export function validateMetadata(run, artifact, jobs, now=Date.now()) {
  if (run.id!==RELEASE.run || run.head_sha!==RELEASE.commit || run.run_attempt!==RELEASE.attempt ||
      run.repository?.full_name!==RELEASE.repository || run.head_repository?.full_name!==RELEASE.repository ||
      run.head_branch!=='main' || run.event!=='push' || run.status!=='completed' || run.conclusion!=='success' ||
      run.path!=='.github/workflows/azure-static-web-apps.yml') throw Error('Wrong validation source/run');
  if (artifact.id!==RELEASE.artifact || artifact.name!==`validated-site-${RELEASE.run}-${RELEASE.attempt}` ||
      artifact.digest!==RELEASE.archive || artifact.expired!==false ||
      !Number.isFinite(Date.parse(artifact.expires_at)) || Date.parse(artifact.expires_at)<=now ||
      artifact.workflow_run?.id!==RELEASE.run || artifact.workflow_run?.head_sha!==RELEASE.commit) throw Error('Wrong, changed or expired artifact');
  if (jobs.total_count!==jobs.jobs?.length || jobs.jobs.length!==4 ||
      ['rollback-checks','Validate website and API'].some(name=>!jobs.jobs.some(j=>j.name===name && j.conclusion==='success')) ||
      ['deploy','close_preview'].some(name=>!jobs.jobs.some(j=>j.name===name && j.conclusion==='skipped'))) throw Error('Validation jobs mismatch');
  return 'Exact validated source, artifact identity and expiry verified';
}
async function main() {
  if(process.env.GITHUB_REPOSITORY!==RELEASE.repository || !process.env.GH_TOKEN) throw Error('Invalid repository/auth context');
  async function read(path) {
    const r=await fetch(`https://api.github.com/repos/${RELEASE.repository}/${path}`,{
      headers:{Accept:'application/vnd.github+json',Authorization:`Bearer ${process.env.GH_TOKEN}`},
      redirect:'error',signal:AbortSignal.timeout(15000)});
    if(!r.ok) throw Error(`Cannot read artifact provenance: HTTP ${r.status}`);
    return r.json();
  }
  const [run,artifact,jobs]=await Promise.all([
    read(`actions/runs/${RELEASE.run}`),read(`actions/artifacts/${RELEASE.artifact}`),read(`actions/runs/${RELEASE.run}/jobs?per_page=100`)]);
  console.log(validateMetadata(run,artifact,jobs));
  console.log(`Owner approval for this deployment run: APPROVE OWNER lits-production ${RELEASE.commit} ${RELEASE.manifest} run:${process.env.GITHUB_RUN_ID} attempt:${process.env.GITHUB_RUN_ATTEMPT}`);
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) await main();
