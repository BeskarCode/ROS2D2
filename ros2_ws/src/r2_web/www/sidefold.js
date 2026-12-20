// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// IDE-like side panels: <aside class="side [right]" data-fold="key" data-label="Name"> folds to a thin strip
// with its name upright, and unfolds with a click on the strip. Each panel's state is kept in this browser.
//   initFolds()            (once per page: every aside[data-fold])
export const foldKey = (key) => `r2web.fold.${key}`;
export const foldedFrom = (stored) => stored === '1';

function store(key, folded) { try { localStorage.setItem(foldKey(key), folded ? '1' : '0'); } catch { /* private mode */ } }
function stored(key) { try { return localStorage.getItem(foldKey(key)); } catch { return null; } }

export function foldable(aside) {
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
