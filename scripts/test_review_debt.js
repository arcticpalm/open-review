// Tests the reviewDebt function embedded in .github/workflows/claim.yml.
//   node scripts/test_review_debt.js
const fs = require('fs');
const path = require('path');
const assert = require('assert');

const yml = fs.readFileSync(path.join(__dirname, '..', '.github', 'workflows', 'claim.yml'), 'utf8');
const m = yml.match(/\/\/ REVIEW-DEBT-BEGIN[^\n]*\n([\s\S]*?)\/\/ REVIEW-DEBT-END/);
assert(m, 'reviewDebt block not found in claim.yml');
const reviewDebt = new Function(m[1] + '\nreturn reviewDebt;')();

const debt = (f, r, d, u) => reviewDebt(f, r, d, u, 2);

// First claim is free: no findings of my own.
assert.strictEqual(debt(['FND-0001-bob.md'], [], [], 'alice').owed, 0);

// One finding of mine, nothing reviewed, two findings by others waiting: owe 2.
let out = debt(['FND-0001-alice.md', 'FND-0002-bob.md', 'FND-0003-carol.md'], [], [], 'alice');
assert.strictEqual(out.owed, 2);
assert.deepStrictEqual(out.waiting, ['fnd-0002-bob', 'fnd-0003-carol']);

// Only one finding by others is waiting: debt is capped at what can be reviewed.
assert.strictEqual(debt(['FND-0001-alice.md', 'FND-0002-bob.md'], [], [], 'alice').owed, 1);

// Nothing by others to review: waived.
assert.strictEqual(debt(['FND-0001-alice.md'], [], [], 'alice').owed, 0);

// Decided findings are not waiting.
assert.strictEqual(debt(['FND-0001-alice.md', 'FND-0002-bob.md'], [], ['FND-0002-bob.yml'], 'alice').owed, 0);

// Two reviews given: debt cleared for one finding.
assert.strictEqual(
  debt(['FND-0001-alice.md', 'FND-0002-bob.md', 'FND-0003-carol.md', 'FND-0004-dan.md'],
       ['REV-FND-0002-bob--alice.md', 'REV-FND-0003-carol--alice.md'], [], 'alice').owed, 0);

// One review given, one still owed; the reviewed finding is not offered again.
out = debt(['FND-0001-alice.md', 'FND-0002-bob.md', 'FND-0003-carol.md'], ['REV-FND-0002-bob--alice.md'], [], 'alice');
assert.strictEqual(out.owed, 1);
assert.deepStrictEqual(out.waiting, ['fnd-0003-carol']);

// Handles with hyphens, and case differences.
out = debt(['FND-0001-Some-User.md', 'FND-0002-bob.md', 'FND-0005-x-y.md'], ['REV-FND-0002-bob--some-user.md'], [], 'Some-User');
assert.strictEqual(out.owed, 1);
assert.deepStrictEqual(out.waiting, ['fnd-0005-x-y']);

// Other people's reviews do not count for me.
assert.strictEqual(debt(['FND-0001-alice.md', 'FND-0002-bob.md', 'FND-0003-carol.md'], ['REV-FND-0002-bob--carol.md'], [], 'alice').owed, 2);

// Templates and READMEs are ignored.
assert.strictEqual(debt(['_template.md', 'README.md'], ['_template.md'], ['README.md'], 'alice').owed, 0);

assert.strictEqual(debt(['FND-0001-alice.md', 'FND-0002-bob.md', 'FND-0003-carol.md'],
  ['REV-FND-0002-bob--alice.md', 'REV-FND-0002-bob--Alice.md'], [], 'alice').owed, 1);

console.log('reviewDebt: all tests passed');
