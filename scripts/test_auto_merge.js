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
  console.log('autoMerge: all tests passed');
})().catch(e => { console.error(e); process.exit(1); });
