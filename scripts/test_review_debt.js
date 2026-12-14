// Execute the actual /claim script against temporary default-branch snapshots.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const cp = require('node:child_process');

const yml = fs.readFileSync(path.join(__dirname, '../.github/workflows/claim.yml'), 'utf8');
const AsyncFunction = Object.getPrototypeOf(async () => {}).constructor;
const run = new AsyncFunction('github', 'context', 'core', 'require', yml.split('script: |')[1]);

async function claim(root, user, expected, credit) {
  let assigned = false, result, reply;
  const issue = { number: 10, state: 'open', labels: [{ name: 'task' }], assignees: [] };
  const issues = {
    get: async () => ({ data: issue }), listForRepo: async () => ({ data: [] }),
    addAssignees: async () => { assigned = true; }, addLabels: async () => {},
    createComment: async x => { reply = x.body; }
  };
  function load(name) {
    if (name === './scripts/eligibility.js') return require('./eligibility');
    if (name.endsWith('.json')) return [user.toLowerCase()]; // Isolate debt from account age.
    assert.equal(name, 'child_process');
    return { execFileSync(cmd, [script, ...args], opts) {
      const text = cp.execFileSync(cmd, [path.resolve(__dirname, '..', script), ...args], { ...opts, cwd: root });
      result = JSON.parse(text);
      return text;
    } };
  }
  await run({ rest: { issues } }, { repo: {}, payload: { issue, comment: { body: '/claim', user: { login: user } } } }, {}, load);
  assert.equal(result.credited, credit);
  assert.equal(result.owed, expected);
  assert.equal(assigned, expected === 0);
  assert.match(reply, expected ? new RegExp('owes ' + expected) : /Lease granted/);
  return result.waiting;
}

(async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'claim-'));
  try {
    for (const dir of ['findings', 'reviews', 'decisions']) fs.mkdirSync(path.join(root, dir));
    const write = (file, data = '') => fs.writeFileSync(path.join(root, file), data);
    const user = 'Some-User';
    const review = (fid, verdict, reviewer = 'some-user') =>
      write('reviews/REV-' + fid + '--' + reviewer + '.md', '---\nfinding: ' + fid + '\nverdict: ' + verdict + '\nagent_model: gpt\n---\n');
    write('reviews/_template.md');
    write('findings/README.md');
    write('findings/FND-0002-bob.md');
    await claim(root, user, 0, 0); // First claim.
    write('findings/FND-0001-Some-User.md');
    await claim(root, user, 1, 0); // Capped by available work.
    for (const fid of ['FND-0003-carol', 'FND-0004-dan', 'FND-0005-x-y', 'FND-0006-lee'])
      write('findings/' + fid + '.md');
    review('FND-0002-bob', 'valid', 'someone-else');
    await claim(root, user, 2, 0);
    review('FND-0002-bob', 'cannot-assess');
    write('decisions/FND-0003-carol.yaml', 'outcome: accepted\nreviews_counted:\n  - REV-FND-0003-carol--dan\n');
    review('FND-0003-carol', 'invalid'); // Late file present despite the gate.
    assert.deepEqual(await claim(root, user, 2, 0), ['FND-0004-dan', 'FND-0005-x-y', 'FND-0006-lee']);
    review('FND-0004-dan', 'invalid');
    review('FND-0004-dan', 'invalid', 'Some-User');
    await claim(root, user, 1, 1); // Aliases count once.
    review('FND-0005-x-y', 'valid-narrower');
    await claim(root, user, 0, 2);
    write('findings/FND-0007-Some-User.md');
    write('decisions/FND-0006-lee.yml', 'outcome: rejected\n');
    await claim(root, user, 0, 2); // No remaining independent work.
    console.log('claim workflow and review debt: all tests passed');
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
})().catch(err => { console.error(err); process.exit(1); });
