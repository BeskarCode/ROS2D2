// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Camera setup: which cameras R2 uses, their number, size, direction and field of view.
// Saves cameras.yaml on the Pi through the web console's /api/cameras.
import { $ } from './dom.js';
import { getJson, postJson, poll } from './api.js';
import './statusbar.js';
import './remote.js';
import { call, connect, scope, setParam, subscribe } from './rosbridge.js';
import { stareView } from './comepreview.js';
import { gestureView } from './gestureview.js';
import { createSensorsTab } from './sensors.js';
import { createSystemTab } from './system.js';
import { createGoalsTab } from './goals.js';
import { createRunsTab } from './runs.js';
import { createImuTab } from './imu.js';
import { createModesTab } from './modes.js';
import { createMotionTab } from './tab_motion.js';
import { createSimTab } from './tab_sim.js';
import { createModePick } from './modepick.js';
import { setupRoute } from './viewlogic.js';
import { initAccordions, initFolds } from './sidefold.js';
import { fitPanel } from './fit.js';
import { initHowto } from './howto.js';
import { createMegaLog } from './megalog.js';
import { showStream, stopStream, syncStreams } from './mjpeg.js';
import { CAMERA_FPS, capFps } from './cammode.js';
import { onSaveKey, toast } from './savekey.js';
import { confirmDialog } from './dialog.js';
import { CONFIRM } from './confirms.js';
import { CAMERA_COLOURS, UI } from './palette.js';
import { createDirty, guardUnload } from './dirty.js';

const TRACKER = '/dome_tracker';

let rows = [];           // one per camera: { use, num, name, source, id, title, modes, mode, yaw, hfov, rotate, extra, running }
let running = [];        // camera names the tracker uses right now
let fileText = '';
let cameraFile = '';

// ---------- load ----------
// The camera list loads again on every rosbridge reconnect: it only speaks (status line,
// File text) while the cameras are the section on screen
const camStatus = (text, cls) => { if (section === 'cameras') status(text, cls); };
let cap = CAMERA_FPS;    // the fps this Pi runs the cameras at (its hardware profile)
async function load() {
  if (section === 'cameras') $('status').innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> loading…';
  const got = await getJson('api/cameras');
  const api = got.data;
  const sys = await getJson('api/system');
  cap = sys.data?.info?.hardware?.capabilities?.camera_fps ?? CAMERA_FPS;
  if (!api || got.error) return camStatus(got.error, 'bad');
  plugged = api.detected.map((d) => d.path).join('|');
  fileText = api.yaml;
  if (section === 'cameras') $('yaml').value = fileText;
  cameraFile = api.file + (api.saved ? '' : ' (the package default: saving creates ~/.config/ros2d2/cameras.yaml)');
  if (section === 'cameras') $('filename').textContent = cameraFile;
  const t = await call(`${TRACKER}/get_parameters`, 'rcl_interfaces/srv/GetParameters', { names: ['cameras'] });
  running = t && t.values[0] ? t.values[0].string_array_value || [] : [];
  // Pixelate as chosen on the console (remembered in this browser), also after a restart
  let pix = null;
  try { pix = localStorage.getItem('r2web.pixelate'); } catch { /* private window */ }
  if (pix !== null) for (const n of running) setParam(`/cameras/${n}/face_detector`, 'pixelate', pix === 'true');

  const configured = Object.entries(api.cameras);       // [name, params] in file order
  const used = new Set();
  rows = [];
  unsaved.clear('cameras');     // the list is rebuilt from the Pi: edits not saved are gone
  // Cameras plugged in: matched to the configured ones by their path
  for (const d of api.detected) {
    const match = configured.find(([, p]) => [d.path, d.id, d.device].includes(String(p.source)));
    if (match) used.add(match[0]);
    rows.push(makeRow(match, configured.indexOf(match), { source: d.id || d.path, id: d.id, title: d.name, modes: d.modes }));
  }
  // Configured but not found (unplugged, or a network camera like an ESP32)
  for (const entry of configured) {
    if (used.has(entry[0])) continue;
    const src = String(entry[1].source ?? '');
    const net = src.includes('://');
    rows.push(makeRow(entry, configured.indexOf(entry), { source: src, title: net ? 'Network camera' : 'Unplugged camera', modes: [], missing: !net }));
  }
  // Numbers: configured ones keep their order, new ones go after
  rows.forEach((r, i) => { r.num = r.num ?? 100 + i; });
  renumber();
  render();
  camStatus(api.saved ? 'Loaded the saved setup.' : 'Using the package default (auto). Save to keep your own.', api.saved ? '' : 'warn');
}

function makeRow(entry, order, found) {
  const [name, p] = entry || [null, {}];
  const w = p.width ?? 640, h = p.height ?? 480, fps = p.fps ?? cap;
  const extra = { ...p };
  for (const k of ['source', 'yaw_deg', 'hfov_deg', 'width', 'height', 'fps', 'rotate']) delete extra[k];
  return {
    use: !!entry, name, num: entry ? order : null,
    source: entry ? String(p.source) : found.source, id: found.id,
    title: found.title, modes: (found.modes || []).map((m) => capFps(m, cap)), mode: `${w}x${h}@${fps}`,
    yaw: Number(p.yaw_deg ?? 0), hfov: Number(p.hfov_deg ?? 60), rotate: Number(p.rotate ?? 0),
    extra, running: running.includes(name),
    missing: !!found.missing,
  };
}

function renumber() {
  // Used cameras first (by their number), then the others; numbers 1..n
  rows.sort((a, b) => (b.use - a.use) || (a.num - b.num));
  rows.forEach((r, i) => { r.num = i + 1; });
}

// ---------- render ----------
function render() {
  const box = $('cams');
  box.querySelectorAll('img').forEach(stopStream);   // close the old MJPEG connections
  box.textContent = '';
  for (const r of rows) {
    const el = document.createElement('div');
    el.className = 'cam' + (r.use ? '' : ' off');
    r.el = el;
    const modes = [...new Set([r.mode, ...r.modes])];
    const ci = rows.indexOf(r);      // makes the ids of this card's controls unique
    el.innerHTML = `
      <div class="pic"><img alt=""><div class="msg"></div><div class="num">${r.num}</div></div>
      <div class="stare" hidden title="Come here's call, rehearsed (the same stare it reacts to, nothing moves); in the Gestures mode, the gesture it sees"><div class="bar"><span></span></div><span class="txt"></span></div>
      <div class="body">
        <div class="row"><span><span class="title"></span><div class="path"></div></span>
          <label><input type="checkbox" class="use"> <i class="fa-solid fa-power-off"></i>use</label></div>
        <div class="row"><span class="lbl"><i class="fa-solid fa-hashtag"></i>number</span><div class="step"><button data-a="left" title="Show this camera earlier in the list"><i class="fa-solid fa-chevron-left"></i></button><b>${r.num}</b><button data-a="right" title="Show this camera later in the list"><i class="fa-solid fa-chevron-right"></i></button></div></div>
        <div class="row"><label for="cam${ci}-mode"><i class="fa-solid fa-expand"></i>size</label><select class="mode" id="cam${ci}-mode">${modes.map((m) => `<option>${m}</option>`).join('')}</select></div>
        <div class="row"><span class="lbl"><i class="fa-solid fa-rotate-right"></i>turn</span><div class="step"><button data-turn="-90" title="Turn the picture a quarter anticlockwise"><i class="fa-solid fa-rotate-left"></i></button><b class="rotate"></b><button data-turn="90" title="Turn the picture a quarter clockwise"><i class="fa-solid fa-rotate-right"></i></button></div></div>
        <div class="row"><label for="cam${ci}-yaw"><i class="fa-solid fa-compass"></i>points to</label><div class="slider"><input type="range" id="cam${ci}-yaw" class="yawr" min="-180" max="180" step="1"><b class="yaw"></b></div></div>
        <div class="row"><label for="cam${ci}-fov"><i class="fa-solid fa-eye"></i>field of view</label><div class="slider"><input type="range" id="cam${ci}-fov" class="hfovr" min="20" max="170" step="1"><b class="hfov"></b></div></div>
      </div>`;
    el.querySelector('.title').textContent = r.title + (r.name ? ` (${r.name})` : '');
    const badge = document.createElement('span');
    badge.className = 'badge ' + (r.missing ? 'offline' : 'online');
    // USB: plugged in; network: online (the same words as the rest of the console)
    const net = String(r.source).includes('://');
    badge.innerHTML = r.missing ? '<i class="fa-solid fa-plug-circle-xmark"></i> offline'
      : net ? '<i class="fa-solid fa-wifi"></i> online' : '<i class="fa-solid fa-plug-circle-check"></i> plugged in';
    el.querySelector('.title').after(badge);
    el.querySelector('.path').textContent = r.source;
    el.querySelector('.use').checked = r.use;
    el.querySelector('.mode').value = r.mode;
    showGeometry(r);
    const msg = el.querySelector('.msg');
    if (r.missing) {
      msg.textContent = 'Not plugged in. Plug it back in, or untick "use" and Save to remove it.';
    } else if (r.running) {
      // The face detector's picture (pixelated when that is on), as MJPEG from web_video_server
      const img = el.querySelector('img');
      img.onload = () => { msg.textContent = ''; };
      showStream(img, `http://${location.hostname}:8081/stream?topic=/cameras/${r.name}/faces/image` +
                      '&type=ros_compressed&qos_profile=sensor_data');
      msg.textContent = 'waiting for the picture…';
    } else {
      msg.textContent = r.use ? 'Not running yet: Save and restart to start it.' : 'Not used.';
    }
    el.querySelector('.use').addEventListener('change', (e) => { r.use = e.target.checked; renumber(); render(); changed(true); });
    el.querySelector('.mode').addEventListener('change', (e) => {
      r.mode = e.target.value; changed();
      if (r.running) {
        const [w, h, fps] = r.mode.split(/[x@]/).map(Number);
        const node = `/cameras/${r.name}/camera`;
        setParam(node, 'width', w, 'int').then(() => setParam(node, 'height', h, 'int')).then(() => setParam(node, 'fps', Math.round(fps), 'int'));
      }
    });
    el.querySelector('.rotate').textContent = `${r.rotate}°`;
    el.querySelectorAll('button[data-turn]').forEach((btn) => btn.addEventListener('click', () => {
      // Live: the camera node turns the picture, and the face finder its boxes (a camera that
      // finds the faces itself is told by it to turn what its finder searches too)
      r.rotate = (r.rotate + Number(btn.dataset.turn) + 360) % 360; changed();
      el.querySelector('.rotate').textContent = `${r.rotate}°`;
      if (r.running) for (const node of [`/cameras/${r.name}/camera`, `/cameras/${r.name}/face_detector`]) setParam(node, 'rotate', r.rotate);
    }));
    el.querySelectorAll('button[data-a]').forEach((b) => b.addEventListener('click', () => act(r, b.dataset.a)));
    el.querySelector('.yawr').value = r.yaw;
    el.querySelector('.hfovr').value = r.hfov;
    el.querySelector('.yawr').addEventListener('input', (e) => slide(r, 'yaw', Number(e.target.value)));
    el.querySelector('.hfovr').addEventListener('input', (e) => slide(r, 'hfov', Number(e.target.value)));
    box.append(el);
  }
}

function showGeometry(r) {
  r.el.querySelector('.yaw').textContent = `${r.yaw > 0 ? '+' : ''}${r.yaw}°`;
  r.el.querySelector('.hfov').textContent = `${r.hfov}°`;
  drawMap();
}

// Slider moved: show it, and tell the tracker straight away (at most ~10 times a second)
const sendTimers = {};
function slide(r, what, value) {
  r[what] = value;
  showGeometry(r);
  changed();
  if (!r.running) return;
  const key = r.name + what;
  clearTimeout(sendTimers[key]);
  sendTimers[key] = setTimeout(() => setParam(TRACKER, `${r.name}.${what === 'yaw' ? 'yaw_deg' : 'hfov_deg'}`, r[what], 'double'), 100);
}

// Top-down map: the dome, its front, and one fan per camera in use
const COLOURS = CAMERA_COLOURS;
function drawMap() {
  const svg = $('map');
  if (!svg) return;
  const used = rows.filter((r) => r.use);
  const R = 95;
  // degrees from the front (+ = right) -> point on the map (front = up)
  const at = (deg, rad) => [Math.sin(deg * Math.PI / 180) * rad, -Math.cos(deg * Math.PI / 180) * rad];
  let out = `<circle r="${R}" fill="none" stroke="${UI.line}" stroke-dasharray="3 4"/>`;
  used.forEach((r, i) => {
    const c = COLOURS[i % COLOURS.length];
    const h = Math.min(r.hfov, 359.9);
    const [x1, y1] = at(r.yaw - h / 2, R), [x2, y2] = at(r.yaw + h / 2, R), [tx, ty] = at(r.yaw, R * 0.62);
    out += `<path d="M0 0 L${x1} ${y1} A${R} ${R} 0 ${h > 180 ? 1 : 0} 1 ${x2} ${y2} Z" fill="${c}" fill-opacity=".22" stroke="${c}" stroke-width="1.5"/>`;
    out += `<circle cx="${tx}" cy="${ty}" r="11" fill="${UI.bg}" stroke="${c}" stroke-width="2"/>` +
           `<text x="${tx}" y="${ty + 4.5}" text-anchor="middle" font-size="13" font-weight="700" fill="${c}">${i + 1}</text>`;
  });
  out += `<circle r="26" fill="${UI.panel}" stroke="${UI.muted}" stroke-width="2"/>` +
         `<path d="M0 -40 L-7 -27 L7 -27 Z" fill="${UI.text}"/>` +
         `<text y="5" text-anchor="middle" font-size="10" fill="${UI.muted}">dome</text>`;
  svg.innerHTML = out;
  // Total view without counting overlaps twice (1 degree steps)
  let seen = 0;
  for (let d = -180; d < 180; d++) if (used.some((r) => Math.abs(((d - r.yaw + 540) % 360) - 180) <= r.hfov / 2)) seen++;
  $('cover').textContent = used.length ? `Together they see ${seen}° of 360°.` : 'No camera in use.';
}

function act(r, a) {
  if (a === 'left' || a === 'right') {
    const i = rows.indexOf(r), j = a === 'left' ? i - 1 : i + 1;
    if (j < 0 || j >= rows.length || !rows[j].use || !r.use) return;
    [rows[i].num, rows[j].num] = [rows[j].num, rows[i].num];
    renumber(); render(); changed(true);
    return;
  }
  if (a === 'yaw-') r.yaw -= 5; if (a === 'yaw+') r.yaw += 5;
  if (a === 'hfov-') r.hfov = Math.max(10, r.hfov - 1); if (a === 'hfov+') r.hfov = Math.min(170, r.hfov + 1);
  showGeometry(r);
  changed();
  // Live: the tracker uses the new direction straight away
  if (r.running) {
    if (a.startsWith('yaw')) setParam(TRACKER, `${r.name}.yaw_deg`, r.yaw, 'double');
    else setParam(TRACKER, `${r.name}.hfov_deg`, r.hfov, 'double');
  }
}

$('identify').addEventListener('click', () => {
  rows.forEach((r) => r.el.classList.add('identify'));
  setTimeout(() => rows.forEach((r) => r.el.classList.remove('identify')), 3000);
});

// ---------- save ----------
let needsRestart = false;
// The page's unsaved changes: one key per tab; the "Unsaved changes" chip and the leave-page warning follow it
const unsaved = createDirty((on) => { $('unsaved').hidden = !on; });
guardUnload(unsaved);
function changed(restart = false) {
  needsRestart = needsRestart || restart;
  unsaved.mark('cameras');
  status(needsRestart ? 'Changed: Save and restart to apply.' : 'Changed (already applied live): Save to keep it.', 'warn');
}

function toYaml() {
  const used = rows.filter((r) => r.use);
  let out = '# R2 cameras, saved from the web console camera setup. Hand edits are fine too:\n' +
            '# the setup page reads this same file. Numbers go left to right.\n';
  used.forEach((r, i) => {
    const [w, h, fps] = r.mode.split(/[x@]/).map(Number);
    out += `cam${i + 1}:\n  source: ${r.source}\n  yaw_deg: ${r.yaw}\n  hfov_deg: ${r.hfov}\n` +
           `  width: ${w}\n  height: ${h}\n  fps: ${Math.round(fps)}\n`;
    for (const [k, v] of Object.entries(r.extra || {})) out += `  ${k}: ${v}\n`;
    if (!('fourcc' in (r.extra || {})) && !r.source.includes('://')) out += '  fourcc: MJPG\n';
  });
  if (!used.length) out += 'auto:\n';
  return out;
}

// Which settings the File tab and the Save buttons work on
let section = 'cameras';
const sensorsTab = createSensorsTab({ status, onDirty: (on) => (on ? unsaved.mark('sensors') : unsaved.clear('sensors')) });
const systemTab = createSystemTab();
const runsTab = createRunsTab();
const goalsTab = createGoalsTab({ openRun: (id) => { showTab('runs'); runsTab.open(id); } });
const imuTab = createImuTab();
const modesTab = createModesTab({ status, onDirty: (on) => (on ? unsaved.mark('modes') : unsaved.clear('modes')) });
const motionTab = createMotionTab({ unsaved });
const simTab = createSimTab();
// System -> Mega log: the whole log, followed only while System is on screen
const megaLog = createMegaLog($('sys-megalog'), { pause: $('sys-megapause'), clear: $('sys-megaclear') });
const megaBus = scope('sysmega');
function megaFollow(on) {
  if (!on) { megaBus.unsubscribeAll(); return; }
  if (megaBus.count()) return;
  megaBus.subscribe('/mega/connected', 'std_msgs/msg/Bool', (m) => { $('sys-megastate').textContent = m.data ? 'connected' : 'not connected'; });
  megaBus.subscribe('/mega/tx', 'std_msgs/msg/String', (m) => {
    if (m.data.startsWith('(not sent) ')) megaLog.add(m.data.slice(11) + '   (not sent)', 'unsent');
    else megaLog.add(m.data, /^(S1|S3|MD):/.test(m.data) ? 'sound' : 'tx');
  });
  megaBus.subscribe('/mega/log', 'std_msgs/msg/String', (m) => megaLog.add(m.data, 'rx'));
}
// the mode PS + L2 on the foot controller starts, which one is on, and Stop (modepick.js)
createModePick($('modepick'), { log: (t) => status(t, '') });

async function save(restart) {
  if (restart && !(await confirmDialog(CONFIRM.restart))) return;     // cancel saves nothing
  const fromFile = !$('file').hidden;
  if (section === 'sensors') {
    const text = fromFile ? $('yaml').value : null;
    if (!(await sensorsTab.save(text))) return;
    if (fromFile) sensorsTab.load();
  } else if (section === 'modes') {
    const text = fromFile ? $('yaml').value : null;
    if (!(await modesTab.save(text))) return;
    if (fromFile) modesTab.load();
  } else {
    const text = fromFile ? $('yaml').value : toYaml();
    const saved = await postJson('api/cameras', { yaml: text });
    if (!saved.ok) return status(saved.error, 'bad');
    const res = saved.data;
    needsRestart = false;
    unsaved.clear('cameras');
    $('yaml').value = text;
    if (!restart) return status(`Saved in ${res.file}.`, 'ok');
  }
  if (!restart) return;
  const before = await serverStarted();
  busy(true);
  status('Saved. Restarting ROS2D2…', 'warn');
  const restarted = await postJson('api/restart', {});
  if (!restarted.ok) {
    status(`Saved, but not restarted: ${restarted.error}`, 'bad');
    toast(`Saved, but not restarted: ${restarted.error}`, 'bad', 5000);
    return busy(false);
  }
  waitForRestart(before);
}

async function serverStarted() {
  return (await getJson('api/cameras?detect=0')).data?.started ?? null;
}

// The page stays (it is cached): a spinner on top while ROS2D2 restarts, asking every second
// until the web server is a new one and ROS answers again, then the settings load afresh
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function waitForRestart(before) {
  const step = (text) => { $('restart-step').textContent = text; };
  $('restarting').hidden = false;
  const until = Date.now() + 120000;
  step('stopping…');
  for (;;) {
    if (Date.now() > until) return restartFailed();
    const now = await serverStarted();
    if (now !== null && now !== before) break;
    if (now === null) step('starting…');
    await wait(1000);
  }
  step('waiting for ROS…');
  while (!(await call(`${TRACKER}/get_parameters`, 'rcl_interfaces/srv/GetParameters', { names: ['cameras'] }))) {
    if (Date.now() > until) return restartFailed();
    await wait(1000);
  }
  $('restarting').hidden = true;
  busy(false);
  await load();
  sensorsTab.load();
  modesTab.load();
  status('Restarted.', 'ok');
}

function restartFailed() {
  $('restarting').hidden = true;
  busy(false);
  status('ROS2D2 did not come back in 2 minutes: look at it on the Pi (journalctl -u r2d2).', 'bad');
}

// Tabs: Sensors (and the IMU), Cameras and dome, Motion, Modes and controllers, System, Advanced (File:
// the text of whichever of Cameras, Sensors and Modes was open last; and the Simulator). Each name below
// is one panel; a tab with two holds two of them (viewlogic.js: setup.html#sensors/imu ...).
let current = 'cameras';   // the panel on screen (Ctrl+S saves it)
const TAB_IDS = [['tab-sensors', 'sensors'], ['tab-form', 'cameras'], ['tab-motion', 'motion'], ['tab-modes', 'modes'], ['tab-system', 'system'], ['tab-runs', 'runs'], ['tab-goals', 'goals'], ['tab-advanced', 'file']];
const TAB_OF = { sensors: 'tab-sensors', imu: 'tab-sensors', cameras: 'tab-form', dome: 'tab-form', motion: 'tab-motion', modes: 'tab-modes', system: 'tab-system', runs: 'tab-runs', goals: 'tab-goals', file: 'tab-advanced', sim: 'tab-advanced' };
const HASH_OF = { sensors: 'sensors', imu: 'sensors/imu', cameras: 'cameras', dome: 'cameras/dome', motion: 'motion', modes: 'modes', system: 'system', runs: 'runs', goals: 'goals', file: 'advanced/file', sim: 'advanced/sim' };
const PANEL_OF = { cameras: 'form' };
let dome = null;           // domecard.js, loaded the first time the Dome is opened
function showTab(name, sub = null) {
  current = name;
  // the address says the tab: a reload, a shared link or Back opens this same one
  if (location.hash !== `#${HASH_OF[name]}`) history.replaceState(null, '', `#${HASH_OF[name]}`);
  if (['cameras', 'sensors', 'modes'].includes(name)) section = name;
  for (const n of Object.keys(TAB_OF)) $(PANEL_OF[n] || n).hidden = n !== name;
  syncStreams();               // the camera cards' pictures only while their tab is open
  $('save').hidden = !['cameras', 'sensors', 'modes', 'file'].includes(name);
  $('restart').hidden = name !== 'cameras';
  $('status').hidden = $('save').hidden;
  for (const [tab] of TAB_IDS) {
    const on = tab === TAB_OF[name], btn = $(tab);
    btn.classList.toggle('on', on);
    btn.setAttribute('aria-selected', String(on));
    btn.tabIndex = on ? 0 : -1;       // one stop in the Tab order; the arrows move between tabs
  }
  document.querySelectorAll('.subtabs button').forEach((b) => b.classList.toggle('on', b.dataset.go === name));
  // the Manual button opens the part of the manual about this tab
  if (name === 'sensors') sensorsTab.show(); else sensorsTab.hide();
  if (name === 'modes') modesTab.show(); else modesTab.hide();
  if (name === 'system') { systemTab.show(); megaFollow(true); } else { systemTab.hide(); megaFollow(false); }
  if (name === 'imu') imuTab.show(); else imuTab.hide();
  if (name === 'runs') runsTab.show(); else runsTab.hide();
  if (name === 'goals') goalsTab.show(); else goalsTab.hide();
  if (name === 'motion') motionTab.show(sub); else motionTab.hide();
  if (name === 'sim') simTab.show(); else simTab.hide();
  if (name === 'dome') {
    if (dome) dome.show(); else import('./domecard.js').then((m) => { dome = m; if (current === 'dome') m.show(); else m.hide(); });
  } else if (dome) dome.hide();
  if (name !== 'file') return;
  if (section === 'sensors') {
    $('yaml').value = sensorsTab.fileText();
    $('filename').textContent = sensorsTab.fileName();
  } else if (section === 'modes') {
    $('yaml').value = modesTab.fileText();
    $('filename').textContent = modesTab.fileName();
  } else {
    $('yaml').value = needsRestart || $('status').classList.contains('warn') ? toYaml() : fileText;
    $('filename').textContent = cameraFile;
  }
}

// Save: the status line below, and the same floating message as Ctrl+S
$('save').addEventListener('click', async () => {
  $('status').textContent = '';
  await save(false);
  const text = $('status').textContent, cls = $('status').classList;
  if (text) toast(text, cls.contains('bad') ? 'bad' : cls.contains('warn') ? 'warn' : 'ok', cls.contains('bad') ? 5000 : 2500);
});
// Ctrl+S: what Save would do, and the status line it leaves, in a message seen from anywhere
onSaveKey(async () => {
  if (current === 'motion') return motionTab.save();
  if (current === 'dome' || current === 'sim') return { ok: null, text: 'Nothing to save here: these apply at once' };
  if (current === 'goals') return { ok: null, text: 'Nothing to save here: the Pi keeps the trophies by itself' };
  if (current === 'runs') return { ok: null, text: 'Nothing to save here: runs are recorded by themselves' };
  if (current === 'system') return { ok: null, text: 'Nothing to save here: the board settings save as you change them' };
  if (current === 'imu') return { ok: null, text: 'Nothing to save here: the IMU settings save as you change them' };
  if ($('save').disabled) return { ok: false, text: 'Cannot save now (an automatic mode or a restart is running)' };
  $('status').textContent = '';
  await save(false);
  const text = $('status').textContent;
  const ok = $('status').classList.contains('ok') || (!!text && !$('status').classList.contains('bad') && !$('status').classList.contains('warn'));
  return { ok, text: text || (ok ? 'Saved' : 'Not saved') };
});
$('restart').addEventListener('click', () => save(true));
for (const [tab, name] of TAB_IDS) $(tab).addEventListener('click', () => showTab(name));
document.querySelectorAll('.subtabs button').forEach((b) => b.addEventListener('click', () => showTab(b.dataset.go)));
// Left/Right (and Home/End) move between the tabs, as in any tab list
$('tab-sensors').parentElement.addEventListener('keydown', (e) => {
  const at = TAB_IDS.findIndex(([tab]) => tab === TAB_OF[current]);
  const to = { ArrowRight: (at + 1) % TAB_IDS.length, ArrowLeft: (at + TAB_IDS.length - 1) % TAB_IDS.length, Home: 0, End: TAB_IDS.length - 1 }[e.key];
  if (to === undefined) return;
  e.preventDefault();
  showTab(TAB_IDS[to][1]);
  $(TAB_IDS[to][0]).focus();
});
$('yaml').addEventListener('input', () => (section === 'cameras' ? changed(true) : (unsaved.mark(section), status('Changed: Save to keep it.', 'warn'))));
sensorsTab.onError(() => { section = 'sensors'; showTab('file'); });
modesTab.onError(() => { if (section === 'modes') showTab('file'); });

// While ROS2D2 restarts: spinning icon on the button, nothing else to press
function busy(on) {
  $('restart').disabled = on;
  $('save').disabled = on;
  $('restart').innerHTML = on ? '<i class="fa-solid fa-spinner fa-spin"></i>Restarting…'
                              : '<i class="fa-solid fa-power-off"></i>Save and restart';
}

function status(text, cls = '') { $('status').textContent = text; $('status').className = 'status ' + cls; }

// Cameras plugged in or out while the page is open: reload the list (unless there are
// unsaved changes, which a reload would throw away)
// (only while the Cameras tab or its File is on screen)
let plugged = null;     // null until the first load has told which are plugged in
poll(async () => {
  if (section !== 'cameras' || (current !== 'cameras' && current !== 'file')) return;
  const api = (await getJson('api/cameras')).data;
  if (!api || !api.detected) return;      // restarting: ask again at the next tick
  const now = api.detected.map((d) => d.path).join('|');
  if (plugged === null || now === plugged) return;   // null: the first load does the work
  if (unsaved.keys().includes('cameras')) {
    status('A camera was plugged in or out. Save (or reload the page) to see it.', 'warn');
    plugged = now;
    return;
  }
  load();
}, 3000);

connect(load);
sensorsTab.load();   // from the web server: works without rosbridge
modesTab.load();
// setup.html#<tab>[/<section>] opens it (the header's icons link here; old addresses like #imu or #file too)
function panelOf(hash) {
  const { tab, section: sec } = setupRoute(hash);
  if (tab === 'sensors') {
    if (sec && sec !== 'imu') sensorsTab.select(sec);      // setup.html#sensors/tof_floor: that sensor's card
    return [sec === 'imu' ? 'imu' : 'sensors'];
  }
  if (tab === 'cameras') return [sec === 'dome' ? 'dome' : 'cameras'];
  if (tab === 'advanced') return [sec === 'sim' ? 'sim' : 'file'];
  return [tab, sec];
}
const tabFromHash = () => { const [n, sub] = panelOf(location.hash); if (n !== current || sub) showTab(n, sub); };
showTab(panelOf(location.hash)[0], panelOf(location.hash)[1]);
addEventListener('hashchange', tabFromHash);

// ---------- Come here's stare, rehearsed (/come/preview): under the picture of the camera it uses ----------
// r2_nav's follow node runs the very same stare logic, driving nothing, only while this is subscribed
// and Come here is not driving: is a stare seen, and how far along (2026-12-07)
// While the Gestures mode is on (/gestures/state) the same line says which gesture it sees instead
let stareAt = 0, gestAt = 0, gest = null;
function showStare(r, s) {
  const box = r.el && r.el.querySelector('.stare');
  if (!box) return;
  const g = gest && r.name === gest.camera && Date.now() - gestAt < 2000 ? gestureView(gest) : null;
  const v = r.running ? g || stareView(s) : null;
  box.hidden = !v;
  if (!v) return;
  box.className = `stare ${v.cls}`;
  box.querySelector('.txt').textContent = v.text;
  box.querySelector('.bar span').style.width = `${v.pct}%`;
}
subscribe('/come/preview', 'std_msgs/msg/String', (m) => {
  let s;
  try { s = JSON.parse(m.data); } catch { return; }   // a frame that is not JSON is not ours: ignored
  stareAt = Date.now();
  for (const r of rows) showStare(r, r.name === s.camera ? s : null);
}, 200);
subscribe('/gestures/state', 'std_msgs/msg/String', (m) => {
  try { gest = JSON.parse(m.data); } catch { return; }   // a frame that is not JSON is not ours: ignored
  gestAt = Date.now();
  for (const r of rows) showStare(r, null);
}, 200);
setInterval(() => {
  if (Date.now() - stareAt > 2000 && Date.now() - gestAt > 2000) for (const r of rows) showStare(r, null);
}, 1000);
initFolds();
initAccordions();
for (const p of document.querySelectorAll('#s-side, #s-inspect, #modes .mlayout > *, #system .syscols > *')) fitPanel(p);
fitPanel($('motion'), () => [...document.querySelectorAll('#motion .cfgside > .cfgcard:not([hidden])')]);
initHowto();
