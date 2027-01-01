// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The phone view (phone.html), in the spirit of MarcDuino's R2 Touch: drive R2 with two sticks,
// play its actions and switch its modes from the phone, through the console's virtual Navs.
//
// While the page is open and on screen it is the two Navs, on (padlink.js): a locked screen, a
// hidden tab or a closed page sends nothing, and the Mega stops by itself. The Pi keeps the sticks
// within remote.yaml's limit (20 % by default) and lets one device drive at a time. Actions and modes
// press their combination, as a controller would: the Pi never switches a mode on by itself.
import { $ } from './dom.js';
import { getJson, postJson } from './api.js';
import { createPadLink } from './padlink.js';
import { THEME_COLOUR } from './palette.js';

// the browser bar takes its colour from the palette (a <meta> cannot use a CSS variable)
document.head.insertAdjacentHTML('beforeend', `<meta name="theme-color" content="${THEME_COLOUR}">`);
import { maskOf } from './padlogic.js';
import { XBUTTONS, isPadawan } from './padawan.js';
import { ACTION_GROUPS, actionGrid, groupActions, modeButtons, phonePills, stickValue } from './phonelogic.js';
import { advertise, call, connect, publish, subscribe } from './rosbridge.js';
import { STOP_CANCEL, onStop, stopAll, stopMessage } from './stopall.js';
import { confirmDialog, promptDialog } from './dialog.js';
import { toast } from './savekey.js';
import { onUpright } from './rotate.js';
import { createNavMap } from './navmap.js';
import { P, frameState, freeNow, interpolatedPose, loadFiles, onNav, start, stateCurrent } from './navdata.js';
import { runNow, whyLine } from './livelogic.js';
import { calibWarning, levelWarning } from './headerlogic.js';
import { MODE_LABELS } from './modesform.js';

const link = createPadLink();
let remote = { stick_limit_pct: 20, guest: false, favorites: [] };
let modes = {}, runMode = null, sim = false, mode = '', auto = false, track = false, heartAt = 0;

// ---------- tabs ----------
let tab = 'live';
function showTab(name) {
  if (remote.guest && name !== 'actions') name = 'actions';
  tab = name;
  for (const t of ['live', 'drive', 'actions']) $(`tab-${t}`).hidden = t !== name;
  document.querySelectorAll('nav.ph-tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === name));
}
document.querySelectorAll('nav.ph-tabs button').forEach((b) => b.addEventListener('click', () => showTab(b.dataset.tab)));

// ---------- Drive: two sticks and each Nav's buttons, held while the finger is on them ----------
// each side: its buttons in rows, and four in a cross beside the stick (up, left, right, down)
const DPAD = [['UP', '▲'], ['LEFT', '◀'], ['RIGHT', '▶'], ['DOWN', '▼']];
const NAV = { rows: [['L1', 'L1'], ['L2', 'L2'], ['L3', 'L3'], ['PS', 'PS'], ['CROSS', '✕', 'cross'], ['CIRCLE', '○', 'circle']], cross: DPAD };
const SHADOW_BUTTONS = { F: NAV, D: NAV };
// padawan360: the same two sticks are the Xbox controller's (left = feet, right = dome, its default)
const XBOX_BUTTONS = {
  F: { rows: [['L1', 'L1'], ['L2', 'L2'], ['L3', 'L3'], ['BACK', 'Back'], ['XBOX', 'Xbox']], cross: DPAD },
  D: { rows: [['R1', 'R1'], ['R2', 'R2'], ['R3', 'R3'], ['START', 'Start']], cross: [['Y', 'Y'], ['X', 'X'], ['B', 'B'], ['A', 'A']] },
};
const xbox = () => isPadawan(link.pads());
const slot = (p) => (xbox() ? 'X' : p);                    // the virtual controller behind each side
const held = { F: new Set(), D: new Set() };
const pressBits = (p) => {
  if (xbox()) link.pad.X.force(maskOf([...held.F, ...held.D], XBUTTONS)); else link.pad[p].force(maskOf(held[p]));
  link.kick();
};

function holdButton(b, p, name) {                            // pressed while the finger is on it
    let id = null;
    b.addEventListener('pointerdown', async (e) => {
      e.preventDefault();
      if (link.owner() === 'other' || !(await link.allowed(slot(p)))) return;
      id = e.pointerId;
      b.setPointerCapture?.(id);
      held[p].add(name);
      b.classList.add('down');
      pressBits(p);
    });
    const up = (e) => {
      if (id === null || e.pointerId !== id) return;
      id = null;
      held[p].delete(name);
      b.classList.remove('down');
      pressBits(p);
    };
    b.addEventListener('pointerup', up);
    b.addEventListener('pointercancel', up);
    onUpright(() => { id = null; });
}
function navButtons() {                                       // this Mega's controller
  for (const p of ['F', 'D']) {
    held[p].clear();
    const side = (xbox() ? XBOX_BUTTONS : SHADOW_BUTTONS)[p];
    for (const [where, list] of [['.ph-btns', side.rows], ['.ph-cross', side.cross]]) {
      document.querySelector(`.ph-nav[data-pad="${p}"] ${where}`).replaceChildren(...list.map(([name, label, cls]) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = `r2btn ph-b ${cls || ''}`;
        b.textContent = label;
        b.setAttribute('aria-label', name);
        holdButton(b, p, name);
        return b;
      }));
    }
  }
  $('ph-start').hidden = !xbox();                            // padawan360 drives only after Start
}
holdButton($('ph-start'), 'D', 'START');
navButtons();

for (const p of ['F', 'D']) {
  const stick = document.querySelector(`.ph-stick[data-pad="${p}"]`), knob = stick.querySelector('.ph-knob');
  let id = null;
  const move = (e) => {
    const r = stick.getBoundingClientRect(), R = r.width / 2 - knob.offsetWidth / 2;
    let dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
    const d = Math.hypot(dx, dy);
    if (d > R) { dx *= R / d; dy *= R / d; }
    knob.style.transform = `translate(${dx}px, ${dy}px)`;
    const v = stickValue(dx, dy, R);
    link.pad[slot(p)].stick(v.x, v.y, p === 'D' && xbox() ? 'R' : 'L');
    link.kick();
  };
  stick.addEventListener('pointerdown', async (e) => {
    e.preventDefault();
    if (id !== null || link.owner() === 'other' || !(await link.allowed(slot(p)))) return;
    id = e.pointerId;
    stick.setPointerCapture?.(id);
    move(e);
  });
  stick.addEventListener('pointermove', (e) => { if (e.pointerId === id) move(e); });
  const end = (e) => {
    if (e.pointerId !== id) return;
    id = null;
    knob.style.transform = '';
    link.pad[slot(p)].stickUp(p === 'D' && xbox() ? 'R' : 'L');               // back to the centre: the Mega stops that motor
    link.kick();
  };
  stick.addEventListener('pointerup', end);
  stick.addEventListener('pointercancel', end);
  onUpright(() => { id = null; });       // the finger still down no longer moves it
}

// the Navs' buttons are for who knows the combinations: shown when asked for, and remembered
const drive = document.querySelector('.ph-drive'), more = $('ph-navbtn');
function showButtons(on) {
  drive.classList.toggle('bare', !on);
  more.setAttribute('aria-pressed', on);
  more.textContent = on ? 'Hide buttons' : 'Buttons';
}
let buttonsOn = false;
try { buttonsOn = localStorage.getItem('r2phonebuttons') === '1'; } catch { /* private window: hidden */ }
showButtons(buttonsOn);
more.addEventListener('click', () => {
  buttonsOn = !buttonsOn;
  showButtons(buttonsOn);
  letGo();                           // none stays pressed out of sight
  try { localStorage.setItem('r2phonebuttons', buttonsOn ? '1' : '0'); } catch { /* not remembered */ }
});

// ---------- Actions: favourites first, then every MarcDuino action ----------
const LONG_MS = 600;
function actionButton(a, isFav) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = `ph-act ${isFav ? 'fav' : ''}`;
  const name = document.createElement('b');
  name.textContent = isFav ? a.name : a.what;
  b.title = `${a.what} · ${a.label}`;
  b.append(name);
  let timer = null, long = false;
  b.addEventListener('pointerdown', () => { long = false; timer = setTimeout(() => { long = true; toggleFav(a, isFav); }, LONG_MS); });
  const cancel = () => clearTimeout(timer);
  b.addEventListener('pointerup', cancel);
  b.addEventListener('pointercancel', cancel);
  b.addEventListener('pointerleave', cancel);
  b.addEventListener('contextmenu', (e) => e.preventDefault());
  b.addEventListener('click', () => { if (!long) run(a, b); });
  return b;
}

let group = null;                    // the one on screen; the favourites first when there are any
function renderActions() {
  const q = $('ph-find').value;
  const g = actionGrid(remote.favorites, q, modes, xbox());
  const now = group || (g.favs.length ? 'fav' : 'show');
  $('ph-groups').replaceChildren(...ACTION_GROUPS.map(([key, label]) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.classList.toggle('on', !q && key === now);
    b.addEventListener('click', () => { group = key; $('ph-find').value = ''; renderActions(); });
    return b;
  }));
  const favs = q || now === 'fav' ? g.favs.filter((f) => `${f.name} ${f.what}`.toLowerCase().includes(q.trim().toLowerCase())) : [];
  const rest = q ? g.rest : groupActions(g.rest, now);
  $('ph-acts').replaceChildren(...favs.map((a) => actionButton(a, true)), ...rest.map((a) => actionButton(a, false)));
  $('ph-astat').textContent = favs.length || rest.length ? '' : q ? 'Nothing matches.' : 'Hold any action down to keep it here.';
  lock(link.busy());
}
$('ph-find').addEventListener('input', renderActions);

function lock(on) {
  const off = !link.pads().mega || link.pads().supported === false;
  document.querySelectorAll('.ph-act').forEach((b) => { b.disabled = on || off; });
}

// One combination pressed for you, in the order the Mega reads it, then the 1.2 s pause it needs
async function run(a, el, stat = $('ph-astat')) {
  if (link.busy() || link.owner() === 'other') return;
  lock(true);
  stat.textContent = `Sending ${a.label}…`;
  const done = await link.runShortcut({ combo: a.combo, label: a.label, what: a.what }, () => {
    el.classList.add('sent');
    stat.textContent = `Sent ${a.label}: ${a.what}.`;
  });
  el.classList.remove('sent');
  if (!done && stat.textContent.startsWith('Sending')) stat.textContent = '';
  lock(false);
}

async function toggleFav(a, isFav) {
  let favorites;
  if (isFav) {
    if (!(await confirmDialog({ title: 'Remove this favourite?', icon: 'fa-star', ok: 'Remove', lines: [`${a.name}: ${a.what}`] }))) return;
    favorites = remote.favorites.filter((f) => f.combo !== a.combo);
  } else {
    const name = await promptDialog({ title: 'New favourite', icon: 'fa-star', lines: [a.what, 'Its name on the button:'],
      value: a.what.slice(0, 20), max: 20, ok: 'Add' });
    if (!name) return;
    favorites = [...remote.favorites, { combo: a.combo, name }];
  }
  await saveRemote({ ...remote, favorites });
}

// remote.yaml as text (YAML takes JSON strings, so the names go in quoted and escaped)
function remoteYaml(r) {
  const favs = r.favorites.map((f) => `  - {combo: ${f.combo}, name: ${JSON.stringify(f.name)}}`).join('\n');
  return `# ROS2D2 Remote window and phone view (saved from the web console).\n` +
    `stick_limit_pct: ${r.stick_limit_pct}\nguest: ${r.guest}\nfavorites:${favs ? `\n${favs}` : ' []'}\n`;
}
async function saveRemote(r) {
  const res = await postJson('api/remote', { yaml: remoteYaml(r) });
  if (!res.ok) { toast(res.error, 'bad', 5000); return; }
  remote = r;
  toast('Favourites saved on R2', 'ok', 1800);
  renderActions();
}

// ---------- Live, the basic one: the map, what R2 does, for how long and how far ----------
const cv = $('map'), map = createNavMap(cv, { onGoal() {}, onMove() {}, onSelect() {}, onRemove() {} });   // watching only
map.opts.pan = true;
map.opts.follow = true;
map.opts.onHand = () => { map.opts.follow = false; };
$('ph-centre').addEventListener('click', () => { map.opts.follow = true; map.centre(); });
new ResizeObserver(() => {                          // the canvas takes the shape of its place
  const b = cv.parentElement.getBoundingClientRect();
  if (!b.width || !b.height) return;
  const k = 600 / Math.min(b.width, b.height);
  cv.width = Math.round(b.width * k); cv.height = Math.round(b.height * k);
  map.redraw();
}).observe(cv.parentElement);
(function frame() {
  if (!document.hidden && tab === 'live') map.draw(frameState({ showRays: true, showTrail: true, showMap: true }));
  requestAnimationFrame(frame);
})();
let runState = null;
const warn = { run: null, imu: null, imuAt: null, tilt: null, tiltAt: null, calibrated: undefined };
function showLive() {
  const any = auto && mode;
  const w = whyLine(stateCurrent() ? P.state : null, (interpolatedPose() || P.pose).th, freeNow());
  $('ph-why').textContent = any ? w.text : 'No mode on';
  const n = runNow(runState);
  $('ph-run').textContent = n ? `${n.on ? '' : 'Last: '}${MODE_LABELS[n.mode] || n.mode} · ${n.time} · ${n.far}` : '';
  const why = levelWarning({ ...warn, run: runMode }, Date.now()) || calibWarning({ ...warn, run: runMode });
  const imu = why && !why.button;                   // the IMU is put right here; the calibration, on a PC or a tablet
  $('ph-warn').hidden = !why || tab !== 'live';
  $('ph-warn').querySelector('span').textContent = !why ? '' : imu ? `${why.text.split('. ')[0]}. R2 still, on a flat floor:` : 'R2 is not calibrated: no automatic mode starts. Calibrate it in Setup, on a PC.';
  $('ph-level').hidden = !imu;
}
$('ph-level').addEventListener('click', async () => {
  $('ph-level').disabled = true;
  const a = await call('/imu/level_here', 'std_srvs/srv/Trigger', {});
  $('ph-level').disabled = false;
  const ok = !!(a && a.success);
  toast(ok ? 'IMU levelled' : `Not levelled: ${(a && a.message) || 'no answer from the IMU'}`, ok ? 'ok' : 'bad', ok ? 2500 : 6000);
  showLive();
});
onNav((kind) => { if (kind === 'state') showLive(); });
setInterval(showLive, 1000);

// ---------- Modes ----------
function renderModes() {
  const box = $('ph-modes');
  const ready = modeButtons(modes, sim, xbox()).filter((m) => m.combo);      // without a combination it cannot start from here
  box.replaceChildren(...ready.map((m) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ph-act';
    const on = m.mode === 'tracking' ? track : auto && mode === m.mode;
    b.classList.toggle('on', on);
    const name = document.createElement('b'), small = document.createElement('small');
    name.textContent = m.label;
    small.textContent = on ? 'On' : 'Off';
    b.addEventListener('click', () => run({ combo: m.combo, label: m.label, what: `${m.label} on / off` }, b, $('ph-mstat')));
    b.append(name, small);
    return b;
  }));
  lock(link.busy());
}

// ---------- STOP: everything let go, the goal cancelled, the mode and face tracking off ----------
function letGo() {
  for (const p of ['F', 'D']) held[p].clear();
  document.querySelectorAll('.ph-b.down').forEach((b) => b.classList.remove('down'));
  document.querySelectorAll('.ph-knob').forEach((k) => { k.style.transform = ''; });
  link.releaseAll();
  link.kick();                                       // still on: the Navs at rest
}
onStop(letGo);
onUpright(letGo);                                    // the sticks are under the cover now
$('ph-stop').addEventListener('click', async () => {
  const r = await stopAll({ call, publish });
  const m = stopMessage(r);
  toast(m.text, m.cls, r.ok ? 2500 : 8000);
});

// ---------- status ----------
function showStatus() {
  const p = link.pads();
  const rosOk = Date.now() - heartAt < 3000;
  $('ph-pills').replaceChildren(...phonePills({ run: runMode, ros: rosOk, mega: !!p.mega }, Date.now()).map((q) => {
    const el = document.createElement('span');
    el.className = `pill ${q.cls}`;
    el.title = q.title || '';
    el.textContent = q.text;
    return el;
  }));
  const other = link.owner() === 'other';
  document.body.classList.toggle('ph-other', other);
  $('ph-other').hidden = !other;
  const why = !p.mega ? 'No Mega: nothing to send to.' : p.supported === false ? 'This Mega firmware has no virtual Navs (ENABLE_VIRTUAL_PAD).' : '';
  $('ph-nomega').hidden = !why;
  $('ph-nomega').textContent = why;
  const lim = p.limit ?? remote.stick_limit_pct;
  $('ph-limit').textContent = `Up to ${lim} %` + (p.F === 'real' || p.D === 'real' || p.X === 'real' ? ' · the real controller wins' : '');
  lock(link.busy());
}
let firmware = null;
link.onPads((p) => {
  if (p.firmware !== firmware) { firmware = p.firmware; letGo(); navButtons(); renderModes(); renderActions(); }
  showStatus();
});
setInterval(showStatus, 1000);

// ---------- loading ----------
// real droid or simulation, from the API (the Go-to-a-point button is for the simulation only)
async function loadRun() {
  const c = await getJson('api/calibrated');
  if (c.ok) warn.calibrated = c.data.calibrated;
  const m = (await getJson('api/system/mode')).data;
  const now = m && m.mode ? m.mode : null;       // no answer: not known yet
  if (now !== runMode) { runMode = now; sim = runMode === 'sim'; renderModes(); showStatus(); }
}
setInterval(loadRun, 10000);

async function load() {
  await loadRun();
  const r = (await getJson('api/remote')).data;
  if (r && r.remote) remote = r.remote;           // no answer: the defaults
  const m = (await getJson('api/modes')).data;
  if (m && !m.error) modes = m.modes;             // no answer: none yet
  // lent to someone (Guest mode): only the actions; else the basic Live and the controller
  document.querySelectorAll('nav.ph-tabs button').forEach((b) => { b.hidden = (b.dataset.tab === 'actions') !== !!remote.guest; });
  showTab(remote.guest ? 'actions' : tab);
  renderActions();
  renderModes();
  showStatus();
}

connect(() => { advertise(STOP_CANCEL.topic, STOP_CANCEL.type); load(); });
loadFiles();
start();                                            // the map's topics
subscribe('/r2/run', 'std_msgs/msg/String', (m) => { try { runState = JSON.parse(m.data); } catch { return; } showLive(); });
subscribe('/imu/status', 'std_msgs/msg/String', (m) => { try { warn.imu = JSON.parse(m.data); warn.imuAt = Date.now(); } catch { /* not ours */ } }, 500);
subscribe('/imu/tilt', 'std_msgs/msg/Float32', (m) => { warn.tilt = m.data; warn.tiltAt = Date.now(); }, 500);
subscribe('/web/heartbeat', 'std_msgs/msg/String', () => { heartAt = Date.now(); });
subscribe('/r2/mode', 'std_msgs/msg/String', (m) => { mode = m.data; renderModes(); });
subscribe('/r2/auto_mode', 'std_msgs/msg/Bool', (m) => { auto = m.data; renderModes(); });
subscribe('/r2/track_mode', 'std_msgs/msg/Bool', (m) => { track = m.data; renderModes(); });
subscribe('/r2/modes/reload', 'std_msgs/msg/Empty', () => load());
link.start();                                        // the two Navs are on while this page is on screen
