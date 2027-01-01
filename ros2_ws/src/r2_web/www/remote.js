// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The Remote window: two virtual PS3 Navs (foot and dome) to try things at home without the real
// controllers. The Mega takes them exactly as real Navs (ROS:PAD, VirtualPad.h), and a real Nav in
// use always wins. Each page imports this: it adds a "Remote" button to the header.
//
// Like a real Nav, each one's state goes out all the time while the window is open (20 a second,
// at rest too): the Mega takes 300 ms of silence as "controller lost" and switches tracking and the
// modes off. So closing the window, leaving the page or hiding the tab is switching the controllers
// off: everything is let go and the Mega stops the motors by itself. One window at a time across tabs;
// the sending itself (and the one-page-at-a-time rule with the phone view) is padlink.js.
import './statusbar.js';      // first: it builds the header whose nav.modes gets the Remote button
import { getJson } from './api.js';
import { shortcutList } from './shortcuts.js';
import { createPadLink } from './padlink.js';
import { closeWarning } from './padlogic.js';
import { confirmDialog } from './dialog.js';
import { headerBottom } from './panel.js';
import { subscribe } from './rosbridge.js';
import { onStop } from './stopall.js';
import { isPadawan, padawanShortcuts } from './padawan.js';

const NAMES = { F: 'Foot Nav', D: 'Dome Nav', X: 'Xbox 360 controller' };

let win = null, btn = null;
const link = createPadLink({ onTick: markHolds });
onStop(() => { link.releaseAll(); link.kick(); });   // the header STOP lets this window's Navs go
const pad = link.pad;
const channel = 'BroadcastChannel' in window ? new BroadcastChannel('r2-remote') : null;
const me = Math.random().toString(36).slice(2);
const running = { track: false, auto: false, mode: '' };     // what closing the window would switch off
subscribe('/r2/track_mode', 'std_msgs/msg/Bool', (m) => { running.track = m.data; });
subscribe('/r2/auto_mode', 'std_msgs/msg/Bool', (m) => { running.auto = m.data; });
subscribe('/r2/mode', 'std_msgs/msg/String', (m) => { running.mode = m.data; });

const button = (b, label, cls = '') =>
  `<button type="button" class="r2btn r2r-b ${cls.split(' ').filter(Boolean).map((c) => `r2r-${c}`).join(' ')}" data-b="${b}">${label}<span class="r2r-fill"></span></button>`;
const navHtml = () => `
  <div class="r2r-shoulders">${button('L1', 'L1')}${button('L2', 'L2')}</div>
  <div class="r2stick r2r-stickbox"><div class="r2knob r2r-knob" data-b="L3">L3</div></div>
  <div class="r2r-dpad"><span></span>${button('UP', '<i class="fa-solid fa-caret-up"></i>')}<span></span>
    ${button('LEFT', '<i class="fa-solid fa-caret-left"></i>')}${button('PS', 'PS', 'round ps')}${button('RIGHT', '<i class="fa-solid fa-caret-right"></i>')}
    <span></span>${button('DOWN', '<i class="fa-solid fa-caret-down"></i>')}<span></span></div>
  <div class="r2r-faces">${button('CROSS', '✕', 'round cross')}${button('CIRCLE', '○', 'round circle')}</div>`;

// padawan360's: one controller, its left stick drives the feet and its right one turns the dome
const dpad = `<div class="r2r-dpad"><span></span>${button('UP', '<i class="fa-solid fa-caret-up"></i>')}<span></span>
    ${button('LEFT', '<i class="fa-solid fa-caret-left"></i>')}<span></span>${button('RIGHT', '<i class="fa-solid fa-caret-right"></i>')}
    <span></span>${button('DOWN', '<i class="fa-solid fa-caret-down"></i>')}<span></span></div>`;
const xboxHtml = () => `
  <div class="r2r-xtop"><span>${button('L2', 'LT · L2')}${button('L1', 'LB · L1')}</span><span>${button('R1', 'RB · R1')}${button('R2', 'RT · R2')}</span></div>
  <div class="r2r-xbody">
    <div class="r2r-xcol"><small>Feet</small><div class="r2stick r2r-stickbox"><div class="r2knob r2r-knob" data-b="L3">L3</div></div>${dpad}</div>
    <div class="r2r-xmid">${button('XBOX', '<i class="fa-brands fa-xbox"></i>', 'round')}<span>${button('BACK', 'Back')}${button('START', 'Start')}</span>
      <small>Start: drive on / off.<br>Without it the feet do not move.</small></div>
    <div class="r2r-xcol"><small>Dome</small><div class="r2stick r2r-stickbox"><div class="r2knob r2r-knob" data-b="R3">R3</div></div>
      <div class="r2r-dpad"><span></span>${button('Y', 'Y', 'round xy')}<span></span>${button('X', 'X', 'round xx')}<span></span>${button('B', 'B', 'round xb')}<span></span>${button('A', 'A', 'round xa')}<span></span></div></div>
  </div>`;

// the controllers of the firmware the Mega runs, drawn again when it changes
let drawn = null;
function drawPads() {
  const x = isPadawan(link.pads());
  if (drawn === x) return;
  drawn = x;
  win.querySelector('.r2r-bar b').textContent = x ? 'Remote control · virtual Xbox 360' : 'Remote control · virtual Navs';
  const box = win.querySelector('.r2r-pads');
  box.classList.toggle('r2r-one', x);
  box.innerHTML = (x ? ['X'] : ['F', 'D']).map((p) => `<div class="r2r-pad" data-pad="${p}"><h4>${NAMES[p]} <span class="r2r-chip">…</span></h4>
      <div class="r2r-warn"><i class="fa-solid fa-triangle-exclamation"></i> A real ${p === 'X' ? 'controller' : p === 'F' ? 'foot Nav' : 'dome Nav'} is connected: if someone moves it, it wins.</div>
      <div class="${x ? 'r2r-xbox' : 'r2r-nav'}">${x ? xboxHtml() : navHtml()}</div></div>`).join('');
  box.querySelectorAll('.r2r-pad').forEach(wirePad);
  win.querySelector('.r2r-tight').innerHTML = `<i class="fa-solid fa-circle-info"></i> ${x
    ? 'One click presses the whole combination. The actions are padawan360\'s own; the modes take L2 or R2 with the d-pad (Setup → Modes).'
    : 'One click presses the whole combination on the two Navs, in the order the Mega needs. The actions are ShadowMD Lite\'s default MarcDuino map; a combination given to a mode (Setup → Modes) starts the mode instead. Free combinations are not listed.'}`;
}

function build() {
  win = document.createElement('div');
  win.className = 'r2remote';
  win.hidden = true;
  win.innerHTML = `<div class="r2r-bar"><i class="fa-solid fa-gamepad"></i><b>Remote control · virtual Navs</b>
      <button class="r2r-x" type="button" title="Close: lets everything go"><i class="fa-solid fa-xmark"></i></button></div>
    <div class="r2r-tabs"><button type="button" class="r2r-on" data-tab="pads"><i class="fa-solid fa-gamepad"></i>Controllers</button>
      <button type="button" data-tab="short" title="Every combination that does something, sent for you with one click"><i class="fa-solid fa-bolt"></i>Shortcuts</button></div>
    <p class="r2r-other"><i class="fa-solid fa-mobile-screen"></i> Another device is driving R2 (the phone view, or a Remote
      in another browser). This window takes over when it has been quiet for a second.</p>
    <div class="r2r-tab" data-tab="pads">
    <div class="r2r-pads"></div>
    <p class="r2r-help"><i class="fa-solid fa-circle-info"></i> Click = press and release. <b>Hold a button 0.6 s</b> to keep it pressed (HOLD),
      then press another to send the combination. Click a held button, or press <b>Esc</b>, to let it go. Closing the window lets everything go.</p>
    </div>
    <div class="r2r-tab r2r-short" data-tab="short" hidden>
      <input class="r2r-sfind" type="search" placeholder="Find: holo, song, panel, Patrol…" aria-label="Find a shortcut">
      <div class="r2r-slist"></div>
      <p class="r2r-sstat"></p>
      <p class="r2r-help tight r2r-tight"></p>
    </div>`;
  document.body.append(win);
  win.querySelector('.r2r-x').addEventListener('click', closeAsked);
  drawn = null;
  drawPads();
  win.querySelectorAll('.r2r-tabs button').forEach((b) => b.addEventListener('click', () => showTab(b.dataset.tab)));
  win.querySelector('.r2r-sfind').addEventListener('input', renderShortcuts);
  dragByBar();
}

const allowed = (p) => link.allowed(p);
const kick = () => link.kick();

// A button held long enough became HOLD while still pressed: mark it now (padlink's tick)
function markHolds(p, names) {
  if (!win) return;
  const padEl = win.querySelector(`.r2r-pad[data-pad="${p}"]`);
  names.forEach((b) => padEl.querySelector(`[data-b="${b}"]`)?.classList.remove('r2r-down'));
  render(padEl);
}

function render(padEl) {
  const p = padEl.dataset.pad;
  const held = pad[p].held();
  padEl.querySelectorAll('[data-b]').forEach((b) => b.classList.toggle('r2r-hold', held.has(b.dataset.b)));
}

function wirePad(padEl) {
  const p = padEl.dataset.pad;
  padEl.querySelectorAll('.r2r-b').forEach((el) => {
    const b = el.dataset.b;
    let pressed = false;
    el.addEventListener('pointerdown', async (e) => {
      e.preventDefault();
      if (!(await allowed(p))) return;
      pressed = true;
      el.setPointerCapture?.(e.pointerId);
      pad[p].down(b, performance.now());
      if (!pad[p].held().has(b)) el.classList.add('r2r-down');
      kick();                       // tick while pressed: the HOLD lights up at 0.6 s, before letting go
    });
    const end = () => {
      if (!pressed) return;
      pressed = false;
      el.classList.remove('r2r-down');
      const { action } = pad[p].up(b, performance.now());
      if (action === 'tap' || action === 'combo') { el.classList.add('r2r-sent'); setTimeout(() => el.classList.remove('r2r-sent'), 300); }
      render(padEl);
      kick();
    };
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
  });

  // the stick: drag it; a click without moving is L3
  padEl.querySelectorAll('.r2r-stickbox').forEach((box) => wireStick(padEl, p, box));
}

function wireStick(padEl, p, box) {
  const knob = box.querySelector('.r2r-knob'), click = knob.dataset.b, side = click === 'R3' ? 'R' : 'L';
  let drag = false, moved = false;
  knob.addEventListener('pointerdown', async (e) => {
    e.preventDefault();
    if (!(await allowed(p))) return;
    drag = true; moved = false;
    knob.setPointerCapture?.(e.pointerId);
  });
  knob.addEventListener('pointermove', (e) => {
    if (!drag) return;
    const r = box.getBoundingClientRect(), R = r.width / 2 - 27;
    let dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
    const d = Math.hypot(dx, dy);
    if (d < 4 && !moved) return;
    moved = true;
    if (d > R) { dx *= R / d; dy *= R / d; }
    knob.style.transform = `translate(${dx}px, ${dy}px)`;
    pad[p].stick(Math.round(128 + 127 * dx / R), Math.round(128 + 127 * dy / R), side);
    kick();
  });
  const stickEnd = () => {
    if (!drag) return;
    drag = false;
    knob.style.transform = '';
    if (!moved) { const t = performance.now(); pad[p].down(click, t); pad[p].up(click, t + 1); }
    else pad[p].stickUp(side);
    render(padEl);
    kick();
  };
  knob.addEventListener('pointerup', stickEnd);
  knob.addEventListener('pointercancel', stickEnd);
}

// --- Shortcuts -------------------------------------------------------------------------------
let shortcuts = shortcutList({}), savedModes = {};

function showTab(name) {
  win.querySelectorAll('.r2r-tabs button').forEach((b) => b.classList.toggle('r2r-on', b.dataset.tab === name));
  win.querySelectorAll('.r2r-tab').forEach((t) => { t.hidden = t.dataset.tab !== name; });
  if (name === 'short') loadShortcuts();
}

async function loadShortcuts() {
  const p = (await getJson('api/modes')).data;     // no answer = restarting: the MarcDuino ones still work
  if (p && !p.error) savedModes = p.modes || {};
  shortcuts = isPadawan(link.pads()) ? padawanShortcuts(savedModes) : shortcutList(savedModes);
  renderShortcuts();
}

const GROUPS = { mode: 'Automatic modes', tracking: 'Face tracking', marcduino: 'MarcDuino actions', padawan: 'Padawan360 actions' };

function renderShortcuts() {
  const list = win.querySelector('.r2r-slist');
  const q = win.querySelector('.r2r-sfind').value.trim().toLowerCase();
  const pads = link.pads();
  const off = !pads.mega || pads.supported === false;
  list.replaceChildren();
  let group = null;
  for (const sc of shortcuts) {
    if (q && !`${sc.what} ${sc.label}`.toLowerCase().includes(q)) continue;
    if (sc.kind !== group) {
      group = sc.kind;
      const h = document.createElement('div');
      h.className = 'r2r-sgroup';
      h.textContent = GROUPS[group];
      list.append(h);
    }
    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'r2r-srow';
    row.disabled = off || link.busy();
    row.dataset.combo = sc.combo;
    const what = document.createElement('span'), keys = document.createElement('span');
    what.textContent = sc.what;
    keys.className = 'r2r-keys';
    keys.textContent = sc.label;
    row.append(what, keys);
    row.addEventListener('click', () => runShortcut(sc, row));
    list.append(row);
  }
  if (!list.children.length) list.textContent = 'Nothing matches.';
  const stat = win.querySelector('.r2r-sstat');
  if (off && !link.busy()) stat.textContent = !pads.mega ? 'No Mega: nothing to send to.' : 'This Mega firmware has no virtual Nav.';
}

function lockShortcuts(on) {
  const pads = link.pads();
  win.querySelectorAll('.r2r-srow').forEach((r) => { r.disabled = on || !pads.mega || pads.supported === false; });
}

async function runShortcut(sc, row) {
  if (link.busy()) return;
  const stat = win.querySelector('.r2r-sstat');
  lockShortcuts(true);
  stat.textContent = `Sending ${sc.label}…`;
  const done = await link.runShortcut(sc, () => {
    row.classList.add('r2r-sent');
    stat.textContent = `Sent ${sc.label}: ${sc.what}.`;
  });
  row.classList.remove('r2r-sent');
  if (!done && stat.textContent.startsWith('Sending')) stat.textContent = '';
  lockShortcuts(false);
}

function showStatus() {
  if (!win) return;
  const pads = link.pads(), was = drawn;
  drawPads();
  if (was !== drawn && !win.querySelector('.r2r-tab[data-tab="short"]').hidden) loadShortcuts();
  win.classList.toggle('r2r-isother', link.owner() === 'other');
  for (const p of drawn ? ['X'] : ['F', 'D']) {
    const el = win.querySelector(`.r2r-pad[data-pad="${p}"]`), chip = el.querySelector('.r2r-chip');
    let text = 'virtual', cls = 'virtual', off = false;
    if (!pads.mega) { text = 'no Mega'; cls = ''; off = true; }
    else if (pads.supported === false) { text = 'this firmware has no virtual Nav'; cls = ''; off = true; }
    else if (pads.supported === null) { text = 'asking the Mega…'; cls = ''; }
    else if (pads[p] === 'real') { text = p === 'X' ? 'real one connected' : 'real Nav connected'; cls = 'real'; }
    chip.textContent = text;
    chip.className = `r2r-chip ${cls ? `r2r-${cls}` : ''}`;
    el.classList.toggle('r2r-off', off);
    el.classList.toggle('r2r-real', pads[p] === 'real' && !off);
  }
  if (!win.querySelector('.r2r-tab[data-tab="short"]').hidden) renderShortcuts();
}

function open() {
  if (!win) build();
  win.hidden = false;
  btn.classList.add('open');
  link.start();                     // the two Navs are "switched on" while the window is open
  showStatus();
  channel?.postMessage({ open: me });     // one window at a time across tabs
}

// Closing by hand (the X or the Remote button): if a mode or face tracking runs on a virtual Nav,
// say that closing switches it off (the Mega takes the quiet Nav as a lost controller) and ask.
async function closeAsked() {
  const off = closeWarning(link.pads(), running);
  if (off) {
    const ok = await confirmDialog({
      title: 'Close the Remote?', icon: 'fa-triangle-exclamation', ok: 'Close',
      lines: [`It runs on the virtual Navs: ${off.join(' and ')}.`,
        'Closing the window switches the virtual Navs off, and the Mega switches that off with them, as when a real controller is lost.'],
      warn: 'Keep the window open (it can be dragged aside) while it should keep going.',
    });
    if (!ok) return;
  }
  close();
}

function close() {
  link.stop();
  if (win) {
    win.hidden = true;
    win.querySelectorAll('.r2r-pad').forEach(render);
    win.querySelectorAll('.r2r-srow.r2r-sent').forEach((r) => r.classList.remove('r2r-sent'));
  }
  btn?.classList.remove('open');
}

function dragByBar() {
  const bar = win.querySelector('.r2r-bar');
  let on = false, sx, sy, ox, oy;
  bar.addEventListener('pointerdown', (e) => {
    if (e.target.closest('.r2r-x')) return;
    on = true;
    const r = win.getBoundingClientRect();
    sx = e.clientX; sy = e.clientY; ox = r.left; oy = r.top;
    win.style.transform = 'none'; win.style.left = `${ox}px`;
    bar.setPointerCapture(e.pointerId);
  });
  bar.addEventListener('pointermove', (e) => {
    if (!on) return;
    win.style.left = `${ox + e.clientX - sx}px`;
    win.style.top = `${Math.max(headerBottom(), oy + e.clientY - sy)}px`;   // never over the header and its STOP
  });
  bar.addEventListener('pointerup', () => { on = false; });
}

// --- page hooks ---------------------------------------------------------------------------
const nav = document.querySelector('nav.modes');
if (nav) {
  btn = document.createElement('a');
  btn.href = '#';
  btn.className = 'r2rbtn';
  btn.title = 'The virtual controller (two PS3 Navs, or an Xbox 360 one with padawan360): try things without the real controllers (a real one in use always wins)';
  btn.innerHTML = '<i class="fa-solid fa-gamepad"></i><span class="lbl">Remote</span>';
  btn.addEventListener('click', (e) => { e.preventDefault(); if (win && !win.hidden) closeAsked(); else open(); });
  nav.append(btn);
}
link.onPads(() => showStatus());
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape' || !win || win.hidden || document.querySelector('dialog[open]')) return;
  for (const p of ['F', 'D', 'X']) pad[p].esc();
  win.querySelectorAll('.r2r-pad').forEach(render);
  kick();
});
channel?.addEventListener('message', (e) => { if (e.data?.open && e.data.open !== me && win && !win.hidden) close(); });
