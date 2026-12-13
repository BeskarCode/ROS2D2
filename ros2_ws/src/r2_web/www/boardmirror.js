// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> System: what the live strip and the mirror of the Pico board show, from /pico/mirror
// (LED, FB and BTN of the Pico, protocol 3), /pico/state and the rest of the console's sources.
// Plain functions, no DOM: test/boardmirror.test.mjs.
import { connectorOf } from './sensormath.js';
import { OLED_COLOURS } from './palette.js';

export const CONNECTOR_NAMES = ['VL1', 'VL2', 'VL3', 'VL4', 'US1', 'US2', 'US3', 'US4', 'US5'];
export const LONG_PRESS_MS = 3000;
const W = 128, H = 64;

/** The display's picture (base64 of the 8 SSD1306 pages) as 128*64 pixels (1 = lit), or null. */
export function fbPixels(b64) {
  if (!b64) return null;
  let bin;
  try { bin = atob(b64); } catch { return null; }   // not base64: no picture
  if (bin.length !== W * H / 8) return null;
  const px = new Uint8Array(W * H);
  for (let page = 0; page < 8; page++) {
    for (let x = 0; x < W; x++) {
      const v = bin.charCodeAt(page * W + x);
      for (let k = 0; k < 8; k++) if (v & (1 << k)) px[(page * 8 + k) * W + x] = 1;
    }
  }
  return px;
}

/** The two-colour display: the top 16 rows yellow, the rest blue. */
export const pixelColor = (y) => (y < 16 ? OLED_COLOURS.top : OLED_COLOURS.bottom);

/** {VL1: true, ..., PICO: true} from the LED line: 9 connector digits, then the Pico's own LED. */
export function ledsOf(digits) {
  if (typeof digits !== 'string' || !/^[01]{9,10}$/.test(digits)) return null;
  const out = Object.fromEntries(CONNECTOR_NAMES.map((c, i) => [c, digits[i] === '1']));
  if (digits.length === 10) out.PICO = digits[9] === '1';
  return out;
}

/** The PWR LED: the Pico cannot read it; on if an HC-SR04 answers (they need its 5 V), else unknown (null). */
export function pwrLit(pico) {
  const s = (pico && pico.sensors) || {};
  return Object.entries(s).some(([n, st]) => n.startsWith('sonar') && st === 'ok') ? true : null;
}

/** The connectors whose sensors the board's display shows now (DS in /pico/state): the one of
 *  VL1..US5, or for "all" every connector with a sensor (`used`); none for the logo, off, or no
 *  live state. */
export function shownConnectors(pico, live, used = []) {
  if (!live || !pico) return [];
  if (CONNECTOR_NAMES.includes(pico.display)) return [pico.display];
  return pico.display === 'all' ? CONNECTOR_NAMES.filter((c) => used.includes(c)) : [];
}

/** Each board connector with a sensor: {VL1: {name, m}} (m in metres, Infinity = nothing in range). */
export function readingsByConnector(sensors, ranges) {
  const out = {};
  for (const [name, s] of Object.entries(sensors || {})) {
    if (!s || !s.pico) continue;
    const c = connectorOf(s);
    if (c) out[c] = { name, m: ranges ? ranges[name] : undefined };
  }
  return out;
}

/** The strip: Mega, Pi, lidar, Pico board and each camera, green when found. */
export function stripItems({ mega, pi, lidar, pico, cameras }) {
  const items = [
    { key: 'mega', label: 'Mega', ok: !!mega, detail: mega ? 'connected' : 'not connected' },
    { key: 'pi', label: 'Raspberry Pi', ok: true, detail: pi && pi.temp_c != null ? `${Math.round(pi.temp_c)} °C` : 'online' },
    { key: 'lidar', label: 'Lidar', ok: !!(lidar && lidar.ok), detail: (lidar && lidar.detail) || 'not connected' },
    { key: 'pico', label: 'Pico board', ok: !!(pico && pico.connected),
      detail: pico && pico.connected ? (pico.firmware || 'connected') : 'not connected' },
  ];
  // a network camera (ok null): the Pi cannot tell from here whether it answers
  // a network camera: ok from its own /status (null = not asked yet), its detail from there
  (cameras || []).forEach((c, i) => items.push({ key: `cam${i}`, label: c.title, ok: c.ok === null ? null : !!c.ok,
    detail: c.detail || (c.ok === null ? 'network' : c.ok ? 'plugged in' : 'not found') }));
  return items;
}

/** The board is live while /pico/state keeps coming (under 3 s old) and says connected. */
export const isLive = (pico, picoAt, now) => !!(pico && pico.connected && now - picoAt < 3000);

/** How long the button was held: a short press or a long one (the real button's 3 s). */
export const pressKind = (ms) => (ms >= LONG_PRESS_MS ? 'long' : 'short');
