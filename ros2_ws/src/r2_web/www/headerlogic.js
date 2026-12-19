// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The desktop header's pure logic (statusbar.js draws it): each part of the droid as a quiet icon
// (grey while fine, amber or red only when something is wrong), the Pi's and the Pico's load as small
// bars, and the mode pills. What is fine or not comes from statuspills.js, the phone's pills, so the
// two never disagree. Tested with node --test.
import { MODE_LABELS } from './modesform.js';
import { statusPills } from './statuspills.js';
import { CPU_ZONES, PICO_TEMP_ZONES, PI_TEMP_ZONES, USED_RAM, ringFill, zone } from './systemfmt.js';

const IMU_STALE_MS = 3000;        // as imulogic.js: no /imu/status this long = no IMU node

// the pills' colour as a state: '' is "not known yet"
const STATE_OF = { ok: 'ok', warn: 'warn', bad: 'bad', '': 'unknown' };

// where each part is set (the one-page console's places, design 2026-12-19 section 8)
const HREF = { run: '#config/system', hw: '#config/system', mega: '#config/system', pico: '#config/system',
  lidar: '#config/sensors', imu: '#config/sensors/imu', cam: '#config/cameras', padF: '#config/modes', padD: '#config/modes' };

// until the one-page console exists (phase 2), the same places on today's pages
const LEGACY = { '#config/system': 'setup.html#system', '#config/sensors': 'setup.html#sensors',
  '#config/sensors/imu': 'setup.html#imu', '#config/cameras': 'setup.html#cameras', '#config/modes': 'setup.html#modes' };

/** A new place (#config/...) as the page of today that has it; anything else as it is. */
export const legacyHref = (href) => LEGACY[href] ?? href;

const item = (key, icon, state, title, href = HREF[key]) => ({ key, icon, state, title, href });

function padItem(key, side, pads) {
  const name = side === 'F' ? 'foot' : 'dome';
  const icon = side === 'F' ? 'fa-shoe-prints' : 'fa-circle-half-stroke';
  const title = `The ${name} controller: a real PS3 Nav, or the virtual one of the Remote window or the phone view`;
  if (!pads || !pads.mega || pads.supported == null) return item(key, icon, 'unknown', `${title} (not known yet)`);
  if (pads.supported === false) return item(key, icon, 'unknown', `${title} (this Mega firmware does not report it)`);
  const p = pads[side];
  return p && p !== 'none' ? item(key, icon, 'ok', `${title}: ${p}`) : item(key, icon, 'off', `${title}: none paired`);
}

function imuItem(imu, at, now) {
  const title = 'The IMU (BNO085): /imu/status';
  if (at == null) return item('imu', 'fa-compass', 'unknown', `${title} (not heard yet)`);
  if (!imu || now - at > IMU_STALE_MS) return item('imu', 'fa-compass', 'bad', `${title}: no IMU node`);
  if (imu.in_use === false) return item('imu', 'fa-compass', 'off', `${title}: not in use`);
  if (!imu.connected) return item('imu', 'fa-compass', 'bad', `${title}: not connected`);
  if (imu.error) return item('imu', 'fa-compass', 'bad', `${title}: ${imu.error}`);
  if (!imu.levelled) return item('imu', 'fa-compass', 'warn', `${title}: not levelled yet`);
  return item('imu', 'fa-compass', 'ok', `${title}: ${imu.simulate ? 'simulated' : 'connected'}, levelled`);
}

/** Each part's state, in the header's order: run, hw, ros, mega, pico, lidar, imu, cam, padF, padD,
 *  then simdome while the Console turns a simulated dome. state: 'ok' | 'warn' | 'bad' | 'off' (not used,
 *  not paired) | 'unknown' (not known yet). s: statusbar.js's state, plus imu (/imu/status) and imuAt. */
export function itemStates(s, now) {
  const p = Object.fromEntries(statusPills(s, now).map((x) => [x.key, x]));
  const from = (key) => item(key, p[key].icon, STATE_OF[p[key].cls] ?? 'unknown', `${p[key].text} · ${p[key].title}`);
  const cams = Object.keys(s.cams || {}).length;
  const out = [from('run'), from('hw'), from('ros'), from('mega'), from('pico'), from('lidar'), imuItem(s.imu, s.imuAt, now),
    cams ? from('cam') : item('cam', 'fa-video', 'off', 'No camera in cameras.yaml'),
    padItem('padF', 'F', s.pads), padItem('padD', 'D', s.pads)];
  if (p.simdome) out.push(item('simdome', 'fa-flask', 'warn', p.simdome.title));
  return out;
}

/** The icon's colour class: grey while fine or not known yet, amber, red, dark grey when not used. */
export function iconClass(state) {
  return { ok: 'fine', unknown: 'fine', warn: 'warn', bad: 'bad', off: 'off' }[state] ?? 'fine';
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
  return { key: b.key, cls: `bar-${b.state}`, fill: ringFill(b.value, lo, hi), title: `${b.label}: ${text}` };
}

/** Everything statusbar.js draws in the header, from its state (st), api/system and the time:
 *  { modes, icons: [{key, icon, cls, title, href}], pi: bars, pico: bars }, bars as {key, cls, fill 0..1, title}. */
export function headerView(st, system, now) {
  const bars = loadBars(system, st.pico?.telemetry).map(barView);
  return {
    modes: modePills(st),
    icons: itemStates(st, now).map((i) => ({ key: i.key, icon: i.icon, cls: `st-${iconClass(i.state)}`, title: i.title, href: legacyHref(i.href) })),
    pi: bars.filter((b) => b.key.startsWith('pi-')),
    pico: bars.filter((b) => b.key.startsWith('pico-')),
  };
}
