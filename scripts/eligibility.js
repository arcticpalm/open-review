// Use the public repository's scoped Actions token. Never count the calendar's
// anonymized private activity. One query, split into non-overlapping UTC months.
const fields = ['totalCommitContributions', 'totalIssueContributions',
  'totalPullRequestContributions', 'totalPullRequestReviewContributions', 'totalRepositoryContributions'];

function activityQuery(now) {
  const ranges = [];
  const end = new Date(now);
  let from = Date.UTC(end.getUTCFullYear(), end.getUTCMonth(), end.getUTCDate() - 364);
  while (from <= now) {
    const date = new Date(from);
    const next = Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 1);
    const to = new Date(Math.min(now, next - 1000));
    ranges.push('m' + ranges.length + ': contributionsCollection(from: "' + date.toISOString() +
      '", to: "' + to.toISOString() + '") { ' + fields.join(' ') + ' }');
    from = next;
  }
  return 'query($login: String!) { user(login: $login) { ' + ranges.join('\n') + ' } }';
}

async function eligible(github, login, now = Date.now()) {
  const query = activityQuery(now);
  const { user } = await github.graphql(query, { login });
  if (!user || Object.keys(user).length !== query.match(/contributionsCollection/g).length)
    throw new Error('Incomplete contribution history');
  let months = 0, total = 0;
  for (const month of Object.values(user)) {
    let n = 0;
    for (const key of fields) {
      if (!Number.isInteger(month[key]) || month[key] < 0) throw new Error('Missing contribution count');
      n += month[key];
    }
    if (n) months++;
    total += n;
  }
  return total >= 5 && months >= 2;
}

module.exports = { eligible, activityQuery, fields };
