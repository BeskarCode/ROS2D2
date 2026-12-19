// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup's one card layout (design 2026-12-19, 7.4): a list on the left, one entry per thing to set,
// and its card on the right: title, one line of what it is, the basics, "Advanced (n)" folded, the
// help behind one icon, and the action bar always in the same order (configlogic.ACTIONS).
import { actionOrder } from './configlogic.js';

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const icon = (name) => { const i = document.createElement('i'); i.className = `fa-solid ${name}`; return i; };

/** The list: items [{ id, icon, text, title?, cls? }]; the selected one marked; a click calls onSelect(id). */
export function renderList(box, items, selected, onSelect) {
  box.replaceChildren(...items.map((it) => {
    const b = el('button', `cfgitem${it.id === selected ? ' on' : ''}${it.cls ? ` ${it.cls}` : ''}`);
    b.type = 'button';
    b.dataset.id = it.id;
    b.title = it.title || it.text;
    b.setAttribute('aria-current', String(it.id === selected));
    b.append(icon(it.icon), el('span', '', it.text));
    b.addEventListener('click', () => onSelect(it.id));
    return b;
  }));
}

/** A card. basic, advanced: Node[]; help: text shown by the ? icon; actions: { view, test, defaults, save }
 *  each { text?, icon?, title?, onClick }. Returns { root, setUnsaved(n), body, advancedBox }. */
export function renderCard({ title, icon: ic, summary, basic = [], advanced = [], help = '', actions = {} }) {
  const root = el('div', 'cfgcard');
  const h = el('h3');
  h.append(icon(ic || 'fa-sliders'), el('span', '', title));
  let helpBox = null;
  if (help) {
    const q = el('button', 'cfghelp');
    q.type = 'button';
    q.title = 'How it works';
    q.setAttribute('aria-label', 'How it works');
    q.append(icon('fa-circle-question'));
    helpBox = el('p', 'help cfghelptext', help);
    helpBox.hidden = true;
    q.addEventListener('click', () => { helpBox.hidden = !helpBox.hidden; });
    h.append(q);
  }
  root.append(h);
  if (summary) root.append(el('p', 'cfgsum', summary));
  if (helpBox) root.append(helpBox);
  const body = el('div', 'cfgbasic');
  body.append(...basic);
  root.append(body);
  const adv = el('details', 'cfgadv');
  const sum = el('summary', '', `Advanced (${advanced.length})`);
  adv.append(sum, ...advanced);
  adv.hidden = !advanced.length;
  root.append(adv);
  const bar = el('div', 'cfgbar');
  let chip = null;
  const DEF = { view: ['View', 'fa-eye'], test: ['Test', 'fa-vial'], defaults: ['Defaults', 'fa-rotate-left'], save: ['Save', 'fa-floppy-disk'] };
  for (const a of actionOrder(actions)) {
    if (a === 'unsaved') { chip = el('span', 'badge warn cfgdirty'); chip.hidden = true; bar.append(chip); continue; }
    const spec = actions[a], b = el('button', a === 'save' ? 'primary' : '');
    b.type = 'button';
    b.dataset.action = a;
    b.title = spec.title || DEF[a][0];
    b.append(icon(spec.icon || DEF[a][1]), document.createTextNode(spec.text || DEF[a][0]));
    b.addEventListener('click', spec.onClick);
    bar.append(b);
  }
  if (bar.childElementCount) root.append(bar);
  return {
    root, body, advancedBox: adv,
    setUnsaved(n) { if (!chip) return; chip.hidden = !n; chip.textContent = `● ${n} unsaved change${n === 1 ? '' : 's'}`; },
  };
}
