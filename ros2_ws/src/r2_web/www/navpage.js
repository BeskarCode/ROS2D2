// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Navigation page: watch the navigator drive R2 (the real one or the simulated one), give it a
// goal, edit the simulated room, and read the telemetry and what goes to the Mega.
import { $ } from './dom.js';
import { getJson, postJson } from './api.js';
import { onRun } from './statusbar.js';
import './remote.js';
import { connect, publish, subscribe } from './rosbridge.js';
import { MODELS } from './models.js';
import { formatCm, fromUi, toUi, uiScale } from './units.js';
import { createNavMap } from './navmap.js';
import { createNavView3d } from './navview3d.js';
import { createModePick } from './modepick.js';
import { GROUPS, FIELDS, changedKeys, getK, liveOrder, liveParam, setK, toNavYaml } from './navsettings.js';
import { call } from './rosbridge.js';
import { nearestPoint, sensorHits } from './sensormath.js';
import { onSaveKey, toast } from './savekey.js';
import { createDirty, guardUnload } from './dirty.js';
import { confirmDialog } from './dialog.js';
import { CONFIRM } from './confirms.js';
import { STALE_S, lateNotice, piClock, stampOf } from './piclock.js';
import { comeLabel, headLabel, navStateView, settingsBox } from './wanderview.js';
import { SENSOR_COLOURS, STATE_COLOURS } from './palette.js';

const COL = SENSOR_COLOURS;
const ROOM_LABELS = { default: 'Test room', living: 'Living room', corridor: 'Narrow corridor', rooms: 'Several rooms', event: 'Event with people' };

// the navigator's state card: its nodes are made once, each message only sets their text
const ns = (() => {
  const box = $('navstate'), mk = (cls, tag = 'div') => { const e = document.createElement(tag); e.className = cls; return e; };
  const big = mk('big'), why = mk('why'), sub = mk('sub'), line = mk('', 'span'), odom = mk('odomage', 'span');
  sub.append(line, ' · ', odom);
  box.append(big, why, sub);
  return { big, why, line, odom };
})();

export const page = {
  // until /odom arrives (it needs the Mega or the simulator) the droid stands at the origin,
  // so the lidar and the sensors still show with R2 on the bench
  sensors: {}, nav: {}, world: null, simSensors: null, pose: { x: 0, y: 0, th: 0 }, prevPose: null, poseAt: 0,
  scan: [], state: {}, wander: null, wanderAt: 0, selected: null, trail: [], stateTimes: [],
  mode: '',
};
const P = page;

// ---------- settings from the web server (sensors.yaml, nav.yaml) ----------
async function loadFiles() {
  const sens = (await getJson('api/sensors')).data;
  if (sens) P.sensors = sens.sensors || {};      // no answer = restarting: keep what we had
  const api = (await getJson('api/nav')).data;
  if (api) {
    P.nav = api.nav || {};
    P.navDefaults = api.defaults || {};
    P.navSaved = api.saved;
    P.navError = api.error;
  }
  buildSettings();
  buildReadings();
}

// ---------- ROS ----------
const yawOf = (q) => Math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z));
subscribe('/odom', 'nav_msgs/msg/Odometry', (m) => {
  const p = m.pose.pose;
  P.prevPose = interpolatedPose() || { x: p.position.x, y: p.position.y, th: yawOf(p.orientation) };
  P.pose = { x: p.position.x, y: p.position.y, th: yawOf(p.orientation) };
  P.poseAt = performance.now();
  const t = P.trail[P.trail.length - 1];
  if (!t || Math.hypot(t[0] - P.pose.x, t[1] - P.pose.y) > 0.05) { P.trail.push([P.pose.x, P.pose.y]); if (P.trail.length > 400) P.trail.shift(); }
  $('pose').textContent = `x ${P.pose.x.toFixed(2)} · y ${P.pose.y.toFixed(2)} · ${Math.round(P.pose.th * 180 / Math.PI)}°`;
}, 100);
subscribe('/scan', 'sensor_msgs/msg/LaserScan', (m) => {
  const lidar = Object.values(P.sensors).find((s) => s.type === 'rplidar_c1');
  if (!lidar || !P.pose) return;
  P.scanStamp = stampOf(m);
  P.scanLate = piClock.late(P.scanStamp);
  if (P.scanLate) return;               // came late: keep it out of the picture
  const { x, y, th } = P.pose, pts = [], base = [];
  let nearest = Infinity;
  for (let i = 0; i < m.ranges.length; i++) {
    const r = m.ranges[i];
    if (r == null || !Number.isFinite(r) || r < m.range_min || r > m.range_max) continue;
    nearest = Math.min(nearest, r);
    const a = m.angle_min + i * m.angle_increment + lidar.yaw_deg * Math.PI / 180;
    const lx = lidar.x + r * Math.cos(a), ly = lidar.y + r * Math.sin(a);
    base.push([lx, ly]);
    pts.push([x + lx * Math.cos(th) - ly * Math.sin(th), y + lx * Math.sin(th) + ly * Math.cos(th)]);
  }
  P.scan = pts;
  P.near = nearestPoint(base);
  P.lidarNearest = nearest;
  P.scanAt = performance.now();
}, 200);
// Patrol and Free roam's head (the wander node): its state, and Patrol's start and radius
subscribe('/wander/state', 'std_msgs/msg/String', (m) => {
  try { P.wander = JSON.parse(m.data); P.wanderAt = performance.now(); } catch { /* a frame that is not JSON is not ours */ }
});
// Come here (the follow node, /come/state): what it is doing, only while it publishes
subscribe('/come/state', 'std_msgs/msg/String', (m) => {
  try { P.come = JSON.parse(m.data); P.comeAt = performance.now(); } catch { /* a frame that is not JSON is not ours */ }
});
const comeNow = () => (P.come && performance.now() - P.comeAt < 1000 ? P.come : null);
const wanderNow = () => (P.wander && performance.now() - P.wanderAt < 1000 ? P.wander : null);
subscribe('/nav/state', 'std_msgs/msg/String', (m) => {
  P.state = JSON.parse(m.data);
  P.stateDelay = piClock.age(P.state.stamp);   // how long it took to get here (null: cannot tell)
  P.stateAt = performance.now();
  const now = performance.now();
  P.stateTimes = [...P.stateTimes.filter((t) => now - t < 2000), now];
  telemetry();
}, 100);
// and again on its own: when messages stop coming, what is shown must turn "not current" too
setInterval(() => { if (P.state) telemetry(); }, 250);
subscribe('/sim/world', 'std_msgs/msg/String', (m) => {
  const first = !P.world;
  P.world = JSON.parse(m.data);
  showRooms();
  if (first) buildReadings();
  showSwitches();
  if (P.selected != null && !P.world.obstacles.some((o) => o.id === P.selected)) select(null);
  simMode(true);
  if (P.world.error) addLine(`· room: ${P.world.error}`, 'info');
});
subscribe('/sim/sensors', 'std_msgs/msg/String', (m) => { P.simSensors = JSON.parse(m.data); buildReadings(); });
subscribe('/mega/tx', 'std_msgs/msg/String', (m) => {
  if (m.data.startsWith('(not sent) ')) addLine(m.data.slice(11) + '   (not sent)', 'unsent');   // → ← ✕ come from .mlog
  else addLine(m.data, /^(S1|S3|MD):/.test(m.data) ? 'sound' : 'tx');
});
subscribe('/mega/log', 'std_msgs/msg/String', (m) => addLine(m.data, 'rx'));
// without the Mega the telemetry still shows (lidar, Pico), but nothing reaches the feet
// and there is no /odom: R2 stays drawn at the origin
let megaConnected = false;
subscribe('/mega/connected', 'std_msgs/msg/Bool', (m) => { megaConnected = m.data; showMega(); });
function showMega() {
  if (simulated) return;
  $('megahint').textContent = megaConnected ? 'connected' : 'not connected: telemetry only, the feet will not move';
}

connect(() => loadFiles());

// the simulator is running (it sent /sim/world): its tools show and the Mega is a simulated one; the
// header's first pill (statuspills.js) says SIMULATION on every page
let simulated = false;
let runMode = null;     // 'real' | 'sim', from the header (statusbar.js); null until it answers
// the simulator's tools: shown while the simulator runs, never on the real droid (an emptied bar goes too)
function showSimTools() {
  document.querySelectorAll('.simonly').forEach((e) => { e.hidden = !simulated || runMode === 'real'; });
  $('simbar').hidden = runMode === 'real';
}
onRun((r) => { runMode = r; showSimTools(); });
function simMode(on) {
  simulated = on;
  showSimTools();
  if (on) $('megahint').textContent = 'simulated Mega';
  else showMega();
  $('maphint').textContent = on
    ? 'Click the floor to send R2 there. Drag an obstacle to move it; click it and press Delete (or right-click it) to remove it.'
    : 'Click the floor to send R2 there (in the odometry frame).';
}
simMode(false);

// ---------- commands ----------
const worldCmd = (cmd) => publish('/sim/world_cmd', 'std_msgs/msg/String', { data: JSON.stringify(cmd) });
function sendGoal(x, y) {
  publish('/nav/goal', 'geometry_msgs/msg/PoseStamped',
    { header: { frame_id: 'odom' }, pose: { position: { x, y, z: 0 }, orientation: { x: 0, y: 0, z: 0, w: 1 } } });
  addLine(`· goal x ${x.toFixed(2)}, y ${y.toFixed(2)}`, 'info');
}
function select(id) { P.selected = id; $('del').disabled = $('shirt').disabled = id == null; }
let moveTimer = 0;
// ---------- rooms, modes, sensors off (rooms, modes and sensors: simulator only) ----------
function showRooms() {
  const sel = $('room'), names = P.world.rooms || [];
  if (sel.options.length !== names.length) {
    sel.innerHTML = names.map((n) => `<option value="${n}">${ROOM_LABELS[n] || n}</option>`).join('');
  }
  if (P.world.name && document.activeElement !== sel) sel.value = P.world.name;
}
$('room').onchange = () => {
  worldCmd({ op: 'room', name: $('room').value });
  P.trail = [];
  addLine(`· room: ${$('room').selectedOptions[0].textContent}`, 'info'); };
// the mode PS + L2 starts, which is on, Stop; in simulation also the fake controller's PS + L2
createModePick($('modepick'), { onPress: () => worldCmd({ op: 'press', what: 'button' }), log: (t) => addLine(t, 'info') });
$('modepick').querySelector('.mp-press').classList.add('simonly');
$('modepick').querySelector('.mp-press').hidden = !simulated;     // made after simMode(false) ran
function onFloor(x, y) {
  sendGoal(x, y);
}
function showSwitches() {
  const off = new Set((P.world && P.world.off) || []);
  document.querySelectorAll('#readings .sw').forEach((b) => {
    const on = !off.has(b.dataset.sw);
    b.classList.toggle('off', !on);
    b.innerHTML = on ? '<i class="fa-solid fa-power-off"></i>on' : '<i class="fa-solid fa-power-off"></i>off';
    b.title = on ? 'Simulate this sensor unplugged (only in the simulator)' : 'Plug it back in (simulator)';
  });
}
const map = createNavMap($('map'), {
  onGoal: onFloor,
  onSelect: select,
  onRemove: (id) => worldCmd({ op: 'remove', id }),
  onMove: (id, x, y, done) => {
    const now = performance.now();
    if (done || now - moveTimer > 100) { moveTimer = now; worldCmd({ op: 'move', id, x, y }); }
  },
});
$('cancel').onclick = () => { publish('/nav/cancel', 'std_msgs/msg/Empty', {}); addLine('· goal cancelled', 'info'); };
$('reset').onclick = async () => {
  if (!(await confirmDialog(CONFIRM.resetRoom))) return;
  worldCmd({ op: 'reset' }); P.trail = [];
};
$('stickbtn').onclick = () => worldCmd({ op: 'press', what: 'stick' });
$('del').onclick = () => { if (P.selected != null) worldCmd({ op: 'remove', id: P.selected }); };
const add = (kind, x, y) => worldCmd({ op: 'add', kind, x, y });
$('addpost').onclick = () => add('post', 0, -1.3);
$('addbox').onclick = () => add('box', -1.5, 1.2);
$('addperson').onclick = () => worldCmd({ op: 'add', kind: 'post', x: 0, y: -1.3, r: 0.15, height: 1.7, marker: true });
$('shirt').onclick = () => {
  const o = P.world && P.world.obstacles.find((q) => q.id === P.selected);
  if (o) worldCmd({ op: 'marker', id: o.id, on: !o.marker });
};
$('addlow').onclick = () => add('low', 0.6, -1.4);
addEventListener('keydown', (e) => {
  if ((e.key === 'Delete' || e.key === 'Backspace') && P.selected != null && !e.target.closest('input, select, textarea')) {
    worldCmd({ op: 'remove', id: P.selected });
  }
});

// ---------- telemetry ----------
function buildReadings() {
  const box = $('readings');
  box.innerHTML = Object.entries(P.sensors).map(([n, s]) => {
    const tag = P.simSensors ? (P.simSensors.includes(n) ? '<i class="sim">sim</i>' : '<i class="real">real</i>') : '';
    const sw = P.world ? `<button class="sw" data-sw="${n}"></button>` : '<span></span>';
    return `<div class="rd" data-n="${n}"><span class="n">${n}${tag}</span><span class="track">` +
           `<span class="fill" style="background:${COL[s.type]}"></span><span class="raw"></span><span class="stop"></span></span><b>–</b>${sw}</div>`;
  }).join('');
  box.querySelectorAll('.sw').forEach((b) => {
    b.onclick = () => worldCmd({ op: 'sensor', name: b.dataset.sw, on: b.classList.contains('off') });
  });
  showSwitches();
}
function telemetry() {
  const st = P.state, current = stateCurrent(), filtered = current ? st.filtered || {} : {}, raw = current ? st.raw || {} : {};
  const stops = st.stops || {};
  // late on arrival, or nothing for a second (then how old the last one is now)
  const notice = lateNotice(fresh(P.stateAt) ? P.stateDelay : piClock.age(st.stamp)), late = $('late');
  late.hidden = !notice;
  late.textContent = notice || '';
  const sources = st.sources || {}, lost = st.lost || [];
  for (const el of document.querySelectorAll('#readings .rd')) {
    const n = el.dataset.n, s = P.sensors[n];
    if (!s) continue;
    const lidar = s.type === 'rplidar_c1';
    const d = lidar ? (scanCurrent() ? P.lidarNearest : undefined) : filtered[n];
    const old = lidar ? !scanCurrent() && P.scanStamp != null : !current;
    const max = Math.min(s.range_max, 3);
    const frac = (v) => (v == null || !Number.isFinite(v) ? 0 : 1 - Math.min(v, max) / max);
    const reporting = lidar ? d !== undefined : n in filtered;
    const ignored = (st.ignored || []).includes(n);
    el.style.opacity = ignored ? 0.45 : '';
    // a sensor that reported and went silent stops R2: say so, in red, with how long ago it last spoke
    const gone = lost.includes(n), age = sources[n];
    const b = el.querySelector('b');
    b.textContent = old ? 'not current' : (ignored ? 'ignored · ' : '') + (gone ? `LOST · ${age == null ? '?' : age.toFixed(1)} s`
      : !reporting ? 'not responding' : s.pitch_deg > 30 ? 'floor ok'
      : d == null || !Number.isFinite(d) ? 'clear' : formatCm(d));
    b.style.color = gone || old ? 'var(--red)' : '';
    el.classList.toggle('old', old);
    b.title = age == null ? 'never heard' : `last reading ${age.toFixed(2)} s ago`;
    const stop = stops[n] || 0, fill = el.querySelector('.fill');
    fill.style.width = `${Math.round(frac(d) * 100)}%`;
    fill.style.background = stop && d != null && d < stop ? STATE_COLOURS.bad : stop && d != null && d < stop * 2 ? STATE_COLOURS.warn : COL[s.type];
    const mk = el.querySelector('.stop');
    mk.style.display = stop ? '' : 'none';
    mk.style.left = `${frac(stop) * 100}%`;
    const rw = el.querySelector('.raw'), r0 = raw[n];
    rw.style.display = lidar || r0 == null || s.pitch_deg > 30 ? 'none' : '';
    if (r0 != null) rw.style.left = `${frac(r0) * 100}%`;
  }
  const view = navStateView(st, { scanPoints: P.scan.length, free: freeNow() });
  ns.big.textContent = view.state;
  ns.big.style.color = { ok: 'var(--green)', warn: 'var(--amber)', bad: 'var(--red)' }[view.cls] || 'var(--muted)';
  ns.line.textContent = view.line;
  const oa = sources.odom, odomOk = oa != null && oa < 0.5;
  ns.odom.textContent = oa == null ? 'odom: none' : `odom ${oa.toFixed(2)} s`;
  ns.odom.style.color = odomOk ? '' : 'var(--red)';
  const head = wanderNow(), come = comeNow();
  ns.why.textContent = view.why
    + (come ? ` · Come here: ${comeLabel(come)}` : '')
    + (head ? ` · ${headLabel(head)}${head.home_dist != null && head.radius ? ` · ${formatCm(head.home_dist)} of ${formatCm(head.radius)} from the start` : ''}` : '');
  $('hz').textContent = `${P.stateTimes.length / 2} Hz`;
}

// ---------- the Mega's lines, repeats grouped ----------
let lastLine = '', repeat = 0;
function addLine(text, cls) {
  const box = $('log');
  if (text === lastLine && box.lastChild) { repeat++; box.lastChild.textContent = `${text}  ×${repeat + 1}`; return; }
  lastLine = text; repeat = 0;
  const el = document.createElement('div');
  el.className = cls;
  el.textContent = text;
  const atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 20;
  box.append(el);
  while (box.children.length > 300) box.firstChild.remove();
  if (atEnd) box.scrollTop = box.scrollHeight;
}

// ---------- drawing: at the screen's rate, R2 sliding between the 10 Hz poses ----------
// the free circle only while the lidar is talking
// Telemetry is only valid while it is current. Each message is checked as it arrives: how long it
// took to get here, by its stamp against the Pi's clock (piclock.js). One that took over 0.5 s
// (rosbridge falling behind) is not current; and none for a second is not current either.
const fresh = (at) => at && performance.now() - at < 1000;
const scanCurrent = () => fresh(P.scanAt) && !P.scanLate;
const stateCurrent = () => fresh(P.stateAt) && P.stateDelay != null && P.stateDelay <= STALE_S;
const lidarNear = () => (scanCurrent() ? P.near : null);
// the free circle: the nearest thing the lidar or any distance sensor sees, from R2's centre
const nearNow = () => {
  const ln = lidarNear();
  return nearestPoint([...(ln ? [[ln.x, ln.y]] : []), ...(stateCurrent() ? sensorHits(P.sensors, P.state.filtered) : [])]);
};
const freeNow = () => (nearNow() ? nearNow().r : null);
function interpolatedPose() {
  if (!P.pose) return null;
  if (!P.prevPose) return P.pose;
  const k = Math.min(1, (performance.now() - P.poseAt) / 100);
  const dth = Math.atan2(Math.sin(P.pose.th - P.prevPose.th), Math.cos(P.pose.th - P.prevPose.th));
  return { x: P.prevPose.x + (P.pose.x - P.prevPose.x) * k, y: P.prevPose.y + (P.pose.y - P.prevPose.y) * k, th: P.prevPose.th + dth * k };
}
export function frameState() {
  return {
    world: P.world, pose: interpolatedPose(), scan: scanCurrent() ? P.scan : [], free: freeNow(), near: nearNow(), sensors: P.sensors,
    readings: stateCurrent() ? P.state.filtered || {} : {},
    stops: P.state.stops || {}, radius: P.nav.safety_radius, goal: P.state.goal, heading: P.state.heading, wander: wanderNow(),
    state: P.state.state, v: P.state.v, selected: P.selected, trail: P.trail,
    showRays: $('rays').checked, showTrail: $('trail').checked,
  };
}
export const drawers = [];

// ---------- 3D ----------
const view3d = createNavView3d($('view3d'));
$('bar3d').innerHTML = `<label class="chk"><input type="checkbox" id="follow" checked><i class="fa-solid fa-crosshairs"></i>follow R2</label>
  <label class="chk"><input type="checkbox" id="room3d" checked><i class="fa-solid fa-border-all"></i>show the room</label>
  <label class="chk"><i class="fa-solid fa-robot"></i><select id="model3d" aria-label="3D model">${Object.entries(MODELS)
    .map(([k, m]) => `<option value="${k}">${m.label}</option>`).join('')}</select></label>
  <span class="hint" style="padding:0">drag to orbit · wheel to zoom</span>`;
$('follow').onchange = () => { view3d.opts.follow = $('follow').checked; view3d.redraw(); };
$('room3d').onchange = () => { view3d.opts.room = $('room3d').checked; view3d.redraw(); };
let model = 'vladimirov';
try { model = localStorage.getItem('r2web.model') || 'vladimirov'; } catch { /* private window */ }
$('model3d').value = MODELS[model] ? model : 'simple';
const pickModel = () => {
  try { localStorage.setItem('r2web.model', $('model3d').value); } catch { /* private window */ }
  view3d.setModel($('model3d').value).catch((e) => addLine(`· could not load the model: ${e}`, 'info'));
};
$('model3d').onchange = pickModel;
pickModel();
drawers.push((st) => view3d.draw(st));
(function frame() {
  if (!document.hidden) {
    const st = frameState();
    map.draw(st);
    for (const d of drawers) d(st);
  }
  requestAnimationFrame(frame);
})();

// ---------- settings (nav.yaml): applied live to the navigator, Save keeps them ----------
// The navigator uses the package defaults until the user saves their own (~/.config/ros2d2/nav.yaml).
// the wander settings are doubles on the ROS side (a pair: a double array)
const isInt = (k) => !k.startsWith('wander.') && Number.isInteger(P.navDefaults[k]) && FIELDS.find((f) => f.key === k)?.step >= 1;
function paramValue(k, v) {
  if (typeof v === 'boolean') return { type: 1, bool_value: v };
  if (typeof v === 'string') return { type: 4, string_value: v };
  if (Array.isArray(v)) return { type: 8, double_array_value: v.map(Number) };
  return isInt(k) ? { type: 2, integer_value: Math.round(v) } : { type: 3, double_value: v };
}
// a field's key -> the parameter it sets, on the navigator and (Patrol and Free roam) on the wander node too
async function applyLive(key) {
  const { name, value } = liveParam(P.nav, key);
  const nodes = name.startsWith('wander.') ? ['/navigator', '/wander'] : ['/navigator'];
  for (const n of nodes) {
    const r = await call(`${n}/set_parameters`, 'rcl_interfaces/srv/SetParameters', { parameters: [{ name, value: paramValue(name, value) }] });
    const res = r && r.results && r.results[0];
    if (res && !res.successful) addLine(`· ${name}: ${res.reason}`, 'info');
  }
}
// the nav settings changed here and not saved yet (they are applied live already): the chip and the leave-page warning
const unsaved = createDirty((on) => { const chip = $('unsaved'); if (chip) chip.hidden = !on; });
guardUnload(unsaved);
function settingsState() {
  const ch = changedKeys(P.nav, P.navDefaults);
  const st = $('settings').querySelector('.st');
  if (!st) return;
  st.textContent = (P.navError ? `nav.yaml: ${P.navError} · ` : '')
    + (unsaved.dirty() ? 'changed: applied now, Save to keep it' : P.navSaved ? `your settings (${ch.length} changed from the defaults)` : 'the defaults');
  st.classList.toggle('warn', unsaved.dirty());
  $('settings').querySelectorAll('.f').forEach((el) => el.classList.toggle('changed', ch.includes(el.dataset.k)));
}
function fmt(f, v) {
  if (f.bool) return v ? 'on' : 'off';
  if (f.options) return v;
  return `${Math.round(toUi(f, v) * 100) / 100} ${uiScale(f.unit).unit || ''}`.trim();
}
// not modal on purpose: the header's STOP must stay clickable while these settings are open
function placeSettings() {      // just under the header, whatever lines it wraps to
  const box = settingsBox(document.querySelector('header').getBoundingClientRect().bottom, window.innerHeight);
  $('settings').style.top = `${box.top}px`;
  $('settings').style.maxHeight = `${box.maxHeight}px`;
}
$('open-settings').addEventListener('click', () => { if (!$('settings').open) { $('settings').show(); placeSettings(); } });
window.addEventListener('resize', () => { if ($('settings').open) placeSettings(); });
$('settings').querySelector('.r2modal-x').addEventListener('click', () => $('settings').close());
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && $('settings').open) $('settings').close(); });   // a non-modal dialog gets no cancel from Esc
function buildSettings() {
  if (!P.nav || !Object.keys(P.nav).length) return;
  $('settings').querySelector('.body').innerHTML = `<p class="st"></p>
    <div class="groups">${GROUPS.map(([title, icon, fields]) => `<div><h4><i class="fa-solid ${icon}"></i> ${title}</h4>${fields.map((f) => {
      const ctl = f.bool ? `<input type="checkbox" id="nav-${f.key}" data-k="${f.key}">`
        : f.options ? `<select id="nav-${f.key}" data-k="${f.key}">${f.options.map((o) => `<option>${o}</option>`).join('')}</select>`
        : `<input type="range" id="nav-${f.key}" data-k="${f.key}" min="${toUi(f, f.min)}" max="${toUi(f, f.max)}" step="${toUi(f, f.step)}">`;
      return `<div class="f" data-k="${f.key}"><label for="nav-${f.key}">${f.label}</label>${ctl}<b></b><small class="help"></small></div>`;
    }).join('')}</div>`).join('')}</div>
    <div class="acts"><button class="primary" id="nav-save" title="Keep these settings in ~/.config/ros2d2/nav.yaml"><i class="fa-solid fa-floppy-disk"></i>Save</button>
      <button id="nav-defaults" title="Every setting back to the package's defaults (applied now; Save to keep it)"><i class="fa-solid fa-rotate-left"></i>Defaults</button></div>`;
  for (const f of FIELDS) {
    const row = $('settings').querySelector(`.f[data-k="${f.key}"]`), inp = row.querySelector('[data-k]');
    row.querySelector('.help').textContent = f.help || '';
    const show = () => { row.querySelector('b').textContent = fmt(f, getK(P.nav, f.key)); };
    if (f.bool) inp.checked = !!getK(P.nav, f.key); else inp.value = f.options ? getK(P.nav, f.key) : toUi(f, getK(P.nav, f.key));
    show();
    const ev = f.bool || f.options ? 'change' : 'input';
    inp.addEventListener(ev, () => {
      setK(P.nav, f.key, f.bool ? inp.checked : f.options ? inp.value : fromUi(f, Number(inp.value)));
      unsaved.mark('settings'); show(); settingsState();
    });
    inp.addEventListener('change', () => applyLive(f.key));
  }
  $('nav-save').onclick = async () => { const r = await saveNav(); toast(r.text, r.ok ? 'ok' : r.ok === null ? 'warn' : 'bad'); };
  $('nav-defaults').onclick = async () => {
    if (!(await confirmDialog(CONFIRM.navDefaults))) return;
    const order = liveOrder(P.nav, P.navDefaults);      // no step in between breaks the body-width checks
    for (const f of FIELDS) setK(P.nav, f.key, getK(P.navDefaults, f.key));
    unsaved.mark('settings');
    buildSettings();
    for (const k of order) await applyLive(k);          // one at a time, in that order
  };
  settingsState();
}

async function saveNav() {
  if (!P.nav) return { ok: null, text: 'The nav settings have not loaded yet' };
  const r = await postJson('api/nav', { yaml: toNavYaml(P.nav) });
  if (r.ok) { unsaved.clear(); P.navSaved = true; addLine(`· settings saved: ${r.data.file}`, 'info'); } else addLine(`· ${r.error}`, 'info');
  settingsState();
  // the server's own text ("not saved: ..."), no prefix added here
  return r.ok ? { ok: true, text: `Nav settings saved in ${r.data.file}` } : { ok: false, text: r.error };
}
onSaveKey(saveNav);
