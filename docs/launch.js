// Shared by the mission desk, the review queue and standalone challenges.
// A handoff only prepares a draft. Never send on behalf of an operator.
function launchIcon(id) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  const use = document.createElementNS(ns, 'use');
  use.setAttribute('href', '#' + id);
  svg.setAttribute('class', 'icon');
  svg.setAttribute('aria-hidden', 'true');
  svg.append(use);
  return svg;
}
function createPromptControls(project) {
  function el(tag, attrs, children = []) {
    const node = document.createElement(tag);
    for (const [key,value] of Object.entries(attrs)) {
      if (key === 'text') node.textContent = value;
      else node.setAttribute(key, value);
    }
    node.append(...children);
    return node;
  }
  const text = (tag, value, cls) => el(tag, { text: value, class: cls });
  const link = (label, href, cls = '') => el('a', { text: label, href, class: cls });
  function button(label, click) {
    const node = el('button', { type: 'button', text: label, class: 'btn' });
    node.onclick = click;
    return node;
  }
  const apps = [
    ['Codex', 'codex://threads/new?originUrl=' + encodeURIComponent(project + '.git') + '&prompt=',
      'Open ChatGPT if asked. Select Open Review or a new empty folder before sending.'],
    ['Cursor', 'cursor://anysphere.cursor-deeplink/prompt?text=', 'Review the prompt, choose Create Chat, then check Local or Cloud before sending.'],
    ['Claude', 'claude://code/new?q=', 'In Claude Desktop, sign in if asked. Check the Code folder and review the full draft before sending.']
  ];
  function promptControls(prompt, { remember = () => true, submit = false, prefix = '', hint } = {}) {
    const box = el('textarea', { id: prefix + 'addr', readonly: '', rows: 5, 'aria-label': 'Agent prompt' });
    box.value = prompt;
    const preview = el('details', { class: 'prompt-preview' }, [
      el('summary', { text: 'Preview prompt' }), box, link('Read the protocol ↗', project + '/blob/main/protocol.txt')
    ]);
    const note = text('p', submit ? 'Copy into your existing agent conversation.' :
      hint || 'Use Open Review or an empty folder. Codex may open as ChatGPT.', 'launch-note');
    note.setAttribute('role', 'status');
    const copy = button('Copy prompt', async () => {
      if (!remember()) return;
      try {
        await navigator.clipboard.writeText(prompt);
        copy.replaceChildren('Copied ✓');
        note.textContent = submit ? 'Paste into the conversation with your draft. Review before publishing.' :
          'Paste in your coding agent and send. It will wait for your go-ahead.';
      } catch {
        preview.open = true;
        box.focus(); box.select();
        note.textContent = 'Use Copy on the selected prompt, then paste it into your coding agent.';
      }
    });
    copy.id = prefix + 'copy';
    copy.prepend(launchIcon('copy-mark'));
    const handoff = el('div', { class: 'handoff' }, [copy]);
    if (!submit) {
      // These app schemes prefill the composer. They never submit or publish.
      for (const [app,base,help] of apps) {
        const a = link(app, base + encodeURIComponent(prompt), 'outline');
        a.prepend(launchIcon(app.toLowerCase() + '-mark'));
        const label = 'Open in ' + (app === 'Claude' ? 'Claude Code' : app);
        a.setAttribute('aria-label', label);
        a.title = label + ' · ' + help;
        a.addEventListener('click', e => {
          e.stopPropagation();
          if (!remember()) { e.preventDefault(); return; }
          note.textContent = help + ' If nothing opens, use Copy prompt.';
        });
        handoff.append(a);
      }
    }
    return { handoff, note, preview, copy };
  }

  return promptControls;
}
