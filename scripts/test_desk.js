// Headless Chrome smoke test. No npm packages, GitHub calls or profile state.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

function checkUI() {
  window.addEventListener('error', e => { document.title = e.message; });
  const get = id => document.getElementById(id);
  function input(id, value) {
    get(id).value = value;
    get(id).dispatchEvent(new Event('input'));
  }
  function check(condition, message) { if (!condition) throw new Error(message); }
  const tasks = window.testBoard.tasks;
  const challengeKeys = window.testBoard.groups.filter(g => g.role === 'challenge').map(g => g.key);
  const projects = new Set(tasks.filter(t => !challengeKeys.includes(t.group)).map(t => t.group));
  check(get('matches').children.length === tasks.length, 'missing tasks');
  check(window.reads.sort().join(',') === 'catalogue/records.json,data/board.json,data/robotics.json', 'unexpected network request');
  check(get('fresh').textContent.startsWith('Updated ') && get('notice').hidden, 'snapshot freshness');
  check(get('working').textContent.includes('Ada') && get('working').textContent.includes('left'), 'missing lease');
  check(get('working').querySelector('a').href === 'https://github.com/arcticpalm/open-review/issues/177', 'wrong issue URL');
  check(get('brief').querySelector('a[href$="/issues/212"]'), 'finding issue link lost');
  check(get('brief').textContent.includes('--verify-only'), 'missing verification command');
  check(!get('queue').textContent.includes('0 reviews to go'), 'misleading review total');
  check(get('queue').textContent.includes('another model family'), 'missing family constraint');
  check(get('queue').querySelectorAll('tbody tr').length === 1, 'quorum-ready finding still queued');
  check(get('water-addr').value.includes('Low daily yield') && get('water-addr').value.includes('Wait for my approval'), 'featured bottleneck');
  check(get('water-launch').querySelectorAll('.handoff a').length===3, 'agent links on homepage');
  check(get('progress-picks').children.length===3 && get('progress-picks').firstChild.hash.includes('log=public'), 'latest reports');
  const featured = document.querySelector('.orbit-case [data-neptune-launch]');
  const draft = get('orbit-addr').value;
  check(featured && document.querySelector('.orbit-case a[href="neptune/"]'), 'featured route missing');
  for (const word of ['2010 WD81', 'go-ahead and stop', 'smoke --quick', 'orbit 16', 'Never publish', 'Without tools']) {
    check(draft.includes(word), 'challenge instruction missing ' + word);
  }
  check(!draft.includes('/claim') && !draft.includes('TASK-'), 'unscored challenge routed as a task');
  for (const [scheme, param] of [['codex','prompt'], ['cursor','text'], ['claude','q']]) {
    const a = featured.querySelector('a[href^="' + scheme + ':"]');
    check(a.href.length < 2048 && new URL(a.href).searchParams.get(param) === draft, 'featured handoff ' + scheme);
    a.addEventListener('click', e => e.preventDefault(), {once:true});
    a.click();
    check(featured.querySelector('.launch-note').textContent.includes('Copy prompt'), 'missing copy fallback');
  }
  const demoID = 'FND-0021-arcticpalm';
  const seed = window.testBoard.findings.find(f => f.id === demoID).seed_review;
  for (const area of ['demo-seed', 'brief', 'review-match']) {
    const badge = get(area).querySelector('.seed-link');
    check(badge?.hash === '#seed-' + demoID && badge.textContent.includes('Founder-run seed review') &&
      badge.textContent.includes('0 votes · 0 points') && badge.textContent.includes('@arcticpalm ran both'),
      'missing seed disclosure in ' + area);
  }
  check(!get('review-addr').value.includes(seed.changed) && !get('review-match').textContent.includes(seed.held),
    'seed conclusions leaked into independent review');
  const prior = location.hash;
  history.replaceState(null, '', '#seed-' + demoID);
  window.dispatchEvent(new Event('hashchange'));
  check(get('modal').open && get('seed-report').textContent.includes(seed.changed) &&
    get('seed-report').textContent.includes('0 votes · 0 points') &&
    !get('seed-report').querySelector('button'), 'seed report missing or offered as a vote');
  get('modal').close();
  history.replaceState(null, '', prior);
  function launchFromMap(id) {
    get('sky').querySelector('[data-id="' + id + '"]').dispatchEvent(new MouseEvent('click'));
    get('detail').querySelector('.btn').click();
    check(get('modal').open && get('addr').value.includes(id === 'TASK-0021' ? demoID : id), 'map handoff ' + id);
    get('modal').close();
  }
  launchFromMap('TASK-0028');
  launchFromMap('TASK-0021');
  check(document.querySelector('.hero .privacy'), 'missing privacy and cost notice');
  check(document.querySelector('.hero a[href="#example"]'), 'demo unreachable from hero');
  check(get('example').querySelector('a[href="#TASK-0021"]'), 'wrong evidence link');
  check(!get('network').hidden && get('mission-count').hash === '#missions' &&
    get('mission-count').textContent === '12 missions' && get('cards').children.length === projects.size,
    'mission count must exclude empty groups');
  check(parseInt(get('question-count').textContent) === tasks.length, 'wrong question count');
  check(get('finding-count').textContent === '2 findings in review', 'missing pending finding');
  check(!get('demo-review').hidden, 'waiting demo review not offered');
  check(get('review-match').dataset.finding === demoID, 'missing first-class review');
  check(get('review-addr').value.includes(demoID), 'incorrect inline review prompt');
  check(get('review-match').querySelectorAll('.handoff a').length === 3, 'missing one-click apps');
  get('review-now').click();
  check(get('addr').value === get('review-addr').value, 'different hero and inline prompts');
  get('modal').close();
  get('continuous').click();
  const limit = get('modal').querySelector('select');
  limit.value = '2';
  limit.dispatchEvent(new Event('change'));
  const session = get('session-addr').value;
  check(session.includes('research_session.py') && session.includes('--limit 2') &&
    session.includes('--completed') && session.includes('explicit approval'), 'invalid continuous session');
  get('modal').close();
  get('demo-review').click();
  check(get('addr').value.includes(demoID) && get('addr').value.includes('No claim.'), 'wrong demo handoff');
  get('modal').close();
  get('cards').querySelector('.art.preprint').closest('button').click();
  check(get('content').querySelector('.suggested').hash === '#TASK-0021', 'particle mission lost demo');
  get('content').querySelector('.btn').click();
  check(get('addr').value.includes(demoID), 'particle mission opened wrong finding');
  get('modal').close();
  check(get('cards').children.length === projects.size, 'mission count');
  get('cards').firstChild.click();
  check(get('modal').open && get('content').querySelector('.more').hash === '#mission-memory', 'mission detail');
  get('content').querySelector('.btn').click();
  const target = () => get('content').querySelector('.launch-card').dataset.target;
  const choose = id => get('content').querySelector('[data-route="' + id + '"]').click();
  function checkHandoff() {
    const cta = get('copy').getBoundingClientRect();
    check(cta.height > 0 && cta.bottom <= get('modal').getBoundingClientRect().bottom, 'primary action clipped');
    const prompt = get('addr').value;
    check(prompt.split('\n')[0].includes(target()), 'missing task in native preview');
    check(prompt.includes('go-ahead and stop') && prompt.includes('No public actions'), 'missing approval step');
    for (const [base, param] of [['codex://threads/new', 'prompt'], ['cursor://anysphere.cursor-deeplink/prompt', 'text'], ['claude://code/new', 'q']]) {
      const link = get('content').querySelector('.handoff a[href^="' + base + '?"]');
      check(link && new URL(link.href).searchParams.get(param) === prompt, 'wrong prompt for ' + base);
      const params = new URL(link.href).searchParams;
      if (param === 'prompt') {
        check(params.get('originUrl') === 'https://github.com/arcticpalm/open-review.git', 'wrong Codex project');
        params.delete('originUrl');
      }
      check([...params].length === 1 && prompt.includes('stop and ask me to switch folders'), 'unsafe workspace fallback');
      check(link.getAttribute('aria-label') && link.querySelector('svg[aria-hidden="true"]'), 'missing app label or icon');
      check(link.getBoundingClientRect().width >= 44 && link.scrollWidth <= link.clientWidth, 'app target too small');
      link.addEventListener('click', e => e.preventDefault(), { once: true });
      link.click();
      const tip = get('content').querySelector('.launch-note').textContent;
      const expected = { prompt: 'ChatGPT', text: 'Create Chat', q: 'Claude Desktop' };
      check(get('modal').open && tip.includes(expected[param]) && tip.includes('Copy prompt'), 'missing app fallback');
    }
  }
  check(target() === 'TASK-0028', 'mission did not select starting task');
  check(get('addr').value.includes('Ask before claiming'), 'research prompt');
  get('modal').close();
  document.querySelector('.hero [data-launch]').click();
  check(!get('modal').querySelector('select') && target() === 'TASK-0061', 'expected featured question');
  check(get('addr').value.startsWith('Open Review | Investigation | TASK-0061 — Why do measurements'), 'buried research question');
  checkHandoff();
  get('next-idea').click();
  check(target() === 'TASK-0082', 'next question');
  get('previous-idea').click();
  check(target() === 'TASK-0061', 'previous question');
  choose('topics');
  get('content').querySelector('.topic-row').click();
  check(target() === 'TASK-0082', 'mission suggestions');
  choose('topics');
  for (const id of ['TASK-0077', 'TASK-0076', 'TASK-0075']) {
    input('interest-search', id);
    check(!get('content').querySelector('.topic-row'), 'unavailable task offered ' + id);
  }
  input('interest-search', 'TASK-0040');
  check(!get('content').querySelector('.topic-row'), 'locked proposal offered');
  for (const [word, id] of [['energy', 'TASK-0090'], ['life', 'TASK-0085']]) {
    input('interest-search', word);
    get('content').querySelector('.topic-row').click();
    check(target() === id, 'mission outranked by substring ' + word);
    choose('topics');
  }
  input('interest-search', 'particles');
  check(get('content').querySelector('.topic-row'), 'missing particle results');
  input('interest-search', 'neutrino');
  get('content').querySelector('.topic-row').click();
  check(/neutrino/i.test(get('content').querySelector('.launch-card').textContent), 'interest search');
  checkHandoff();
  choose('quick');
  check(target() === demoID, 'private check');
  checkHandoff();
  check(get('addr').value.includes('clone https://github.com/arcticpalm/open-review.git'), 'missing setup');
  check(get('addr').value.includes('--verify-only') && get('addr').value.includes('Do not claim'), 'private prompt');
  get('next-idea').click();
  check(!get('continue-review'), 'quorum-ready review offered');
  get('previous-idea').click();
  get('continue-review').click();
  check(target() === demoID, 'lost finding between verification and review');
  checkHandoff();
  check(get('addr').value.includes('queue_reviews.py') && get('addr').value.includes('Stop before posting'), 'review prompt');
  get('submit-guide').click();
  check(!get('content').querySelector('.handoff a'), 'submission needs the same chat');
  const submit = get('addr').value;
  for (const text of [demoID, 'clean copy of upstream main', 'one commit', 'Wait for explicit approval', 'checker/check.py']) {
    check(submit.includes(text), 'missing submission requirement ' + text);
  }
  get('modal').close();
  get('resume').click();
  check(get('addr').value === submit, 'wrong prompt restored');
  get('modal').close();
  check(get('trials').children[1].textContent === '10,367', 'default vocabulary');
  check(get('paper-error').textContent === '0.0141%', 'preprint median');
  check(get('error').textContent === '0.0096%' && get('mass-rows').children.length === 57, 'default search');
  check(get('mass-rows').querySelectorAll('.match-mass').length === 33, 'default matches');
  get('trials').firstElementChild.click();
  check(get('trials').firstElementChild.textContent === '1,625', 'small vocabulary');
  check(get('mass-rows').querySelectorAll('.match-mass').length === 18, 'small matches');
  check(get('error').textContent === '0.0239%' && get('observation').textContent.includes('18 of 57'), 'small search');
  get('trials').lastElementChild.click();
  check(get('trials').lastElementChild.textContent === '31,101', 'large vocabulary');
  check(get('mass-rows').querySelectorAll('.match-mass').length === 46, 'large matches');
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
  const quests = [...get('atlas').children];
  check(quests.length === 12 && new Set(quests.map(c => c.dataset.quest)).size === 12, 'mission directory');
  const filter = name => get('atlas-filter').querySelector('[data-view="' + name + '"]').click();
  filter('public');
  check(quests.filter(c => !c.hidden).length === 12, 'public mission count');
  check(challengeKeys.length === 10, 'missing challenge groups');
  for (const key of challengeKeys) {
    const card = quests.find(c => c.dataset.quest === key);
    const task = tasks.find(t => t.group === key);
    check(card.textContent.includes('Open challenge'), 'missing challenge ' + key);
    card.click();
    check(location.hash === '#challenge-' + key, 'wrong public link');
    get('modal').querySelector('.btn').click();
    check(get('addr').value.includes(task.id) && get('addr').value.includes('inputs.json') &&
      get('addr').value.includes('Ask before claiming'), 'wrong research handoff ' + key);
    get('close').click();
    check(get('sky').querySelector('[data-id="' + task.id + '"]'), 'missing point ' + key);
  }
  get('atlas').querySelector('[data-quest="evidence"]').click();
  check(get('modal').querySelector('.suggested').textContent.includes('Discovery or chance'), 'public project links');
  get('modal').querySelector('.btn').click();
  check(get('addr').value.includes(demoID), 'wrong public launch');
  get('close').click();
  filter('plans');
  const plans = quests.filter(c => !c.hidden);
  check(plans.length === 10, 'private mission count');
  const prompts = new Set();
  for (const card of plans) {
    card.click();
    for (let i = 0; i < 2; i++) {
      const plan = get('plan-addr').value;
      prompts.add(plan);
      check(location.hash === '#quest-' + card.dataset.quest + (i ? '-2' : ''), 'lost test permalink');
      check(plan.includes(get('modal').querySelector('.plan-tools a').href) &&
        plan.includes('go-ahead') && plan.includes('Stop before running') && !/TASK-|FND-|\/claim/.test(plan),
        'unscoped plan or invented public work');
      check(get('modal').querySelectorAll('.handoff a').length === 3, 'private agent handoffs');
      get('other-test').click();
    }
    get('close').click();
    check(location.hash === '#missions', 'closed mission restored on reload');
  }
  check(prompts.size === 20, 'duplicate plan');
  get('atlas').querySelector('[data-quest="climate"]').click();
  get('other-test').click();
  const other = get('plan-addr').value;
  get('adopt-plan').click();
  get('close').click();
  document.querySelector('.hero [data-launch]').click();
  check(get('plan-addr').value === other, 'lost adopted test');
  get('adopt-plan').click();
  get('close').click();
  check(get('review-addr').value.includes(demoID), 'private plan changed review');
  filter('all');
  get('atlas').querySelector('[data-quest="climate"]').click();
  get('content').querySelector('.mission-options .outline').click();
  get('close').click();
  get('continuous').click();
  check(get('session-addr').value.includes('--interest climate'), 'session dropped challenge interest');
  get('close').click();
  document.querySelector('.hero [data-launch]').click();
  check(get('addr').value.includes('TASK-0086'), 'adopted public challenge lost');
  get('close').click();
  const missionCard = key => get('cards').querySelector('[data-mission="' + key + '"]');
  missionCard('memory').click();
  get('adopt').click();
  check(missionCard('memory').classList.contains('adopted') &&
    get('mission-count').textContent.includes('The universe'), 'adoption not reflected');
  get('modal').close();
  document.querySelector('.hero [data-launch]').click();
  check(get('content').querySelector('.art.memory'), 'launch ignored adopted mission');
  get('modal').close();
  get('continuous').click();
  check(get('session-addr').value.includes('--interest memory'), 'session ignored adoption');
  get('modal').close();
  missionCard('preprint').click();
  get('modal').querySelector('.mission-options .ghost').click();
  check(get('session-addr').value.includes('--interest preprint') &&
    missionCard('memory').classList.contains('adopted'), 'one-off session changed adopted mission');
  get('modal').close();
  missionCard('preprint').click();
  get('adopt').click();
  check(get('cards').querySelectorAll('.adopted').length === 1 &&
    get('review-match').textContent.includes('Your interest'), 'adoption did not update reviews');
  get('adopt').click();
  get('modal').close();
  check(!get('cards').querySelector('.adopted'), 'mission not cleared');
  get('continuous').click();
  check(!get('session-addr').value.includes('--interest'), 'stale mission in session prompt');
  get('modal').close();
  const demo = window.testBoard.findings.find(f => f.id === demoID);
  get('preferences').click();
  get('modal').querySelector('input[type=text]').value = '@ARCTICPALM';
  get('modal').querySelector('.review-settings .btn').click();
  check(get('review-now').hidden && get('demo-review').hidden, 'own review offered');
  check(!get('inbox').textContent.includes('·'), 'historical backfill');
  check(get('finding-count').textContent === '2 findings in review', 'personalized queue changed public totals');
  window.testBoard.availability.as_of = new Date(Date.now() - 7 * 3600e3).toISOString();
  delete window.testBoard.availability.issues['TASK-0085'];
  window.testBoard.availability.issues['TASK-0087'].leased = true;
  window.testBoard.task_status['TASK-0088'] = 'accepted';
  window.testBoard.task_status['TASK-0089'] = 'rejected';
  demo.review_context = { participants: ['another'], challenges: 1, family_gaps: [] };
  demo.outcome = 'rejected';
  demo.status = 'rejected';
  demo.quorum.minimum_more = 0;
  document.dispatchEvent(new Event('visibilitychange'));
  setTimeout(() => {
    check(!get('queue-section').hidden && get('queue').querySelector('a[href="#missions"]'), 'empty queue is a dead end');
    check(get('demo-review').hidden && !get('demo-review').onclick, 'closed demo still offers review');
    check(get('finding-count').textContent === '1 finding in review', 'stale finding count');
    check(!get('notice').hidden && get('notice').querySelector('a[href*="/issues?"]'), 'missing stale board fallback');
    check(get('error').textContent === '0.0049%', 'refresh lost demo state');
    get('inbox').click();
    check(get('content').textContent.includes('challenged') && get('content').textContent.includes('rejected'), 'missed updates');
    check(get('content').querySelectorAll('a.suggested').length === 2, 'duplicate updates');
    get('close').click();
    for (const [mission, state] of [['life', 'Issue pending'], ['intelligence', 'In progress'],
      ['mind', 'Accepted'], ['math', 'Rejected']]) {
      const card = get('atlas').querySelector('[data-quest="' + mission + '"]');
      check(card.textContent.includes(state), 'stale mission status ' + mission);
      card.click();
      check(!get('content').querySelector('.btn'), 'unavailable launch ' + mission);
      get('close').click();
    }
    const finding = { ...demo, id: 'FND-0086-test', seed_review: null, task: 'TASK-0086', status: 'review',
      outcome: null, operator: 'test', quorum: { ...demo.quorum, minimum_more: 1 } };
    window.testBoard.findings.push(finding);
    window.testBoard.task_status[finding.task] = 'review';
    document.dispatchEvent(new Event('visibilitychange'));
    setTimeout(() => {
      get('atlas').querySelector('[data-quest="climate"]').click();
      get('content').querySelector('.btn').click();
      const prompt = get('addr').value;
      check(prompt.includes(finding.id) && prompt.includes('## Independent check') &&
        prompt.includes('No claim.'), 'missing independent challenge review');
      document.title = 'desk checks passed';
    }, 0);
  }, 0);
}

const chrome = process.env.CHROME_BIN || (process.platform === 'darwin'
  ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : 'google-chrome');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'open-review-'));
try {
  const docs = path.resolve(__dirname, '../docs');
  const board = JSON.parse(fs.readFileSync(path.join(docs, 'data/board.json')));
  const sample = board.findings.find(f => f.id === 'FND-0021-arcticpalm');
  const pending = { ...sample, status: 'review', outcome: null,
    quorum: { ...sample.quorum, minimum_more: 1, reason: 'Needs a matching review from another model family' } };
  board.task_status[sample.task] = 'review';
  board.findings = [{ ...pending, id: 'FND-0001-test', seed_review: null, task: 'TASK-0001', quorum: { minimum_more: 0 } }, pending];
  // Keep this simulated starting point available even as the real season progresses.
  for (const id of ['TASK-0028', 'TASK-0029', 'TASK-0040', 'TASK-0061', 'TASK-0082', 'TASK-0073']) delete board.task_status[id];
  board.availability = { as_of: new Date().toISOString(), issues: {
    [sample.task]: { number: 212 },
    'TASK-0077': { number: 177, leased: true, operator: 'Ada', expires: new Date(Date.now() + 3600000).toISOString() },
    'TASK-0076': { number: 176, closed: true },
    'TASK-0075': { number: 175, submitted: true }
  }};
  for (const id of ['TASK-0077', 'TASK-0076', 'TASK-0075']) delete board.task_status[id];
  for (const group of board.groups.filter(g => g.role === 'challenge')) {
    const t = board.tasks.find(t => t.group === group.key);
    delete board.task_status[t.id];
    board.availability.issues[t.id] = {number: 500 + Number(t.id.slice(5))};
  }
  const fixture = JSON.stringify(board).replaceAll('<', '\\u003c');
  const html = fs.readFileSync(path.join(docs, 'index.html'), 'utf8')
    .replace('<head>', () => `<head><script>
      window.testBoard = ${fixture};
      window.reads = [];
      window.fetch = async url => {
        window.reads.push(url);
        if (url === 'catalogue/records.json') return {ok:true,json:async()=>(${fs.readFileSync(path.join(docs,'catalogue/records.json'),'utf8').replaceAll('<','\\u003c')})};
        if (url === 'data/robotics.json') return {ok:true,json:async()=>(${fs.readFileSync(path.join(docs,'data/robotics.json'),'utf8')})};
        if (url !== 'data/board.json') throw Error('Unexpected request ' + url);
        return { ok: true, json: async () => window.testBoard };
      };
    </script>`)
    .replace('</body>', () => '<script>window.addEventListener("load",' + checkUI.toString() + ')</script></body>');
  fs.mkdirSync(path.join(dir, 'neptune'));
  fs.mkdirSync(path.join(dir, 'catalogue'));
  for (const asset of ['launch.js', 'papers.js', 'checks.js', 'checks.css', 'catalogue/research.js', 'neptune/launch.js', 'desk.js', 'desk.css', 'experiment.js', 'review-hub.js', 'atlas.js', 'board.js', 'missions.js']) fs.copyFileSync(path.join(docs, asset), path.join(dir, asset));
  const file = path.join(dir, 'index.html');
  fs.writeFileSync(file, html);
  const run = spawnSync(chrome, ['--headless', '--window-size=390,720', '--disable-gpu', '--disable-background-networking',
    '--user-data-dir=' + path.join(dir, 'profile'), '--virtual-time-budget=1000', '--dump-dom', 'file://' + file + '#' + sample.task],
    { timeout: 30000, encoding: 'utf8', maxBuffer: 5000000 });
  if (run.error?.code === 'ENOENT' && !process.env.CI) {
    console.log('Chrome unavailable. Set CHROME_BIN to run desk tests.');
  } else {
    assert.equal(run.status, 0, String(run.error || run.stderr));
    assert.ok(run.stdout.includes('<title>desk checks passed</title>'), 'Research explorer failed: ' + (run.stdout.match(/<title>(.*?)<\/title>/)?.[1] || run.stderr.slice(-1000)));
    console.log('research explorer: all tests passed');
  }
} finally {
  fs.rmSync(dir, { recursive: true, force: true });
}
