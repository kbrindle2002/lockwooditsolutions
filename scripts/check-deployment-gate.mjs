// Future CI-only metadata requests. Offline tests exercise the pure policy module.
import { BRANCHES, validateOwnerApproval } from './deployment-policy.mjs';

const environment = process.env.LITS_ENVIRONMENT;
const repository = process.env.GITHUB_REPOSITORY;
const run = process.env.GITHUB_RUN_ID;
if (!Object.hasOwn(BRANCHES, environment || '') || repository !== 'kbrindle2002/lockwooditsolutions' ||
    !/^[1-9]\d*$/.test(run || '') || !process.env.GH_TOKEN) throw new Error('Missing or invalid gate context');

async function read(path) {
  const response = await fetch(`https://api.github.com/repos/${repository}/${path}`, {
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${process.env.GH_TOKEN}` },
    redirect: 'error', signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new Error(`Cannot verify deployment approval metadata (HTTP ${response.status})`);
  return response.json();
}
const prefix = `environments/${encodeURIComponent(environment)}`;
const settings = await read(prefix);
const policies = await read(`${prefix}/deployment-branch-policies?per_page=100`);
const reviews = await read(`actions/runs/${run}/approvals`);
console.log(validateOwnerApproval({
  environment, repository, run, attempt: process.env.GITHUB_RUN_ATTEMPT,
  commit: process.env.GITHUB_SHA,
  digest: environment === 'lits-preview-cleanup' ? 'cleanup' : process.env.LITS_MANIFEST_SHA256,
}, settings, policies, reviews));
