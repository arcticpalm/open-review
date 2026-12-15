// Keep the search index in memory and the watchlist on the visitor's device.
function createDesk({ missions, el, select, points, lanes, repo }) {
  const $ = id => document.getElementById(id);
  const base = 'https://github.com/' + repo + '/blob/main/';
  const names = { open: 'Open', review: 'In review', working: 'In progress', accepted: 'Accepted', rejected: 'Rejected' };
  const stateName = t => t.pendingIssue ? 'Issue pending' : t.closed && t.state === 'open' ? 'Closed' : names[t.state];
  const saved = new Set();
  const key = 'open-review-saved';
  try { JSON.parse(localStorage.getItem(key) || '[]').forEach(id => saved.add(id)); } catch {}
  let records = [], active = '', first = true;
  const link = (text, href) => el('a', { text, href });
  const button = (text, fn, cls = 'ghost') => {
    const b = el('button', { text, type: 'button', class: cls });
    b.addEventListener('click', fn);
    return b;
  };
  const para = text => el('p', { text });
  const actions = kids => el('div', { class: 'desk-actions' }, kids);
  function copy(label, value) {
    return button(label, async event => {
      const target = event.currentTarget;
      try {
        await navigator.clipboard.writeText(value);
        target.textContent = 'Copied';
        setTimeout(() => { target.textContent = label; }, 1800);
      } catch {
        target.replaceWith(el('code', { text: value }));
      }
    });
  }
  function finding(f) {
    const section = el('section', { class: 'record' });
    const q = f.quorum;
    section.append(el('h4', { text: f.id + ' · ' + (f.outcome || 'In review') }), para(f.claim),
      link('Finding', base + 'findings/' + f.id + '.md'));
    if (f.outcome) {
      section.append(link('Decision and counted reviews', base + 'decisions/' + (f.decision_file || f.id + '.yml')));
      if (f.decision) section.append(para('Recorded ' + f.decision));
    } else {
      section.append(para(q.reason + '. ' + q.substantive + ' substantive verdicts. Acceptance needs ' +
        q.accept_threshold + ', rejection needs ' + q.reject_threshold + '. The reviews must span at least ' + q.families_required + (q.families_required === 1 ? ' model family.' : ' model families.')));
    }
    if (missions.canReview(f)) {
      section.append(button('Review with an agent', () => missions.launch(f.task, f.id), 'btn'));
    }
    if (f.seed_review) section.append(missions.seedLink(f));
    if (f.machine_rerun) {
      const cmd = 'python3 scripts/review.py ' + f.id + ' --verify-only';
      const info = el('details', {}, [el('summary', { text: 'Evidence and SHA-256 hashes' })]);
      for (const file of f.evidence) info.append(link(file.path.split('/').pop(), base + file.path), el('code', { text: file.sha256 }));
      if (f.dataset_hashes) info.append(para('Pinned inputs'), el('code', { text: f.dataset_hashes }));
      section.append(para('Run from the repository root with Docker. This checks the output without filing a review.'),
        el('code', { text: cmd }), copy('Copy verification command', cmd), info);
    } else section.append(para('Manual reproduction required. The gate has no machine run for this finding.'));
    return section;
  }
  function show(t) {
    const panel = $('brief');
    panel.replaceChildren();
    if (!t) {
      panel.append(para('No results. Try another term or reset the filters.'));
      return;
    }
    const pin = t.pin || '';
    panel.append(el('small', { text: [t.id, t.groupName, lanes[t.lane], stateName(t)].join(' · ') }),
      el('h3', { text: t.title }), para(t.scope), el('h4', { text: 'What counts' }), para(t.done),
      para('Submit ' + t.deliverable + ' · Up to ' + points[t.ceiling] + ' points'));
    if (t.challenge && t.independent) panel.append(el('h4', { text: 'Independent check' }), para(t.independent));
    const toggle = button(saved.has(t.id) ? 'Remove from saved' : 'Save task', () => {
      if (saved.has(t.id)) saved.delete(t.id); else saved.add(t.id);
      try { localStorage.setItem(key, JSON.stringify([...saved])); } catch {}
      draw();
    });
    const taskURL = base + 'tasks/' + t.id + '.md';
    const tools = [el('a', { class: 'btn', href: taskURL, text: 'Task and sources' })];
    if (t.challenge) tools.push(link('Fixed input', base + 'challenges/' + t.id + '.json'));
    if (t.url !== taskURL) tools.push(link('GitHub issue', t.url));
    tools.push(toggle, copy('Copy link', location.href.split('#')[0] + '#' + t.id));
    panel.append(actions(tools));
    if (missions.available(t)) panel.append(button('Launch on this task', () => missions.launch(t.id), 'btn'));
    else if (t.pendingIssue) panel.append(para('Waiting for the task issue. Check back before claiming.'));
    else if (t.state === 'open' && t.closed) panel.append(para('The issue is closed. Check GitHub before claiming.'));
    else if (t.state === 'open') panel.append(para('The proposal unlocks once all four supporting tasks are accepted.'));
    t.results.forEach(f => panel.append(finding(f)));
    if (pin && pin !== 'NEW') {
      const related = records.filter(other => other.pin === pin && other.id !== t.id);
      const source = pin.startsWith('LEDGER-') ? 'ledger/' + pin + '.md' : 'baseline/' + pin.split('-')[1] + '.yml';
      const items = [link(pin, base + source)];
      if (related.length) items.push(button('Explore ' + (related.length + 1) + ' tasks sharing this source', () => {
        reset(); $('search').value = pin; draw(); $('search').focus();
      }));
      panel.append(actions(items));
      if (related.length) {
        panel.append(el('h4', { text: 'Connected research' }));
        for (const other of related.slice(0, 3)) {
          const row = link(other.title, '#' + other.id);
          row.className = 'related';
          row.prepend(el('small', { text: lanes[other.lane] + ' · ' + names[other.state] }));
          panel.append(row);
        }
      }
    }
  }
  function draw() {
    const tokens = $('search').value.toLowerCase().trim().split(/\s+/);
    const state = $('status').value, lane = $('lane').value;
    const shown = records.filter(t => (!$('mission').value || $('mission').value === t.group) && (!lane || t.lane === lane) &&
      (!state || (state === 'saved' ? saved.has(t.id) : state === t.state && (state !== 'open' || (!t.pendingIssue && !t.closed)))) && tokens.every(w => /^(ledger|pin)-/.test(w) ? (t.pin || '').toLowerCase() === w : t.search.includes(w)));
    if (!shown.some(t => t.id === active)) active = shown[0]?.id || '';
    $('count').textContent = shown.length + ' of ' + records.length + ' tasks';
    $('matches').replaceChildren(...shown.map(t => {
      const item = button(t.title, () => {
        active = t.id;
        history.replaceState(null, '', '#' + active);
        select(active);
        for (const other of $('matches').children) other.setAttribute('aria-pressed', String(other === item));
        show(t);
        if (window.matchMedia('(max-width:700px)').matches) $('brief').focus();
      }, 'match');
      item.prepend(el('small', { text: [t.id, stateName(t), lanes[t.lane], saved.has(t.id) ? 'Saved' : ''].filter(Boolean).join(' · ') }));
      item.setAttribute('aria-pressed', String(t.id === active));
      return item;
    }));
    show(shown.find(t => t.id === active));
  }
  function reset() { for (const id of ['search', 'lane', 'status', 'mission']) $(id).value = ''; }
  function deepLink() {
    const id = location.hash.slice(1);
    if (id.startsWith('mission-') && records.some(t => 'mission-' + t.group === id)) {
      reset(); $('mission').value = id.slice(8); active = ''; draw(); $('matches').scrollTop = 0;
      $('explore').scrollIntoView();
      return true;
    }
    if (!records.some(t => t.id === id)) return false;
    reset(); active = id; draw(); select(id);
    const item = $('matches').querySelector('[aria-pressed=true]');
    $('matches').scrollTop = item.offsetTop - item.parentElement.offsetTop;
    $(matchMedia('(max-width:700px)').matches ? 'brief' : 'explore').scrollIntoView();
    return true;
  }
  for (const [value, text] of Object.entries(lanes)) $('lane').append(el('option', { value, text }));
  document.addEventListener('click', event => {
    const anchor = event.target.closest('a');
    if (anchor?.id === 'browse' || anchor?.hash === '#explore') {
      reset(); active = ''; draw(); $('matches').scrollTop = 0;
    }
    if (anchor && anchor.hash === location.hash && /^#(TASK-|mission-)/.test(anchor.hash)) {
      event.preventDefault();
      deepLink();
    }
  });
  for (const id of ['search', 'lane', 'status', 'mission']) $(id).addEventListener('input', () => {
    active = ''; $('matches').scrollTop = 0; draw();
    history.replaceState(null, '', '#explore');
  });
  $('clear').addEventListener('click', () => { reset(); active = ''; draw(); history.replaceState(null, '', '#explore'); $('matches').scrollTop = 0; $('search').focus(); });
  window.addEventListener('hashchange', deepLink);
  return { update(tasks, board) {
    for (const group of board.groups) {
      if (tasks.some(t => t.group === group.key) && ![...$('mission').options].some(o => o.value === group.key))
        $('mission').append(el('option', { value: group.key, text: missions.name(group) }));
    }
    const meta = new Map(board.tasks.map(t => [t.id, t]));
    records = tasks.map(task => {
      const t = { ...meta.get(task.id), ...task };
      t.results = board.findings.filter(f => f.task === t.id);
      t.search = [t.id, t.title, t.scope, t.groupName, t.pin, t.deliverable, ...t.results.flatMap(f => [f.id, f.claim])].join(' ').toLowerCase();
      return t;
    }).sort((a, b) => Number(b.state === 'review') - Number(a.state === 'review'));
    if (!first || !deepLink()) draw();
    if (first && location.hash && !location.hash.startsWith('#TASK-') && !location.hash.startsWith('#mission-')) $(location.hash.slice(1))?.scrollIntoView();
    first = false;
  }};
}
