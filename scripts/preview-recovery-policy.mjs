import {approvalComment, validateOwnerApproval} from './deployment-policy.mjs';
import {pathToFileURL} from 'node:url';
export const PREVIEW = Object.freeze({name:'recovery-bbf72c1',
  commit:'bbf72c1930dff37a0b092710f1303152948f1940',
  digest:'5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde'});
export function previewApproval(context) {
  return `APPROVE PREVIEW RECOVERY lits-production ${PREVIEW.name} ${PREVIEW.commit} ${PREVIEW.digest} run:${context.run} attempt:${context.attempt}`;
}
export function validatePreviewApproval(context,settings,policies,reviews) {
  if(context.repository!=='kbrindle2002/lockwooditsolutions' || context.environment!=='lits-production' ||
      context.commit!==PREVIEW.commit || context.digest!==PREVIEW.digest || context.target!==PREVIEW.name ||
      settings?.id!==29526322689 || !Array.isArray(reviews)) throw Error('Wrong preview recovery identity');
  // Reuse the existing owner/environment/rejection checks, only after matching the
  // more specific preview approval. Ordinary production approval cannot authorize it.
  const converted=reviews.map(r=>r?.comment?.trim()===previewApproval(context)
    ? {...r,comment:approvalComment(context)} : {...r,comment:''});
  return validateOwnerApproval(context,settings,policies,converted);
}
export function validatePreviewUrl(value) {
  const url=new URL(value);
  if(url.protocol!=='https:' || url.username || url.password || url.port || url.search || url.hash ||
      url.pathname!=='/' || !url.hostname.startsWith('wonderful-pebble-079a29c10-recovery-bbf72c1.') ||
      !url.hostname.endsWith('.azurestaticapps.net')) throw Error('Unexpected preview URL; stop');
  return url.origin;
}
// Preparation only: returns an explicit cleanup command; never executes it.
export function previewCleanupCommand(target) {
  if(target!==PREVIEW.name) throw Error('Cleanup restricted to named rehearsal preview');
  return ['az','staticwebapp','environment','delete','--name','lits-website',
    '--resource-group','LockwoodITS-RG','--subscription','11c0df7d-0040-485d-ad7f-1a48a8e0061f',
    '--environment-name',PREVIEW.name,'--yes'];
}
async function main() {
  const env=process.env;
  if(env.GITHUB_REPOSITORY!=='kbrindle2002/lockwooditsolutions' || env.GITHUB_REF!=='refs/heads/main' ||
      env.LITS_DEPLOYMENT_ENABLED!=='false' || env.LITS_PREVIEW_REHEARSAL_ENABLED!=='true' ||
      !/^[1-9]\d*$/.test(env.GITHUB_RUN_ID||'') || !/^[1-9]\d*$/.test(env.GITHUB_RUN_ATTEMPT||'') || !env.GH_TOKEN)
    throw Error('Preview rehearsal context/locks invalid');
  async function read(path) {
    const r=await fetch(`https://api.github.com/repos/kbrindle2002/lockwooditsolutions/${path}`,{
      headers:{Accept:'application/vnd.github+json',Authorization:`Bearer ${env.GH_TOKEN}`},
      redirect:'error',signal:AbortSignal.timeout(10000)});
    if(!r.ok) throw Error('Cannot verify preview approval metadata');return r.json();
  }
  const [settings,policies,reviews]=await Promise.all([
    read('environments/lits-production'),read('environments/lits-production/deployment-branch-policies?per_page=100'),
    read(`actions/runs/${env.GITHUB_RUN_ID}/approvals`)]);
  console.log(validatePreviewApproval({repository:env.GITHUB_REPOSITORY,environment:'lits-production',
    commit:PREVIEW.commit,digest:PREVIEW.digest,target:PREVIEW.name,run:env.GITHUB_RUN_ID,attempt:env.GITHUB_RUN_ATTEMPT},settings,policies,reviews));
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) await main();
