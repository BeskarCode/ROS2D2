// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The header of every desktop page, the same everywhere: the ROS2D2 logo, the section links, the status
// pills (statuspills.js decides what they say), the STOP and the Astromech Spain logo. Each page has an
// empty <header data-page="console|nav|setup"> and imports this first: it builds the header while the
// module loads (so remote.js and the page find nav.modes and #manual) and keeps the pills up to date.
import { getJson, poll } from './api.js';
import { advertise, call, connect, publish, subscribe } from './rosbridge.js';
import { STOP_CANCEL, stopAll } from './stopall.js';
import { createStopButton } from './stopbutton.js';
import { toast } from './savekey.js';
import { HARDWARE_URL, parseHardware, setHardware } from './hardware.js';
import { headerParts, scanAgeOf, statusPills } from './statuspills.js';
import { trackHeader } from './panel.js';

const st = { run: null, hw: null, ros: null, mega: null, pico: null, picoAt: null, scanAt: null, cams: {}, auto: false, mode: '', track: false, pads: null, simdome: false };
let box = null, heartAt = 0, started = false;
const runWatchers = [];

/** A page's way to know "the real droid or the simulation" ('real' | 'sim'): called now if known, and on every change. */
export function onRun(fn) {
  runWatchers.push(fn);
  if (st.run) fn(st.run);
}

/** What only a page knows, for its optional pill (the Console's { simdome: true|false }). */
export function setStatus(patch) {
  Object.assign(st, patch);
  render();
}

function icon(name, cls = '') {
  const i = document.createElement('i');
  i.className = `fa-solid ${name}${cls ? ` ${cls}` : ''}`;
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
    if (l.id) a.id = l.id;
    if (l.on) a.className = 'on';
    if (l.title) a.title = l.title;
    a.append(icon(l.icon), document.createTextNode(l.text));
    if (l.external) {
      a.target = '_blank';
      a.rel = 'noopener';
      const ext = icon('fa-arrow-up-right-from-square', 'ext');
      ext.setAttribute('aria-label', '(opens GitHub in a new tab)');
      a.append(ext);
    }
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
  header.replaceChildren(brand, nav, box, stop, logo);
}

function render() {
  if (!box) return;
  const now = Date.now();
  st.ros = heartAt ? now - heartAt < 3000 : st.ros;
  box.replaceChildren(...statusPills(st, now).map((p) => {
    const el = document.createElement(p.href ? 'a' : 'span');
    el.className = `pill ${p.cls}`;
    el.title = p.title;
    if (p.href) el.href = p.href;
    el.append(icon(p.icon), document.createTextNode(p.text));     // text goes in as text
    return el;
  }));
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
  subscribe('/r2/mode', 'std_msgs/msg/String', (m) => { st.mode = m.data; render(); });
  subscribe('/mega/pads', 'std_msgs/msg/String', (m) => {
    try { st.pads = JSON.parse(m.data); } catch { return; }   // a frame that is not JSON is not ours: ignored
    render();
  });
  subscribe('/r2/track_mode', 'std_msgs/msg/Bool', (m) => { st.track = m.data; render(); });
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
  poll(() => getJson('api/system/mode').then(({ data: m }) => { if (m) { const was = st.run; st.run = m.mode || null; render(); if (st.run !== was) runWatchers.forEach((f) => f(st.run)); } }), 10000);
  // nothing heard after a while is "nothing there", not "not known yet"
  setTimeout(() => { for (const k of ['picoAt', 'scanAt']) if (st[k] == null) st[k] = 0; render(); }, 8000);
}

start();
