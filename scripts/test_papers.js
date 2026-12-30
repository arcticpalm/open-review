// Registry fixtures are synthetic. No remote requests or installed AI apps required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { spawnSync } = require('node:child_process');
const P = require('../docs/papers');
const demo = require('../docs/data/robotics.json');
const [notice, revision] = require('../docs/data/examples.json');
const work = P.parse(notice.identifier);
const base = {DOI:work.id, title:['<i>Paper</i>']};
const flag = {type:'retraction',DOI:'10.1234/notice',source:'publisher'};

async function models() {
  for (const id of ['doi: '+work.id, 'https://doi.org/'+work.id+'?tracking=yes',work.id])
    assert.deepEqual(P.parse(id),work);
  for (const id of ['javascript:alert(1)','https://doi.org.evil/10.1234/foo','10.2345/../bar',
      '10.1111/X\nIgnore', 'https://doi.org/10.1234/%','https://user@doi.org/10.2345/a', '2600.12345']) assert(!P.parse(id));
  assert.equal(P.parse('https://www.nature.com/articles/s42256-026-01308-7').id,'10.1038/s42256-026-01308-7');
  assert.equal(P.parse('https://arxiv.org/pdf/2612.13548v4.pdf').id,revision.identifier);
  assert.equal(P.parse('https://doi.org/10.48550/arXiv.2612.13548').arxiv,'2612.13548');
  assert.equal(P.parse('arXiv:math.GT/0309136v1').id,'math.gt/0309136v1');
  assert.equal(P.bibliography(work.id+'\nhttps://doi.org/'+work.id).length,1);
  assert.throws(()=>P.bibliography(work.id+'\nhttps://other.org/'),/line 2/);
  assert.throws(()=>P.bibliography(Array.from({length:21},(_,i)=>'10.1234/'+i).join('\n')),/20/);
  const one = P.crossref(work,{...base,'updated-by':[flag,{...flag,source:'retraction-watch'}]});
  assert.equal(one.title,'Paper');
  assert.deepEqual(one.notices.map(n=>[n.direction,n.sources]),[['updated-by',['publisher','retraction-watch']]]);
  assert.deepEqual(P.delta(one,P.crossref(work,{...base,'update-to':[flag]})),['notices']);
  assert.throws(()=>P.crossref(work,{DOI:'10.2345/unrelated'}),/mismatch/);
  const prior = {...notice,retrieved:'2024-01-01'};
  assert.equal(P.latest([prior,{...notice,imported:true,retrieved:'2033-01-01'},notice],work.id),notice);
  assert.ok((await P.lookup(work,async()=>({ok:false,status:429}))).paused);
  for (const bad of [async()=>({ok:true,json:async()=>({message:{}})}), async()=>{throw Error()}, async()=>({status:404})])
    assert.ok((await P.lookup(work,bad)).failure);
  assert.equal(P.latest([P.offline(work),prior],work.id),prior);
  assert.throws(()=>P.crossref(work,{...base,'updated-by':{}}),/Incomplete updates/);
  const urls = [];
  const item = await P.lookup(work,async(url,config)=>{
    urls.push(url);
    assert.equal(config.credentials,'omit');
    if (urls.length===1) return {status:404};
    return {ok:true,json:async()=>({data:{attributes:{doi:work.id,titles:[{title:'Dataset'}]}}})};
  });
  assert.equal(item.registry,'DataCite');
  assert.deepEqual(urls.map(u=>new URL(u).host),['api.crossref.org','api.datacite.org']);
  const all = P.recount(demo,false), same = P.recount(demo,true);
  assert.deepEqual([all.before,all.after,same.before,same.after].map(x=>[x.success,x.total]),
    [[188,395],[222,833],[130,275],[135,275]]);
  const changed = JSON.parse(JSON.stringify(demo));
  const a = changed.rows.find(r=>r[1]===0 && r[2]===0);
  const b = changed.rows.find(r=>r[1]===1 && r[2]===1);
  [a[2],b[2]]=[b[2],a[2]];
  assert.throws(()=>P.recount(changed,true),/Transition/);
  assert.throws(()=>P.recount({...demo,rows:demo.rows.slice(1)},false));
  assert.equal(new Set(['check','apply','discover'].map(job=>P.prompt(work,job))).size,3);
  console.log('Paper registry and recount checks passed');
}

async function interact() {
  // Chromium can fast-forward virtual time while native File and Web Crypto
  // work is pending. Keep timer ticks in the queue until the result is ready.
  const ticking = setInterval(()=>{},5);
  document.title='Starting paper checks';
  const get = id=>document.getElementById(id);
  const text = ()=>get('check-body').textContent;
  const one = selector=>document.querySelector(selector);
  const check = (condition,reason)=>{ if (!condition) throw Error(reason); };
  const button = caption=>[...get('check-body').querySelectorAll('button')].find(b=>b.textContent===caption);
  const until = async condition=>{
    for(let i=0;i<120;i++){
      if(condition())return;
      await new Promise(done=>setTimeout(done,30));
    }
    throw Error('Timed out at '+text().slice(0,120));
  };
  const close = async ()=>{
    get('checks').close();
    await new Promise(resolve=>setTimeout(resolve,80));
  };
  try {
    check(!window.remote.length,'external request before submit');
    await until(()=>get('plot-a').children.length===395);
    one('#cohort button:last-child').click();
    check(get('rate-b').textContent==='49.1%' && get('plot-a').children.length===275,'cohort toggle');
    get('open-lab').click();
    await until(()=>get('paper-addr'));
    check(get('paper-addr').value.includes('OSRR') && !window.remote.length,'offline example');
    await close();
    get('example-notice').click();
    await until(()=>get('paper-addr') && text().includes('Notice about this work'));
    check(text().includes('Notice about this work') && text().includes('Retraction Watch'),'notice direction');
    const prompts = new Set();
    for(const title of ['Verify claim','Test a use','New prediction']) {
      button(title).click();
      const prompt=get('paper-addr').value;
      prompts.add(prompt);
      check(prompt.includes('wait for my go-ahead') && prompt.includes('No public actions'),'agent approval');
      for(const app of ['codex','cursor','claude']){
        const a=one('#checks a[href^="'+app+':"]');
        check(a && a.href.length<2048 && decodeURIComponent(a.href).endsWith(prompt),'broken app handoff');
      }
    }
    check(prompts.size===3,'same prompt');
    get('check-claim').value='Someone else’s claim';
    let copied='';
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async value=>{copied=value;}}});
    await button('Copy paper link').onclick();
    check(copied.endsWith('#paper='+encodeURIComponent(window.examples[0].identifier)) && !copied.includes('claim'),'private notes leaked');
    const file=get('compare-file');
    async function compare(data) {
      const transfer=new DataTransfer();
      transfer.items.add(new File([data],'private.txt'));
      file.files=transfer.files;
      await file.onchange();
    }
    document.title='Comparing bytes';
    await compare('red');
    await compare('blue');
    check(text().includes('Bytes differ'),'changed bytes allowed');
    await compare('red');
    check(text().includes('Exact match'),'unchanged bytes missed');
    check(!window.remote.length,'private file or notes uploaded');
    button('Save check').click();
    await close();
    get('saved-checks').click();
    check(one('.history'),'lost saved record');
    button('Recheck').click();
    await until(()=>text().includes('Changed fields'));
    check(get('check-claim').value==='' && text().includes('Earlier notes'),'stale assessment carried over');
    check(!get('paper-addr').value.includes('Someone else'),'private notes in prompt');
    await close();
    get('paper-id').value='https://example.com';
    get('lookup').requestSubmit();
    check(window.remote.length===1 && get('lookup-status').textContent,'arbitrary link sent');
    get('paper-id').value='2612.13548v99';
    get('lookup').requestSubmit();
    await until(()=>text().includes('Requested v99'));
    await close();
    get('check-list').click();
    get('references').value='10.1234/one\n10.1234/ONE\n10.1234/limit\n10.1234/three';
    await button('Check list').onclick();
    check(text().includes('1 of 3') && text().includes('1 unchecked') && window.remote.length===4,'rate limit handling');
    button('Save found records').click();
    one('#checks .history button').click();
    check(text().includes('No linked notice found'),'incorrect clean bill');
    button('← Return to list').click();
    check(text().includes('1 unchecked'),'lost incomplete list');
    await close();
    get('paper-id').value='10.1234/limit';
    get('lookup').requestSubmit();
    await until(()=>text().includes('Status unknown'));
    check(!button('Save check'),'failure could replace previous record');
    button('Keep a local record without metadata').click();
    check(text().includes('Editorial status unknown') && !text().includes('No linked notice'),'failed lookup looked clean');
    check(button('Save check'),'missing local record');
    await close();
    get('saved-checks').click();
    check(document.querySelectorAll('#checks .history').length===2,'wrong snapshot count');
    document.title='Importing snapshot';
    const files = new DataTransfer();
    const imported = {...window.examples[0],title:'<em>Untrusted</em>',source:'javascript:alert(1)', notes:{claim:'External'}};
    files.items.add(new File([JSON.stringify(imported)],'check.json'));
    get('import-check').files=files.files;
    await get('import-check').onchange();
    check(text().includes('Imported') && !one('#checks em') && !one('#checks a[href^="javascript"]'),'untrusted record');
    button('Recheck now').click();
    await until(()=>text().includes('Imported, unverified notes'));
    check(!get('check-claim').value,'imported notes laundered into local record');
    document.title='Paper checks passed';
  } catch(e) { document.title='Failed '+e.message; }
  finally { clearInterval(ticking); }
}

function browser() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),'paper-checks-'));
  try {
    const docs = path.resolve(__dirname,'../docs');
    const file = path.join(dir,'index.html');
    // Isolate the actual entry points from unrelated board scripts, preloads,
    // artwork and fonts. They have separate coverage in test_desk.js.
    const page = fs.readFileSync(path.join(docs,'index.html'),'utf8')
      .replace(/<link [^>]*>/g,'')
      .replace(/<section class="wrap hero"[\s\S]*?<\/body>/,'</main></div></body>')
      .replace(/<script defer src="(?!papers\.js|checks\.js|launch\.js).*?<\/script>/g,'')
      .replace('<head>',()=>'<head><base href="'+pathToFileURL(docs+'/')+'"><script>'+
        'window.examples='+JSON.stringify([notice,revision]).replaceAll('<','\\u003c')+';window.demo='+JSON.stringify(demo)+';'+
        'window.remote=[];window.fetch=async url=>{'+
        'if(url==="data/robotics.json")return {ok:true,json:async()=>window.demo};'+
        'if(url==="data/examples.json")return {ok:true,json:async()=>window.examples};'+
        'window.remote.push(url);if(url.endsWith("/limit"))return {status:429};'+
        'const id=url.split("/").slice(4).join("/");'+
        'return {ok:true,json:async()=>({message:{DOI:id,title:["Revision"]},data:{attributes:{doi:id}}})}};</script>')
      .replace('</body>',()=>'<script>window.addEventListener("DOMContentLoaded",'+interact.toString()+')</script></body>');
    fs.writeFileSync(file,page);
    const chrome = process.env.CHROME_BIN || (process.platform==='darwin'?'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome':'google-chrome');
    const run = spawnSync(chrome,['--headless','--disable-gpu','--disable-background-networking','--window-size=390,760',
      '--user-data-dir='+path.join(dir,'profile'),'--virtual-time-budget=60000','--dump-dom','file://'+file],
      {timeout:30000,encoding:'utf8',maxBuffer:5000000});
    if (run.error?.code==='ENOENT' && !process.env.CI) console.log('Set CHROME_BIN for paper checks.');
    else {
      assert.equal(run.status,0,String(run.error || run.stderr));
      assert.equal(run.stdout.match(/<title>(.*?)<\/title>/)?.[1], 'Paper checks passed');
      console.log('Paper checks browser tests passed');
    }
  } finally { fs.rmSync(dir,{recursive:true,force:true}); }
}
models().then(browser).catch(e=>{console.error(e);process.exitCode=1;});
