// Run the actual Stars page offline, including the shared handoff code.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {spawnSync} = require('node:child_process');

async function checkStars() {
  const get = id => document.getElementById(id);
  const expect = (value, message) => { if (!value) throw Error(message); };
  try {
    for (const link of document.querySelectorAll('a[href^="#"]')) {
      expect(get(link.hash.slice(1)), 'missing section ' + link.hash);
    }
    for (const [i, radius, speed, tide] of [[0,'449 km','8.95 cm/s',166],
      [1,'265 km','8.57 cm/s',357], [2,'742,445 km','12.46 m/s',374]]) {
      get('planets').children[i].click();
      expect(get('radius').textContent === radius && get('speed').textContent === speed, 'orbit ' + i);
      expect(get('tide').textContent === tide + ' pm/s²', 'tide ' + i);
      expect(document.querySelectorAll('#planets [aria-pressed=true]').length === 1, 'selection');
    }
    get('planets').children[0].click();
    for (const [phase, velocity] of [[250,'8.95 cm/s away'], [750,'8.95 cm/s toward us'], [1000,'0 cm/s']]) {
      get('phase').value = phase;
      get('phase').dispatchEvent(new Event('input'));
      expect(get('velocity').textContent === velocity, 'direction ' + phase);
    }
    expect(get('day').textContent === 'Day 365.3', 'year length');
    Object.defineProperty(navigator, 'clipboard', {value:{writeText:async () => {throw Error('blocked');}}});
    const prompts = new Set();
    for (const launch of document.querySelectorAll('[data-investigate]')) {
      launch.click();
      const prompt = get('stars-addr').value;
      prompts.add(prompt);
      expect(get('launch').open && prompt.includes(get('modal-title').textContent), 'dialog');
      expect(prompt.includes('private unscored') && prompt.includes('wait for my go-ahead'), 'consent');
      if (launch.dataset.investigate === 'feedback') expect(prompt.includes('2016–2025'), 'test split');
      expect(document.querySelectorAll('.handoff a').length === 3, 'app count');
      for (const link of document.querySelectorAll('.handoff a')) {
        const url = new URL(link.href);
        const param = {'codex:':'prompt','cursor:':'text','claude:':'q'}[url.protocol];
        expect(url.searchParams.get(param) === prompt && link.href.length < 2048, 'handoff length '+link.href.length);
      }
      await get('stars-copy').onclick();
      expect(document.activeElement === get('stars-addr') && document.querySelector('.prompt-preview').open, 'manual copy');
      get('close').click();
    }
    expect(prompts.size === 7, 'six investigations and the replication');
    document.title = 'Stars passed';
  } catch (e) { document.title = 'Failure ' + e.message; }
}

const dir = fs.mkdtempSync(path.join(os.tmpdir(),'stars-test-'));
try {
  const docs = path.resolve(__dirname,'../docs');
  const file = path.join(dir,'index.html');
  const html = fs.readFileSync(path.join(docs,'stars/index.html'),'utf8')
    .replace('<head>', () => '<head><base href="' + require('node:url').pathToFileURL(docs+'/stars/') + '">')
    .replace('</body>', () => '<script>window.addEventListener("load",'+checkStars.toString()+')</script></body>');
  fs.writeFileSync(file,html);
  const chrome = process.env.CHROME_BIN || (process.platform === 'darwin'
    ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : 'google-chrome');
  const run = spawnSync(chrome,['--headless','--disable-gpu','--disable-background-networking','--window-size=390,760',
    '--user-data-dir='+path.join(dir,'profile'),'--virtual-time-budget=5000','--dump-dom','file://'+file],
    {timeout:30000,encoding:'utf8',maxBuffer:5000000});
  if (run.error?.code === 'ENOENT' && !process.env.CI) console.log('Set CHROME_BIN for Stars checks.');
  else {
    assert.equal(run.status,0,String(run.error || run.stderr));
    assert.equal(run.stdout.match(/<title>(.*?)<\/title>/)?.[1], 'Stars passed');
    console.log('Stars browser checks passed');
  }
} finally { fs.rmSync(dir,{recursive:true,force:true}); }
