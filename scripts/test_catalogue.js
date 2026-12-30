// Exercise the Pages UI without a network connection or an installed agent.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {spawnSync} = require('node:child_process');

async function check() {
  const get = id => document.getElementById(id);
  const one = css => document.querySelector(css);
  const all = css => [...document.querySelectorAll(css)];
  const expect = (value, message) => { if (!value) throw Error(message); };
  const visit = async url => {
    const changed = new Promise(resolve => window.addEventListener('hashchange', resolve, {once:true}));
    location.hash = url;
    await changed;
  };
  try {
    get('menu').click();
    expect(get('nav').classList.contains('expanded') && one('#nav [aria-current]').textContent === 'Discoveries', 'mobile navigation');
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));
    expect(get('menu').getAttribute('aria-expanded') === 'false' && document.activeElement === get('menu'), 'dismiss navigation');
    const rows = window.fixture.discoveries.flatMap(d => d.applications.map(a => [d,a]));
    expect(all('.entry').length === window.fixture.discoveries.length, 'discovery count');
    one('[data-view=applications]').click();
    expect(all('.entry').length === rows.length, 'missing applications');
    expect(assessment([5,4,3,2,1,null]).low === 63 && assessment([5,4,3,2,1,null]).high === 71, 'weights and unknown range');
    const ranked = rows.filter(([,a])=>a.ratings);
    expect(get('counts').textContent.includes(ranked.length+' ranked'), 'ranked count');
    expect(all('.entry .score').length === ranked.length, 'unscored hypotheses');
    const scores = all('.score span').map(e=>parseInt(e.textContent));
    expect(scores.every((n,i)=>!i || n<=scores[i-1]), 'rank order');
    get('period').value = '2025–26';
    get('period').onchange();
    get('origin').value = 'AI';
    get('origin').onchange();
    get('order').value = 'Readiness';
    get('order').onchange();
    expect(all('.score').length === ranked.filter(([d])=>d.year>=2025 && d.origin.startsWith('AI')).length,'recent AI');
    expect(one('.score b').textContent.includes('5/5'), 'custom ranking');
    const saved = location.hash;
    await visit(one('.entry').hash);
    expect(all('.metric').length === 6 && one('.breakdown').textContent.includes('Unknown'), 'missing breakdown');
    await visit(one('.return').hash);
    expect(location.hash===saved && get('order').value==='Readiness', 'lost ranking filters');
    get('clear').click();
    one('[data-view=connections]').click();
    expect(all('.entry').length===rows.filter(([,a])=>a.via).length && !one('.score'), 'connections');
    get('field').value='Materials science';
    get('field').onchange();
    expect(one('[data-use=desert-condenser]'), 'missing second field');
    await visit(one('[data-use=desert-condenser]').hash);
    expect(one('[data-job=solve]').getAttribute('aria-pressed')==='true', 'connection action');
    await visit('#view=applications');
    get('stage').value = 'Proposed';
    get('stage').onchange();
    expect(all('.entry').length === rows.filter(([,a]) => a.via).length, 'stage filter');
    get('search').value = 'cable drought';
    get('search').oninput();
    expect(one('.entry').dataset.use === 'local-drought', 'search did not select proposal');
    const filtered = location.hash;
    await visit(one('.entry').hash);
    expect(all('.evidence .via').length >= 2 && one('.prior'), 'missing underlying research');
    await visit(one('.return').hash);
    expect(location.hash === filtered && get('stage').value === 'Proposed', 'lost filters');
    get('search').value = '<img src=x onerror=alert(1)>';
    get('search').oninput();
    expect(!get('empty').hidden && !one('#results img'), 'empty search');
    get('clear').click();
    one('[data-view=barriers]').click();
    get('kind').value = 'Measurement';
    get('kind').onchange();
    expect(all('.entry').length === rows.filter(([,a]) => a.kind==='Measurement').length, 'barrier type filter');
    await visit(one('.entry').hash);
    expect(one('[data-job=solve]').getAttribute('aria-pressed') === 'true', 'wrong barrier handoff');
    await visit('#view=barriers');
    const first = one('.quick-open');
    first.click();
    expect(get('quick-addr').value.includes('Unrun test') && all('.quick .handoff a').length===3, 'quick launch');
    const card = one('.quick .entry');
    const brief = get('quick-addr').value;
    first.click();
    expect(!get('quick-addr'), 'dismiss quick launch');
    await visit(card.hash);
    expect(get('research-addr').value===brief,'quick launch must use the same brief');
    await visit('#view=progress');
    const logged = rows.filter(([,a])=>a.history);
    expect(all('.entry').length === logged.length && !one('.entry .score'), 'public history includes estimates');
    const latest = logged.map(([,a])=>a.history.at(-1).date).sort().at(-1);
    expect(one('.entry').textContent.includes(latest), 'most recent first');
    await visit(one('.entry').hash);
    const updates = all('.milestone').length;
    expect(updates && all('.milestone .citation').length===updates, 'missing source');
    one('.log-head button').click();
    const form = one('.note-editor form');
    form.elements.source.value='javascript:alert(1)';
    form.elements.result.value='<img src=x> A local test';
    form.requestSubmit();
    expect(!one('.local-note') && !form.checkValidity(),'unsafe note URL');
    form.elements.source.value='https://example.org/report';
    form.elements.source.oninput();
    form.requestSubmit();
    expect(!one('.local-note img') && one('.local-note').textContent.includes('<img src=x>'), 'private note text');
    expect(all('.milestone').length===updates && one('.report a').search==='', 'notes are private');
    await visit('#view=progress&log=mine');
    expect(all('.entry').length===1 && one('.entry').textContent.includes('1 private note'), 'personal tracking');
    await visit(one('.entry').hash);
    expect(one('.log-head button').getAttribute('aria-pressed')==='true' && one('.local-note'), 'lost follow');
    one('.log-head button').click();
    window.confirm=()=>true;
    one('.local-note button').click();
    await visit('#view=progress&log=mine');
    expect(!one('.entry') && !get('empty').hidden,'remove local evidence');
    one('[data-log=all]').click();
    expect(all('.entry').length === logged.length, 'local work changed public log');
    await visit('#open=cool-streets&use=whales');
    expect(!get('message').hidden && get('record').hidden, 'invalid link should not offer another job');
    for (const [d,a] of rows) {
      await visit('#open='+d.id+'&use='+a.id);
      expect(one('#record h1').textContent === (a.via ? a.title : d.title) && one('.test').textContent.includes(a.test), 'wrong evidence '+a.id);
      const prompts = new Set();
      for (const b of all('[data-job]')) {
        b.click();
        const draft = get('research-addr').value;
        prompts.add(draft);
        for (const word of [d.source.url, a.title, a.barrier, 'Wait for my approval', 'No claims', 'private brief']) {
          expect(draft.includes(word) && !draft.includes('/claim'), 'prompt lost context '+a.id);
        }
        if (b.dataset.job === 'solve') expect(draft.includes(a.test), 'lost proposed test');
        if (b.dataset.job === 'cost' && a.cost) expect(draft.includes(a.cost.url), 'missing cost citation');
        if (a.via) expect(draft.includes(a.evidence) && draft.includes(a.prior.url) && !one('.breakdown'), 'lost proposed mechanism');
        expect(all('.handoff a').length === 3, 'missing launcher');
        for (const link of all('.handoff a')) {
          const url = new URL(link.href);
          const param = {'codex:':'prompt','cursor:':'text','claude:':'q'}[url.protocol];
          expect(link.href.length < 2048 && url.searchParams.get(param) === draft, 'broken handoff '+a.id+' '+b.dataset.job+' '+link.href.length);
        }
      }
      expect(prompts.size === 4, 'duplicate briefs');
    }
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async () => {throw Error('blocked');}}});
    await get('research-copy').onclick();
    expect(one('.prompt-preview').open && document.activeElement === get('research-addr'), 'manual copy');
    document.title = 'Catalogue passed';
  } catch(e) { document.title = 'Failure ' + e.message; }
}

const dir = fs.mkdtempSync(path.join(os.tmpdir(),'catalogue-test-'));
try {
  const docs = path.resolve(__dirname,'../docs');
  const root = path.join(docs,'catalogue');
  const fixture = fs.readFileSync(path.join(root,'records.json'),'utf8').replaceAll('<','\\u003c');
  const html = fs.readFileSync(path.join(root,'index.html'),'utf8')
    .replace('<head>', () => '<head><script>window.fixture='+fixture+';window.fetch=async()=>({ok:true,json:async()=>fixture});</script>')
    .replace('</body>', () => '<script>window.addEventListener("load",'+check.toString()+')</script></body>');
  for (const name of ['launch.js','papers.js','desk.css','catalogue/catalogue.css','catalogue/research.js','catalogue/progress.js','catalogue/catalogue.js']) {
    fs.mkdirSync(path.join(dir,'catalogue'),{recursive:true});
    fs.copyFileSync(path.join(docs,name),path.join(dir,name));
  }
  const file = path.join(dir,'catalogue/index.html');
  fs.writeFileSync(file,html);
  const chrome = process.env.CHROME_BIN || (process.platform === 'darwin'
    ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : 'google-chrome');
  // Hundreds of in-page route and assignment changes in this offline fixture.
  const run = spawnSync(chrome,['--headless','--disable-ipc-flooding-protection','--disable-gpu','--disable-background-networking','--window-size=390,760',
    '--user-data-dir='+path.join(dir,'profile'),'--virtual-time-budget=5000','--dump-dom','file://'+file],
    {timeout:30000,encoding:'utf8',maxBuffer:5000000});
  if (run.error?.code === 'ENOENT' && !process.env.CI) console.log('Set CHROME_BIN for catalogue checks.');
  else {
    assert.equal(run.status,0,String(run.error || run.stderr));
    assert.equal(run.stdout.match(/<title>(.*?)<\/title>/)?.[1], 'Catalogue passed');
    console.log('catalogue browser checks passed');
  }
} finally { fs.rmSync(dir,{recursive:true,force:true}); }
