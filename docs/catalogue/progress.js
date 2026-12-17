// Only a reviewed change to records.json updates the public history.
// Following and evidence notes live on this device, independent of task leases.
function progressTracker({node, label, link, cite, route}) {
  const memory = new Map();
  const key = id => 'open-review:progress:v1:' + id;
  const empty = () => ({following:false, notes:[]});
  const safeSource = url => {
    try {
      const u = new URL(url);
      return u.protocol === 'https:' && !u.username && !u.password;
    } catch { return false; }
  };
  function read(a) {
    if (memory.has(a.id)) return memory.get(a.id);
    try {
      const data = JSON.parse(localStorage.getItem(key(a.id)));
      if (Array.isArray(data?.notes)) return data;
    } catch {}
    return empty();
  }
  function mine(a) {
    const data = read(a);
    return data.following || data.notes.length > 0;
  }
  function detail(d,a) {
    const root = node('section','timeline');
    root.tabIndex = -1;
    const title = node('h2','','Progress');
    const follow = node('button','outline');
    const head = node('div','log-head');
    head.append(title,follow);
    const message = node('small');
    message.setAttribute('role','status');
    const local = node('div','private-log');
    root.append(label(a.title),head,message);
    const data = read(a);
    if (a.history?.length) {
      root.append(node('p','caption','External reports · No Open Review impact claimed'));
      for (const event of [...a.history].reverse()) {
        const item = node('article','milestone');
        const source = event.source === 'study' ? d.source : event.source === 'use' ? a.source : event.source;
        item.append(label(event.date + ' · ' + event.type),node('h3','',event.title),
          node('p','',event.change),cite(source));
        root.append(item);
      }
    } else {
      root.append(node('p','caption',a.via ? 'This connection is untested. No result has been recorded.' :
        'Current evidence · ' + a.stage + '. No dated milestones have been logged yet.'));
    }

    const editor = node('details','note-editor');
    const form = node('form');
    const today = new Date().toISOString().slice(0,10);
    function field(tag,text,props) {
      const wrapper = node('label','',text);
      const input = Object.assign(node(tag), {required:true}, props);
      wrapper.append(input);
      form.append(wrapper);
      return input;
    }
    const date = field('input','Evidence date',{type:'date',name:'date',max:today,value:today});
    const outcome = field('select','What did you find?',{name:'outcome'});
    for (const value of ['New evidence','No improvement','Unclear result','Adoption reported']) {
      outcome.add(new Option(value,value));
    }
    const source = field('input','Public source',{name:'source',type:'url',maxLength:500,placeholder:'https://…'});
    const result = field('textarea','What changed compared with the baseline? What remains open?',{
      name:'result',rows:4,maxLength:1000
    });
    const save = node('button','btn','Save on this device');
    form.append(save);
    editor.append(node('summary','','+ Record evidence'),node('p','caption',
      'Saved in this browser only. Use public evidence. Keep personal or sensitive information out of your notes.'),form);
    root.append(local,editor,link('My research on this device →',route({view:'progress',log:'mine'}),'via'));

    function render() {
      follow.textContent = data.following ? 'Following ✓' : 'Follow';
      follow.setAttribute('aria-pressed',String(!!data.following));
      local.replaceChildren();
      for (const n of data.notes) {
        const item = node('article','local-note');
        const remove = node('button','ghost','Delete note');
        remove.onclick = () => {
          if (!window.confirm('Delete this private note?')) return;
          data.notes = data.notes.filter(x=>x !== n);
          persist('Note deleted.');
        };
        item.append(label('Private · ' + n.date + ' · ' + n.outcome), node('p','',n.result));
        if (safeSource(n.source)) item.append(link('Source ↗',n.source,'citation'));
        const report = node('details','report');
        const draft = node('textarea');
        draft.rows = 6;
        draft.readOnly = true;
        draft.setAttribute('aria-label','Evidence to share');
        draft.value = [a.title+' ('+a.id+')', 'Bottleneck · '+a.barrier, n.date+' · '+n.outcome,
          n.result,n.source,'Please check this evidence before updating the public progress log.'].join('\n');
        draft.onfocus = () => draft.select();
        report.append(node('summary','','Suggest a public update'),node('p','caption',
          'Review and copy this note. Paste it into a new GitHub issue if you want it published under your account. Maintainers check the source before updating the log.'),
          draft,link('Open blank issue on GitHub ↗','https://github.com/arcticpalm/open-review/issues/new','citation'));
        item.append(report,remove);
        local.append(item);
      }
    }
    function persist(text) {
      memory.set(a.id,data);
      try {
        localStorage.setItem(key(a.id),JSON.stringify(data));
        message.textContent = text;
      } catch {
        message.textContent = 'Storage unavailable. Changes last until reload.';
      }
      render();
    }
    follow.onclick = () => {
      data.following = !data.following;
      persist(data.following ? 'Following in My research on this device.' : 'Unfollowed. Saved notes stay private.');
    };
    source.oninput = result.oninput = () => {source.setCustomValidity('');result.setCustomValidity('');};
    form.onsubmit = e => {
      e.preventDefault();
      if (!safeSource(source.value)) source.setCustomValidity('Use a public HTTPS link without credentials.');
      if (!result.value.trim()) result.setCustomValidity('Describe the evidence.');
      if (!form.reportValidity()) return;
      data.notes.unshift({date:date.value,outcome:outcome.value,source:source.value,result:result.value.trim()});
      persist('Saved privately. Public progress is unchanged.');
      form.reset();
      editor.open = false;
    };
    render();
    return root;
  }
  return {detail, read, mine};
}
