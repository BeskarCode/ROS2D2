// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// ROS2D2 web console: talks to ROS through the page's shared rosbridge socket (rosbridge.js).
import { $ } from './dom.js';
import { setStatus } from './statusbar.js';
import './remote.js';
import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { onSaveKey } from './savekey.js';
import { RoomEnvironment } from './vendor/environments/RoomEnvironment.js';
import { MODELS, loadModel } from './models.js';
import { applyPixelRatio, renderSettings } from './hardware.js';
import { easeDome } from './domeanim.js';
import { createModePick } from './modepick.js';
import { CAMERA_COLOURS, hexNumber } from './palette.js';
import { advertise, call, connect, publish, setParam, subscribe, unsubscribe } from './rosbridge.js';
import { showStream, stopStream, streamUrl } from './mjpeg.js';
import { INFO_THROTTLE_MS, tileOffline, fpsText, tileTopic } from './camtile.js';

const params = new URLSearchParams(location.search);
// Pictures come from web_video_server as MJPEG (a plain <img>); rosbridge only carries data
const VIDEO = (topic) => streamUrl(topic, { host: location.hostname || 'localhost', port: params.get('video') || 8081 });
const MAX_SPEED = 80;          // ShadowMDLite clamps |DM:| to DOME_TRACKER_MAX_SPEED
const TRACKER = '/dome_tracker';


// ---------- node parameters, changed live through rosbridge ----------
// The cameras the tracker follows, left to right: { name, yaw, hfov, width, frames, latest, tile }
let cams = [];
let aimDirty = true;
const boxObserver = new ResizeObserver((entries) => {
  for (const e of entries) {
    const c = cams.find((x) => x.tile && x.tile.contains(e.target));
    if (c) measureBox(c);
  }
});

const detector = (c) => `/cameras/${c.name}/face_detector`;

// kind 'bool' | 'double': the ROS type, so a whole number typed in the rate box stays a double
function applyParam(node, name, kind, value) {
  setParam(node, name, value, kind).then((r) => {
    if (!r) { console.warn('service failed', `${node}/set_parameters`, name); return; }
    const res = r.results && r.results[0];
    if (res && !res.successful) console.warn(name, res.reason);
  });
}

function getParams(node, names, fn) {
  call(`${node}/get_parameters`, 'rcl_interfaces/srv/GetParameters', { names }).then((r) => {
    if (!r) { console.warn('service failed', `${node}/get_parameters`); return; }
    fn(Object.fromEntries(names.map((n, i) => {
      const v = r.values[i];
      const value = { 1: v.bool_value, 2: v.integer_value, 3: v.double_value, 4: v.string_value,
                      9: v.string_array_value }[v.type];
      return [n, value];
    })));
  });
}

function readParams() {
  getParams(TRACKER, ['deg_per_s_at_80', 'simulate', 'cameras'], (v) => {
    $('rate').value = v.deg_per_s_at_80;
    $('simulate').checked = v.simulate;
    showSim(v.simulate);
    const names = v.cameras || [];
    getParams(TRACKER, names.flatMap((n) => [`${n}.yaw_deg`, `${n}.hfov_deg`]), (g) => {
      setCameras(names.map((n) => ({ name: n, yaw: g[`${n}.yaw_deg`], hfov: g[`${n}.hfov_deg`] })));
    });
  });
}

// the tracker turns a simulated dome (its Simulate box): the aim marks show, and the header says so
let domeSimulated = false;
function showSim(on) { domeSimulated = on; aimDirty = true; setStatus({ simdome: on }); }

// The mode the controller switched on (/r2/mode from the Mega bridge, latched; "" = none): it picks
// each tile's picture (the mode pill itself is in the shared status bar, statusbar.js)
let modeNow = '';
function showMode(mode) {
  modeNow = mode || '';
  refreshStreams();
}

$('rate').addEventListener('change', () => {
  const v = Number($('rate').value);
  if (v > 0) applyParam(TRACKER, 'deg_per_s_at_80', 'double', v);
});
$('simulate').addEventListener('change', () => {
  applyParam(TRACKER, 'simulate', 'bool', $('simulate').checked);
  showSim($('simulate').checked);
});
$('pixelate').addEventListener('change', () => {
  savePref('pixelate', String($('pixelate').checked));
  for (const c of cams) applyParam(detector(c), 'pixelate', 'bool', $('pixelate').checked);
  refreshStreams();
});
// Show faces: the detector's picture with the boxes even with nothing using the faces
$('showfaces').checked = loadPref('showfaces', 'false') === 'true';
$('showfaces').addEventListener('change', () => {
  savePref('showfaces', String($('showfaces').checked));
  refreshStreams();
});
// Like the monitors in Windows: the number shows big on each picture for a moment
$('identify').addEventListener('click', () => {
  for (const c of cams) c.tile.classList.add('identify');
  setTimeout(() => { for (const c of cams) c.tile.classList.remove('identify'); }, 3000);
});

// ---------- rosbridge (the page's shared socket, rosbridge.js) ----------
// Subscribed while the module loads, before the socket opens: a latched topic (/r2/track_mode,
// /r2/mode, /mega/connected) reaches every callback the page has by then, the status bar's too.
// rosbridge.js asks for them again after a reconnect and lets them go while the page is hidden.
let trackOn = null;

subscribe('/dome/speed_cmd', 'std_msgs/msg/Int16', onSpeed);
subscribe('/r2/track_mode', 'std_msgs/msg/Bool', (m) => setTrack(m.data));
subscribe('/mega/tx', 'std_msgs/msg/String', onTx);
subscribe('/mega/log', 'std_msgs/msg/String', (m) => { if ($('megarx').checked) addLine(m.data, 'rx'); });
subscribe('/mega/connected', 'std_msgs/msg/Bool', onConnected);
subscribe('/dome/angle_estimate', 'std_msgs/msg/Float32', (m) => { angleDeg = m.data; });
subscribe('/r2/mode', 'std_msgs/msg/String', (m) => showMode(m.data));

// On every (re)connection: advertise what this page publishes, and read the tracker's settings
function onRosOpen() {
  // latch: the tracker's subscription is transient-local, a volatile publisher would not match
  advertise('/r2/track_mode', 'std_msgs/msg/Bool', { latch: true });
  advertise('/dome/angle_reset', 'std_msgs/msg/Empty');
  readParams();
}

// ---------- camera and faces ----------
// One tile per camera, left to right by where it points, numbered like monitors
function setCameras(list) {
  for (const c of cams) {
    unsubscribe(`/cameras/${c.name}/faces`, c.onFaces);
    unsubscribe(`/cameras/${c.name}/camera_info`, c.onInfo);
    stopStream(c.tile.querySelector('img'));
  }
  boxObserver.disconnect();   // the old tiles' pictures are gone: forget them
  cams = list.sort((a, b) => a.yaw - b.yaw).map((c) => ({ ...c, width: null, frames: 0, latest: null }));
  const box = $('cams');
  box.textContent = '';
  if (!cams.length) box.innerHTML = '<div class="camtile"><div class="nocam">no camera — see ⚙ Camera setup</div></div>';
  cams.forEach((c, i) => {
    c.tile = document.createElement('div');
    c.tile.className = 'camtile';
    c.tile.title = `${c.name}: ${c.yaw >= 0 ? '+' : ''}${c.yaw}°, ${c.hfov}° wide`;
    c.tile.innerHTML = '<img alt=""><div class="offline">OFFLINE</div><div class="num"></div><div class="aim"><span>simulated dome</span></div>';
    c.tile.querySelector('.num').textContent = i + 1;
    box.append(c.tile);
    const img = c.tile.querySelector('img');
    img.addEventListener('load', () => measureBox(c));
    boxObserver.observe(img);
    measureBox(c);
    // One faces message per picture the detector handled: it only counts the detector's fps
    // (whether the camera is alive comes from camera_info, below)
    c.onFaces = (m) => {
      c.frames++;
      c.lastFrame = performance.now();
      onFaces(c, m);
    };
    c.onInfo = (m) => {
      c.width = m.width;
      c.lastInfo = performance.now();
    };
    subscribe(`/cameras/${c.name}/faces`, 'vision_msgs/msg/Detection2DArray', c.onFaces);
    subscribe(`/cameras/${c.name}/camera_info`, 'sensor_msgs/msg/CameraInfo', c.onInfo, INFO_THROTTLE_MS);
  });
  // Pixelate is remembered in this browser and put back after ROS2D2 restarts
  if (cams.length) getParams(detector(cams[0]), ['pixelate'], (v) => {
    const pref = loadPref('pixelate', null);
    const want = pref === null ? v.pixelate : pref === 'true';
    $('pixelate').checked = want;
    if (want !== v.pixelate) for (const c of cams) applyParam(detector(c), 'pixelate', 'bool', want);
    refreshStreams();
  });
  refreshStreams();
  addFans();
}

// Each tile shows the plain picture unless something uses the faces: then the detector's picture
// (watching it is what wakes the detector up, see face_watch). Only reopened when it changes.
function refreshStreams() {
  const opts = { trackOn: !!trackOn, mode: modeNow, pixelate: $('pixelate').checked, showFaces: $('showfaces').checked };
  cams.forEach((c, i) => {
    const topic = tileTopic(c.name, opts);
    if (topic === c.topic) return;
    c.topic = topic;
    const img = c.tile.querySelector('img');
    img.alt = topic === tileTopic(c.name, { showFaces: true }) ? `camera ${i + 1} with detected faces` : `camera ${i + 1}`;
    showStream(img, VIDEO(topic));
  });
}

// What each camera sees, drawn on the 3D dome as see-through fans that turn with it
const FAN_COLOURS = CAMERA_COLOURS.map(hexNumber);
function addFans() {
  if (!current) return;
  const old = current.dome.getObjectByName('fans');
  if (old) current.dome.remove(old);
  const g = new THREE.Group();
  g.name = 'fans';
  g.visible = $('showfov').checked;
  cams.forEach((c, i) => {
    // CircleGeometry draws in XY; laid flat it maps angle phi to (cos phi, 0, -sin phi).
    // Front is +Z and + yaw is to the right (-X), so a yaw of t sits at phi = -90 deg - t.
    const h = THREE.MathUtils.degToRad(Math.min(c.hfov, 359));
    const mid = -Math.PI / 2 - THREE.MathUtils.degToRad(c.yaw);
    const fan = new THREE.Mesh(new THREE.CircleGeometry(3.2, 48, mid - h / 2, h),
      new THREE.MeshBasicMaterial({ color: FAN_COLOURS[i % FAN_COLOURS.length], transparent: true, opacity: 0.18,
        side: THREE.DoubleSide, depthWrite: false }));
    fan.rotation.x = -Math.PI / 2;
    fan.position.y = 0.25;
    g.add(fan);
  });
  current.dome.add(g);
  needsRender = true;
}
$('showfov').addEventListener('change', () => {
  const f = current && current.dome.getObjectByName('fans');
  if (f) f.visible = $('showfov').checked;
  needsRender = true;
});
setInterval(() => {
  $('fps').textContent = fpsText(cams.map((c) => c.frames));
  // No camera_info nor picture for 3 s: unplugged or stuck (the camera node keeps trying to reopen it)
  for (const c of cams) {
    c.frames = 0;
    c.tile.classList.toggle('off', tileOffline(Math.max(c.lastInfo || 0, c.lastFrame || 0) || null, performance.now()));
  }
}, 1000);

function onFaces(c, m) {
  const d = m.detections;
  c.latest = d.length && c.width ? {
    t: performance.now(),
    count: d.length,
    score: d[0].results.length ? d[0].results[0].hypothesis.score : null,
    size: d[0].bbox.size_x / c.width,
    // degrees from the dome's front, + = right
    bearing: c.yaw + (d[0].bbox.center.position.x - c.width / 2) / (c.width / 2) * c.hfov / 2,
  } : null;
  // All cameras together: the biggest face is the one R2 follows
  const now = performance.now();
  const fresh = cams.map((k) => k.latest).filter((l) => l && now - l.t < 500);
  $('faces').textContent = fresh.reduce((n, l) => n + l.count, 0);
  if (!fresh.length) { $('score').textContent = '–'; $('facex').textContent = '–'; return; }
  const best = fresh.reduce((a, b) => (b.size > a.size ? b : a));
  $('score').textContent = best.score == null ? '–' : best.score.toFixed(2);
  $('facex').textContent = (best.bearing >= 0 ? 'right ' : 'left ') + Math.abs(best.bearing).toFixed(0) + '°';
}

function setTrack(on) {
  trackOn = on;
  refreshStreams();
  $('track').innerHTML = '<i class="fa-solid fa-crosshairs"></i>Track: ' + (on ? 'ON' : 'off');
  $('track').classList.toggle('on', on);
}
$('track').addEventListener('click', () => {
  if (megaConnected) {
    // With a Mega only the controller turns tracking on (PS + L2 on the dome Nav); we can only stop it
    if (trackOn) call('/r2/track_mode/disable', 'std_srvs/srv/Trigger', {});
    return;
  }
  const next = !trackOn;
  publish('/r2/track_mode', 'std_msgs/msg/Bool', { data: next }, { latch: true });
  setTrack(next);
});

// ---------- Mega: what is sent and what it answers ----------
let megaConnected = null;     // null = no bridge running (simulation)
let paused = false;
const MAX_LINES = 300;

function onConnected(m) {
  megaConnected = m.data;
  $('megastate').textContent = m.data ? 'connected' : 'not connected';
  $('track').title = m.data ? 'Turn on with PS + L2 on the dome Nav; here you can only stop it' : '';
}

function onTx(m) {
  if (m.data.startsWith('(not sent) ')) addLine(m.data.slice(11), 'unsent');
  else addLine(m.data, 'tx');
}

// Like tail -f: the newest line at the bottom, and the log follows it while you are at the bottom;
// scroll up to read and it stays where you are until you go back down.
function addLine(text, cls) {
  if (paused) return;
  const log = $('megalog');
  const follow = log.scrollHeight - log.scrollTop - log.clientHeight < 24;
  const last = log.lastElementChild;
  // 15 identical ROS:DOME: lines a second: group repeats on one line with a counter
  if (last && last.dataset.text === text && last.dataset.cls === cls) {
    const n = Number(last.dataset.n) + 1;
    last.dataset.n = n;
    last.querySelector('.n').textContent = '×' + n;
    last.querySelector('.t').textContent = clock();
  } else {
    const div = document.createElement('div');
    div.className = cls;
    div.dataset.text = text; div.dataset.cls = cls; div.dataset.n = 1;
    div.innerHTML = '<span class="t"></span><span class="x"></span><span class="n"></span>';
    div.querySelector('.t').textContent = clock();
    div.querySelector('.x').textContent = text;
    log.append(div);
    while (log.childElementCount > MAX_LINES) log.firstElementChild.remove();
  }
  if (follow) log.scrollTop = log.scrollHeight;
}

function clock() {
  const d = new Date();
  return d.toLocaleTimeString('en-GB') + '.' + String(d.getMilliseconds()).padStart(3, '0').slice(0, 1);
}

$('megapause').addEventListener('click', () => {
  paused = !paused;
  $('megapause').innerHTML = paused ? '<i class="fa-solid fa-play"></i>Resume' : '<i class="fa-solid fa-pause"></i>Pause';
  $('megapause').classList.toggle('on', paused);
});
$('megaclear').addEventListener('click', () => { $('megalog').textContent = ''; });

// ---------- dome speed and angle (estimated by the tracker node) ----------
let angleDeg = 0;
let simStopped = true;
function onSpeed(m) {
  const speed = m.data;
  // No bridge: show what it would send (protocol.dome_tick: repeat while turning, one stop, then quiet)
  if (megaConnected === null && (speed !== 0 || !simStopped)) {
    addLine(`ROS:DOME:${Math.max(-MAX_SPEED, Math.min(MAX_SPEED, speed))}`, 'sim');
  }
  simStopped = speed === 0;
  const pct = Math.max(-1, Math.min(1, speed / MAX_SPEED)) * 50;
  const fill = $('speedfill');
  fill.style.left = (pct < 0 ? 50 + pct : 50) + '%';
  fill.style.width = Math.abs(pct) + '%';
  $('speed').textContent = 'speed ' + speed;
}
$('zero').addEventListener('click', () => publish('/dome/angle_reset', 'std_msgs/msg/Empty', {}));

// ---------- 3D view ----------
const canvas = $('view3d');
// The 3D view is drawn only when something changed: the dome turning, the camera orbiting, the size, a model
let needsRender = true;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: renderSettings(undefined).antialias, alpha: true });
applyPixelRatio(renderer, () => { needsRender = true; });   // antialias is fixed at creation
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
camera.position.set(4.2, 4.6, 6.4);

scene.add(new THREE.HemisphereLight(0xdde8ff, 0x202530, 1.2));
const sun = new THREE.DirectionalLight(0xffffff, 2.2);
sun.position.set(4, 8, 6);
scene.add(sun);

// Chrome and metal parts need something to reflect
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;

let current = null;     // { root, dome } of the model on screen
function loadPref(key, fallback) { try { return localStorage.getItem('r2web.' + key) || fallback; } catch { return fallback; } }   // storage off (private mode): the default
function savePref(key, v) { try { localStorage.setItem('r2web.' + key, v); } catch { /* private window */ } }

for (const [key, m] of Object.entries(MODELS)) {
  const o = document.createElement('option');
  o.value = key; o.textContent = m.label;
  $('model').append(o);
}
async function showModel(key) {
  if (!MODELS[key]) key = 'simple';
  $('model').value = key;
  $('loading').style.display = 'flex';
  // ?split=0.76&pitch=-12&roll=3 try another dome cut while tuning a new model
  const tune = {};
  for (const [q, k] of [['split', 'domeFrom'], ['pitch', 'pitch'], ['roll', 'roll']]) {
    if (params.has(q)) tune[k] = Number(params.get(q));
  }
  try {
    const next = await loadModel(key, tune);
    if (current) scene.remove(current.root);
    current = next;
    scene.add(current.root);
    needsRender = true;
    $('credit').innerHTML = MODELS[key].credit ? 'Model: ' + MODELS[key].credit : '';
    addFans();
    savePref('model', key);
  } catch (e) {
    console.error('model', key, e);
    $('credit').textContent = 'Could not load ' + MODELS[key].label;
  }
  $('loading').style.display = 'none';
}
$('model').addEventListener('change', async () => { await showModel($('model').value); if (params.has('tune')) { fillTune(); decorate(); } });

// ?tune=1: - / + buttons to place the dome cut by eye (on the blue line at the bottom of the dome)
const CUT = ['split', 'pitch', 'roll'];
const tv = { split: 0.75, pitch: 0, roll: 0, turn: 90 };   // what the panel shows
let tuneTurn = null;
let history = [];          // earlier cut values, for Undo / Ctrl+Z
let recutTimer = null;

const cutValues = () => Object.fromEntries(CUT.map((k) => [k, tv[k]]));
function showTune() {
  for (const row of document.querySelectorAll('.trow')) {
    $('v-' + row.dataset.k).textContent = tv[row.dataset.k].toFixed(Number(row.dataset.dec));
  }
  $('t-out').textContent = `domeFrom: ${tv.split.toFixed(3)}, pitch: ${tv.pitch.toFixed(1)}, roll: ${tv.roll.toFixed(1)}`;
  tuneTurn = tv.turn;
  needsRender = true;
}
function setCut(vals) { Object.assign(tv, vals); showTune(); }
function modelCut() {
  const m = MODELS[$('model').value];
  return { split: m.domeFrom, pitch: m.pitch || 0, roll: m.roll || 0 };
}
function fillTune() {
  if (!MODELS[$('model').value].url) return;
  history = [];
  setCut(modelCut());
}
function undo() {
  if (!history.length) return;
  setCut(history.pop());
  recut();
}
function step(k, dir, dec) {
  if (CUT.includes(k)) history.push(cutValues());
  tv[k] = Number((tv[k] + dir).toFixed(dec + 1));
  if (k === 'turn') tv.turn = ((tv.turn + 540) % 360) - 180;
  showTune();
  if (CUT.includes(k)) { clearTimeout(recutTimer); recutTimer = setTimeout(recut, 80); }
}
if (params.has('tune')) {
  document.body.classList.add('tune');
  $('tune').style.display = 'flex';
  for (const row of document.querySelectorAll('.trow')) {
    const [minus, plus] = row.querySelectorAll('button');
    const s = Number(row.dataset.step), dec = Number(row.dataset.dec);
    for (const [btn, dir] of [[minus, -s], [plus, s]]) {
      // One step per click; held down, it keeps stepping
      let hold = null;
      const stop = () => { clearTimeout(hold); clearInterval(hold); hold = null; };
      btn.addEventListener('pointerdown', () => {
        step(row.dataset.k, dir, dec);
        hold = setTimeout(() => { hold = setInterval(() => step(row.dataset.k, dir, dec), 90); }, 400);
      });
      for (const ev of ['pointerup', 'pointerleave', 'pointercancel']) btn.addEventListener(ev, stop);
    }
  }
  $('t-undo').addEventListener('click', undo);
  $('t-reset').addEventListener('click', () => { history.push(cutValues()); setCut(modelCut()); recut(); });
  addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); }
  });
  $('t-plane').addEventListener('change', () => {
    const m = current && current.root.getObjectByName('cutMarker');
    if (m) m.visible = $('t-plane').checked;
    needsRender = true;
  });
  $('t-hide').addEventListener('change', () => { if (current) current.dome.visible = !$('t-hide').checked; needsRender = true; });
  showTune();
}
// The cut drawn on the model: a see-through magenta disc on the plane, with a bright rim
function cutMarker(cut) {
  const g = new THREE.Group();
  g.position.copy(cut.centre);
  g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), cut.normal);
  const disc = new THREE.Mesh(new THREE.CircleGeometry(1.7, 64),
    new THREE.MeshBasicMaterial({ color: 0xff2bd6, transparent: true, opacity: 0.35, side: THREE.DoubleSide, depthWrite: false }));
  disc.rotation.x = -Math.PI / 2;
  const rim = new THREE.Mesh(new THREE.TorusGeometry(1.7, 0.02, 8, 128),
    new THREE.MeshBasicMaterial({ color: 0xff2bd6 }));
  rim.rotation.x = -Math.PI / 2;
  g.add(disc, rim);
  g.name = 'cutMarker';
  return g;
}
function decorate() {
  if (!params.has('tune') || !current || !current.cut) return;
  const marker = cutMarker(current.cut);
  marker.visible = $('t-plane').checked;
  current.root.add(marker);
  current.dome.visible = !$('t-hide').checked;
}

async function recut() {
  const key = $('model').value;
  const next = await loadModel(key, {
    domeFrom: tv.split, pitch: tv.pitch, roll: tv.roll,
  });
  if (current) scene.remove(current.root);
  current = next;
  scene.add(current.root);
  needsRender = true;
  decorate();
  addFans();
}
showModel(params.get('model') || loadPref('model', 'vladimirov')).then(() => { if (params.has('tune')) { fillTune(); decorate(); } });

const floor = new THREE.Mesh(new THREE.CircleGeometry(3, 64),
  new THREE.MeshStandardMaterial({ color: 0x1b2230, roughness: 1 }));
floor.rotation.x = -Math.PI / 2;
scene.add(floor);
// Arrow on the floor: where the body faces (the dome angle is measured from it)
const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.18, 0.4, 3),
  new THREE.MeshBasicMaterial({ color: 0x3b82f6 }));
arrow.rotation.x = Math.PI / 2;
arrow.position.set(0, 0.01, 2.3);
scene.add(arrow);

const controls = new OrbitControls(camera, canvas);
controls.target.set(0, 2.2, 0);
controls.enablePan = false;
controls.minDistance = 4;
controls.maxDistance = 16;
// Calibration: look closely at the head
if (params.has('tune')) {
  camera.position.set(2.4, 3.9, 3.6);
  controls.target.set(0, 2.9, 0);
  controls.minDistance = 1.5;
}
controls.update();

function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * renderer.getPixelRatio())) {
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
}
controls.addEventListener('change', () => { needsRender = true; });
new ResizeObserver(() => { needsRender = true; }).observe(canvas);

// Size of each camera picture (c.box), kept by a ResizeObserver and the first load: placeAim runs
// only when this, the dome angle or the simulated flag changes
function measureBox(c) {
  const img = c.tile.querySelector('img');
  const ratio = img.naturalWidth && img.naturalHeight ? img.naturalWidth / img.naturalHeight : 4 / 3;
  c.box = { bw: img.clientWidth, bh: img.clientHeight, ratio };
  aimDirty = true;
}

// The picture is letterboxed inside its box (object-fit: contain): put the line on the picture itself
function placeAim() {
  for (const c of cams) {
    const aim = c.tile.querySelector('.aim');
    const frac = 0.5 + (angleDeg - c.yaw) / c.hfov;      // where the simulated dome looks, in this picture
    if (!domeSimulated || frac < 0 || frac > 1 || !c.box) { aim.style.display = 'none'; continue; }
    const { bw, bh, ratio } = c.box;
    const w = Math.min(bw, bh * ratio);
    aim.style.display = 'block';
    aim.style.left = ((bw - w) / 2 + frac * w) + 'px';
  }
}

let shown = 0;
let angleShown = null;
function frame() {
  // + = right. Ease towards the latest estimate: it arrives ~15 times a second
  const eased = easeDome(shown, angleDeg);
  if (eased.shown !== shown) needsRender = true;   // includes the last snap to the target
  shown = eased.shown;
  if (angleDeg !== angleShown) {
    angleShown = angleDeg;
    $('angle').textContent = `${angleDeg >= 0 ? '+' : ''}${angleDeg.toFixed(0)}°`;
    aimDirty = true;
  }
  // Where the simulated dome looks, on the (fixed) camera picture
  if (aimDirty) { aimDirty = false; placeAim(); }

  controls.update();
  if (needsRender) {
    needsRender = false;
    resize();
    // ?turn=90 holds the dome at that angle, to check where a new model is cut
    const turn = tuneTurn ?? (params.has('turn') ? Number(params.get('turn')) : null);
    if (current) current.dome.rotation.y = -THREE.MathUtils.degToRad(turn ?? shown);
    renderer.render(scene, camera);
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
connect(onRosOpen);

// ---------- the mode PS + L2 starts, and Stop (modepick.js is shared with Navigation; same socket) ----------
createModePick($('modepick'), { log: (t) => addLine(t, 'info') });

// Ctrl+S: this page keeps nothing to save (its settings apply at once); say so instead of the browser's dialog
onSaveKey(async () => ({ ok: null, text: 'Nothing to save on this page: its settings apply at once' }));
