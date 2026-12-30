// Keep the paper tool independent of board availability, GitHub and agent accounts.
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const repo = 'https://github.com/arcticpalm/open-review';
  const controls = createPromptControls(repo);
  const key = 'open-review/papers/1';
  const dialog = $('checks'), body = $('check-body'), input = $('paper-id');
  const el = (tag, text = '', cls = '') => Object.assign(document.createElement(tag), {textContent:text,className:cls});
  const div = (cls,...nodes) => {
    const box = el('div','',cls);
    box.append(...nodes);
    return box;
  };
  const btn = (text, onclick, cls = '') => Object.assign(el('button',text,cls),{type:'button',onclick});
  const link = (text,href) => Object.assign(el('a',text),{href,target:'_blank',rel:'noopener noreferrer'});
  const status = () => {
    const p = el('p','','status');
    p.setAttribute('role','status');
    return p;
  };
  function open(kicker,title,...nodes) {
    const heading = Object.assign(el('h2',title),{id:'checks-title',tabIndex:-1});
    body.replaceChildren(el('div',kicker,'eyebrow'),heading,...nodes);
    if (!dialog.open) dialog.showModal();
    heading.focus({preventScroll:true});
    dialog.scrollTop = 0;
  }
  let sequence = 0;
  dialog.addEventListener('close', () => {
    if (!dialog.open) { sequence++; body.replaceChildren(); }
  });
  function download(record) {
    const a = document.createElement('a');
    const url = URL.createObjectURL(new Blob([JSON.stringify(record,null,2)+'\n'],{type:'application/json'}));
    a.href = url;
    a.download = 'check.json';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  // Reject malformed imports. No stored URL can become a link or a network target.
  function valid(r) {
    return r?.schema === Papers.schema && Papers.parse(r.identifier)?.id === r.identifier &&
      typeof r.identifier === 'string' && typeof r.title === 'string' && typeof r.retrieved === 'string' &&
      Number.isFinite(Date.parse(r.retrieved)) && ['DataCite','Crossref','Unavailable'].includes(r.registry) &&
      Array.isArray(r.notices) && r.notices.every(n => typeof n?.type === 'string' && Array.isArray(n.sources) &&
        n.sources.every(s => typeof s === 'string') && ['update-to','updated-by','relation'].includes(n.direction)) &&
      Array.isArray(r.versions) && r.versions.every(v => /^v[1-9]\d{0,3}$/.test(v?.version));
  }
  function history() {
    const records = JSON.parse(localStorage.getItem(key) || '[]');
    if (!Array.isArray(records) || !records.every(valid)) throw Error('Unreadable local history');
    return records;
  }
  function store(snapshots) {
    const copies = history().filter(r => !snapshots.some(s => s.identifier === r.identifier &&
      s.retrieved === r.retrieved && !!s.imported === !!r.imported));
    localStorage.setItem(key, JSON.stringify([...snapshots,...copies]));
  }
  function save(record,message) {
    try {
      store([record]);
      message.textContent = 'Saved on this device. Reopen from My checks.';
    } catch { message.textContent = 'Unable to save here. Download the JSON to keep your work.'; }
  }
  // All identifiers are validated before sending the first. Check serially and
  // keep incomplete results visible without overwriting any saved baseline.
  function bibliography(ids=[]) {
    const list = Object.assign(el('textarea'),{rows:5,maxLength:11000,id:'references',value:ids.join('\n'),
      placeholder:'10.1177/1758835920922055\n2612.13548v4'});
    const results = el('div'), progress = status(), actions = div('check-actions');
    const intro = 'One DOI or arXiv link per line. Up to 20 distinct papers. Only identifiers go to Crossref or DataCite. You decide what to save.';
    const title = 'Check a reading list';
    const start = btn('Check list', async ()=>{
      let papers;
      try { papers = Papers.bibliography(list.value); }
      catch (error) { progress.textContent = error.message; list.focus(); return; }
      const ticket = ++sequence;
      let attempted = 0, stopped = false;
      const stop = btn('Stop after this paper',()=>{ stopped = true; stop.disabled = true; });
      let baseline;
      try { baseline = history(); } catch { baseline = null; }
      const active = () => dialog.open && ticket===sequence;
      results.replaceChildren();
      actions.replaceChildren(stop);
      list.disabled=true;
      const snapshots = [];
      for (const [i,paper] of papers.entries()) {
        if (i && !stopped) await new Promise(resolve=>setTimeout(resolve,1100));
        if (!active()) return;
        if (stopped) break;
        progress.textContent = 'Checking '+(i+1)+' of '+papers.length+' · '+paper.id;
        const record = await Papers.lookup(paper);
        if (!active()) return;
        attempted++;
        if (record.failure) {
          results.append(div('history',link(paper.id,paper.url),el('p','Status unknown. '+record.failure,'flag')));
          if (record.paused) break;
          continue;
        }
        const prior = baseline && Papers.latest(baseline,paper.id);
        const changes = prior ? Papers.delta(prior,record) : [];
        const row = btn(record.title||paper.id,()=>{
          show(record,prior);
          body.prepend(btn('← Return to list',restore));
        });
        row.disabled=true;
        const updates = record.notices.map(n=>(n.direction==='update-to'?'Notice for another work · ':'')+n.type);
        const info = updates.join(', ') || (record.registry==='Crossref'?'No linked notice in Crossref':'Editorial status unknown');
        const diff = !baseline?'Local history unavailable':!prior?'First check':changes.length?'Changed · '+changes.join(', '):'Tracked fields unchanged';
        results.append(div('history',row,el('small',paper.id+' · '+diff),el('p',info,updates.length?'flag':'')));
        snapshots.push(record);
      }
      list.disabled=false;
      for (const button of results.querySelectorAll('button')) button.disabled=false;
      const linked = snapshots.filter(r=>r.notices.length).length;
      progress.textContent = snapshots.length+' of '+papers.length+' metadata records found · '+linked+' with linked updates · '+
        (attempted-snapshots.length)+' unknown · '+(papers.length-attempted)+' unchecked. Registry coverage is incomplete.';
      actions.replaceChildren(start);
      if (snapshots.length) {
        const msg = status();
        actions.append(btn('Save found records',()=>{
          try { store(snapshots); msg.textContent = 'Saved '+snapshots.length+' snapshots on this device.'; }
          catch { msg.textContent = 'Unable to save. Open an individual record to export it.'; }
        },'outline'),msg);
      }
    },'btn');
    actions.append(start);
    function restore() {
      open('Bibliography',title,el('p',intro),Object.assign(el('label','Paper identifiers'),{htmlFor:list.id}),list,actions,progress,results,
        el('p','Larger bibliography? The local command can monitor up to 100 DOIs.'),link('Get the DOI monitor ↗',repo+'/blob/main/scripts/WATCH.md'));
    }
    restore();
  }
  function personal() {
    sequence++;
    const list = el('div'), message = status();
    open('On this device','My checks',
      el('p','Your snapshots stay in this browser. Recheck a source to see what changed. Download a copy before clearing your browser data.'),list,message);
    try {
      const records = history();
      const ids = [...new Set(records.map(r=>r.identifier))];
      if (ids.length) list.append(btn('Recheck saved papers',()=>bibliography(ids),'outline'));
      if (!records.length) list.append(el('p','No saved checks yet. Try a paper or open a saved example.'));
      for (const [i,r] of records.entries()) {
        const name = btn(r.title || r.identifier,()=>show(r));
        const remove = btn('Remove',()=>{
          try {
            const fresh = history();
            if (JSON.stringify(fresh[i]) !== JSON.stringify(r)) return personal();
            fresh.splice(i,1);
            localStorage.setItem(key,JSON.stringify(fresh));
            personal();
          } catch { message.textContent = 'Could not update this browser’s storage.'; }
        });
        list.append(div('history',name,el('small',r.identifier+' · '+r.retrieved.slice(0,16).replace('T',' ')+' UTC'+
          (r.imported?' · Imported':r.example?' · Example':'')+(r.notes?.outcome?' · '+r.notes.outcome:'')),
          div('check-actions',btn('Recheck',()=>lookup(r.identifier,r)),remove)));
      }
    } catch { message.textContent = 'Local history is unavailable. You can still open and download individual files.'; }
    const again = btn('Check a paper',()=>{ dialog.close(); input.focus(); },'btn');
    const file = Object.assign(el('input','','file-input'),{type:'file',accept:'.json,application/json',id:'import-check'});
    file.onchange = async () => {
      try {
        if (!file.files.length) return;
        if (file.files[0].size > 4194304) throw Error('Too large');
        const record = JSON.parse(await file.files[0].text());
        if (!valid(record)) throw Error('Invalid snapshot');
        if (file.isConnected && dialog.open) show({...record,imported:true});
      } catch { message.textContent = 'Choose an Open Review check JSON up to 4 MB.'; }
    };
    body.append(div('check-actions',again,btn('Try a saved example',()=>example(0))),
      el('h3','Open an exported check'),Object.assign(el('label','Read a local JSON file without uploading it.'),{htmlFor:file.id}),file,
      el('p','Following a bibliography? Use the open source DOI monitor for a list of papers.'),
      link('Monitor a reading list ↗',repo+'/blob/main/scripts/WATCH.md'));
  }
  function registry(record,paper) {
    const notices = div('band');
    if (record.registry === 'Unavailable') {
      notices.append(el('strong','Editorial status unknown'),el('p','You created this record without registry metadata. Recheck later. A lookup failure does not establish a withdrawal or source outage.'));
    } else if (record.registry === 'Crossref') {
      if (!record.notices.length) notices.append(el('strong','No linked notice found in Crossref'));
      for (const item of record.notices) {
        const kind = item.type.replaceAll('-',' ');
        const label = item.direction === 'updated-by' ? 'Notice about this work · ' : 'This record is a notice · ';
        const ref = Papers.parse(item.id);
        notices.append(el('p',label+kind+(item.date?' · '+item.date:''),'flag'));
        if (ref) notices.append(link((item.direction==='update-to'?'Original work':'Read notice')+' ↗ '+ref.id,ref.url));
        notices.append(el('p','Reported by '+item.sources.map(s=>s==='retraction-watch'?'Retraction Watch':s).join(' and ')));
      }
      notices.append(el('p','Notice coverage is incomplete. A retraction alone does not establish misconduct. Read the publisher’s explanation.'),
        link('How Crossref and Retraction Watch collect notices ↗','https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/'));
    } else {
      notices.append(el('strong','DataCite metadata'+(record.version?' · Version '+record.version:'')),
        el('p','Editorial status unknown. Check the source directly for corrections or withdrawals.'));
      if (paper.arxiv) {
        if (paper.requested && !record.versions.some(v=>v.version===paper.requested))
          notices.append(el('p','Requested '+paper.requested+' is absent from these metadata. Verify the exact version at arXiv.','flag'));
        const dates = div('check-links');
        for (const v of record.versions) dates.append(link(v.version+' · '+v.date,'https://arxiv.org/abs/'+paper.arxiv+v.version));
        notices.append(dates,el('p','Metadata covers the whole preprint. Your link points to '+(paper.requested || 'the latest version')+'.'));
      }
      for (const item of record.notices) {
        const ref = Papers.parse(item.id);
        if (ref) notices.append(link(item.type+' · '+ref.id+' ↗',ref.url));
        else notices.append(el('p',item.type));
      }
    }
    return notices;
  }
  function fingerprint(record) {
    const details = el('details'), message = status();
    let evidence = record.fingerprint;
    const validHash = hash => typeof hash==='string' && /^[a-f0-9]{64}$/.test(hash);
    if (!validHash(evidence?.sha256)) evidence = null;
    const label = el('p','','digest');
    const file = Object.assign(el('input','','file-input'),{type:'file',id:'compare-file'});
    function update() {
      label.textContent = evidence ? 'Saved SHA-256 · '+evidence.sha256 : 'No file fingerprint yet.';
    }
    update();
    file.onchange = async ()=>{
      const selected = file.files[0];
      if (!selected) return;
      if (selected.size > 64*1024*1024) { message.textContent = 'Choose a file up to 64 MB or use the offline packer for larger files.'; return; }
      file.disabled=true;
      message.textContent = 'Computing on this device…';
      try {
        const bytes = await crypto.subtle.digest('SHA-256',await selected.arrayBuffer());
        const sha256 = Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('');
        if (evidence) {
          message.textContent = evidence.sha256 === sha256 ? 'Exact match with the saved fingerprint.' :
            'Bytes differ. This might be another version or format. The original fingerprint is unchanged.';
        } else {
          evidence = {sha256,bytes:selected.size};
          message.textContent = 'Fingerprint ready. Save or export below to keep it.';
          update();
        }
      } catch { message.textContent = 'Cannot read the file here. Try HTTPS or the offline packer.'; }
      file.disabled=false;
      file.value='';
    };
    details.append(el('summary','Check a local paper or data file'),
      el('p','Record a fingerprint now. Choose a file again to compare its bytes. The file stays on this device. A match cannot prove authenticity.'),label,
      Object.assign(el('label','Choose one file up to 64 MB'),{htmlFor:file.id}),file,message);
    return {details, read:()=>evidence};
  }
  function notesFor(record) {
    const details = el('details'), fields = {};
    details.append(el('summary','Record a test or an access problem'));
    const notes = record.notes || {};
    for (const [id,title,options] of [
      ['access','Could you open the evidence?', ['Not checked','Full text available','Metadata only','Could not access']],
      ['claim','Exact claim and location'],['method','Test, inputs and what would disprove the claim'],
      ['outcome','Your assessment', ['Untested','Consistent with test','Contradicted by test','Inconclusive','Blocked']],
      ['evidence','Result, uncertainties and links to evidence'],['next','What new question or use does this suggest?']
    ]) {
      const field = el(options ? 'select' : 'textarea');
      field.id = 'check-'+id;
      if (options) for (const value of options) field.add(new Option(value,value));
      else { field.rows = 2; field.maxLength = 2000; }
      if (typeof notes[id] === 'string' && (!options || options.includes(notes[id]))) field.value = notes[id];
      fields[id] = field;
      details.append(Object.assign(el('label',title),{htmlFor:field.id}),field);
    }
    details.append(el('small','Your private notes are unreviewed. Save or export below before closing. They never enter an agent prompt.'));
    return {details, read:()=>Object.fromEntries(Object.entries(fields).map(([k,f])=>[k,f.value]))};
  }
  function handoff(paper, lab) {
    const tabs = div('choices'), target = el('div');
    const jobs = lab ? [['check','Challenge the recount']] : [['check','Verify claim'],['discover','New prediction'],['apply','Test a use']];
    for (const [job,title] of jobs) {
      const button = btn(title,()=>{
        for (const tab of tabs.children) tab.setAttribute('aria-pressed',String(tab===button));
        const prompt = Papers.prompt(paper,job,lab);
        const {handoff,note,preview} = controls(prompt,{prefix:'paper-'});
        target.replaceChildren(handoff,note,preview);
      });
      tabs.append(button);
    }
    tabs.firstChild.click();
    return div('agent-check',el('h3',lab?'Try to break the result':'Investigate with an agent'),
      el('small','Private draft · Sends the source link to the app you choose. Review before running. Agent costs may apply.'),
      tabs,target);
  }
  function show(record,previous,lab=false) {
    const paper = Papers.parse(record.identifier);
    const notes = notesFor(record), file = fingerprint(record), message = status();
    const current = () => ({...record,notes:notes.read(),fingerprint:file.read()});
    const endpoint = (record.registry==='DataCite'?'https://api.datacite.org/dois/':'https://api.crossref.org/works/') + paper.doi;
    const offline = record.registry === 'Unavailable';
    const links = div('check-links',link('Open paper ↗',paper.url),
      btn('Recheck now',()=>lookup(record.identifier,current())));
    if (!offline) links.append(link('Registry ↗',endpoint));
    const label = record.imported?'Imported · Unverified':record.example?'Saved example':offline?'Local note':'Registry snapshot';
    open(label+' · '+record.retrieved.slice(0,10),record.title || record.identifier,el('p',record.identifier+' · '+record.registry),links);
    if (!paper.arxiv) links.append(link('Search Europe PMC ↗','https://europepmc.org/search?query='+encodeURIComponent('DOI:"'+paper.id+'"')));
    if (previous?.registry === 'Unavailable') {
      body.append(el('p','The previous note had no registry data. This is a new baseline.'));
    } else if (previous) {
      const changes = Papers.delta(previous,record);
      const diff = div('band',el('strong',changes.length?'Changed fields · '+changes.join(', '):'No change in tracked metadata'),
        el('p','Compared with the '+previous.retrieved.slice(0,10)+' snapshot. The paper and its files may still have changed.'));
      const past = el('details');
      past.append(el('summary','Previous metadata'),el('p',previous.title),registry(previous,paper));
      if (previous.notes) past.append(el('p',(previous.imported?'Imported, unverified notes':'Earlier notes')+' · '+Object.values(previous.notes).filter(v=>typeof v==='string' && v).join('\n')));
      if (previous.fingerprint) past.append(el('p','Earlier SHA-256 · '+previous.fingerprint.sha256));
      diff.append(past);
      body.append(diff);
    }
    if (lab) body.append(labMethod());
    body.append(registry(record,paper));
    if (record.identifier === Papers.paperID && !lab) body.append(btn('Inspect the robotics recount →',()=>show(current(),previous,true)));
    const invite = btn('Copy paper link',async ()=>{
      const url = new URL(location.href);
      url.search = '';
      url.hash = 'paper='+encodeURIComponent(paper.id);
      try {
        await navigator.clipboard.writeText(url.href);
        message.textContent = 'Copied an identifier-only link for a second reader. Your notes stay private.';
      } catch {
        const fallback = Object.assign(el('input'),{type:'text',readOnly:true,value:url.href});
        fallback.setAttribute('aria-label','Link for a second reader');
        message.replaceChildren('Copy this link to invite another check.',fallback);
        fallback.select();
      }
    });
    const actions = div('check-actions',btn('Save check',()=>save(current(),message),'btn'),
      btn('Export JSON',()=>download(current()),'outline'),invite,btn('My checks',personal));
    body.append(notes.details,file.details,actions,message,el('p','Export includes metadata and your notes. Keep any permitted paper or data files separately.'),
      link('Pack files for offline verification ↗',repo+'/blob/main/scripts/CAPSULE.md'),handoff(paper,lab),
      el('p','Only public submissions that pass independent review count toward the board.'),
      link('Propose a test for others ↗',repo+'/tree/main/proposals'));
  }
  async function lookup(id,previous) {
    const paper = Papers.parse(id);
    if (!paper) {
      $('lookup-status').textContent = 'Use a DOI such as 10.1177/1758835920922055 or an arXiv ID such as 2612.13548v4.';
      input.focus();
      return;
    }
    $('lookup-status').textContent = '';
    const ticket = ++sequence;
    open('Metadata lookup','Checking '+paper.id+'…',el('p','Looking for registered versions and notices. Closing this window dismisses the result.'));
    const record = await Papers.lookup(paper);
    if (sequence !== ticket || !dialog.open) return;
    if (record.failure) {
      open('Status unknown',paper.id,el('p',record.failure),el('p','A failed lookup says nothing about the paper. No saved checks were changed.'),
        div('check-actions',link('Open source ↗',paper.url),btn('Retry',()=>lookup(id,previous)),btn('Try a saved example',()=>example(0))));
      body.append(btn('Keep a local record without metadata',()=>show(Papers.offline(paper)),'outline'));
      if (previous) body.append(btn('Return to previous check',()=>show(previous)));
      return;
    }
    if (!previous) {
      try { previous = Papers.latest(history(),record.identifier); } catch {}
    }
    show(record,previous);
  }
  async function example(index,lab=false) {
    const ticket = ++sequence;
    try {
      const response = await fetch('data/examples.json');
      const record = (await response.json())[index];
      if (!response.ok || !valid(record)) throw Error();
      if (sequence === ticket) show(record,null,lab);
    } catch {
      if (sequence===ticket) open('Saved example','Example unavailable',link('Read the source ↗',Papers.parse(index ? Papers.paperID:Papers.exampleID).url));
    }
  }
  function labMethod() {
    const node = div('band',el('strong','The samples changed'));
    const table = el('table');
    for (const [index,values] of [['Demo records','Dec 8','Dec 29'],['All','188 / 395','222 / 833'],['In both','130 / 275','135 / 275'],['Only in one','58 / 120','87 / 558']].entries()) {
      const tr = el('tr');
      values.forEach((v,i)=>tr.append(el(i && index?'td':'th',v)));
      table.append(tr);
    }
    node.append(table,el('p','We joined venue, year and repository folder and checked titles and repository URLs. All 130 shared successes retained that label. Two partial and three skipped demos became successes. One commit field changed.'),
      el('p','Each dot is a demo record. Bright dots are successes. Other labels include partial checks and skipped runs. Some outcomes may have carried forward. We did not rerun the demos.'),
      el('small','Derived from Enric Cervera’s OSRR workflow · © 2026 Universitat Jaume I · CC BY 4.0'),
      div('check-links',link('Table 4 · v1','https://arxiv.org/html/2612.13548v1#S5.T4'),link('Table 4 · v4','https://arxiv.org/html/2612.13548v4#S5.T4'),link('Dec 7 data','https://doi.org/10.5281/zenodo.24945691'),link('Dec 29 data','https://doi.org/10.5281/zenodo.25749798'),
        link('License','https://creativecommons.org/licenses/by/4.0/'),link('Rows','data/robotics.json'),link('Method and code ↗',repo+'/tree/main/experiments/robotics')));
    return node;
  }
  function draw(id,group) {
    $('rate-'+id).textContent = group.rate.toFixed(1)+'%';
    $('count-'+id).textContent = group.success+' of '+group.total+' succeeded';
    const svg = $('plot-'+id), columns = Math.ceil(Math.sqrt(group.total * 2.25));
    svg.setAttribute('viewBox','0 0 '+columns+' '+Math.ceil(group.total/columns));
    svg.replaceChildren(...group.values.map((value,i)=>{
      const dot = document.createElementNS('http://www.w3.org/2000/svg','circle');
      dot.setAttribute('cx',i%columns+.5);
      dot.setAttribute('cy',Math.floor(i/columns)+.5);
      dot.setAttribute('r','.34');
      if (value) dot.setAttribute('fill','#414b64');
      return dot;
    }));
  }
  async function initPlot() {
    const buttons = [...$('cohort').children];
    try {
      const response = await fetch('data/robotics.json');
      const data = await response.json();
      if (!response.ok) throw Error();
      const results = [Papers.recount(data,false),Papers.recount(data,true)];
      const summary = $('insight').textContent;
      buttons.forEach((b,i)=> b.onclick = ()=>{
        buttons.forEach(tab=>tab.setAttribute('aria-pressed',String(tab===b)));
        draw('a',results[i].before);
        draw('b',results[i].after);
        $('insight').textContent = i ? 'The drop reverses. Among the same 275 records, five more succeeded in the later version.' : summary;
      });
      buttons[0].click();
    } catch {
      $('insight').textContent = 'The row data could not be checked. Showing the published totals only.';
      buttons.forEach(b=>b.disabled=true);
    }
  }
  function prefill() {
    if (!location.hash.startsWith('#paper=')) return;
    const id = new URLSearchParams(location.hash.slice(1)).get('paper');
    if (!Papers.parse(id)) return;
    input.value = id;
    $('lookup-status').textContent = 'Select Check paper to look up this identifier.';
    input.focus();
  }
  $('lookup').onsubmit = e => { e.preventDefault(); lookup(input.value); };
  input.oninput = () => { $('lookup-status').textContent = ''; };
  $('saved-checks').onclick = personal;
  $('check-list').onclick = ()=>bibliography();
  $('open-lab').onclick = ()=>example(1,true);
  $('example-notice').onclick = ()=>example(0);
  $('example-version').onclick = ()=>example(1);
  window.addEventListener('hashchange',prefill);
  prefill();
  initPlot();
})();
