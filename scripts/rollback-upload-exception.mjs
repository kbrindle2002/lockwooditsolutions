export function rollbackPublicationException(env, identity) {
  const approved = env.LITS_ROLLBACK_UPLOAD_TREE || '';
  if (!approved) return false;
  if (!/^[a-f0-9]{40}$/.test(approved)) throw Error('Invalid rollback exception tree');
  if (identity.tree !== approved) return false;
  if (env.GITHUB_REPOSITORY !== 'kbrindle2002/lockwooditsolutions' ||
      env.GITHUB_EVENT_NAME !== 'push' || env.GITHUB_REF !== 'refs/heads/main' ||
      env.GITHUB_RUN_ATTEMPT !== '1' || identity.head !== env.GITHUB_SHA ||
      identity.parents.length !== 1 || identity.parents[0] !== 'd999a6e1c4f3de9e17de8a7994b1ff9431d8cbb0' ||
      identity.parentTree !== 'a93049bb880f019538d6c02c90649039e410487b') {
    throw Error('Rollback exception publication identity mismatch');
  }
  return true;
}

export function isWaivedRollbackRun(run) {
  return run.id === 47266649607 &&
    run.head_sha === '8940b7e6b6d44d04be8684def0057af0f722399e' &&
    run.head_branch === 'main' && run.event === 'push' && run.run_attempt === 1 &&
    run.status === 'completed' && run.conclusion === 'success';
}
