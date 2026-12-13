// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The console's own confirmation window, instead of the browser's confirm(): same colours and
// buttons as the rest of the console. Esc or Cancel = no; Enter or the main button = yes.
// Its look is in console.css (.r2dlg).
//   if (await confirmDialog({ title, lines: ['…', '…'], ok: 'Flash', icon: 'fa-microchip', warn: '…' })) …

const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;     // text from the Pi goes in as text, never as HTML
  return e;
};
const icon = (name) => el('i', `fa-solid ${name}`);

export function confirmDialog({ title, lines = [], warn = '', ok = 'OK', cancel = 'Cancel', icon: ic = 'fa-circle-question' }) {
  return new Promise((resolve) => {
    const d = el('dialog', 'r2dlg');
    const h = el('h3');
    h.append(icon(ic), document.createTextNode(title));
    const body = el('div', 'body');
    for (const l of lines) body.append(el('p', '', l));
    if (warn) {
      const w = el('p', 'warn');
      w.append(icon('fa-triangle-exclamation'), document.createTextNode(warn));
      body.append(w);
    }
    const acts = el('div', 'acts');
    const no = el('button', '', cancel);
    const yes = el('button', 'primary', ok);
    no.type = yes.type = 'button';
    acts.append(no, yes);
    d.append(h, body, acts);
    const done = (v) => { d.close(); d.remove(); resolve(v); };
    no.addEventListener('click', () => done(false));
    yes.addEventListener('click', () => done(true));
    d.addEventListener('cancel', (e) => { e.preventDefault(); done(false); });   // Esc
    document.body.append(d);
    d.showModal();
    yes.focus();
  });
}

// The same window with a text box: the text typed (trimmed), or null for Cancel / Esc / empty.
//   const name = await promptDialog({ title: 'Name this favourite', value: 'Vol +', max: 20 })
export function promptDialog({ title, lines = [], value = '', max = 40, ok = 'OK', cancel = 'Cancel', icon: ic = 'fa-pen' }) {
  return new Promise((resolve) => {
    const d = el('dialog', 'r2dlg');
    const h = el('h3');
    h.append(icon(ic), document.createTextNode(title));
    const body = el('div', 'body');
    for (const l of lines) body.append(el('p', '', l));
    const input = el('input');
    input.type = 'text';
    input.maxLength = max;
    input.value = value;
    body.append(input);
    const acts = el('div', 'acts');
    const no = el('button', '', cancel);
    const yes = el('button', 'primary', ok);
    no.type = yes.type = 'button';
    acts.append(no, yes);
    d.append(h, body, acts);
    const done = (v) => { d.close(); d.remove(); resolve(v); };
    no.addEventListener('click', () => done(null));
    yes.addEventListener('click', () => done(input.value.trim() || null));
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); yes.click(); } });
    d.addEventListener('cancel', (e) => { e.preventDefault(); done(null); });
    document.body.append(d);
    d.showModal();
    input.focus();
    input.select();
  });
}
