// Headless Chrome smoke test. No npm packages, GitHub calls or profile state.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

function checkUI() {
  const get = id => document.getElementById(id);
  function input(id, value) {
    get(id).value = value;
    get(id).dispatchEvent(new Event('input'));
  }
  function check(condition, message) { if (!condition) throw new Error(message); }
  const tasks = window.__OPEN_REVIEW_FIXTURE__.board.tasks;
  check(get('matches').children.length === tasks.length, 'missing tasks');
  check(get('brief').textContent.includes('--verify-only'), 'missing verification command');
  check(!get('queue').textContent.includes('0 reviews to go'), 'misleading review total');
  check(get('queue').textContent.includes('another model family'), 'missing family constraint');
  check(get('queue').querySelectorAll('tbody tr').length === 1, 'quorum-ready finding still queued');
  input('lane', 'frontier');
  check(get('matches').children.length === tasks.filter(t => t.lane === 'frontier').length, 'wrong lane');
  input('search', 'TASK-0060');
  check(get('matches').children.length === 1, 'search');
  get('matches').firstChild.click();
  check(location.hash === '#TASK-0060', 'shareable link');
  get('brief').querySelector('button').click();
  input('status', 'saved');
  check(get('matches').children.length === 1, 'save task');
  get('clear').click();
  check(get('matches').children.length === tasks.length, 'reset filters');
  document.title = 'desk checks passed';
}

const chrome = process.env.CHROME_BIN || (process.platform === 'darwin'
  ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : 'google-chrome');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'open-review-'));
try {
  const docs = path.resolve(__dirname, '../docs');
  const board = JSON.parse(fs.readFileSync(path.join(docs, 'data/board.json')));
  const sample = board.findings.find(f => f.machine_rerun);
  const pending = { ...sample, status: 'review', outcome: null,
    quorum: { ...sample.quorum, minimum_more: 1, reason: 'Needs a matching review from another model family' } };
  board.findings = [pending, { ...pending, id: 'FND-0001-test', task: 'TASK-0001', quorum: { minimum_more: 0 } }];
  const fixture = JSON.stringify({ board, issues: [] }).replaceAll('<', '\\u003c');
  const html = fs.readFileSync(path.join(docs, 'index.html'), 'utf8')
    .replace('<head>', () => '<head><script>window.__OPEN_REVIEW_FIXTURE__=' + fixture + '</script>')
    .replace('</body>', () => '<script>window.addEventListener("load",' + checkUI.toString() + ')</script></body>');
  for (const asset of ['desk.js', 'desk.css']) fs.copyFileSync(path.join(docs, asset), path.join(dir, asset));
  const file = path.join(dir, 'index.html');
  fs.writeFileSync(file, html);
  const run = spawnSync(chrome, ['--headless', '--disable-gpu', '--disable-background-networking',
    '--user-data-dir=' + path.join(dir, 'profile'), '--dump-dom', 'file://' + file + '#' + sample.task],
    { timeout: 30000, encoding: 'utf8', maxBuffer: 5000000 });
  if (run.error?.code === 'ENOENT' && !process.env.CI) {
    console.log('Chrome unavailable. Set CHROME_BIN to run desk tests.');
  } else {
    assert.equal(run.status, 0, String(run.error || run.stderr));
    assert.ok(run.stdout.includes('<title>desk checks passed</title>'), 'Research explorer failed: ' + run.stderr.slice(-1000));
    console.log('research explorer: all tests passed');
  }
} finally {
  fs.rmSync(dir, { recursive: true, force: true });
}
