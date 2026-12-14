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
  const fixture = window.__OPEN_REVIEW_FIXTURE__.board;
  check(get('cards').children.length === new Set(tasks.map(t => t.group)).size, 'mission count');
  get('cards').firstChild.click();
  check(get('modal').open && get('content').querySelector('.more').hash === '#mission-memory', 'mission detail');
  get('content').querySelector('.btn').click();
  check(get('target').value === 'TASK-0028', 'mission did not select starting task');
  check(![...get('target').options].some(o => o.value === 'TASK-0040'), 'locked proposal offered');
  get('content').querySelector('.btn').click();
  check(get('addr').value.includes('TASK-0028') && get('addr').value.includes('Ask before claiming'), 'research prompt');
  get('modal').close();
  document.querySelector('.hero [data-launch]').click();
  check(get('target').value === fixture.findings[0].id, 'first run');
  get('content').querySelector('.btn').click();
  check(get('addr').value.includes('clone https://github.com/arcticpalm/open-review.git'), 'missing setup');
  check(get('addr').value.includes('--verify-only') && get('addr').value.includes('Do not claim'), 'private prompt');
  get('continue-review').click();
  check(get('target').value === fixture.findings[0].id, 'lost finding between verification and review');
  const cta = get('content').querySelector('.btn').getBoundingClientRect();
  check(cta.bottom <= get('modal').getBoundingClientRect().bottom, 'primary action clipped');
  check(get('target').options.length === 1, 'quorum-ready review offered');
  get('content').querySelector('.btn').click();
  check(get('addr').value.includes('queue_reviews.py') && get('addr').value.includes('Stop before posting'), 'review prompt');
  get('submit-guide').click();
  const submit = get('addr').value;
  for (const text of [fixture.findings[0].id, 'clean copy of upstream main', 'one commit', 'Wait for explicit approval', 'checker/check.py']) {
    check(submit.includes(text), 'missing submission requirement ' + text);
  }
  get('modal').close();
  get('resume').click();
  check(get('addr').value === submit, 'wrong prompt restored');
  get('modal').close();
  get('trials').firstElementChild.click();
  check(get('error').textContent === '0.0239%' && get('observation').textContent.includes('18 of 57'), 'small search');
  get('trials').lastElementChild.click();
  check(get('error').textContent === '0.0049%' && get('observation').textContent.includes('46 of 57'), 'large search');
  input('mission', 'memory');
  check(get('matches').children.length === tasks.filter(t => t.group === 'memory').length, 'mission filter');
  get('clear').click();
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
  // Keep this simulated starting point available even as the real season progresses.
  for (const id of ['TASK-0028', 'TASK-0029', 'TASK-0040']) delete board.task_status[id];
  const fixture = JSON.stringify({ board, issues: [] }).replaceAll('<', '\\u003c');
  const html = fs.readFileSync(path.join(docs, 'index.html'), 'utf8')
    .replace('<head>', () => '<head><script>window.__OPEN_REVIEW_FIXTURE__=' + fixture + '</script>')
    .replace('</body>', () => '<script>window.addEventListener("load",' + checkUI.toString() + ')</script></body>');
  for (const asset of ['desk.js', 'desk.css', 'board.js', 'missions.js']) fs.copyFileSync(path.join(docs, asset), path.join(dir, asset));
  const file = path.join(dir, 'index.html');
  fs.writeFileSync(file, html);
  const run = spawnSync(chrome, ['--headless', '--window-size=390,720', '--disable-gpu', '--disable-background-networking',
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
