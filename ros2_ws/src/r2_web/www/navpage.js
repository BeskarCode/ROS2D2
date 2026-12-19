// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Navigation page: watch the navigator drive R2 (the real one or the simulated one), give it a
// goal, edit the simulated room, and read the telemetry and what goes to the Mega. The Map panel:
// slam_toolbox's map under the room, mapping / Save as / Localize in / Map off, goals on the map
// while R2 is localized, and the patrol route on the map (maplogic.js).
import { $ } from './dom.js';
import { getJson, poll, postJson } from './api.js';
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
import { inUseSensors, nearestPoint, sensorHits } from './sensormath.js';
import { onSaveKey, toast } from './savekey.js';
import { createDirty, guardUnload } from './dirty.js';
import { confirmDialog, promptDialog } from './dialog.js';
import { CONFIRM } from './confirms.js';
import { STALE_S, lateNotice, piClock, stampOf } from './piclock.js';
import { comeLabel, headLabel, navStateView } from './wanderview.js';
import { openPanel } from './panel.js';
import { SENSOR_COLOURS, STATE_COLOURS } from './palette.js';
import { onHardware } from './hardware.js';
import { ROUTE_MAX, gridToImageData, mapActions, mapOdomTf, mapStateNow, matchOdom, odomToMap, routeCommand, statusLine,
  tierLine } from './maplogic.js';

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
  // the Map panel: map_nav's state, api/system/slam, the map image, map -> odom, the route (map), what a click does
  mapNav: null, slam: null, slamPending: null, slamError: '', hw: null, map: null, mapTf: null, odomSeen: [], route: [], routeAt: 0, clickRoute: false,
};
const P = page;

// ---------- settings from the web server (sensors.yaml, nav.yaml) ----------
async function loadFiles() {
  const sens = (await getJson('api/sensors')).data;
  if (sens) P.sensors = sens.sensors || {};      // all: the list marks the ignored ones; the map draws only those in use. No answer = restarting: keep what we had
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
  P.odomSeen = [...P.odomSeen.slice(-19), { t: stampOf(m), ...P.pose }];   // the last 2 s, for map -> odom
  const t = P.trail[P.trail.length - 1];
  if (!t || Math.hypot(t[0] - P.pose.x, t[1] - P.pose.y) > 0.05) { P.trail.push([P.pose.x, P.pose.y]); if (P.trail.length > 400) P.trail.shift(); }
  $('pose').textContent = `x ${formatCm(P.pose.x)} · y ${formatCm(P.pose.y)} · ${Math.round(P.pose.th * 180 / Math.PI)}°`;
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
// slam_toolbox's map, at most every 5 s: made into an image once per message, drawn from it every frame
subscribe('/map', 'nav_msgs/msg/OccupancyGrid', (m) => {
  const img = gridToImageData(m.info, m.data);
  if (!img.width || !img.height) return;
  const c = document.createElement('canvas');
  c.width = img.width; c.height = img.height;
  c.getContext('2d').putImageData(new ImageData(img.rgba, img.width, img.height), 0, 0);
  P.map = { canvas: c, info: m.info };
}, 5000);
// map_nav: localized or not, R2 on the map, the route and the plan's state
subscribe('/map_nav/state', 'std_msgs/msg/String', (m) => {
  let st;
  try { st = JSON.parse(m.data); } catch { return; }      // a frame that is not JSON is not ours
  P.mapNav = st;
  // map -> odom from R2 in both frames: the /odom closest in time to the one map_nav used (none
  // within 0.5 s, or no pose on the map: no transform, and nothing is put on the map)
  const odom = Array.isArray(st.pose_map) ? matchOdom(P.odomSeen, st.stamp) : null;
  P.mapTf = odom ? mapOdomTf(st.pose_map, odom) : null;
  // map_nav's copy of the route wins (another browser may have changed it), but not over a click just made
  if (Array.isArray(st.route) && performance.now() - P.routeAt > 1500 && JSON.stringify(st.route) !== JSON.stringify(P.route)) {
    P.route = st.route;
    showRoute();
  }
  showMap();
}, 200);
// current by its own Pi stamp, like the telemetry (piclock.js): a late state is no state, so R2 counts as
// not localized (goals go in odom, no route points) and its transform is not used
const mapNavNow = () => mapStateNow(P.mapNav);
const mapTfNow = () => (mapNavNow() ? P.mapTf : null);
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
    : 'Click the floor to send R2 there (on the map while R2 is localized, otherwise in the odometry frame).';
}
simMode(false);

// ---------- commands ----------
const worldCmd = (cmd) => publish('/sim/world_cmd', 'std_msgs/msg/String', { data: JSON.stringify(cmd) });
// a click is in odom (the canvas); while R2 is localized the goal goes on the map (map_nav plans it)
function sendGoal(x, y) {
  const st = mapNavNow(), tf = mapTfNow(), frame = st && st.loc === 'ok' && tf ? 'map' : 'odom';
  const [gx, gy] = frame === 'map' ? odomToMap(tf, x, y) : [x, y];
  publish('/nav/goal', 'geometry_msgs/msg/PoseStamped',
    { header: { frame_id: frame }, pose: { position: { x: gx, y: gy, z: 0 }, orientation: { x: 0, y: 0, z: 0, w: 1 } } });
  addLine(`· goal x ${formatCm(gx)}, y ${formatCm(gy)} (${frame})`, 'info');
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
  if (!P.clickRoute) return sendGoal(x, y);
  const tf = mapTfNow();
  if (!mapActions(mapNavNow(), slamNow(mapNavNow())).canRoute || !tf) return toast('Route points need R2 localized on the map', 'warn');
  if (P.route.length >= ROUTE_MAX) return toast(`A route holds at most ${ROUTE_MAX} points`, 'warn');
  const [mx, my] = odomToMap(tf, x, y);
  P.route = [...P.route, [mx, my]];
  sendRoute();
  addLine(`· route point ${P.route.length}: x ${formatCm(mx)}, y ${formatCm(my)}`, 'info');
}

// ---------- the Map panel ----------
function setClick(route) {
  P.clickRoute = route;
  $('click-goal').classList.toggle('on', !route);
  $('click-route').classList.toggle('on', route);
}
$('click-goal').onclick = () => setClick(false);
$('click-route').onclick = () => setClick(true);
// latched, like map_nav's own copy: the navigator and map_nav take it even if they start later
function sendRoute() {
  P.routeAt = performance.now();
  publish('/nav/route', 'std_msgs/msg/String', { data: routeCommand(P.route) }, { latch: true });
  showRoute();
}
function showRoute() {
  const n = P.route.length;
  $('routeinfo').textContent = n ? `patrol route: ${n} point${n > 1 ? 's' : ''}` : 'no patrol route';
}
$('clearroute').onclick = () => { P.route = []; sendRoute(); addLine('· patrol route cleared', 'info'); };
showRoute();
// what runs now: map_nav's own slam and map while it talks (api/system/slam says what R2D2_ARGS asks for,
// which differs during a switch); the saved maps always from the api
function slamNow(st) {
  return st && typeof st.slam === 'string' ? { ...(P.slam || {}), slam: st.slam, map: st.map || '' } : P.slam;
}
// a switch asked for and not running yet: over when map_nav reports it (or, for off, goes quiet with the
// api saying off), when the api reports the switch failed, or after SWITCH_MAX_MS
const SWITCH_MAX_MS = 120000;
function switchDone(st) {
  const p = P.slamPending;
  if (!p) return true;
  const ran = st ? st.slam === p.slam && (p.slam !== 'localize' || st.map === p.map)
    : p.slam === 'off' && P.slam && P.slam.slam === 'off';
  if (ran || performance.now() - p.at > SWITCH_MAX_MS) P.slamPending = null;
  return !P.slamPending;
}
function showMap() {
  const st = mapNavNow(), sl = slamNow(st), a = mapActions(st, sl), slam = sl && sl.slam, idle = switchDone(st);
  const p = P.slamPending;
  $('mapslam').textContent = !idle ? `switching to ${p.slam}${p.map ? ` ${p.map}` : ''}…`
    : !sl ? '–' : slam === 'localize' ? `localize in ${sl.map}` : slam;
  $('map-on').disabled = !idle || !a.canMap;
  $('map-save').disabled = !a.canSave;
  $('map-loc').disabled = !idle || !a.canLocalize;
  $('map-off').disabled = !idle || !sl || slam === 'off';
  $('click-route').disabled = !a.canRoute && !P.clickRoute;
  $('mapstatus').textContent = st ? statusLine(st) : slam === 'off' ? 'map off: R2 navigates in odometry only' : statusLine(null);
  $('maptier').textContent = tierLine(st, P.hw);
  const refusal = st && st.refusal;
  $('maprefusal').hidden = !refusal;
  $('maprefusal').textContent = refusal || '';
  // the saved maps, behind the "Localize in ▾" choice (rebuilt only when the list changed)
  const sel = $('map-loc'), maps = (P.slam && P.slam.maps) || [];
  if (sel.dataset.maps !== maps.join('\n')) {
    sel.dataset.maps = maps.join('\n');
    sel.replaceChildren(new Option(maps.length ? 'Localize in ▾' : 'Localize in ▾ (no saved map)', ''),
      ...maps.map((n) => new Option(n, n)));
  }
}
async function loadSlam() {
  const r = await getJson('api/system/slam');
  if (r.data && typeof r.data.slam === 'string') P.slam = r.data;      // no answer = restarting: keep what we had
  // a switch that failed after its 200 (r2-mode): said once, and the buttons work again
  const err = (r.data && typeof r.data.error === 'string' && r.data.error) || '';
  if (err && err !== P.slamError) { toast(`Map switch failed: ${err}`, 'bad', 10000); addLine(`· map switch failed: ${err}`, 'info'); P.slamPending = null; }
  if (r.data) P.slamError = err;
  showMap();
}
poll(loadSlam, 5000);
setInterval(showMap, 1000);      // map_nav gone quiet: the panel says so
onHardware((hw) => { P.hw = hw; showMap(); });
// mapping, localizing and off restart ROS2D2 (r2-mode): asked first; the page reconnects by itself
async function switchSlam(slam, map = '') {
  if (!(await confirmDialog(CONFIRM.slam))) return;
  const r = await postJson('api/system/slam', { slam, map });
  if (!r.ok) { toast(r.error, 'bad'); return; }
  if (r.data.warning) toast(r.data.warning, 'warn', 8000);
  else toast(r.data.unchanged ? 'Already so: nothing to restart' : 'ROS2D2 restarts…', 'ok');
  if (!r.data.unchanged) { P.slamPending = { slam, map, at: performance.now() }; P.slamError = ''; }
  addLine(`· map: ${slam}${map ? ` ${map}` : ''}`, 'info');
  loadSlam();
}
$('map-on').onclick = () => switchSlam('mapping');
$('map-off').onclick = () => switchSlam('off');
$('map-loc').onchange = () => {
  const name = $('map-loc').value;
  $('map-loc').value = '';
  if (name) switchSlam('localize', name);
};
$('map-save').onclick = async () => {
  const name = await promptDialog({ title: 'Save the map as', icon: 'fa-floppy-disk', ok: 'Save', max: 32,
    value: (slamNow(mapNavNow()) || {}).map || '', lines: ['Lower-case letters, digits, _ and -, up to 32. The route and where the map started are saved with it.'] });
  if (!name) return;
  publish('/map_nav/cmd', 'std_msgs/msg/String', { data: JSON.stringify({ op: 'save', name }) });
  addLine(`· saving the map as ${name}`, 'info');
};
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
// the map draws only when its frame changed (navmap.js); the beams and the trail switches redraw it at once
for (const id of ['rays', 'trail']) $(id).addEventListener('change', () => map.redraw());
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
    const ignored = (st.ignored || []).includes(n) || (s && s.enabled === false);
    el.style.opacity = ignored ? 0.45 : '';
    // a sensor that reported and went silent stops R2: say so, in red, with how long ago it last spoke
    const gone = lost.includes(n), age = sources[n];
    const b = el.querySelector('b');
    b.textContent = s.enabled === false ? 'ignored' : old ? 'not current' : (ignored ? 'ignored · ' : '') + (gone ? `LOST · ${age == null ? '?' : age.toFixed(1)} s`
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
// (each view draws again only when its frame changed: drawkeys.js)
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
  return nearestPoint([...(ln ? [[ln.x, ln.y]] : []), ...(stateCurrent() ? sensorHits(inUseSensors(P.sensors), P.state.filtered) : [])]);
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
    world: P.world, pose: interpolatedPose(), scan: scanCurrent() ? P.scan : [], free: freeNow(), near: nearNow(), sensors: inUseSensors(P.sensors),
    readings: stateCurrent() ? P.state.filtered || {} : {},
    stops: P.state.stops || {}, radius: P.nav.safety_radius, goal: P.state.goal, heading: P.state.heading, wander: wanderNow(),
    state: P.state.state, v: P.state.v, selected: P.selected, trail: P.trail,
    map: P.map, mapTf: mapTfNow(), route: P.route, routeI: mapNavNow() ? mapNavNow().route_i : null,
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
  <span class="hint flush">drag to orbit · wheel to zoom</span>`;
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
// under the header, whatever lines it wraps to (panel.js): the header's STOP stays clickable while these settings are open
$('open-settings').addEventListener('click', () => openPanel($('settings')));
$('settings').querySelector('.r2modal-x').addEventListener('click', () => $('settings').close());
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
