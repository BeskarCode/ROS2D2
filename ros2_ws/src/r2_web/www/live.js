// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Live (index.html): watch R2 while the modes act. What R2 sees (2D, 3D or both), what it does and why,
// its motion, the cameras with faces and gestures, the dome's angle, and the warnings with the Mega's
// log. Watching only: this page sends nothing but STOP (the header) and the Pico's telemetry request
// (the header's load bars). Everything that commands R2 is in Setup or on the controllers.
// (design 2026-12-19 section 7.3; built from the Console and Navigation pages, 2026-12-20)
import { $ } from './dom.js';
import { getJson, poll } from './api.js';
import { onItems } from './statusbar.js';
import './remote.js';
import { connect, scope } from './rosbridge.js';
import { MODELS } from './models.js';
import { createNavMap } from './navmap.js';
import { createNavView3d } from './navview3d.js';
import { P, comeNow, exploreNow, frameState, freeNow, interpolatedPose, loadFiles, onNav, poseText, start, stoppedByNow, wanderNow } from './navdata.js';
import { createReadings } from './navreadings.js';
import { comeLabel, exploreLabel, headLabel } from './wanderview.js';
import { lateNotice, piClock } from './piclock.js';
import { formatCm } from './units.js';
import { Alerts, GESTURE_ICON, Tally, motionLine, runNow, stoppedText, tunedNow, whyLine } from './livelogic.js';
import { createMegaLog } from './megalog.js';
import { INFO_THROTTLE_MS, fpsText, tileOffline, tileTopic } from './camtile.js';
import { showStream, stopStream, streamUrl } from './mjpeg.js';
import { GESTURES, gestureView } from './gestureview.js';
import { MODE_LABELS } from './modesform.js';
import { onSaveKey, toast } from './savekey.js';
import { initLichtblick } from './lichtblick.js';

/** What this page publishes on its own (the header adds STOP and /pico/telemetry_request): nothing. */
export const LIVE_PUBLISHES = [];

const params = new URLSearchParams(location.search);
const VIDEO = (topic) => streamUrl(topic, { host: location.hostname || 'localhost', port: params.get('video') || 8081 });
const pref = (k, d) => { try { return localStorage.getItem('r2web.' + k) ?? d; } catch { return d; } };
const keep = (k, v) => { try { localStorage.setItem('r2web.' + k, v); } catch { /* private window */ } };
const bus = scope('live');
const camScope = scope('livecams');   // the cameras' topics: let go when the cameras are hidden
const alerts = new Alerts();

// ---------- what R2 sees: 2D, 3D or both (remembered in this browser) ----------
const map = createNavMap($('map'), { onGoal() {}, onMove() {}, onSelect() {}, onRemove() {} });   // watching only
let view3d = null;
function show3d(on) {
  if (on && !view3d) {
    view3d = createNavView3d($('view3d'));
    view3d.opts.follow = $('follow').checked;
    view3d.opts.room = $('room3d').checked;
    view3d.setModel($('model3d').value).catch(() => {});
  }
}
function setView(v) {
  if (!['2d', '3d', 'both'].includes(v)) v = 'both';
  keep('liveview', v);
  document.querySelectorAll('#viewsel button').forEach((b) => b.classList.toggle('on', b.dataset.v === v));
  $('sees').className = `sees v-${v}`;
  show3d(v !== '2d');
  map.redraw();
  if (view3d) view3d.redraw();
}
document.querySelectorAll('#viewsel button').forEach((b) => b.addEventListener('click', () => setView(b.dataset.v)));
initLichtblick({ group: $('lblick'), open: $('lbopen'), help: $('lbhelp') });
$('model3d').innerHTML = Object.entries(MODELS).map(([k, m]) => `<option value="${k}">${m.label}</option>`).join('');
$('model3d').value = MODELS[pref('model', 'vladimirov')] ? pref('model', 'vladimirov') : 'simple';
$('model3d').onchange = () => { keep('model', $('model3d').value); if (view3d) view3d.setModel($('model3d').value).catch(() => {}); };
$('follow').onchange = () => { if (view3d) { view3d.opts.follow = $('follow').checked; view3d.redraw(); } };
$('room3d').onchange = () => { if (view3d) { view3d.opts.room = $('room3d').checked; view3d.redraw(); } };
for (const id of ['rays', 'trail', 'maplayer']) $(id).addEventListener('change', () => map.redraw());
map.opts.pan = true;
map.opts.onHand = () => { $('follow2d').checked = false; keep('follow2d', 'false'); };
$('centre2d').onclick = () => map.centre();
$('follow2d').checked = pref('follow2d', 'false') === 'true';
map.opts.follow = $('follow2d').checked;
$('follow2d').onchange = () => { map.opts.follow = $('follow2d').checked; keep('follow2d', String($('follow2d').checked)); map.redraw(); };
setView(pref('liveview', 'both'));

// only the map, on the whole screen; the canvas takes the shape of its place (a phone is not 3:2)
function mapSize() {
  const cv = $('map'), r = cv.parentElement.getBoundingClientRect(), only = document.body.classList.contains('maponly');
  const k = only && r.width && r.height ? 600 / Math.min(r.width, r.height) : 0;
  const [w, h] = k ? [Math.round(r.width * k), Math.round(r.height * k)] : [900, 600];
  if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; map.redraw(); }
}
function mapOnly(on) {
  document.body.classList.toggle('maponly', on);
  $('maponly').setAttribute('aria-pressed', String(on));
  $('maponly').querySelector('i').className = `fa-solid ${on ? 'fa-compress' : 'fa-expand'}`;
  keep('maponly', String(on));
  mapSize();
}
$('maponly').onclick = () => mapOnly(!document.body.classList.contains('maponly'));
new ResizeObserver(mapSize).observe($('map').parentElement);
mapOnly(pref('maponly', 'false') === 'true');

(function frame() {
  if (!document.hidden) {
    const st = frameState({ showRays: $('rays').checked, showTrail: $('trail').checked, showMap: $('maplayer').checked });
    if (!$('sees').classList.contains('v-3d')) map.draw(st);
    if (view3d && !$('sees').classList.contains('v-2d')) view3d.draw(st);
  }
  requestAnimationFrame(frame);
})();

// ---------- what it does and why ----------
const readings = createReadings($('readings'));
const isGo = (s) => s && s.state && s.state !== 'idle';
function doing() {
  const st = P.state, pose = interpolatedPose() || P.pose;
  const now = performance.now();
  const current = P.stateAt && now - P.stateAt < 1000;
  const w = whyLine(current ? st : null, pose.th, freeNow());
  $('why').textContent = w.text;
  $('why').className = `big ${current ? ({ stop: 'bad', 'gave up': 'bad', 'no odom': 'bad', 'sensor lost': 'bad', 'no data': 'bad', waiting: 'warn', avoiding: 'warn', searching: 'warn', turning: 'warn', reversing: 'warn' }[st.state] || (isGo(st) ? 'ok' : '')) : ''}`;
  $('detail').textContent = w.detail;
  $('stoppedby').textContent = stoppedText(stoppedByNow());
  $('motion').textContent = current ? motionLine(st.v, P.seenV, st.w) : '';
  const head = wanderNow(), come = comeNow();
  $('modeline').textContent = [mode === 'explore' ? exploreLabel(exploreNow()) : '',
    come ? `Come here: ${comeLabel(come)}` : '',
    head ? `${headLabel(head)}${head.home_dist != null && head.radius ? ` · ${formatCm(head.home_dist)} of ${formatCm(head.radius)} from the start` : ''}` : ''].filter(Boolean).join(' · ');
  const notice = st.stamp != null ? lateNotice(current ? P.stateDelay : piClock.age(st.stamp)) : null;
  $('late').hidden = !notice;
  $('late').textContent = notice || '';
  const oa = (st.sources || {}).odom;
  $('odomline').textContent = `${oa == null ? 'odom: none' : `odom ${oa.toFixed(2)} s`} · tries ${st.tries ?? 0} · lidar ${P.scan.length} points`;
  $('hz').textContent = `${P.stateTimes.filter((t) => now - t < 2000).length / 2} Hz`;
  if ($('advanced').open) readings.update();
}
onNav((kind) => {
  const top = alerts.list()[0];
  if (kind === 'files' || kind === 'sensors') readings.build();
  if (kind === 'odom') $('pose').textContent = poseText();
  if (kind === 'state') { alerts.fromNavState(P.prevState, P.state, Date.now()); if (alerts.list()[0] !== top) showAlerts(); }
});
// what R2 moves with: the calibration in use and the saved settings, each a link to where it is changed
async function showTuned() {
  const [drive, saved] = await Promise.all([getJson('api/drive'), getJson('api/saved')]);
  const t = tunedNow(drive.ok ? drive.data : null, saved.ok ? saved.data : null);
  $('tuned').hidden = !t;
  if (!t) return;
  $('tunedfloor').textContent = t.floor;
  $('tunedsaved').textContent = t.saved;
}
poll(showTuned, 30000);        // another screen may apply one meanwhile
setInterval(doing, 250);       // also when messages stop coming: what is shown turns "not current"

// ---------- cameras (api/cameras: the configured ones), faces, gestures ----------
let cams = [], trackOn = false, mode = '', gest = null, gestAt = 0, camsOn = pref('livecams', 'on') !== 'off';
const faces = [];     // the last faces seen, newest first: { t, cam, count, bearing }
async function loadCams() {
  const api = (await getJson('api/cameras')).data;
  if (!api || !api.cameras) return;
  const list = Object.entries(api.cameras).map(([name, p]) => ({ name, yaw: Number(p.yaw_deg ?? 0), hfov: Number(p.hfov_deg ?? 60) }))
    .sort((a, b) => a.yaw - b.yaw);
  if (JSON.stringify(list.map((c) => c.name)) === JSON.stringify(cams.map((c) => c.name))) return;
  for (const c of cams) stopStream(c.tile.querySelector('img'));
  cams = list.map((c) => ({ ...c, frames: 0, width: null, topic: null }));
  const box = $('cams');
  box.textContent = '';
  if (!cams.length) box.innerHTML = '<div class="camtile"><div class="nocam">no camera: see Setup → Cameras</div></div>';
  cams.forEach((c, i) => {
    c.tile = document.createElement('div');
    c.tile.className = 'camtile';
    c.tile.title = `${c.name}: ${c.yaw >= 0 ? '+' : ''}${c.yaw}°, ${c.hfov}° wide`;
    c.tile.innerHTML = '<img alt=""><div class="offline">OFFLINE</div><div class="num"></div><div class="gest" hidden><div class="bar"><span></span></div><span class="txt"></span></div>';
    c.tile.querySelector('.num').textContent = i + 1;
    box.append(c.tile);
  });
  showCams();
}
// pictures and faces only while the cameras are shown (folded: no stream, no topic: the Pi saves both)
function showCams() {
  $('camfold').innerHTML = camsOn ? '<i class="fa-solid fa-eye-slash"></i>Hide' : '<i class="fa-solid fa-eye"></i>Show';
  $('cams').hidden = !camsOn;
  camScope.unsubscribeAll();
  for (const c of cams) {
    if (camsOn) camTopicsIn(c); else { stopStream(c.tile.querySelector('img')); c.topic = null; }
  }
  refreshStreams();
}
function camTopicsIn(c) {
  c.onFaces = (m) => { c.frames++; c.lastFrame = performance.now(); onFaces(c, m); };
  c.onInfo = (m) => { c.width = m.width; c.lastInfo = performance.now(); };
  camScope.subscribe(`/cameras/${c.name}/faces`, 'vision_msgs/msg/Detection2DArray', c.onFaces);
  camScope.subscribe(`/cameras/${c.name}/camera_info`, 'sensor_msgs/msg/CameraInfo', c.onInfo, INFO_THROTTLE_MS);
}
$('camfold').addEventListener('click', () => { camsOn = !camsOn; keep('livecams', camsOn ? 'on' : 'off'); showCams(); });
// the plain picture unless something uses the faces (the rule of camtile.tileTopic); Pixelate and Show
// faces are set in Setup -> Cameras and dome, remembered in this browser
function refreshStreams() {
  if (!camsOn) return;
  const opts = { trackOn, mode, pixelate: pref('pixelate', 'false') === 'true', showFaces: pref('showfaces', 'false') === 'true' };
  cams.forEach((c, i) => {
    const topic = tileTopic(c.name, opts);
    if (topic === c.topic) return;
    c.topic = topic;
    const img = c.tile.querySelector('img');
    img.alt = topic === tileTopic(c.name, { showFaces: true }) ? `camera ${i + 1} with detected faces` : `camera ${i + 1}`;
    showStream(img, VIDEO(topic));
  });
}
addEventListener('storage', (e) => { if (e.key === 'r2web.pixelate' || e.key === 'r2web.showfaces') refreshStreams(); });
function onFaces(c, m) {
  const d = m.detections;
  if (!d.length || !c.width) return;
  const bearing = c.yaw + (d[0].bbox.center.position.x - c.width / 2) / (c.width / 2) * c.hfov / 2;
  const score = d[0].results.length ? d[0].results[0].hypothesis.score : null;
  const last = faces[0], now = Date.now();
  if (last && last.cam === c.name && now - last.t < 1000) Object.assign(last, { t: now, count: d.length, bearing, score });
  else { faces.unshift({ t: now, cam: c.name, count: d.length, bearing, score }); faces.length = Math.min(faces.length, 8); pop('faces'); }
}
// faces in view and every gesture seen, beside the dome dial: the count, the last one ringed, a new one pops
const tally = new Tally(GESTURES);
function buildTally() {
  const chip = (key, icon, digit, title) => `<span class="tg" data-k="${key}" title="${title}"><i class="fa-solid ${icon}"></i>` +
    `${digit ? `<span class="d">${digit}</span>` : ''}<b>0</b></span>`;
  $('tally').innerHTML = chip('faces', 'fa-face-smile', '', 'faces in view now') +
    GESTURES.map((g) => chip(g, GESTURE_ICON[g][0], GESTURE_ICON[g][1], `gesture ${g}`)).join('');
}
function pop(key) {
  const el = $('tally').querySelector(`[data-k="${key}"]`);
  if (!el) return;
  el.classList.remove('pop'); void el.offsetWidth; el.classList.add('pop');     // restart the animation
}
function showTally(now) {
  const n = faces.length && now - faces[0].t < 1000 ? faces[0].count : 0;
  const f = $('tally').querySelector('[data-k="faces"]');
  f.querySelector('b').textContent = n;
  f.classList.toggle('seen', n > 0);
  for (const g of GESTURES) {
    const el = $('tally').querySelector(`[data-k="${g}"]`);
    const c = tally.counts[g];
    el.querySelector('b').textContent = c;
    el.classList.toggle('seen', c > 0);
    el.classList.toggle('last', tally.last === g);
    el.title = `gesture ${g}: seen ${c} time${c === 1 ? '' : 's'}` +
      (tally.last === g ? ` · the last one, at ${new Date(tally.lastAt).toLocaleTimeString('en-GB')}` : '');
  }
}
buildTally();
function showGesture() {
  const g = mode === 'gestures' && gest && Date.now() - gestAt < 2000 ? gestureView(gest) : null;
  for (const c of cams) {
    const box = c.tile.querySelector('.gest');
    const v = g && c.name === gest.camera ? g : null;
    box.hidden = !v;
    if (!v) continue;
    box.className = `gest ${v.cls}`;
    box.querySelector('.txt').textContent = v.text;
    box.querySelector('.bar span').style.width = `${v.pct}%`;
  }
}
setInterval(() => {
  $('fps').textContent = camsOn ? fpsText(cams.map((c) => c.frames)) : 'hidden';
  for (const c of cams) {
    c.frames = 0;
    c.tile.classList.toggle('off', camsOn && tileOffline(Math.max(c.lastInfo || 0, c.lastFrame || 0) || null, performance.now()));
  }
  showGesture();
  const now = Date.now();
  $('lastfaces').innerHTML = faces.length ? faces.map((f) => `<div><span class="t">${new Date(f.t).toLocaleTimeString('en-GB')}</span> ${f.count} face${f.count > 1 ? 's' : ''} · ${f.cam} · ${f.bearing >= 0 ? 'right' : 'left'} ${Math.abs(f.bearing).toFixed(0)}°${f.score == null ? '' : ` · score ${f.score.toFixed(2)}`}</div>`).join('')
    : '<div class="none">none yet</div>';
  $('facesnow').textContent = faces.length && now - faces[0].t < 1000 ? `${faces[0].count} now` : '';
  showTally(now);
}, 1000);
loadCams();
poll(loadCams, 10000);         // a camera added in Setup shows here too

// ---------- the dome: its estimated angle and speed, as a dial ----------
let domeDeg = 0, domeSpeed = 0;
function showDome() {
  $('domeneedle').setAttribute('transform', `rotate(${domeDeg})`);
  $('domeang').textContent = `${domeDeg >= 0 ? '+' : ''}${domeDeg.toFixed(0)}°`;
  $('domespeed').textContent = domeSpeed ? `turning ${domeSpeed > 0 ? 'right' : 'left'} · speed ${Math.abs(domeSpeed)}` : 'still';
  $('domefaces').textContent = trackOn ? 'face tracking on' : '';
}

// ---------- the bottom panel: Warnings | Mega log, one at a time (remembered in this browser) ----------
function showBottom(which) {
  for (const b of document.querySelectorAll('#bp-tabs button')) {
    const on = b.dataset.bp === which;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', String(on));
  }
  $('bp-alerts').hidden = which !== 'alerts';
  $('bp-mega').hidden = which !== 'mega';
  keep('livebottom', which);
}
document.querySelectorAll('#bp-tabs button').forEach((b) => b.addEventListener('click', () => showBottom(b.dataset.bp)));
showBottom(pref('livebottom', 'alerts') === 'mega' ? 'mega' : 'alerts');

// ---------- warnings, and the Mega's log ----------
function showAlerts() {
  const list = alerts.list();
  $('alertn').textContent = list.length ? `${list.length}` : 'none';
  $('alertn').classList.toggle('bad', list.some((a) => a.level === 'bad'));
  $('alerts').innerHTML = list.length ? list.slice(0, 12).map((a) => `<div class="al ${a.level}"><span class="t">${new Date(a.t).toLocaleTimeString('en-GB')}</span><span class="x"></span></div>`).join('')
    : '<div class="none">Nothing to report.</div>';
  $('alerts').querySelectorAll('.x').forEach((el, i) => { el.textContent = list[i].text; });   // text goes in as text
}
showAlerts();
let prevItems = null;
onItems((items, now) => { alerts.fromItems(prevItems, items, now); if (prevItems && alerts.list()[0]?.t === now) showAlerts(); prevItems = items; });
const mlog = createMegaLog($('megalog'), { pause: $('megapause'), clear: $('megaclear') });

// ---------- the topics: the navigator's (navdata.js) and this page's own ----------
start();
bus.subscribe('/r2/track_mode', 'std_msgs/msg/Bool', (m) => { trackOn = m.data; refreshStreams(); showDome(); });
bus.subscribe('/r2/mode', 'std_msgs/msg/String', (m) => {
  if (mode && !m.data) toast('Run saved — Setup → Runs', 'ok', 4000);   // run_recorder kept it (~/r2_runs/)
  mode = m.data || ''; $('modename').textContent = mode ? MODE_LABELS[mode] || mode : 'no mode'; refreshStreams(); });
bus.subscribe('/r2/run', 'std_msgs/msg/String', (m) => {
  let run;
  try { run = runNow(JSON.parse(m.data)); } catch { return; /* not ours */ }
  const box = $('runnow');
  box.hidden = !run;
  if (!run) return;
  box.className = `runnow${run.on ? ' on' : ''}`;
  $('runmode').textContent = `${run.on ? 'ON' : 'Last'}: ${MODE_LABELS[run.mode] || run.mode}`;
  $('runtime').textContent = run.time;
  $('runfar').textContent = run.far;
});
bus.subscribe('/gestures/state', 'std_msgs/msg/String', (m) => {
  try { gest = JSON.parse(m.data); gestAt = Date.now(); } catch { return; /* not ours */ }
  if (tally.see(gest.gesture || null, gestAt)) { pop(gest.gesture); showTally(gestAt); }
}, 200);
bus.subscribe('/dome/angle_estimate', 'std_msgs/msg/Float32', (m) => { domeDeg = m.data; showDome(); }, 100);
bus.subscribe('/dome/speed_cmd', 'std_msgs/msg/Int16', (m) => { domeSpeed = m.data; showDome(); }, 100);
bus.subscribe('/mega/connected', 'std_msgs/msg/Bool', (m) => { $('megastate').textContent = m.data ? 'connected' : 'not connected'; });
bus.subscribe('/mega/tx', 'std_msgs/msg/String', (m) => {
  if (m.data.startsWith('(not sent) ')) mlog.add(m.data.slice(11) + '   (not sent)', 'unsent');
  else mlog.add(m.data, /^(S1|S3|MD):/.test(m.data) ? 'sound' : 'tx');
});
bus.subscribe('/mega/log', 'std_msgs/msg/String', (m) => {
  if ($('megarx').checked) mlog.add(m.data, 'rx');
  const n = alerts.list().length, top = alerts.list()[0];
  alerts.fromMegaLine(m.data, Date.now());
  if (alerts.list().length !== n || alerts.list()[0] !== top) showAlerts();
});
loadFiles();                   // from the web server: works before rosbridge
connect(() => loadFiles());
showDome();

// Ctrl+S: nothing to keep on this page; say so instead of the browser's dialog
onSaveKey(async () => ({ ok: null, text: 'Nothing to save on Live: settings are in Setup' }));
