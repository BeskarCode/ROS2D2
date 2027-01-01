// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The desktop header's pure logic (statusbar.js draws it): each part of the droid as a quiet icon
// (grey while fine, amber or red only when something is wrong), the Pi's and the Pico's load as small
// bars, and the mode pills. What is fine or not comes from statuspills.js, the phone's pills, so the
// two never disagree. Tested with node --test.
import { firmwareName, isPadawan } from './padawan.js';
import { MODE_LABELS } from './modesform.js';
import { statusPills, wifiPercent } from './statuspills.js';
import { CPU_ZONES, PICO_TEMP_ZONES, PI_TEMP_ZONES, USED_RAM, ringFill, zone } from './systemfmt.js';

export const LEVEL_MAX_TILT = 10;  // degrees, as r2_shadow_bridge's protocol.py: the bridge starts no automatic mode above it
const TILT_STALE_MS = 2000;
const IMU_STALE_MS = 3000;        // as imulogic.js: no /imu/status this long = no IMU node

// the pills' colour as a state: '' is "not known yet"
const STATE_OF = { ok: 'ok', warn: 'warn', bad: 'bad', '': 'unknown' };

// where each part is set: its Setup tab (viewlogic.js)
const HREF = { run: 'setup.html#system', hw: 'setup.html#system', wifi: 'setup.html#system', mega: 'setup.html#system', pico: 'setup.html#system',
  lidar: 'setup.html#sensors', imu: 'setup.html#sensors/imu', cam: 'setup.html#cameras', padF: 'setup.html#modes', padD: 'setup.html#modes' };

const item = (key, icon, state, title, href = HREF[key]) => ({ key, icon, state, title, href });

/** padawan360 has one controller, not two Navs. */
function xpadItem(pads) {
  const title = 'The Xbox 360 controller (or the Joy-Cons): the real one, or the virtual one of the Remote window or the phone view';
  return pads.X && pads.X !== 'none' ? item('padX', 'fa-gamepad', 'ok', `${title}: ${pads.X}`, HREF.padF) : item('padX', 'fa-gamepad', 'off', `${title}: none connected`, HREF.padF);
}

function padItem(key, side, pads) {
  const name = side === 'F' ? 'foot' : 'dome';
  const icon = side === 'F' ? 'fa-shoe-prints' : 'fa-circle-half-stroke';
  const title = `The ${name} controller: a real PS3 Nav, or the virtual one of the Remote window or the phone view`;
  if (!pads || !pads.mega || pads.supported == null) return item(key, icon, 'unknown', `${title} (not known yet)`);
  if (pads.supported === false) return item(key, icon, 'unknown', `${title} (this Mega firmware does not report it)`);
  const p = pads[side];
  return p && p !== 'none' ? item(key, icon, 'ok', `${title}: ${p}`) : item(key, icon, 'off', `${title}: none paired`);
}

/** The strip under the header while the IMU is not level: { text, href } or null. "levelled" alone is not
 *  enough: an old levelling with the box moved reads tens of degrees standing still (2026-12-28: 35).
 *  Nothing in the simulation: the IMU there is the real board, lying anyhow. */
export function levelWarning(s, now) {
  const imu = s.imu;
  if (s.run === 'sim' || !imu || s.imuAt == null || now - s.imuAt > IMU_STALE_MS) return null;
  if (!imu.connected || imu.in_use === false) return null;
  const tilt = s.tiltAt != null && now - s.tiltAt <= TILT_STALE_MS ? s.tilt : null;
  if (imu.levelled && !(tilt > LEVEL_MAX_TILT)) return null;
  const what = imu.levelled ? `The IMU is not level: it reads ${Math.round(tilt)}°` : 'The IMU is not levelled yet';
  return { text: `${what}. R2 starts no automatic mode until it is levelled, standing still on a flat floor.`, href: HREF.imu };
}

/** The strip while R2 was never calibrated: the bridge starts no automatic mode (calibrated: api/calibrated;
 *  undefined: not known). Nothing in the simulation. */
export function calibWarning(s) {
  if (s.calibrated !== null || s.run !== 'real') return null;
  return { text: 'R2 is not calibrated yet. It starts no automatic mode until it is.', href: 'setup.html#motion/drive', button: 'Calibrate R2', icon: 'fa-gamepad' };
}

function imuItem(imu, at, now, level) {
  const title = 'The IMU (BNO085): /imu/status';
  if (at == null) return item('imu', 'fa-compass', 'unknown', `${title} (not heard yet)`);
  if (!imu || now - at > IMU_STALE_MS) return item('imu', 'fa-compass', 'bad', `${title}: no IMU node`);
  if (imu.in_use === false) return item('imu', 'fa-compass', 'off', `${title}: not in use`);
  if (!imu.connected) return item('imu', 'fa-compass', 'bad', `${title}: not connected`);
  if (imu.error) return item('imu', 'fa-compass', 'bad', `${title}: ${imu.error}`);
  if (imu.levelled && level) return item('imu', 'fa-compass', 'bad', `${title}: ${level.text}`);
  if (!imu.levelled) return item('imu', 'fa-compass', 'warn', `${title}: not levelled yet`);
  return item('imu', 'fa-compass', 'ok', `${title}: ${imu.simulate ? 'simulated' : 'connected'}, levelled`);
}

/** The link's quality written beside its icon: a phone has no mouse to hover it. '' by cable or not known. */
const wifiText = (w) => { const pc = wifiPercent(w); return pc == null ? '' : `${pc} %`; };

/** Each part's state, in the header's order: run, hw, ros, mega, pico, lidar, imu, cam, padF, padD,
 *  then simdome while the Console turns a simulated dome. state: 'ok' | 'warn' | 'bad' | 'off' (not used,
 *  not paired) | 'unknown' (not known yet). s: statusbar.js's state, plus imu (/imu/status) and imuAt. */
export function itemStates(s, now) {
  const p = Object.fromEntries(statusPills(s, now).map((x) => [x.key, x]));
  const from = (key) => item(key, p[key].icon, STATE_OF[p[key].cls] ?? 'unknown', `${p[key].text} · ${p[key].title}`);
  const cams = Object.keys(s.cams || {}).length;
  const out = [{ ...from('run'), icon: 'r2' }, from('hw'), { ...from('wifi'), value: wifiText(s.wifi) }, from('ros'), { ...from('mega'), value: firmwareName(s.pads), title: `${from('mega').title}${firmwareName(s.pads) ? `: it runs ${firmwareName(s.pads)}` : ''}` }, from('pico'), from('lidar'), imuItem(s.imu, s.imuAt, now, levelWarning(s, now)),
    cams ? from('cam') : item('cam', 'fa-video', 'off', 'No camera in cameras.yaml'),
    ...(isPadawan(s.pads) ? [xpadItem(s.pads)] : [padItem('padF', 'F', s.pads), padItem('padD', 'D', s.pads)])];
  if (p.simdome) out.push(item('simdome', 'fa-flask', 'warn', p.simdome.title));
  return out;
}

/** The icon's colour class: green when fine, grey while not known yet, amber, red, dark grey when not used.
 *  (2026-12-20: all grey when fine read as "not working": ROS connected and its icon grey.) */
export function iconClass(state) {
  return { ok: 'ok', unknown: 'fine', warn: 'warn', bad: 'bad', off: 'off' }[state] ?? 'fine';
}

const ZONE_STATE = { ok: 'fine', warn: 'warn', bad: 'bad' };

function bar(key, label, value, zones, unit) {
  const ok = value != null && Number.isFinite(value);
  const z = ok ? zone(value, zones) : null;
  return { key, label, value: ok ? value : null, unit, state: z ? ZONE_STATE[z.cls] : 'none' };
}

/** The load bars: the Pi's CPU, RAM used and temperature (api/system), the Pico's cores, temperature
 *  and memory used (/pico/state telemetry). value: % or °C, null with no data (an older Pico firmware
 *  sends no memory); state: 'fine' | 'warn' | 'bad' with the System rings' zones, 'none' with no data. */
export function loadBars(system, picoTm) {
  const m = system?.mem;
  const used = m && m.total ? (1 - m.available / m.total) * 100 : null;
  const tm = picoTm || {};
  return [
    bar('pi-cpu', 'Pi CPU', system?.cpu ? system.cpu[0] : null, CPU_ZONES, '%'),
    bar('pi-ram', 'Pi RAM used', used, USED_RAM, '%'),
    bar('pi-temp', 'Pi temperature', system?.temp_c ?? null, PI_TEMP_ZONES, '°C'),
    bar('pico-c0', 'Pico core 0', tm.c0 ?? null, CPU_ZONES, '%'),
    bar('pico-c1', 'Pico core 1', tm.c1 ?? null, CPU_ZONES, '%'),
    bar('pico-temp', 'Pico temperature', tm.temp_c ?? null, PICO_TEMP_ZONES, '°C'),
    bar('pico-mem', 'Pico memory used', tm.mem ?? null, USED_RAM, '%'),
  ];
}

/** The mode pills: the automatic mode on (one at most) and face tracking. Gestures adds "come here"
 *  while it brings R2 to someone (/gestures/state). */
export function modePills(s) {
  const out = [];
  if (s.auto && s.mode) {
    let text = MODE_LABELS[s.mode] || s.mode;
    if (s.mode === 'gestures' && s.gesture === 'come here') text += ' · come here';
    out.push({ key: 'mode', text, title: 'The automatic mode on (Setup → Modes)' });
  }
  if (s.track) out.push({ key: 'track', text: 'Face tracking', title: 'The dome follows faces' });
  return out;
}

// how full each bar is drawn: the same spans as the System rings
const SPAN = { 'pi-temp': [30, 90], 'pico-temp': [10, 90] };

function barView(b) {
  const [lo, hi] = SPAN[b.key] || [0, 100];
  const text = b.value == null
    ? (b.key === 'pico-mem' ? 'no data (Pico firmware older than 2026-12-19)' : 'no data')
    : `${Math.round(b.value)} ${b.unit}`;
  return { key: b.key, cls: `bar-${b.state === 'fine' ? 'ok' : b.state}`, fill: ringFill(b.value, lo, hi), title: `${b.label}: ${text}` };
}

/** Everything statusbar.js draws in the header, from its state (st), api/system and the time:
 *  { modes, icons: [{key, icon, cls, title, href}], pi: bars, pico: bars }, bars as {key, cls, fill 0..1, title}. */
export function headerView(st, system, now) {
  const bars = loadBars(system, st.pico?.telemetry).map(barView);
  return {
    modes: modePills(st),
    icons: itemStates(st, now).map((i) => ({ key: i.key, icon: i.icon, cls: `st-${iconClass(i.state)}`, title: i.title, href: i.href, value: i.value || '' })),
    pi: bars.filter((b) => b.key.startsWith('pi-')),
    pico: bars.filter((b) => b.key.startsWith('pico-')),
    barsHref: 'setup.html#system',     // the load bars open the telemetry
  };
}
