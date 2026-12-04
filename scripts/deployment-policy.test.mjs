import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { OWNER, BRANCHES, approvalComment, validateOwnerApproval } from './deployment-policy.mjs';

// Pure synthetic fixtures: no environment, credentials, fetch, or application imports.
function fixture(environment = 'lits-production') {
  const context = { environment, repository: 'kbrindle2002/lockwooditsolutions', commit: 'a'.repeat(40), digest: environment === 'lits-preview-cleanup' ? 'cleanup' : 'b'.repeat(64), run: '123', attempt: '1' };
  const settings = { id: 42, name: environment, can_admins_bypass: false, deployment_branch_policy: { protected_branches: false, custom_branch_policies: true }, protection_rules: [{ type: 'required_reviewers', prevent_self_review: false, reviewers: [{ type: 'User', reviewer: { ...OWNER } }] }] };
  const branch_policies = BRANCHES[environment].map(name => ({ name, type: 'branch' }));
  return { context, settings, policies: { total_count: branch_policies.length, branch_policies }, reviews: [{ state: 'approved', user: { ...OWNER, type: 'User' }, comment: approvalComment(context), environments: [{ id: 42, name: environment }] }] };
}
function check(f) { return validateOwnerApproval(f.context, f.settings, f.policies, f.reviews); }
test('rollback approval binds the retained baseline rather than the controller commit', () => {
  const f = fixture();
  f.context.commit = '2ef117a2b689c5e27d500956b8d8ff4ffe671ebe';
  f.context.digest = '0391e55050a195023785b7d6d076353409cfa1912b95cfaecae78e115154152d';
  f.reviews[0].comment = approvalComment(f.context);
  assert.doesNotThrow(() => check(f));
  f.context.commit = '8940b7e6b6d44d04be8684def0057af0f722399e';
  assert.throws(() => check(f));
});
for (const environment of Object.keys(BRANCHES)) test(`accepts exact owner approval for ${environment}`, () => assert.match(check(fixture(environment)), /not independent/));
const rejected = {
  'non-owner approver': f => f.reviews[0].user.login = 'someone-else',
  'wrong owner ID': f => f.reviews[0].user.id = 123,
  'bot approval': f => f.reviews[0].user.type = 'Bot',
  'missing approval': f => f.reviews = [],
  'legacy independent comment': f => f.reviews[0].comment = f.reviews[0].comment.replace('APPROVE OWNER', 'APPROVE'),
  'wrong commit': f => f.context.commit = 'c'.repeat(40),
  'wrong manifest': f => f.context.digest = 'c'.repeat(64),
  'wrong run': f => f.context.run = '124',
  'stale attempt': f => f.context.attempt = '2',
  'wrong environment ID': f => f.reviews[0].environments[0].id = 43,
  'wrong environment name': f => f.reviews[0].environments[0].name = 'other',
  'a rejection vetoes approval': f => f.reviews.push({ state: 'rejected', environments: [{ id: 42 }] }),
  'malformed review response': f => f.reviews = {},
  'administrator bypass': f => f.settings.can_admins_bypass = true,
  'missing bypass evidence': f => delete f.settings.can_admins_bypass,
  'self approval disabled': f => f.settings.protection_rules[0].prevent_self_review = true,
  'extra reviewer': f => f.settings.protection_rules[0].reviewers.push({ type: 'User', reviewer: { login: 'other', id: 123 } }),
  'wrong required reviewer': f => f.settings.protection_rules[0].reviewers[0].reviewer.id = 123,
  'unrestricted branches': f => f.settings.deployment_branch_policy = null,
  'unexpected branch': f => f.policies.branch_policies[0].name = '*',
  'tag instead of branch': f => f.policies.branch_policies[0].type = 'tag',
  'incomplete policies': f => f.policies.total_count = 2,
  'wrong repository': f => f.context.repository = 'other/repository',
  'invalid attempt': f => f.context.attempt = '0',
};
for (const [name, mutate] of Object.entries(rejected)) test(`rejects ${name}`, () => { const f = fixture(); mutate(f); assert.throws(() => check(f)); });
test('unrelated environment rejection does not veto this approval', () => { const f = fixture(); f.reviews.push({ state: 'rejected', environments: [{ id: 99, name: 'other' }] }); assert.doesNotThrow(() => check(f)); });
test('cleanup cannot substitute an artifact digest', () => { const f = fixture('lits-preview-cleanup'); f.context.digest = 'b'.repeat(64); assert.throws(() => check(f)); });
test('duplicate cleanup branch policy rejected', () => { const f = fixture('lits-preview-cleanup'); f.policies.branch_policies[1].name = 'main'; assert.throws(() => check(f)); });

function runCli(mode = 'ok') {
  const f = fixture();
  const program = `
    const f = ${JSON.stringify(f)};
    globalThis.fetch = async (url, options) => {
      if (options.redirect !== 'error' || !options.signal) throw Error('Missing request protections');
      const prefix = 'https://api.github.com/repos/kbrindle2002/lockwooditsolutions/';
      const path = url.slice(prefix.length);
      if (!url.startsWith(prefix)) throw Error('Unexpected host');
      const data = {
        'environments/lits-production': f.settings,
        'environments/lits-production/deployment-branch-policies?per_page=100': f.policies,
        'actions/runs/123/approvals': f.reviews,
      };
      if (!Object.hasOwn(data, path)) throw Error('Unexpected request');
      if (${JSON.stringify(mode)} === 'http-error') return { ok: false, status: 403 };
      if (${JSON.stringify(mode)} === 'bad-json') return { ok: true, json() { throw Error('Malformed response'); } };
      if (${JSON.stringify(mode)} === 'missing-approval' && path.endsWith('/approvals')) return { ok: true, json: async () => [] };
      return { ok: true, json: async () => data[path] };
    };
    await import('./check-deployment-gate.mjs');
  `;
  return spawnSync(process.execPath, ['--input-type=module', '-e', program], {
    cwd: new URL('.', import.meta.url), encoding: 'utf8', timeout: 10000,
    env: { GH_TOKEN: 'synthetic-not-a-credential', LITS_ENVIRONMENT: f.context.environment,
      GITHUB_REPOSITORY: f.context.repository, GITHUB_RUN_ID: f.context.run,
      GITHUB_RUN_ATTEMPT: f.context.attempt, GITHUB_SHA: f.context.commit,
      LITS_MANIFEST_SHA256: f.context.digest, GITHUB_ACTOR: OWNER.login, GITHUB_TRIGGERING_ACTOR: OWNER.login },
  });
}
test('CLI accepts owner-triggered run using mocked metadata', () => { const r = runCli(); assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /not independent review/); });
for (const mode of ['http-error', 'bad-json', 'missing-approval']) test(`CLI fails closed on ${mode}`, () => { const r = runCli(mode); assert.notEqual(r.status, 0); assert.doesNotMatch(r.stdout, /approval verified/); });
