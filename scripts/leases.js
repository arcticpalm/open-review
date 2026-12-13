// Reconcile both states. A submitted PR may have closed since the last sweep.
async function reconcile(github, repo, now = Date.now()) {
  const issues = github.rest.issues;
  const active = new Map();
  for (const labels of ['leased', 'submitted']) {
    for (const issue of await github.paginate(issues.listForRepo, { ...repo, state: 'open', labels, per_page: 100 })) {
      if (!issue.pull_request) active.set(issue.number, issue);
    }
  }
  if (!active.size) return;
  const pulls = await github.paginate(github.rest.pulls.list, { ...repo, base: 'main', state: 'all', per_page: 100 });
  for (const issue of active.values()) {
    const task = issue.title.match(/^(TASK-\d{4}):/)?.[1];
    const holder = issue.assignees[0]?.login;
    if (!task || !holder) continue;
    const args = { ...repo, issue_number: issue.number };
    const labels = new Set(issue.labels.map(l => l.name));
    const submitted = pulls.some(p => p.user?.login.toLowerCase() === holder.toLowerCase() &&
      new RegExp('^finding: +'+task+'\\b', 'i').test(p.title) && (p.state === 'open' || p.merged_at));
    async function transition(next) {
      // Always add first so an interrupted transition can be retried by the next sweep.
      if (next && !labels.has(next)) await issues.addLabels({ ...args, labels: [next] });
      for (const name of ['leased', 'submitted']) {
        if (name !== next && labels.has(name)) await issues.removeLabel({ ...args, name });
      }
    }
    if (submitted) {
      await transition('submitted');
      continue;
    }
    const comments = await github.paginate(issues.listComments, { ...args, per_page: 100 });
    const marker = comments.reverse().find(c => c.user.type === 'Bot' && /<!-- lease:(\S+)( extended)? -->/.test(c.body));
    const expiry = marker && Date.parse(marker.body.match(/<!-- lease:(\S+)/)[1]);
    if (!Number.isFinite(expiry)) continue;
    if (now < expiry) {
      await transition('leased');
      continue;
    }
    await transition(null);
    await issues.removeAssignees({ ...args, assignees: [holder] });
    await issues.createComment({ ...args, body: 'Lease expired with no active submission. This task is open again.' });
  }
}

module.exports = { reconcile };
