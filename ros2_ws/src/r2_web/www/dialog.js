// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The console's own confirmation window, instead of the browser's confirm(): same colours and
// buttons as the rest of the console. Esc or Cancel = no; Enter or the main button = yes.
// Its look is in console.css (.r2dlg). It opens under the header (panel.js), so the header's STOP still works.
//   if (await confirmDialog({ title, lines: ['…', '…'], ok: 'Flash', icon: 'fa-microchip', warn: '…' })) …

import { openPanel } from './panel.js';

const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;     // text from the Pi goes in as text, never as HTML
  return e;
};
const icon = (name) => el('i', `fa-solid ${name}`);

// open `d` under the header; `done(v)` answers once and closes it (Esc or a close from elsewhere = `no`)
function openAnswer(d, resolve, no) {
  let answered = false;
  let close = null;
  const done = (v) => {
    if (answered) return;
    answered = true;
    if (close) close();
    d.remove();
    resolve(v);
  };
  close = openPanel(d, { onClose: () => done(no) });      // it adds d to the page
  return done;
}

// A window while something runs, with no buttons: nothing else can be pressed (the header's STOP still
// works) and Esc does not close it. Returns close(), to call when it is over.
//   const busy = busyDialog({ title: 'Adjusting', lines: ['Measuring…'] }); try { await … } finally { busy(); }
export function busyDialog({ title, lines = [], icon: ic = 'fa-spinner fa-spin' }) {
  const d = el('dialog', 'r2dlg');
  const h = el('h3');
  h.append(icon(ic), document.createTextNode(title));
  const body = el('div', 'body');
  for (const l of lines) body.append(el('p', '', l));
  d.append(h, body);
  let finished = false;
  let shown = null;
  const keep = () => { if (!finished) shown = openPanel(d, { onClose: keep }); };
  keep();
  return () => {
    if (finished) return;
    finished = true;
    shown();
    d.remove();
  };
}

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
    const no = el('button', '', cancel ?? '');
    const yes = el('button', 'primary', ok);
    no.type = yes.type = 'button';
    acts.append(...(cancel == null ? [] : [no]), yes);
    d.append(h, body, acts);
    const done = openAnswer(d, resolve, false);      // Esc = no
    no.addEventListener('click', () => done(false));
    yes.addEventListener('click', () => done(true));
    yes.focus();
  });
}

// The same window with a text box: the text typed (trimmed), or null for Cancel / Esc / empty.
//   const name = await promptDialog({ title: 'Name this favourite', value: 'Vol +', max: 20 })
//   fix: text -> the text allowed, put right in the box as it is typed (a name with rules never ends in an error)
export function promptDialog({ title, lines = [], value = '', max = 40, ok = 'OK', cancel = 'Cancel', icon: ic = 'fa-pen', fix = null }) {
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
    if (fix) {
      input.autocapitalize = 'none';
      const clean = (e) => {
        if (e.isComposing) return;                 // a phone's keyboard half way through a word
        const was = input.value, now = fix(was);
        if (now === was) return;
        const at = fix(was.slice(0, input.selectionStart)).length;
        input.value = now;
        input.setSelectionRange(at, at);
      };
      input.addEventListener('input', clean);
      input.addEventListener('compositionend', clean);
    }
    body.append(input);
    const acts = el('div', 'acts');
    const no = el('button', '', cancel);
    const yes = el('button', 'primary', ok);
    no.type = yes.type = 'button';
    acts.append(no, yes);
    d.append(h, body, acts);
    const done = openAnswer(d, resolve, null);       // Esc = no
    no.addEventListener('click', () => done(null));
    yes.addEventListener('click', () => done((fix ? fix(input.value) : input.value).trim() || null));
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); yes.click(); } });
    input.focus();
    input.select();
  });
}

// A help window ("How it works"): the title, the help (a Node, or text), and Close. Esc, Close or a
// click outside it closes it. Wider than the questions, for reading.
//   helpDialog({ title: 'How it works', body: node })
export function helpDialog({ title, body }) {
  return new Promise((resolve) => {
    const d = el('dialog', 'r2dlg r2help');
    const h = el('h3');
    h.append(icon('fa-circle-info'), document.createTextNode(title));
    const b = el('div', 'body');
    if (typeof body === 'string') b.append(el('p', '', body)); else b.append(body);
    const acts = el('div', 'acts');
    const close = el('button', 'primary', 'Close');
    close.type = 'button';
    acts.append(close);
    d.append(h, b, acts);
    const done = openAnswer(d, resolve, undefined);
    close.addEventListener('click', () => done(undefined));
    d.addEventListener('click', (e) => { if (e.target === d) done(undefined); });     // the backdrop
    close.focus();
  });
}
