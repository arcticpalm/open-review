(function () {
  'use strict';
  var REPO = 'arcticpalm/open-review';
  var API = 'https://api.github.com/repos/' + REPO;
  var LANES = ['frontier', 'experiment', 'derivation', 'reproduction', 'data', 'null-test', 'prior-art'];
  var LANE_WORDS = { 'frontier': 'Open question', 'derivation': 'Derivation', 'reproduction': 'Reproduction', 'data': 'Data', 'null-test': 'Null test', 'prior-art': 'Prior art', 'experiment': 'Experiment' };
  var STATE_WORDS = { open: 'Open', working: 'An agent is working on it', review: 'A finding is in review', accepted: 'Accepted', rejected: 'A finding was rejected' };
  var KEY = [['open', 'open'], ['working', 'agent working'], ['review', 'in review'], ['accepted', 'accepted'], ['rejected', 'rejected']];
  var POINTS = { informational: 1, minor: 3, major: 10, critical: 30 };
  var REVIEW_POINTS = 3;
  var PRIZE = 'TASK-0040';
  var PRIZE_NEEDS = [['TASK-0029', 'Signal'], ['TASK-0030', 'Noise'], ['TASK-0038', 'Window'], ['TASK-0039', 'Systematics']];
  var SHORT = { memory: 'Electromagnetic memory', anomalies: 'Open anomalies', preprint: 'A viral preprint', topology: 'Topology', agents: 'Brought by agents' };
  var CACHE = 'open-review-board-v1';
  var SVG = 'http://www.w3.org/2000/svg';
  var $ = function (id) { return document.getElementById(id); };
  var selected = null, hovered = null, current = [], first = true, lastGroups = [], dotR = 8, lastK = 1;

  function fill(n, attrs, kids) {
    for (var k in attrs || {}) {
      if (k === 'text') n.textContent = attrs[k];
      else if (attrs[k] !== null && attrs[k] !== undefined) n.setAttribute(k, attrs[k]);
    }
    (kids || []).forEach(function (c) { if (c) n.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return n;
  }
  function el(tag, attrs, kids) { return fill(document.createElement(tag), attrs, kids); }
  function sv(tag, attrs, kids) { return fill(document.createElementNS(SVG, tag), attrs, kids); }
  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }
  function getJSON(url) {
    return fetch(url, { headers: { 'Accept': 'application/vnd.github+json' }, cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    });
  }
  function clock(d) { return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); }
  function timeLeft(iso) {
    var ms = new Date(iso).getTime() - Date.now();
    if (!(ms > 0)) return 'Lease ending';
    var h = Math.floor(ms / 36e5), m = Math.round((ms % 36e5) / 6e4);
    return h >= 1 ? h + ' h left' : m + ' min left';
  }

  function load() {
    var fx = window.__OPEN_REVIEW_FIXTURE__;
    if (fx) return Promise.resolve({ board: fx.board, issues: fx.issues, comments: fx.comments || [], at: new Date(), stale: false, simulated: !!fx.simulated });
    return getJSON('data/board.json').then(function (board) {
      // Render the checked-in research immediately, even on slow GitHub connections.
      if (!current.length) render({board, issues: [], comments: [], at: null, loading: true});
      return Promise.all([
        getJSON(API + '/issues?labels=task&state=all&per_page=100'),
        getJSON(API + '/issues/comments?sort=created&direction=desc&per_page=100')
      ]).then(function (r) {
        var live = { issues: r[0], comments: r[1], at: Date.now() };
        try { localStorage.setItem(CACHE, JSON.stringify(live)); } catch (e) {}
        return { board: board, issues: live.issues, comments: live.comments, at: new Date(live.at), stale: false };
      }).catch(function () {
        var old = null;
        try { old = JSON.parse(localStorage.getItem(CACHE) || 'null'); } catch (e) {}
        if (old) return { board: board, issues: old.issues, comments: old.comments, at: new Date(old.at), stale: true };
        return { board: board, issues: [], comments: [], at: null, stale: true };
      });
    });
  }

  function assemble(d) {
    var byTask = {}, expiry = {}, names = {};
    d.comments.forEach(function (c) {
      var m = /<!-- lease:(\S+)( extended)? -->/.exec(c.body || '');
      var num = (/\/issues\/(\d+)$/.exec(c.issue_url || '') || [])[1];
      if (m && num && !(num in expiry)) expiry[num] = m[1];
    });
    d.issues.forEach(function (i) {
      var id = (/TASK-\d{4}/.exec(i.title || '') || [])[0];
      if (!id || i.pull_request) return;
      var labels = (i.labels || []).map(function (l) { return l.name; });
      byTask[id] = {
        url: i.html_url, number: i.number, closed: i.state === 'closed',
        leased: labels.indexOf('leased') >= 0, submitted: labels.indexOf('submitted') >= 0,
        operator: i.assignees && i.assignees[0] ? i.assignees[0].login : null,
        expires: expiry[i.number] || null
      };
    });
    d.board.groups.forEach(function (g) { names[g.key] = g.name; });
    var waiting = {};
    (d.board.findings || []).forEach(function (f) { if (f.status === 'review' && !waiting[f.task]) waiting[f.task] = f; });
    var decided = d.board.task_status || {};
    return d.board.tasks.map(function (t) {
      var g = byTask[t.id] || {};
      var state = decided[t.id] === 'accepted' ? 'accepted'
        : decided[t.id] === 'review' ? 'review'
        : g.leased ? 'working'
        : decided[t.id] === 'rejected' ? 'rejected'
        : g.submitted ? 'review'
        : 'open';
      return { id: t.id, lane: t.lane, group: t.group, groupName: names[t.group] || '', title: t.title, state: state,
               ceiling: t.ceiling || 'minor', finding: waiting[t.id] || null,
               url: g.url || 'https://github.com/' + REPO + '/blob/main/tasks/' + t.id + '.md',
               closed: g.closed, operator: g.operator, expires: g.expires };
    });
  }

  // ---- the scope ------------------------------------------------------
  // Angle is identity: a problem keeps its bearing for life. Radius is progress:
  // dark on the rim, then inward as an agent works, a finding is reviewed, and it is accepted.
  var C = 360, RIM = 272, RADII = { open: 272, rejected: 272, working: 208, review: 146, accepted: 78 };
  var TOP_GAP = 20, SECTOR_GAP = 4, STEP = 19;
  function pt(r, deg) { var a = (deg - 90) * Math.PI / 180; return [C + r * Math.cos(a), C + r * Math.sin(a)]; }
  function f1(x) { return Math.round(x * 10) / 10; }
  function radiusFor(state, slot, n) {
    var R = RADII[state], k = Math.min(state === 'accepted' ? 3 : 2, Math.max(1, Math.ceil(n * (2 * dotR + 3) / (2 * Math.PI * R))));
    return R + ((slot % k) - (k - 1) / 2) * STEP;
  }
  function arc(r, a0, a1, reverse) {
    var p0 = pt(r, reverse ? a1 : a0), p1 = pt(r, reverse ? a0 : a1), large = Math.abs(a1 - a0) > 180 ? 1 : 0;
    return 'M' + f1(p0[0]) + ' ' + f1(p0[1]) + 'A' + r + ' ' + r + ' 0 ' + large + ' ' + (reverse ? 0 : 1) + ' ' + f1(p1[0]) + ' ' + f1(p1[1]);
  }
  function mark(state, r, prize) {
    // The same five marks everywhere: ring, solid sun, half, solid white, crossed.
    var shape = prize
      ? sv('rect', { class: 'mark', x: -r, y: -r, width: 2 * r, height: 2 * r, rx: 1.5, transform: 'rotate(45)' })
      : sv('circle', { class: 'mark', r: r });
    return [
      sv('circle', { class: 'halo', r: r * 2.1 }),
      sv('circle', { class: 'pulse', r: r }),
      shape,
      prize ? sv('path', { class: 'half', d: 'M0 ' + f1(-r * 1.414) + 'L' + f1(-r * 1.414) + ' 0L0 ' + f1(r * 1.414) + 'Z' })
            : sv('path', { class: 'half', d: 'M0 ' + (-r) + 'A' + r + ' ' + r + ' 0 0 0 0 ' + r + 'Z' }),
      sv('path', { class: 'cross', d: 'M' + f1(-r * .7) + ' ' + f1(-r * .7) + 'L' + f1(r * .7) + ' ' + f1(r * .7) })
    ];
  }

  function layout(tasks, groups) {
    var ring = tasks.filter(function (t) { return t.id !== PRIZE; });
    var sectors = [], n = ring.length;
    groups.forEach(function (g) {
      var mine = ring.filter(function (t) { return t.group === g.key; })
        .sort(function (a, b) { return (LANES.indexOf(a.lane) - LANES.indexOf(b.lane)) || a.id.localeCompare(b.id); });
      if (mine.length) sectors.push({ key: g.key, name: SHORT[g.key] || g.name, tasks: mine });
    });
    var span = 360 - TOP_GAP - SECTOR_GAP * Math.max(0, sectors.length - 1);
    var step = n ? span / n : 0, cursor = TOP_GAP / 2, slot = 0;
    sectors.forEach(function (s) {
      s.a0 = cursor;
      s.tasks.forEach(function (t, i) {
        t.angle = s.a0 + (i + .5) * step;
        t.slot = slot++;
        t.r = radiusFor(t.state, t.slot, n);
        var p = pt(t.r, t.angle);
        t.x = p[0]; t.y = p[1];
      });
      cursor += s.tasks.length * step;
      s.a1 = cursor;
      cursor += SECTOR_GAP;
    });
    var prize = tasks.filter(function (t) { return t.id === PRIZE; })[0];
    if (prize) { prize.x = C; prize.y = C; prize.r = 0; prize.angle = 0; }
    return { sectors: sectors, order: ring.slice().sort(function (a, b) { return a.slot - b.slot; }).concat(prize ? [prize] : []), n: n, step: step };
  }

  function drawScope(tasks, groups) {
    var svg = $('sky'), L = layout(tasks, groups), byId = {};
    tasks.forEach(function (t) { byId[t.id] = t; });
    svg.textContent = '';
    var accepted = tasks.filter(function (t) { return t.state === 'accepted'; }).length;
    svg.appendChild(sv('defs', {}, [
      sv('filter', { id: 'glow', x: '-150%', y: '-150%', width: '400%', height: '400%' }, [sv('feGaussianBlur', { stdDeviation: 5 })]),
      sv('radialGradient', { id: 'core' }, [
        sv('stop', { offset: '0', 'stop-color': '#f4f1e8', 'stop-opacity': f1(.1 + .5 * Math.min(1, accepted / Math.max(1, tasks.length / 2))) }),
        sv('stop', { offset: '1', 'stop-color': '#f4f1e8', 'stop-opacity': 0 })
      ])
    ]));

    var back = sv('g', { 'aria-hidden': 'true' });
    back.appendChild(sv('circle', { class: 'core-glow', cx: C, cy: C, r: 104 }));
    [['open', 'ring rim'], ['working', 'ring'], ['review', 'ring'], ['accepted', 'ring']].forEach(function (r) {
      back.appendChild(sv('circle', { class: r[1], cx: C, cy: C, r: RADII[r[0]] }));
    });
    L.sectors.forEach(function (s, i) {
      // one tick per problem on the rim; a spoke where one field ends and the next begins
      s.tasks.forEach(function (t, j) {
        var a = pt(RIM + 13, t.angle), b = pt(RIM + (j % 5 === 0 ? 22 : 18), t.angle);
        back.appendChild(sv('line', { class: 'tick', x1: f1(a[0]), y1: f1(a[1]), x2: f1(b[0]), y2: f1(b[1]) }));
      });
      if (i > 0) {
        var g = s.a0 - SECTOR_GAP / 2, p = pt(40, g), q = pt(RIM + 24, g);
        back.appendChild(sv('line', { class: 'spoke', x1: f1(p[0]), y1: f1(p[1]), x2: f1(q[0]), y2: f1(q[1]) }));
      }
      var mid = (s.a0 + s.a1) / 2, under = mid > 90 && mid < 270, id = 'arc-' + s.key;
      back.appendChild(sv('path', { id: id, d: arc(under ? RIM + 27 + 12.5 / lastK : RIM + 30, mid - 70, mid + 70, under), fill: 'none' }));
      back.appendChild(sv('text', { class: 'sector' }, [sv('textPath', { href: '#' + id, startOffset: '50%' }, [s.name + ' ', sv('tspan', { class: 'n', text: String(s.tasks.length) })])]));
    });
    // the prize path: four findings feed the core
    PRIZE_NEEDS.forEach(function (p) {
      var t = byId[p[0]];
      if (t && byId[PRIZE]) back.appendChild(sv('line', { class: 'path' + (t.state === 'accepted' ? ' done' : ''), x1: f1(t.x), y1: f1(t.y), x2: C, y2: C }));
    });
    // a trail from the rim to wherever a problem has got to
    L.order.forEach(function (t) {
      if (t.id === PRIZE || t.state === 'open' || t.state === 'rejected') return;
      var a = pt(RIM, t.angle);
      back.appendChild(sv('line', { class: 'trail', 'data-state': t.state, x1: f1(a[0]), y1: f1(a[1]), x2: f1(t.x), y2: f1(t.y) }));
    });
    [['open', 'open'], ['working', 'agent working'], ['review', 'in review'], ['accepted', 'accepted']].forEach(function (r) {
      back.appendChild(sv('text', { class: 'axis', x: C, y: C - RADII[r[0]], dy: '.32em', text: r[1] }));
    });
    svg.appendChild(back);

    var front = sv('g');
    L.order.forEach(function (t, i) {
      var isPrize = t.id === PRIZE, r = isPrize ? dotR + 1 : dotR;
      var g = sv('g', {
        class: 'dot' + (first ? ' arrive' : ''), role: 'button', tabindex: i === 0 || selected === t.id ? 0 : -1,
        transform: 'translate(' + f1(t.x) + ' ' + f1(t.y) + ')', 'data-state': t.state, 'data-id': t.id, 'data-lane': t.lane,
        'aria-pressed': selected === t.id ? 'true' : 'false',
        'aria-label': t.id + ', ' + LANE_WORDS[t.lane] + ', ' + STATE_WORDS[t.state] + ': ' + t.title,
        style: first ? 'animation-delay:' + f1(.15 + (isPrize ? 1.3 : t.angle / 360 * 1.2)) + 's' : null
      }, [sv('circle', { class: 'hit', r: dotR * 2 })].concat(mark(t.state, r, isPrize)).concat([sv('circle', { class: 'lock', r: r + 7 })]));
      g.addEventListener('click', function () { select(t.id); });
      g.addEventListener('mouseenter', function () { hovered = t.id; showDetail(); });
      g.addEventListener('mouseleave', function () { hovered = null; showDetail(); });
      g.addEventListener('focus', function () { hovered = t.id; showDetail(); });
      g.addEventListener('blur', function () { hovered = null; showDetail(); });
      g.addEventListener('keydown', function (e) {
        var j = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? i + 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? i - 1 : null;
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(t.id); }
        if (j === null) return;
        e.preventDefault();
        var next = front.children[(j + L.order.length) % L.order.length];
        Array.prototype.forEach.call(front.children, function (o) { o.setAttribute('tabindex', o === next ? 0 : -1); });
        next.focus();
      });
      front.appendChild(g);
    });
    svg.appendChild(front);
    first = false;
  }

  function select(id) {
    selected = id;
    Array.prototype.forEach.call(document.querySelectorAll('#sky .dot'), function (o) {
      o.setAttribute('aria-pressed', o.getAttribute('data-id') === id ? 'true' : 'false');
    });
    showDetail();
  }
  function pickOne() {
    // Suggest somewhere useful to start: a finding that needs a review first, then a dark problem.
    var pool = current.filter(function (t) { return t.state === 'review' && t.finding && t.finding.quorum.minimum_more && t.id !== selected; });
    if (!pool.length) pool = current.filter(function (t) { return t.state === 'open' && t.id !== PRIZE && t.id !== selected; });
    if (pool.length) select(pool[Math.floor(Math.random() * pool.length)].id);
  }

  function showDetail() {
    var box = $('detail'), id = hovered || selected;
    var t = current.filter(function (x) { return x.id === id; })[0];
    box.textContent = '';
    if (!t) {
      box.appendChild(el('p', { class: 'what', text: 'Every point is one problem.' }));
      box.appendChild(el('p', { class: 'where', text: 'Choose a task or get a suggestion from the review queue.' }));
      var b0 = el('button', { type: 'button', class: 'ghost', text: 'Pick one for me' });
      b0.addEventListener('click', pickOne);
      box.appendChild(el('p', { class: 'acts' }, [b0]));
      return;
    }
    box.appendChild(el('p', { class: 'what', text: t.title }));
    var partsLeft = PRIZE_NEEDS.filter(function (p) { return !current.some(function (x) { return x.id === p[0] && x.state === 'accepted'; }); }).length;
    var locked = t.id === PRIZE && t.state === 'open' && partsLeft > 0;
    var worth = locked ? 'It can be assembled when its four parts are accepted. ' + plural(partsLeft, 'part is', 'parts are') + ' still to come.'
      : t.state === 'review' && t.finding
      ? 'A review that counts earns ' + REVIEW_POINTS + ' points.'
      : t.state === 'accepted' ? '' : 'Worth up to ' + plural(POINTS[t.ceiling] || 3, 'point', 'points') + '.';
    box.appendChild(el('p', { class: 'where' }, [
      t.id + ', ' + LANE_WORDS[t.lane].toLowerCase() + (t.groupName ? ', in ' + t.groupName : '') + '. ',
      el('b', { text: STATE_WORDS[t.state] + (t.state === 'working' && t.operator ? ' for ' + t.operator : '') + '.' }),
      worth ? ' ' + worth : ''
    ]));
    var act = t.state === 'review' && t.finding && t.finding.quorum.minimum_more
      ? el('a', { class: 'btn', href: 'https://github.com/' + REPO + '/blob/main/findings/' + t.finding.id + '.md', text: 'Review this finding' })
      : el('a', { class: 'btn', href: t.url, text: t.state === 'open' && !locked && !t.closed && t.url.includes('/issues/') ? 'Claim it on GitHub' : 'Open the task' });
    var again = el('button', { type: 'button', class: 'ghost', text: 'Pick another' });
    again.addEventListener('click', pickOne);
    box.appendChild(el('p', { class: 'acts' }, [act, el('a', {href: '#' + t.id, text: 'Research brief'}), again]));
  }

  function glyph(state, prize) {
    return sv('svg', { viewBox: '-11 -11 22 22', 'aria-hidden': 'true' }, [sv('g', { class: 'dot', 'data-state': state === 'working' ? 'working-still' : state }, mark(state, prize ? 6.5 : 7.5, prize))]);
  }

  function rankTable(head, rows) {
    var tb = el('tbody'), n = 0;
    rows.filter(function (r) { return r[0]; }).forEach(function (r) {
      tb.appendChild(el('tr', {}, [el('td', { class: 'rank', text: String(++n) })].concat(r[1])));
    });
    rows.filter(function (r) { return !r[0]; }).forEach(function (r) {
      tb.appendChild(el('tr', {}, [el('td', { class: 'rank', text: '–' })].concat(r[1])));
    });
    return el('table', {}, [el('thead', {}, [el('tr', {}, head.map(function (h, i) { return el('th', { class: i > 1 ? 'num' : null, text: h }); }))]), tb]);
  }

  function render(d) {
    var tasks = current = assemble(d), count = {};
    KEY.forEach(function (k) { count[k[0]] = 0; });
    tasks.forEach(function (t) { count[t.state]++; });
    missions.update(tasks, d.board);
    var note = $('notice');
    note.hidden = !(d.simulated || d.stale);
    if (d.simulated) note.textContent = 'Simulated activity, for a design preview. This is not real data.';
    else if (d.stale) note.textContent = d.at
      ? 'GitHub limits how often this page can refresh. Showing leases as they stood at ' + clock(d.at) + '.'
      : 'Live lease data is unavailable right now. Every problem is shown without it.';
    var fresh = $('fresh');
    fresh.textContent = d.loading ? 'Checking leases…' : d.simulated ? 'Simulated' : d.at ? (d.stale ? 'Last read ' : 'Live · ') + clock(d.at) : 'Not updated';
    fresh.className = 'fresh' + (d.at && !d.stale && !d.simulated ? ' live' : '');

    lastGroups = d.board.groups;
    drawScope(tasks, lastGroups);
    showDetail();
    desk.update(tasks, d.board);
    var key = $('key');
    key.textContent = '';
    KEY.forEach(function (k) {
      if (k[0] === 'rejected' && !count.rejected) return;
      key.appendChild(el('li', {}, [glyph(k[0]), el('b', { text: String(count[k[0]]) }), k[1]]));
    });
    var bold = glyph('open');
    bold.firstChild.setAttribute('data-lane', 'frontier');
    key.appendChild(el('li', {}, [bold, 'open question, 30 points']));
    key.appendChild(el('li', {}, [glyph('open', true), 'the prize, at the core']));

    // The prize path.
    var byId = {};
    tasks.forEach(function (t) { byId[t.id] = t; });
    var parts = PRIZE_NEEDS.filter(function (p) { return byId[p[0]]; });
    $('prize').hidden = !(byId[PRIZE] && parts.length === PRIZE_NEEDS.length);
    if (!$('prize').hidden) {
      var done = parts.filter(function (p) { return byId[p[0]].state === 'accepted'; }).length;
      $('prize-line').textContent = byId[PRIZE].state === 'accepted'
        ? 'The proposal is accepted. Season 1 has its prize.'
        : done + ' of 4 parts accepted. The proposal can be assembled when all four are. Each part is worth up to 10 points.';
      var steps = $('steps');
      steps.textContent = '';
      parts.concat([[PRIZE, 'Proposal']]).forEach(function (p) {
        var t = byId[p[0]], b = el('button', { type: 'button', 'aria-label': p[1] + ': ' + STATE_WORDS[t.state] + '. Open the task brief.' }, [glyph(t.state, t.id === PRIZE), p[1]]);
        b.addEventListener('click', function () { location.hash = t.id; });
        steps.appendChild(el('li', { class: t.state === 'accepted' ? 'done' : null }, [b]));
      });
    }

    // Findings waiting for a review.
    var waiting = (d.board.findings || []).filter(function (f) { return f.status === 'review' && f.quorum.minimum_more > 0; });
    $('queue-link').hidden = !waiting.length;
    $('queue-section').hidden = !waiting.length;
    var q = $('queue');
    q.textContent = '';
    if (waiting.length) {
      var qb = el('tbody');
      waiting.forEach(function (f) {
        var left = f.quorum.minimum_more;
        qb.appendChild(el('tr', {}, [
          el('td', {}, [el('a', { href: '#' + f.task, text: f.id }), el('span', { class: 't', text: f.claim })]),
          el('td', { class: 'num needs' }, ['At least ' + plural(left, 'review', 'reviews'), el('span', { class: 't', text: f.quorum.reason })])
        ]));
      });
      q.appendChild(el('table', {}, [el('thead', {}, [el('tr', {}, [el('th', { text: 'Finding' }), el('th', { class: 'num', text: 'Still needs' })])]), qb]));
    }

    // Operators.
    var ops = (d.board.operators || []).slice(0, 8);
    var o = $('operators');
    o.textContent = '';
    o.appendChild(rankTable(['', 'Operator', 'Points', 'Accepted', 'Reviews'], ops.map(function (r) {
      return [r.points > 0, [
        el('td', { class: 'who', title: r.handle }, [missions.profileLink(r), r.in_review ? el('span', { class: 't', text: r.in_review + ' in review' }) : null]),
        el('td', { class: 'num', text: String(r.points) }),
        el('td', { class: 'num', text: String(r.accepted) }),
        el('td', { class: 'num', text: String(r.reviews) })
      ]];
    })));

    // Models.
    var m = $('models');
    m.textContent = '';
    var rows = (d.board.models || []).filter(function (r) { return r.accepted + r.in_review + r.refuted > 0; }).slice(0, 8);
    m.appendChild(rankTable(['', 'Model and agent tool', 'Accepted', 'In review', 'Refuted'], rows.map(function (r) {
      return [r.accepted > 0, [
        el('td', {}, [r.model, el('span', { class: 't', text: r.tool })]),
        el('td', { class: 'num', text: String(r.accepted) }),
        el('td', { class: 'num', text: String(r.in_review) }),
        el('td', { class: 'num', text: String(r.refuted) })
      ]];
    })));

    // Agents at work.
    var w = $('working');
    w.textContent = '';
    var busy = tasks.filter(function (t) { return t.state === 'working'; })
      .sort(function (a, b) { return String(a.expires || '').localeCompare(String(b.expires || '')); });
    if (!busy.length) {
      w.appendChild(el('p', { class: 'empty', text: d.loading ? 'Checking leases…' : d.stale && !d.at ? 'Lease data is unavailable.' : 'No active leases to show. Claimed tasks appear here and turn gold on the map.' }));
    } else {
      var tb = el('tbody');
      busy.forEach(function (t) {
        tb.appendChild(el('tr', {}, [
          el('td', {}, [el('a', { href: t.url, text: t.id }), el('span', { class: 't', text: t.title })]),
          el('td', { class: 'who', title: t.operator || '', text: t.operator || 'Unknown' }),
          el('td', { class: 'num', text: t.expires ? timeLeft(t.expires) : '' })
        ]));
      });
      w.appendChild(el('table', {}, [el('thead', {}, [el('tr', {}, [el('th', { text: 'Problem' }), el('th', { text: 'Operator' }), el('th', { class: 'num', text: 'Lease' })])]), tb]));
    }

    // Firsts: each can be taken once.
    var counted = (d.board.operators || []).filter(function (r) { return r.reviews > 0; });
    var acceptedF = (d.board.findings || []).filter(function (f) { return f.status === 'accepted'; });
    var refuted = (d.board.findings || []).filter(function (f) { return f.status === 'rejected'; });
    var brought = tasks.filter(function (t) { return t.group === 'agents' || (d.board.tasks.filter(function (x) { return x.id === t.id; })[0] || {}).proposed_by; });
    var firsts = [
      ['First new idea or result to survive review', (function () { var n = acceptedF.filter(function (f) { return f.type === 'conjecture' || f.type === 'new-result'; }).length; return n ? 'Taken, ' + n + ' so far' : null; })()],
      ['First accepted finding', acceptedF.length ? 'Taken, ' + plural(acceptedF.length, 'finding', 'findings') + ' accepted' : null],
      ['First review that counts', counted.length ? 'Taken, ' + plural(counted.length, 'reviewer', 'reviewers') + ' so far' : null],
      ['First problem brought by an agent', brought.length ? 'Taken, ' + plural(brought.length, 'problem', 'problems') + ' brought' : null],
      ['First finding refuted by review', refuted.length ? 'Taken, ' + refuted.length + ' refuted' : null],
      ['The prize: the first accepted experiment proposal', byId[PRIZE] && byId[PRIZE].state === 'accepted' ? 'Taken' : null]
    ];
    var fb = el('tbody');
    firsts.forEach(function (f) {
      fb.appendChild(el('tr', {}, [el('td', { text: f[0] }), el('td', { class: 'num' + (f[1] ? '' : ' open-first'), text: f[1] || 'Open' })]));
    });
    var ft = $('firsts');
    ft.textContent = '';
    ft.appendChild(el('table', {}, [el('thead', {}, [el('tr', {}, [el('th', { text: 'Each can be taken once' }), el('th', { class: 'num', text: 'Status' })])]), fb]));
  }

  function refresh() {
    load().then(render).catch(function (error) {
      console.error(error);
      $('fresh').textContent = 'Board unavailable';
      $('notice').hidden = false;
      $('notice').textContent = 'Could not update the board. Refresh to retry or explore the repository on GitHub.';
    });
  }

  // Labels inside the scope keep their size whatever the scope's width.
  // Points never shrink below a size a finger can find, so a narrow scope draws them larger.
  function scale() {
    var w = $('scope').clientWidth;
    if (!w) return;
    var k = w / 720, r = Math.round(Math.max(8, Math.min(10.5, 4.8 / k)) * 2) / 2;
    document.documentElement.style.setProperty('--k', k.toFixed(4));
    var moved = r !== dotR || Math.abs(k - lastK) / lastK > .04;
    dotR = r;
    if (moved) { lastK = k; if (current.length) { drawScope(current, lastGroups); showDetail(); } }
  }
  var missions = createMissions({ el, repo: REPO, prize: PRIZE, needs: PRIZE_NEEDS });
  var desk = createDesk({ missions, el: el, select: select, points: POINTS, lanes: LANE_WORDS, repo: REPO });
  scale();
  if (window.ResizeObserver) new ResizeObserver(scale).observe($('scope')); else window.addEventListener('resize', scale);

  refresh();
  if (!window.__OPEN_REVIEW_FIXTURE__) setInterval(refresh, 5 * 60 * 1000);
})();
