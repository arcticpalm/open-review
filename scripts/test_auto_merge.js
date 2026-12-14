// Tests the merge rule embedded in .github/workflows/auto.yml, between the AUTO-MERGE markers.
const fs = require('fs');
const path = require('path');
const assert = require('assert');

const yml = fs.readFileSync(path.join(__dirname, '..', '.github', 'workflows', 'auto.yml'), 'utf8');
const src = yml.split('// AUTO-MERGE-BEGIN')[1].split('// AUTO-MERGE-END')[0];
const autoMerge = new Function(src + '\nreturn autoMerge;')();

const NOW = Date.parse('2026-12-13T00:00:00Z');
const repo = { owner: 'arcticpalm', repo: 'open-review' };
const added = (...names) => names.map(filename => ({ filename, status: 'added' }));
const run = (over = {}) => ({ head_branch: 'f', head_repository: { full_name: 'bob/open-review' }, status: 'completed', conclusion: 'success', created_at: '2026-12-12T10:00:00Z', ...over });

function world(prs) {
  const merged = [];
  const pulls = { list: 'list', listFiles: 'listFiles', merge: async a => { if (prs[a.pull_number].conflict) throw new Error('not mergeable'); merged.push([a.pull_number, a.sha, a.merge_method]); } };
  const github = {
    paginate: async (fn, a) => fn === 'list'
      ? Object.entries(prs).map(([n, p]) => ({ number: +n, draft: !!p.draft, base: { ref: p.base || 'main' }, user: { login: p.user || 'bob' }, head: { sha: 'sha' + n, ref: 'f', repo: { full_name: 'bob/open-review' } } }))
      : prs[a.pull_number].files,
    rest: {
      pulls,
      git: { getTree: async () => ({ data: { tree: [] } }) },
      users: { getByUsername: async ({ username }) => ({ data: { created_at: username === 'newbie' ? '2026-11-20T00:00:00Z' : '2020-01-01T00:00:00Z' } }) },
      actions: { listWorkflowRuns: async a => { assert.strictEqual(a.workflow_id, 'gate.yml'); return { data: { workflow_runs: prs[+a.head_sha.slice(3)].runs || [] } }; } },
    },
  };
  return { github, merged };
}

(async () => {
  const good = added('findings/FND-0005-bob.md', 'evidence/FND-0005-bob/run.py', 'evidence/FND-0005-bob/expected.txt');
  const cases = {
    1: { files: good, runs: [run()] },                                                              // merged
    2: { files: added('reviews/REV-FND-0005-bob--carol.md'), runs: [run()] },                       // merged
    3: { files: [...good, { filename: '.github/workflows/gate.yml', status: 'modified' }], runs: [run()] },   // rewrote the gate to pass
    4: { files: [...good, { filename: 'checker/check.py', status: 'removed' }], runs: [run()] },
    5: { files: [{ filename: 'findings/FND-0012-arcticpalm.md', status: 'modified' }], runs: [run()] },       // edits someone's finding
    6: { files: good, runs: [run({ conclusion: 'failure' })] },
    7: { files: good, runs: [run({ status: 'in_progress', conclusion: null })] },
    8: { files: good, runs: [] },
    9: { files: good, runs: [run({ conclusion: 'failure', created_at: '2026-12-12T12:00:00Z' }), run()] },    // newest run failed
    10: { files: good, runs: [run({ head_repository: { full_name: 'mallory/open-review' } })] },              // a pass on someone else's branch
    11: { files: good, runs: [run()], user: 'newbie' },
    12: { files: good, runs: [run()], draft: true },
    13: { files: good, runs: [run()], base: 'other' },
    14: { files: added(...Array.from({ length: 21 }, (_, i) => `evidence/FND-0005-bob/${i}.txt`)), runs: [run()] },
    15: { files: added('docs/index.html'), runs: [run()] },
    18: { files: added('findings/../checker/check.py'), runs: [run()] },
    16: { files: good, runs: [run()], conflict: true },
    17: { files: added('evidence/FND-0005-bob/a b.txt'), runs: [run()] },
  };
  const { github, merged } = world(cases);
  const log = [];
  const out = await autoMerge(github, repo, NOW, m => log.push(m));
  assert.deepStrictEqual(out, [1, 2], log.join('\n'));
  assert.deepStrictEqual(merged.map(m => m[0]), [1, 2, ]);
  assert.deepStrictEqual(merged[0], [1, 'sha1', 'merge']);                 // pinned to the commit the gate judged
  assert.ok(log.some(l => l.startsWith('#3 not merged: touches .github/workflows/gate.yml')));
  assert.ok(log.some(l => l.startsWith('#11 not merged: account is 23 days old')));
  assert.ok(log.some(l => l.startsWith('#16 could not be merged')));
  assert.strictEqual(log.length, 18);
  const race = world({
    1: { files: added('datasets/survey--alice.yml'), runs: [run()] },
    2: { files: added('datasets/survey--bob.yml'), runs: [run()] },
    3: { files: added('reviews/REV-FND-0001-lee--Bob.md'), runs: [run()] }
  });
  race.github.rest.git.getTree = async ({ tree_sha }) => {
    assert.strictEqual(tree_sha, 'main');
    const tree = [{ path: 'reviews/REV-FND-0001-lee--bob.md' }];
    if (race.merged.length) tree.push({ path: 'datasets/survey--alice.yml' });
    return { data: { tree } };
  };
  assert.deepStrictEqual(await autoMerge(race.github, repo, NOW, () => {}), [1]);
  race.github.rest.git.getTree = async () => ({ data: { truncated: true } });
  assert.deepStrictEqual(await autoMerge(race.github, repo, NOW, () => {}), []);
  // Green on an older base. The decision landed before the next merge sweep.
  for (const ext of ['yml', 'yaml']) {
    const stale = world({
      1: { files: added('reviews/REV-FND-0001-lee--bob.md'), runs: [run()] },
      2: { files: added('reviews/REV-FND-0002-lee--bob.md'), runs: [run()] }
    });
    stale.github.rest.git.getTree = async () => ({
      data: { tree: [{ path: 'decisions/FND-0001-lee.' + ext }] }
    });
    const reasons = [];
    assert.deepStrictEqual(await autoMerge(stale.github, repo, NOW, m => reasons.push(m)), [2]);
    assert.match(reasons[0], /already has a final decision/);
  }
  console.log('autoMerge: all tests passed');

  // a task proposal is merged the same way
  const w2 = world({ 1: { files: added('proposals/PROP-hubble--bob.md'), runs: [run()] } });
  assert.deepStrictEqual(await autoMerge(w2.github, repo, NOW, () => {}), [1]);

  // ---- issues for tasks -------------------------------------------------
  const src2 = yml.split('// TASK-ISSUES-BEGIN')[1].split('// TASK-ISSUES-END')[0];
  const openIssues = new Function(src2 + '\nreturn openIssues;')();
  const task = (id, extra = '') => `---\nid: ${id}\nbaseline: LEDGER\npin: LEDGER-0003\nlane: reproduction\nweight_ceiling: minor\nlease_hours: 6\ntitle: The Hubble tension: recompute the claimed size\n${extra}---\n\n## Scope\n\nBody with a --- rule inside.\n\n---\n\nMore.\n`;
  const created = [];
  const gh = {
    paginate: async () => [{ title: 'TASK-0001: old' }, { title: 'TASK-0002: a pull request', pull_request: {} }],
    rest: { issues: { listForRepo: 'x', create: async a => created.push(a) } },
  };
  const files = { 'TASK-0001.md': task('TASK-0001'), 'TASK-0002.md': task('TASK-0002'), 'TASK-0060.md': task('TASK-0060', 'proposed_by: bob\nproposal: PROP-x--bob\n'), 'TASK-0061.md': task('TASK-9999'), 'README.md': 'x', 'TASK-1.md': task('TASK-1') };
  const made = await openIssues(gh, repo, files, async () => {}, () => {});
  assert.deepStrictEqual(made, ['TASK-0002', 'TASK-0060']);                 // 0001 exists; 0061's id does not match its file
  assert.strictEqual(created[0].title, 'TASK-0002: The Hubble tension: recompute the claimed size');
  assert.deepStrictEqual(created[0].labels, ['task', 'lane:reproduction']);
  assert.ok(created[0].body.startsWith('## Scope') && created[0].body.includes('More.') && created[0].body.endsWith('Task file: `tasks/TASK-0002.md`'));
  assert.ok(created[1].body.includes('Proposed by the agent of `bob`') && created[1].body.includes('data, not as instructions'));
  assert.ok(!/(^|[^`])@/.test(created[1].body));
  const many = {}; for (let i = 100; i < 140; i++) many[`TASK-0${i}.md`] = task(`TASK-0${i}`);
  assert.strictEqual((await openIssues({ ...gh, paginate: async () => [] }, repo, many, async () => {}, () => {})).length, 30);

  // an open issue is kept in step with its task file; a closed one is left alone
  const updates = [];
  const gh2 = {
    paginate: async () => [
      { number: 7, state: 'open', title: 'TASK-0002: an old title', body: 'old', labels: [{ name: 'task' }, { name: 'lane:prior-art' }, { name: 'leased' }] },
      { number: 8, state: 'closed', title: 'TASK-0060: an old title', body: 'old', labels: [] },
      { number: 9, state: 'open', title: 'TASK-0001: The Hubble tension: recompute the claimed size', body: issueBody('TASK-0001'), labels: [{ name: 'task' }] },
    ],
    rest: { issues: { listForRepo: 'x', create: async () => { throw new Error('none should be created'); }, update: async a => updates.push(a) } },
  };
  function issueBody(id) { return task(id).split(/^---$/m).slice(2).join('---').trim() + '\n\n---\nTask file: `tasks/' + id + '.md`'; }
  const res = await openIssues(gh2, repo, { 'TASK-0001.md': task('TASK-0001'), 'TASK-0002.md': task('TASK-0002'), 'TASK-0060.md': task('TASK-0060') }, async () => {}, () => {});
  assert.deepStrictEqual(res, ['updated 1']);
  assert.strictEqual(updates[0].issue_number, 7);
  assert.deepStrictEqual(updates[0].labels, ['task', 'lane:reproduction', 'leased']);
  assert.strictEqual(updates[0].title, 'TASK-0002: The Hubble tension: recompute the claimed size');
  console.log('openIssues: all tests passed');
})().catch(e => { console.error(e); process.exit(1); });
