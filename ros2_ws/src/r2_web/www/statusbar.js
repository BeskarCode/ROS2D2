// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The header of every desktop page, the same everywhere: the ROS2D2 logo, the section links, the mode
// pills, each part of the droid as a quiet icon (grey while fine, amber or red when not), the Pi's and
// the Pico's load bars (headerlogic.js decides all of it), the STOP and the Astromech Spain logo. Each page has an
// empty <header data-page="console|nav|setup"> and imports this first: it builds the header while the
// module loads (so remote.js and the page find nav.modes and #manual) and keeps the pills up to date.
import { getJson, poll } from './api.js';
import { advertise, call, connect, publish, subscribe } from './rosbridge.js';
import { STOP_CANCEL, stopAll } from './stopall.js';
import { createStopButton } from './stopbutton.js';
import { toast } from './savekey.js';
import { HARDWARE_URL, parseHardware, setHardware } from './hardware.js';
import { headerParts, scanAgeOf } from './statuspills.js';
import { headerView, calibWarning, itemStates, levelWarning } from './headerlogic.js';
import { trackHeader } from './panel.js';
import './rotate.js';

const st = { run: null, hw: null, ros: null, mega: null, pico: null, picoAt: null, scanAt: null, cams: {}, auto: false, mode: '', track: false, pads: null, simdome: false,
  imu: null, imuAt: null, tilt: null, tiltAt: null, gesture: '' };
let system = null;               // api/system?telemetry=1: the Pi's CPU, RAM and temperature for the bars
let levelBar = null;             // the strip under the header: the IMU is not level
let box = null, heartAt = 0, started = false;
const itemWatchers = [];

/** Each part's state as the header shows it (headerlogic.itemStates), on every refresh: Live's warnings. */
export function onItems(fn) { itemWatchers.push(fn); }

/** What only a page knows, for its optional pill (the Console's { simdome: true|false }). */
export function setStatus(patch) {
  Object.assign(st, patch);
  render();
}

function icon(name, cls = '') {
  const i = document.createElement('i');
  // 'r2': the droid's own icon (an R2 drawn in console.css), the rest Font Awesome
  i.className = name === 'r2' ? `r2icon${cls ? ` ${cls}` : ''}` : `fa-solid ${name}${cls ? ` ${cls}` : ''}`;
  return i;
}

function buildHeader(header) {
  const h = headerParts(header.dataset.page);
  const brand = document.createElement('a');
  brand.href = h.logo.href;
  const img = document.createElement('img');
  img.className = 'brand';
  img.src = h.logo.src;
  img.alt = h.logo.alt;
  brand.append(img);
  const nav = document.createElement('nav');
  nav.className = 'modes';
  for (const l of h.links) {
    const a = document.createElement('a');
    a.href = l.href;
    if (l.on) a.className = 'on';
    a.title = l.title || l.text;      // a narrow screen shows the icon only: the name is here
    const text = document.createElement('span');
    text.className = 'lbl';
    text.textContent = l.text;
    a.append(icon(l.icon), text);
    nav.append(a);
  }
  box = document.createElement('span');
  box.className = 'pills';
  // the STOP: no confirm, never disabled, on every page that has this header
  const stop = createStopButton(document, { stop: () => stopAll({ call, publish }), notify: toast });
  const logo = document.createElement('img');
  logo.className = 'logo';
  logo.src = h.astromech.src;
  logo.alt = h.astromech.alt;
  levelBar = document.createElement('div');
  levelBar.className = 'levelbar';
  levelBar.hidden = true;
  levelBar.setAttribute('role', 'alert');
  header.replaceChildren(brand, nav, box, stop, logo, levelBar);   // inside: --header-bottom counts it
}

function bars(label, list, href) {
  const g = document.createElement('a');           // opens the telemetry (Setup → System)
  g.className = 'loadbars';
  g.href = href;
  g.title = `${label}: open the telemetry`;
  const name = document.createElement('small');
  name.textContent = label;
  g.append(name);
  for (const b of list) {
    const el = document.createElement('span');
    el.className = `loadbar ${b.cls}`;
    el.title = b.title;
    el.style.setProperty('--fill', String(b.fill));
    g.append(el);
  }
  return g;
}

let levelText = '';
function renderLevel(now) {
  const w = levelWarning(st, now) || calibWarning(st);
  if ((w ? w.text : '') === levelText) return;     // only when it changes: the button is not rebuilt under the finger
  levelText = w ? w.text : '';
  levelBar.hidden = !w;
  if (!w) { levelBar.replaceChildren(); return; }
  const text = document.createElement('span');
  text.textContent = w.text;
  const go = document.createElement('a');
  go.className = 'btn';
  go.href = w.href;
  go.append(icon(w.icon || 'fa-ruler-horizontal'), document.createTextNode(w.button || 'Level the IMU'));
  levelBar.replaceChildren(icon('fa-triangle-exclamation'), text, go);
}

function render() {
  if (!box) return;
  const now = Date.now();
  renderLevel(now);
  st.ros = heartAt ? now - heartAt < 3000 : st.ros;
  const v = headerView(st, system, now);
  const modes = v.modes.map((m) => {
    const el = document.createElement('a');
    el.className = 'pill ok';
    el.href = 'setup.html#modes';
    el.title = m.title;
    el.append(icon(m.key === 'track' ? 'fa-face-smile' : 'fa-gamepad'), document.createTextNode(m.text));   // text goes in as text
    return el;
  });
  const icons = document.createElement('span');
  icons.className = 'sticons';
  icons.append(...v.icons.map((i) => {
    const el = document.createElement(i.href ? 'a' : 'span');
    el.className = `sticon ${i.cls}`;
    el.title = i.title;
    el.setAttribute('aria-label', i.title);
    if (i.href) el.href = i.href;
    el.append(icon(i.icon));
    if (i.value) el.append(Object.assign(document.createElement('small'), { textContent: i.value }));
    return el;
  }));
  box.replaceChildren(...modes, icons, bars('Pi', v.pi, v.barsHref), bars('Pico', v.pico, v.barsHref));
  if (itemWatchers.length) { const items = itemStates(st, now); for (const fn of itemWatchers) fn(items, now); }
}

function start() {
  const header = document.querySelector('header[data-page]');
  if (!header || started) return;
  started = true;
  buildHeader(header);
  render();
  trackHeader();                   // --header-bottom: the Remote and the maximized views start under the header
  connect(() => { advertise(STOP_CANCEL.topic, STOP_CANCEL.type); if (!heartAt) heartAt = Date.now(); render(); });   // the shared socket; the heartbeat keeps it honest
  // the heartbeat also says how long ago the last /scan came (r2_web/heartbeat.py): the lidar pill
  // without subscribing to /scan, whose every scan rosbridge would deserialize
  subscribe('/web/heartbeat', 'std_msgs/msg/String', (m) => {
    heartAt = Date.now();
    const age = scanAgeOf(m.data);
    if (age != null) st.scanAt = heartAt - age * 1000;
  });
  subscribe('/mega/connected', 'std_msgs/msg/Bool', (m) => { st.mega = m.data; render(); });
  subscribe('/pico/state', 'std_msgs/msg/String', (m) => {
    try { st.pico = JSON.parse(m.data); st.picoAt = Date.now(); } catch { /* a frame that is not JSON is not ours */ }
  }, 1000);
  subscribe('/r2/auto_mode', 'std_msgs/msg/Bool', (m) => { st.auto = m.data; render(); });
  subscribe('/r2/mode', 'std_msgs/msg/String', (m) => { if (m.data !== st.mode) st.gesture = ''; st.mode = m.data; render(); });
  subscribe('/mega/pads', 'std_msgs/msg/String', (m) => {
    try { st.pads = JSON.parse(m.data); } catch { return; }   // a frame that is not JSON is not ours: ignored
    render();
  });
  subscribe('/r2/track_mode', 'std_msgs/msg/Bool', (m) => { st.track = m.data; render(); });
  subscribe('/imu/status', 'std_msgs/msg/String', (m) => {
    try { st.imu = JSON.parse(m.data); st.imuAt = Date.now(); } catch { /* a frame that is not JSON is not ours */ }
  }, 500);
  subscribe('/imu/tilt', 'std_msgs/msg/Float32', (m) => { st.tilt = m.data; st.tiltAt = Date.now(); }, 500);
  subscribe('/gestures/state', 'std_msgs/msg/String', (m) => {    // only sent while Gestures is on
    try { st.gesture = JSON.parse(m.data).state || ''; } catch { /* not ours */ }
  }, 1000);
  // the load bars, only while the page is seen: the Pi's from api/system, the Pico's telemetry asked
  // for every 2 s (the bridge stops it 5 s after the last ask)
  poll(() => getJson('api/system?telemetry=1').then(({ data }) => { if (data) { system = data; render(); } }), 5000);
  poll(() => publish('/pico/telemetry_request', 'std_msgs/msg/Bool', { data: true }), 2000);
  getJson('api/cameras?detect=0').then(({ data: c }) => {       // no answer: no camera pills, as before
    for (const name of Object.keys(c?.cameras || {})) {
      st.cams[name] = 0;
      subscribe(`/cameras/${name}/camera_info`, 'sensor_msgs/msg/CameraInfo', () => { st.cams[name] = Date.now(); }, 2000);
    }
    render();
  });
  setInterval(render, 1000);       // ages the "seen lately" ones
  // the real droid or the simulation: asked now and every 10 s (it only changes with a restart)
  // the hardware profile: read once (it changes only with a restart), asked again until it answers
  let hwKnown = false;
  const askHw = () => hwKnown ? Promise.resolve() : getJson(HARDWARE_URL).then(({ data }) => {
    const hw = parseHardware(data);
    if (!hw.profile) return;
    hwKnown = true; st.hw = hw.profile; setHardware(hw); render();
  });
  poll(() => askHw(), 10000);
  poll(() => getJson('api/wifi/link').then(({ data }) => { st.wifi = data || null; render(); }), 5000);
  poll(() => getJson('api/system/mode').then(({ data: m }) => { if (m) { st.run = m.mode || null; render(); } }), 10000);
  poll(() => getJson('api/calibrated').then(({ ok, data }) => { if (ok) { st.calibrated = data.calibrated; render(); } }), 10000);
  // nothing heard after a while is "nothing there", not "not known yet"
  setTimeout(() => { for (const k of ['picoAt', 'scanAt', 'imuAt']) if (st[k] == null) st[k] = 0; render(); }, 8000);
}

start();
