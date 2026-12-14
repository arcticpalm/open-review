const assert = require('node:assert/strict');
const { reconcile } = require('./leases');
const { eligible, fields, activityQuery } = require('./eligibility');
const fs = require('node:fs');
const path = require('node:path');
const now = Date.parse('2026-12-13T05:00:00Z');

async function sweep(state, merged, expired, labels, title = 'finding: TASK-0060 test') {
  const changes = [];
  const issue = { number: 5, title: 'TASK-0060: test', assignees: [{ login: 'Alice' }], labels: labels.map(name => ({ name })) };
  const pr = { user: { login: 'alice' }, title, state, merged_at: merged ? '2026-12-12' : null };
  const expiry = new Date(now + (expired ? -1000 : 1000)).toISOString();
  const issues = {
    listForRepo: 'list', listComments: 'comments',
    addLabels: async a => changes.push('+' + a.labels[0]), removeLabel: async a => changes.push('-' + a.name),
    removeAssignees: async () => changes.push('release'), createComment: async () => changes.push('comment')
  };
  const github = { rest: { issues, pulls: { list: 'pulls' } },
    paginate: async (fn, opts) => fn === 'list' ? (labels.includes(opts.labels) ? [issue] : [])
      : fn === 'pulls' ? [pr] : [{ user: { type: 'Bot' }, body: '<!-- lease:' + expiry + ' extended -->' }] };
  await reconcile(github, {}, now);
  return changes;
}

function activity(counts, restricted = 0) {
  return async query => ({ user: Object.fromEntries(query.match(/contributionsCollection/g).map((_, i) =>
    ['m' + i, { ...Object.fromEntries(fields.map(k => [k, 0])), totalCommitContributions: counts[i] || 0,
      restrictedContributionsCount: restricted }])) });
}

(async () => {
  assert.deepEqual(await sweep('open', false, false, ['leased']), ['+submitted', '-leased']);
  assert.deepEqual(await sweep('closed', false, false, ['submitted']), ['+leased', '-submitted']);
  assert.deepEqual(await sweep('closed', false, true, ['submitted']), ['-submitted', 'release', 'comment']);
  assert.deepEqual(await sweep('closed', true, true, ['submitted']), []);
  assert.deepEqual(await sweep('open', false, true, ['leased'], 'review: TASK-0060'), ['-leased', 'release', 'comment']);
  assert.deepEqual(await sweep('open', false, false, ['leased', 'submitted']), ['-leased']);
  assert.match(activityQuery(now), /2025-12-14T00:00:00/);
  assert.match(activityQuery(now), /2026-12-13T05:00:00/);
  assert.equal(await eligible({ graphql: activity([4, 1]) }, 'user', now), true);
  assert.equal(await eligible({ graphql: activity([1, 3], 500) }, 'user', now), false);
  assert.equal(await eligible({ graphql: activity([9]) }, 'user', now), false);
  await assert.rejects(eligible({ graphql: async () => ({ user: {} }) }, 'user', now));
  // Exercise the actual workflow entrypoint: an outage or an ineligible account never grants a lease.
  const source = fs.readFileSync(path.join(__dirname, '../.github/workflows/claim.yml'), 'utf8').split('script: |')[1];
  const run = new (Object.getPrototypeOf(async () => {}).constructor)('github', 'context', 'core', 'require', source);
  async function claim(graphql, exceptions = [], created_at = '2020-01-01') {
    const messages = [];
    const issue = { number: 1, labels: [{ name: 'task' }], state: 'open', assignees: [] };
    const issues = { get: async () => ({ data: issue }), listForRepo: async () => ({ data: [] }),
      addAssignees: async () => messages.push('assigned'), addLabels: async () => {},
      createComment: async x => messages.push(x.body) };
    const github = { graphql, rest: { issues, users: { getByUsername: async () => ({ data: { created_at } }) },
    } };
    await run(github, { repo: {}, payload: { issue, comment: { user: { login: 'Ada' }, body: '/claim' } } },
      { warn() {}, warning() {} }, name => {
        if (name === 'child_process') return { execFileSync: () => '{"owed":0}' };
        return name.endsWith('.json') ? exceptions : require('./eligibility');
      });
    return messages[0];
  }
  assert.match(await claim(activity([4, 0])), /five public/);
  assert.match(await claim(async () => { throw Error(); }), /could not be verified/);
  assert.match(await claim(activity([4, 2]), [], new Date().toISOString()), /90 days/);
  assert.equal(await claim(activity([4, 1])), 'assigned');
  assert.equal(await claim(null, ['ada']), 'assigned');
  console.log('leases and eligibility: all tests passed');
})().catch(e => { console.error(e); process.exit(1); });
