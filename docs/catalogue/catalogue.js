// Editorial application priorities. The endpoints vary only missing inputs.
const criteria = [
  ['Potential impact',25], ['Evidence',20], ['Readiness',20],
  ['Economics',15], ['Scalability',10], ['Time to use',10]
];
function assessment(ratings) {
  const total = fill => ratings.reduce((sum,x,i) => sum + (x ?? fill) * criteria[i][1] / 5, 0);
  const low = total(1), high = total(5);
  return {low, high, range: (low === high ? low : low + '–' + high) + ' / 100'};
}

function catalogue(data) {
  const $ = id => document.getElementById(id);
  const node = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  };
  const link = (text, href, cls) => Object.assign(node('a', cls, text), {href});
  const cite = s => link(s.title + ' ↗', s.url, 'citation');
  const label = text => node('span', 'eyebrow', text);
  const uniq = list => [...new Set(list)].sort();
  const items = data.discoveries;
  const rows = items.flatMap(d => d.applications.map(a => ({d, a, score:a.ratings && assessment(a.ratings)})));
  const orders = ['Overall',...criteria.map(c => c[0])];
  for (const order of orders) $('order').add(new Option(order, order));
  const method = () => node('p','', 'Agents rate each use from 1 to 5. ' +
    criteria.map(([name,w]) => name + ' ' + w + '%').join(' · ') +
    '. Multiply each rating by its weight and divide by five. Unknowns span 1–5. The range shows how unknowns affect the score. It is not a confidence interval. A high time score means nearer use. These judgments await independent review.');
  $('ranking').querySelector('.method').append(method());
  const byUse = new Map(rows.map(row => [row.a.id, row]));
  const controls = createPromptControls('https://github.com/arcticpalm/open-review');
  const modes = [...document.querySelectorAll('[data-view]')];
  const fields = uniq(items.map(d => d.field));
  const filters = {
    field: fields, area: uniq(rows.map(({a}) => a.area)),
    kind: uniq(rows.map(({a}) => a.kind)),
    stage: ['Proposed', 'Theory', 'Lab', 'Field', 'In use'],
    origin: ['Human-led','AI','AI-assisted','AI-generated'],
    period: ['2025–26','2026','2025','Earlier']
  };
  const query = () => new URLSearchParams(location.hash.slice(1));
  const route = params => '#' + new URLSearchParams(params);
  const path = (a, action = 'apply') => route({open: byUse.get(a.id).d.id, use: a.id, action});
  const tracker = progressTracker({node,label,link,cite,route});
  let personal = false;
  const mode = () => modes.find(m => m.getAttribute('aria-pressed') === 'true').dataset.view;

  const normalize = x => x.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '');
  const browser = $('browser'), record = $('record');
  let lastList = '#view=discoveries', lastCard;

  function participants({d,a}) {
    return a.via ? a.via.map(id => byUse.get(id).d) : [d];
  }
  const role = d => d.origin === 'Human' ? 'Human-led' : d.origin;
  const latest = a => a.history?.at(-1);
  function progressCard(d,a) {
    const last = latest(a);
    const entry = link('',path(a,'solve')+'&log='+(personal ? 'mine' : 'public'),'entry');
    entry.dataset.use = a.id;
    const local = tracker.read(a);
    const heading = personal ? (local.following ? 'Following' : 'My research') + ' · ' + local.notes.length + (local.notes.length === 1 ? ' private note' : ' private notes')
      : last.date + ' · ' + last.type;
    entry.append(label(heading),node('h2','',personal ? a.title : last.title),
      node('p','',last?.change || a.evidence),node('span','blocker','Still open · ' + a.barrier),
      node('span','foot',personal ? 'View my research' : 'See evidence history'));
    return entry;
  }

  function launchCard(d,a,entry) {
    const wrapper = node('article','quick');
    const button = node('button','quick-open','Launch an agent ↗');
    const slot = node('div','quick-draft');
    const close = () => {
      slot.replaceChildren();
      button.setAttribute('aria-expanded','false');
      button.textContent = 'Launch an agent ↗';
    };
    close();
    button.onclick = () => {
      if (slot.childElementCount) return close();
      $('results').querySelector('.quick-open[aria-expanded=true]')?.click();
      const sources = a.source ? [a.source] : a.via.map(id=>byUse.get(id).a.source);
      const kit = controls(researchPrompt(d,a,'solve',sources), {
        prefix:'quick-',hint:'Private draft · Approval required. Agent costs may apply.'
      });
      slot.append(kit.handoff,kit.note,kit.preview);
      button.setAttribute('aria-expanded','true');
      button.textContent = 'Close launcher ×';
      slot.scrollIntoView({block:'nearest'});
    };
    wrapper.append(entry,button,slot);
    return wrapper;
  }

  function card(row, group, view, rank) {
    const {d,a,score} = row;
    if (view === 'progress') return progressCard(d,a);
    const isDiscovery = view === 'discoveries';
    const isBarrier = view === 'barriers';
    const header = view === 'connections' ? participants(row).map(x=>x.field).join(' × ') :
      isDiscovery ? d.field + ' · ' + d.year + ' · ' + role(d) :
      (isBarrier ? a.kind : a.area) + ' · ' + a.stage;
    const title = isDiscovery ? d.title : a.title;
    const description = isDiscovery ? d.result : isBarrier ? a.constraint : a.evidence;
    const foot = isDiscovery ? group.map(x => x.a.area).filter((x,i,l) => l.indexOf(x) === i).join(' · ')
      : isBarrier ? 'Evidence and test' : d.title;
    const entry = link('', path(a, isBarrier || a.via ? 'solve' : 'apply'), 'entry');
    if (view === 'applications' && score) {
      const meta = node('div','score');
      meta.append(node('b','',rank), node('span','',score.range));
      entry.append(meta);
    }
    entry.dataset.use = a.id;
    if (isDiscovery) entry.append(illustration(d.id));
    entry.append(label(header), node('h2', '', title));
    if (isBarrier) entry.append(node('span','blocker',a.barrier));
    entry.append(node('p', '', description));
    if (view === 'applications' || view === 'connections') {
      entry.append(node('span','blocker','Barrier · ' + a.barrier));
    }
    entry.append(node('span','foot', view === 'connections' ? 'Inspect the evidence' : foot));
    return isBarrier || view === 'connections' ? launchCard(d,a,entry) : entry;
  }

  function list() {
    const view = mode();
    const terms = normalize($('search').value).split(/\s+/).filter(Boolean);
    const progress = view === 'progress';
    $('progress-controls').hidden = !progress;
    $('find-barrier').hidden = view === 'barriers';
    $('see-progress').hidden = progress;
    for (const b of document.querySelectorAll('[data-log]')) {
      b.setAttribute('aria-pressed',(b.dataset.log === 'mine') === personal);
    }
    const ranked = view === 'applications';
    const connections = view === 'connections';
    $('ranking').hidden = !ranked;
    $('stage').hidden = connections;
    const order = $('order').selectedIndex - 1;
    $('guide').textContent = progress ? (personal
      ? 'Applications you follow and evidence you saved on this device. Private notes never count as public progress.'
      : 'Latest documented change per application. Open a record for dates, sources and limits. These reports come from outside Open Review. Year filters refer to the original study.')
      : ranked
      ? (order < 0 ? 'Ranked by the low end of each score range. Unknowns widen the range.' : 'Ranked by ' + criteria[order][0].toLowerCase() + ' out of 5. The overall score appears on the right.') + ' Untested connections stay unranked.'
      : connections ? 'Each hypothesis links two fields. Open one to see prior work and a test that could rule it out.'
      : view === 'discoveries' ? 'Newest studies first. AI includes both model-assisted research and model-generated results.'
      : 'Choose a bottleneck to compare possible solutions with your agent.';
    const matches = d => {
      const origin = $('origin').value, period = $('period').value;
      return (!$('field').value || d.field === $('field').value)
        && (!origin || (origin === 'AI' ? d.origin.startsWith('AI') : role(d) === origin))
        && (!period || (period === 'Earlier' ? d.year < 2025 : period === '2025–26' ? d.year >= 2025 : d.year === Number(period)));
    };
    const hits = rows.filter(row => {
      const {d,a} = row;
      if (progress && !(personal ? tracker.mine(a) : latest(a))) return false;
      if (connections && !a.via) return false;
      if (!(connections ? participants(row) : [d]).some(matches)) return false;
      if ($('area').value && a.area !== $('area').value) return false;
      if (!connections && $('stage').value && a.stage !== $('stage').value) return false;
      if ($('kind').value && a.kind !== $('kind').value) return false;
      const corpus = normalize([...(a.via || []).map(id => {
        const r = byUse.get(id);
        return [r.d.title,r.d.field,r.a.title,r.d.credit].join(' ');
      }),d.credit,d.origin,a.rationale,d.title,d.year,d.result,d.field,d.source.title,a.title,a.area,a.stage,a.kind,a.prior?.context,
        a.evidence,a.constraint,a.barrier,a.test,a.source?.title,...(a.history || []).map(h=>h.title+' '+h.change+' '+h.type)].join(' '));
      return terms.every(t => corpus.includes(t));
    });
    const priority = row => order < 0 ? row.score?.low : row.a.ratings?.[order];
    if (ranked) hits.sort((x,y) => (priority(y) ?? -1) - (priority(x) ?? -1)
      || (y.score?.low ?? 0) - (x.score?.low ?? 0));
    else if (progress) hits.sort((x,y) => (latest(y.a)?.date || '').localeCompare(latest(x.a)?.date || ''));
    else hits.sort((x,y) => y.d.year - x.d.year);
    const groups = new Map();
    for (const hit of hits) {
      const id = view === 'discoveries' ? hit.d.id : hit.a.id;
      if (!groups.has(id)) groups.set(id, []);
      groups.get(id).push(hit);
    }
    let place = 0;
    const cards = [...groups.values()].map((g,i) => {
      let rank;
      if (ranked) {
        const value = priority(g[0]);
        if (!i || priority(hits[i-1]) !== value) place = i + 1;
        rank = value == null ? 'Unknown' : '#' + place + (order < 0 ? '' : ' · ' + value + '/5');
      }
      return card(g[0], g, view, rank);
    });
    $('results').replaceChildren(...cards);
    $('empty').hidden = !!cards.length;
    $('empty').textContent = progress && personal && !rows.some(r=>tracker.mine(r.a))
      ? 'Open an application and choose Follow or Record evidence to keep it here.'
      : 'No matches. Try a broader term or reset the filters.';
    const count = new Set(hits.flatMap(h => connections ? participants(h).map(d=>d.field) : [h.d.field])).size;
    const name = cards.length === 1 ? {discoveries:'discovery', applications:'application', connections:'connection', barriers:'barrier'}[view] : view;
    const scored = hits.filter(r => r.score).length;
    $('counts').textContent = progress
      ? hits.length + (personal ? ' saved' : ' applications · ' + hits.reduce((n,r)=>n+r.a.history.length,0) + ' reports')
      : ranked
      ? scored + ' ranked · ' + (hits.length - scored) + ' proposed'
      : cards.length + ' ' + (view === 'barriers' ? (cards.length === 1 ? 'bottleneck' : 'bottlenecks') : name) + ' across ' + count + (count === 1 ? ' discipline' : ' disciplines');
    const params = new URLSearchParams({view});
    for (const key of ['search', ...Object.keys(filters)]) {
      if ($(key).value) params.set(key, $(key).value);
    }
    if (ranked && order >= 0) params.set('order',$('order').value);
    const nFilters = Object.keys(filters).filter(key => $(key).value).length;
    $('toggle').textContent = 'Filters' + (nFilters ? ' (' + nFilters + ')' : '');
    $('clear').hidden = params.size === 1;
    if (progress && personal) params.set('log','mine');
    lastList = route(params);
    history.replaceState({list: lastList}, '', lastList);
  }

  function breakdown(a) {
    const panel = node('section','breakdown');
    panel.append(label('Application score · Agent estimate'),
      node('h2','',assessment(a.ratings).range),node('p','',a.rationale));
    criteria.forEach(([name,w],i) => {
      const line = node('div','metric');
      const value = a.ratings[i];
      const bar = node('span','bar');
      bar.style.setProperty('--value',(value || 0) * 20 + '%');
      line.append(node('span','',name + ' · ' + w + '%'),bar,node('span','',value ? value + '/5' : 'Unknown'));
      panel.append(line);
    });
    if (a.cost) panel.append(node('p','',a.cost.context),cite(a.cost));
    const info = node('details','method');
    info.append(node('summary','','How the scores work'),method());
    panel.append(info);
    return panel;
  }

  function detail(d, a, action) {
    const joined = (a.via || []).map(id => byUse.get(id));
    const sources = a.source ? [a.source] : joined.map(r => r.a.source);
    document.title = a.title + ' · Open Review';
    const back = link('← ' + ({barriers:'Bottlenecks',applications:'Opportunities',connections:'Connections',progress:'Progress'}[new URLSearchParams(lastList.slice(1)).get('view')] || 'Discoveries'), lastList, 'return');
    const jump = link('Launch an agent ↓','#agent','jump-agent');
    jump.onclick = e => {
      e.preventDefault();
      choices.querySelector('[aria-pressed=true]').focus({preventScroll:true});
      assignment.scrollIntoView({block:'start'});
    };
    const copy = node('button', 'share', 'Copy link');
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(location.href);
        copy.textContent = 'Link copied ✓';
      } catch {
        const input = Object.assign(node('input'), {value:location.href, readOnly:true});
        input.setAttribute('aria-label','Select and copy this link');
        copy.replaceWith(input); input.select();
      }
    };
    const tools = node('div','summary');
    tools.append(back,jump,copy);
    const h = node('h1','',a.via ? a.title : d.title);
    h.tabIndex = -1;
    const evidence = node('div','evidence');
    const paper = !a.via && Papers.parse(d.source.url);
    if (!a.via) evidence.append(label(d.field + ' · ' + d.year + ' · ' + role(d)),h,node('p','lead',d.result),node('small','',d.source.title.startsWith(d.credit) ? '' : d.credit),cite(d.source));
    if (paper) evidence.append(link('Check versions and notices →','../#paper='+encodeURIComponent(paper.id),'citation'));
    const picker = node('div','picker');
    if (d.applications.length > 1) {
      picker.append(label('Explore a use'));
      for (const other of d.applications) {
        const opt = link(other.title + (other.via ? ' · Proposed' : ''), path(other, action));
        if (a === other) opt.setAttribute('aria-current','true');
        picker.append(opt);
      }
    }
    if (!a.via) evidence.append(picker, label(a.area + ' · ' + a.stage), node('h2','',a.title), node('p','',a.evidence));
    if (joined.length) {
      evidence.append(label(joined.map(row=>row.d.field).join(' × ')),h,
        label('Agent hypothesis · Test pending'),node('p','lead',a.evidence));
      for (const row of joined) {
        evidence.append(link(row.a.title+' →',path(row.a),'via'),
          node('small','',row.a.evidence),cite(row.a.source));
      }
    }
    if (a.prior) evidence.append(node('p','prior',a.prior.context),cite(a.prior));
    evidence.append(node('h3','',a.barrier),node('p','',a.constraint),...sources.filter(s => !a.via && s.url !== d.source.url).map(cite));
    evidence.append(link('Explore barriers · '+a.kind+' →',route({view:'barriers',kind:a.kind}),'via'));
    const progress = tracker.detail(d,a);
    const toLog = node('button','to-log','Track evidence ↓');
    toLog.onclick = () => {
      progress.focus({preventScroll:true});
      progress.scrollIntoView({block:'start'});
    };
    evidence.prepend(toLog);
    const fromLog = node('button','via','Launch on this bottleneck →');
    fromLog.onclick = () => jump.click();
    progress.append(fromLog);
    evidence.append(progress);
    const test = node('section','test');
    test.append(label('Proposed test · Unrun'),node('p','',a.test));
    const assignment = node('aside','assignment');
    const choices = node('div','modes');
    choices.setAttribute('role','group');
    choices.setAttribute('aria-label','Agent assignment');
    const brief = node('p');
    const box = node('div');
    const jobs = {
      verify: ['Check', 'Check the original discovery against replications and conflicting evidence.'],
      apply: ['Apply', 'Investigate this use, its costs and evidence. Look for another field where it could work.'],
      cost: ['Costs', 'Check costs against current practice, find who pays and estimate when the switch would make sense.'],
      solve: ['Solve', 'Compare two ways around this barrier and design a test that could rule one out.']
    };
    function select(key) {
      action = key;
      for (const b of choices.children) b.setAttribute('aria-pressed', b.dataset.job === key);
      brief.textContent = jobs[key][1];
      const draft = researchPrompt(d,a,key,sources);
      const {handoff,note,preview} = controls(draft, {prefix:'research-',hint:'Open a draft or paste the prompt into any agent.'});
      box.replaceChildren(handoff,note,preview);
      copy.textContent = 'Copy link';
    }
    for (const [key,[text]] of Object.entries(jobs)) {
      const b = node('button','',text);
      b.dataset.job = key;
      b.onclick = () => {
        select(key);
        history.replaceState(history.state,'',path(a,key));
        const manual = tools.querySelector('input');
        if (manual) manual.value = location.href;
      };
      choices.append(b);
    }
    select(Object.hasOwn(jobs,action) ? action : 'apply');
    assignment.append(label('Launch an agent'),node('h2','',a.barrier),node('p','',a.constraint),choices,brief,box,
      node('small','privacy','Private draft · No points or account required here. Your agent may charge for use.'));
    const right = node('div','sidebar');
    right.append(assignment,test);
    if (a.ratings) evidence.append(breakdown(a));
    const grid = node('div','detail-grid');
    grid.append(evidence,right);
    record.replaceChildren(tools,grid);
    const connections = rows.filter(r => r.a.via?.includes(a.id));
    const related = rows.filter(r => r.d !== d && r.a.area === a.area && !connections.includes(r) && !joined.includes(r));
    if (connections.length || related.length) {
      const more = node('div','related');
      more.append(node('h2','','Follow the connections'));
      for (const r of [...connections,...related.slice(0,6)]) {
        const item = link('',path(r.a, r.a.via ? 'solve' : 'apply'));
        item.append(label(r.d.field + ' · ' + r.a.stage), node('span','',r.a.title+' →'));
        more.append(item);
      }
      record.append(more);
    }
  }

  function render() {
    const params = query();
    const d = items.find(x => x.id === params.get('open'));
    const a = d && (params.has('use') ? d.applications.find(x => x.id === params.get('use')) : d.applications[0]);
    browser.hidden = !!a;
    record.hidden = !a;
    $('message').hidden = true;
    if (a) {
      if (params.has('log') && !lastCard) lastList = params.get('log') === 'mine' ? '#view=progress&log=mine' : '#view=progress';
      detail(d,a,params.get('action'));
      window.scrollTo(0,0);
      if (params.has('log')) {
        const log = record.querySelector('.timeline');
        log.focus({preventScroll:true});
        log.scrollIntoView({block:'start'});
      } else record.querySelector('h1').focus({preventScroll:true});
      return;
    }
    if (params.has('open')) {
      $('message').hidden = false;
      $('message').textContent = 'That record is unavailable. Choose another entry below.';
    }
    document.title = 'Discoveries · Open Review';
    const view = modes.some(b => b.dataset.view === params.get('view')) ? params.get('view') : 'discoveries';
    personal = params.get('log') === 'mine';
    modes.forEach(b => b.setAttribute('aria-pressed',b.dataset.view === view));
    $('order').value = orders.includes(params.get('order')) ? params.get('order') : orders[0];
    $('search').value = params.get('search') || '';
    for (const [key,values] of Object.entries(filters)) {
      $(key).value = values.includes(params.get(key)) ? params.get(key) : '';
    }
    list();
    const previous = [...$('results').querySelectorAll('.entry')].find(el => el.dataset.use === lastCard);
    if (previous) previous.focus();
    else if (lastCard) $('search').focus();
  }
  for (const [key,values] of Object.entries(filters)) {
    for (const value of values) $(key).add(new Option(value,value));
    $(key).onchange = list;
  }
  $('toggle').onclick = () => {
    const open = $('toggle').getAttribute('aria-expanded') === 'true';
    $('toggle').setAttribute('aria-expanded', !open);
  };
  for (const b of document.querySelectorAll('[data-log]')) b.onclick = () => {
    personal = b.dataset.log === 'mine';
    list();
  };
  $('order').onchange = list;
  $('search').oninput = list;
  document.querySelector('.skip').onclick = e => {e.preventDefault(); (record.hidden ? $('search') : record.querySelector('h1')).focus();};
  for (const b of modes) b.onclick = () => {
    personal = false;
    if (b.dataset.view === 'connections') $('stage').value = '';
    modes.forEach(opt => opt.setAttribute('aria-pressed', opt === b));
    list();
  };
  $('clear').onclick = () => {
    for (const key of ['search',...Object.keys(filters)]) $(key).value = '';
    personal = false;
    $('order').selectedIndex = 0;
    list(); $('search').focus();
  };
  $('results').onclick = e => {lastCard = e.target.closest('.entry')?.dataset.use;};
  $('provenance').textContent = 'Agent research · ' + data.asOf + ' · Codex / GPT-6. These are literature summaries and research proposals, pending independent review.';
  window.addEventListener('hashchange', render);
  render();
}

// Keep the other sections reachable even when the catalogue data fails.
const menu = document.getElementById('menu');
const nav = document.getElementById('nav');
menu.onclick = () => menu.setAttribute('aria-expanded', nav.classList.toggle('expanded'));
document.addEventListener('click', e => {
  if (!menu.contains(e.target) && nav.classList.contains('expanded')) menu.click();
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && nav.classList.contains('expanded')) {
    menu.click();
    menu.focus();
  }
});

fetch('records.json').then(r => {
  if (!r.ok) throw Error('Missing records');
  return r.json();
}).then(catalogue).catch(() => {
  const message = document.getElementById('message');
  message.hidden = false;
  message.textContent = 'The catalogue could not load. Refresh to retry or ';
  const link = document.createElement('a');
  link.href = '../#missions'; link.textContent = 'explore missions →';
  message.append(link);
});

// Decorative line studies. These are illustrations, never measured curves.
function illustration(id) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox','0 0 360 96');
  svg.setAttribute('preserveAspectRatio','xMidYMid slice');
  svg.setAttribute('aria-hidden','true');
  const {sin,cos,exp,PI} = Math;
  const colors = {
    'fiber-seismology':'#65ecda','radiative-cooling':'#ffb673','compressed-sensing':'#b6a2ff',
    'tree-canopy':'#81dea9','pulsar-timing':'#83b5ff','cool-streets':'#ff9279',
    'cosmic-muon-imaging':'#f1c581','satellite-gravity':'#61c7ff','peer-comparison':'#d292e9'
  };
  const seed = [...id].reduce((n,c) => (n*31 + c.charCodeAt(0)) % 65521, 0);
  svg.style.color = colors[id] || 'hsl(' + (seed % 360) + ' 76% 75%)';
  for (let i=0;i<25;i++) {
    const path = document.createElementNS(ns,'path');
    const points = [];
    for (let j=0;j<=100;j++) {
      const t=j/100, a=t*2*PI, b=i/24, u=b-.5;
      let x=t*360, y=48;
      switch (id) {
        case 'fiber-seismology': y+=u*34+sin(a*2.5+2*b)*26*exp(-((t-.5)**2)*7)+sin(a*6+b)*6; break;
        case 'radiative-cooling': x=180+cos(a)*(39+145*b); y=90+sin(a)*(39+81*b); break;
        case 'compressed-sensing': y+=u*68+33*cos(a*8+u*6)*exp(-((t-.5)**2)*41); break;
        case 'cosmic-muon-imaging': y=106-92*(1-Math.abs(2*t-1))+(b-.4)*76; break;
        case 'tree-canopy': y+=u*70+26*cos(a*3+2*b)+7*sin(a*10);break;
        case 'pulsar-timing': y+=u*64-(12+30*b)*(cos(a*3+b*.22)**30);break;
        case 'satellite-gravity': x=180+125*cos(a)*cos(b*2)+48*sin(a);y+=39*sin(a+b*3);break;
        case 'peer-comparison': y+=u*90*(.6+.4*cos(a*1.5))+14*cos(3*a);break;
        case 'ungauged-rivers': y+=u*36+22*sin(a+b)+12*sin(3*a+b);break;
        case 'inscription-restoration': y+=u*70+8*Math.sign(sin(a*6+i/3))*sin(a*2);break;
        case 'riblet-surfaces': y+=u*78+14*cos(a*5+b*2);break;
        case 'sodium-storage': y+=u*90+Math.abs(sin(a*4+b))*24-12;break;
        case 'tandem-solar': y+=u*80+22*cos(a*2+3*b);break;
        case 'carbonated-concrete': x=180+135*cos(a+b*3);y+=u*48+28*sin(a*3);break;
        default: {
          const k = 1 + seed % 4;
          switch (seed % 5) {
            case 0: y += u*62 + 24*cos(a*k + b*(2+seed%8)) + 7*sin(a*(5+seed%5)-b*6); break;
            case 1: y += u*80 + 29*cos(a*k+2*b)*exp(-((t-.5)**2)*12); break;
            case 2: x=180+(65+85*b)*sin(a); y+=44*cos(k*a+u*2); break;
            case 3: y+=u*90*(.25+.75*cos(a*k/2))+20*sin(a*2); break;
            case 4: y+=u*90+20*Math.abs(sin(a*k+b*3))-10; break;
          }
        }
      }
      points.push(x.toFixed(1)+','+y.toFixed(1));
    }
    path.setAttribute('d','M'+points.join(' '));
    path.setAttribute('opacity',.25+.7*sin(i/24*PI));
    svg.append(path);
  }
  return svg;
}
