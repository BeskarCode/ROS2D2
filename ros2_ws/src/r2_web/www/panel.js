// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Every window of the console (confirmations, Navigation settings, the System details) opens through here,
// UNDER the header: never in the browser's top layer (showModal), which would cover the header and leave its
// STOP unclickable. A backdrop covers the page below the header only, so the page behind does not take clicks
// but the header does. Esc closes the window on top, one per press. Its look: .r2panel in console.css.
//   const close = openPanel(dialog, { onClose: () => …, closeOnBackdrop: true });
import { panelBox, panelStack } from './panellogic.js';

const stack = panelStack();
const opened = new WeakMap();          // dialog -> its panel, while open
let wired = false;

/** Where the header ends on screen, in px (0 when the page has none). */
export function headerBottom() {
  const h = document.querySelector('header');
  return h ? h.getBoundingClientRect().bottom : 0;
}

function placeAll() {
  const hb = headerBottom();
  document.documentElement.style.setProperty('--header-bottom', `${Math.round(hb)}px`);
  for (const p of stack.all()) p.place(hb);
}

// once per page: Esc closes the top window only; a resize or a header that wraps to more lines re-places them
function wire() {
  if (wired) return;
  wired = true;
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || !stack.top()) return;
    e.preventDefault();
    e.stopImmediatePropagation();      // this Esc was for the window: not also for the Remote or a maximized view
    stack.top().close();
  });
  window.addEventListener('resize', placeAll);
  const h = document.querySelector('header');
  if (h && typeof ResizeObserver === 'function') new ResizeObserver(placeAll).observe(h);
}

/** Keep --header-bottom (px) up to date for the CSS of windows that are not dialogs (the Remote, the
 *  maximized sensor view): they start under the header too. */
export function trackHeader() {
  wire();
  placeAll();
}

/** Open `dialog` (a <dialog>) under the header, above the windows already open. Returns its close function;
 *  dialog.close() from anywhere closes it the same way. onClose runs once, however it was closed. */
export function openPanel(dialog, { onClose, closeOnBackdrop = false } = {}) {
  const was = opened.get(dialog);
  if (was) return was.close;
  wire();
  const bg = document.createElement('div');
  bg.className = 'r2panel-bg';
  // the last one opened is on top: same layer, later in the page
  document.body.append(bg, dialog);
  dialog.classList.add('r2panel');
  const panel = {
    place(hb) {
      const box = panelBox(hb, window.innerHeight);
      bg.style.top = `${Math.round(hb)}px`;
      dialog.style.top = `${box.top}px`;
      dialog.style.maxHeight = `${box.maxHeight}px`;
    },
    close() {
      if (opened.get(dialog) !== panel) return;
      opened.delete(dialog);
      stack.close(panel);
      dialog.removeEventListener('close', panel.close);
      bg.remove();
      if (dialog.open) dialog.close();
      if (onClose) onClose();
    },
  };
  opened.set(dialog, panel);
  stack.open(panel);
  dialog.addEventListener('close', panel.close);
  if (closeOnBackdrop) bg.addEventListener('click', panel.close);
  dialog.show();
  placeAll();
  return panel.close;
}
