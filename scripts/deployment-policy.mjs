export const OWNER = Object.freeze({ login: 'kbrindle2002', id: 6154415 });
export const BRANCHES = Object.freeze({
  'lits-production': ['main'],
  'lits-preview': ['refs/pull/*/merge'],
  'lits-preview-cleanup': ['main', 'refs/pull/*/merge'],
});

export function approvalComment({ environment, commit, digest, run, attempt }) {
  return `APPROVE OWNER ${environment} ${commit} ${digest} run:${run} attempt:${attempt}`;
}

export function validateOwnerApproval(context, settings, policies, reviews) {
  const { environment, repository, commit, digest, run, attempt } = context;
  if (!Object.hasOwn(BRANCHES, environment) || repository !== 'kbrindle2002/lockwooditsolutions' ||
      !/^[a-f0-9]{40}$/.test(commit || '') || !/^[1-9]\d*$/.test(run || '') ||
      !/^[1-9]\d*$/.test(attempt || '') ||
      (environment === 'lits-preview-cleanup' ? digest !== 'cleanup' : !/^[a-f0-9]{64}$/.test(digest || ''))) {
    throw new Error('Invalid owner approval context');
  }
  const rules = settings?.protection_rules?.filter(rule => rule.type === 'required_reviewers');
  const rule = rules?.[0];
  const reviewer = rule?.reviewers?.[0];
  if (settings?.name !== environment || !Number.isSafeInteger(settings.id) || settings.id <= 0 ||
      settings.can_admins_bypass !== false || rules?.length !== 1 || rule.prevent_self_review !== false ||
      rule.reviewers?.length !== 1 || reviewer?.type !== 'User' ||
      reviewer.reviewer?.id !== OWNER.id || reviewer.reviewer?.login !== OWNER.login ||
      settings.deployment_branch_policy?.protected_branches !== false ||
      settings.deployment_branch_policy?.custom_branch_policies !== true) {
    throw new Error('Exact solo-owner environment protection required; administrator bypass prohibited');
  }
  const expected = BRANCHES[environment];
  if (!Number.isSafeInteger(policies?.total_count) || policies.total_count !== expected.length ||
      !Array.isArray(policies.branch_policies) || policies.branch_policies.length !== expected.length ||
      new Set(policies.branch_policies.map(p => p.name)).size !== expected.length ||
      policies.branch_policies.some(p => p.type !== 'branch' || !expected.includes(p.name))) {
    throw new Error('Exact deployment branch restrictions required');
  }
  const matchesEnvironment = review => review?.environments?.some(e => e.id === settings.id || e.name === environment);
  if (!Array.isArray(reviews) || reviews.some(r => r?.state === 'rejected' && matchesEnvironment(r)) ||
      !reviews.some(r => r?.state === 'approved' && r.comment?.trim() === approvalComment(context) &&
        r.user?.type === 'User' && r.user.id === OWNER.id && r.user.login === OWNER.login &&
        r.environments?.some(e => e.id === settings.id && e.name === environment))) {
    throw new Error(`Exact owner approval required: ${approvalComment(context)}`);
  }
  return 'Explicit solo-owner approval verified; this is not independent review.';
}
