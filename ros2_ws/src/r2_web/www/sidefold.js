// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// IDE-like side panels: <aside class="side [right]" data-fold="key" data-label="Name"> folds to a thin strip
// with its name upright, and unfolds with a click on the strip. Each panel's state is kept in this browser.
//   initFolds()            (once per page: every aside[data-fold])
export const foldKey = (key) => `r2web.fold.${key}`;
export const foldedFrom = (stored) => stored === '1';

function store(key, folded) { try { localStorage.setItem(foldKey(key), folded ? '1' : '0'); } catch { /* private mode */ } }
function stored(key) { try { return localStorage.getItem(foldKey(key)); } catch { return null; } }

export function foldable(aside) {
  if (aside.querySelector(':scope > .foldstrip')) return;     // already
  const key = aside.dataset.fold, label = aside.dataset.label || '';
  const right = aside.classList.contains('right');
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'foldbtn';
  const strip = document.createElement('button');
  strip.type = 'button';
  strip.className = 'foldstrip';
  strip.innerHTML = `<i class="fa-solid ${right ? 'fa-angles-left' : 'fa-angles-right'}"></i><span></span>`;
  strip.querySelector('span').textContent = label;
  strip.title = `Show ${label}`;
  aside.prepend(strip);
  const head = aside.querySelector('.sidehead');
  (head || aside).append(btn);
  const set = (folded) => {
    aside.classList.toggle('folded', folded);
    btn.innerHTML = `<i class="fa-solid ${right ? 'fa-angles-right' : 'fa-angles-left'}"></i>`;
    btn.title = `Fold ${label} to the side`;
    btn.setAttribute('aria-expanded', String(!folded));
    store(key, folded);
    dispatchEvent(new Event('resize'));          // the maps and 3D views take the room
  };
  btn.addEventListener('click', () => set(true));
  strip.addEventListener('click', () => set(false));
  set(foldedFrom(stored(key)));
}

export function initFolds(root = document) { root.querySelectorAll('aside[data-fold]').forEach(foldable); }

// An accordion, like a code editor's side sections: in <div data-accordion="key">, each child card whose
// first child is an <h4> is a section; clicking a title opens that one and folds the others, so the
// column never scrolls. The open one is kept in this browser (the first one, the first time).
//   initAccordions()       (once per page: every [data-accordion])
export const accKey = (key) => `r2web.acc.${key}`;

export function accordion(box) {
  const key = box.dataset.accordion;
  const secs = [...box.children].filter((c) => c.firstElementChild && c.firstElementChild.tagName === 'H4');
  const open = (i) => {
    secs.forEach((s, j) => {
      s.classList.toggle('acc-shut', j !== i);
      s.firstElementChild.setAttribute('aria-expanded', String(j === i));
    });
    try { localStorage.setItem(accKey(key), String(i)); } catch { /* private mode */ }
  };
  secs.forEach((s, i) => {
    const h = s.firstElementChild;
    h.classList.add('acc-head');
    h.tabIndex = 0;
    h.setAttribute('role', 'button');
    h.title = 'Open this section (the others fold)';
    h.addEventListener('click', () => open(i));
    h.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(i); } });
  });
  let first = 0;
  try { first = Number(localStorage.getItem(accKey(key)) || 0); } catch { /* private mode */ }
  open(first >= 0 && first < secs.length ? first : 0);
}

export function initAccordions(root = document) { root.querySelectorAll('[data-accordion]').forEach(accordion); }
