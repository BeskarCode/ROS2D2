// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// What the droid's sensors see, without DOM or three.js (tested with node --test).
// Sensors carry the sensors.yaml fields: metres and degrees in ROS axes (base_link):
// x forward, y left, z up; yaw_deg + = left, pitch_deg + = down.
// Screens never show signs: sideText() says "30° left".

import { formatCm } from './units.js';
import { LIDAR_POINTS, SENSOR_COLOURS, SENSOR_PALETTE } from './palette.js';
// R2 as measured on its three legs (hardware/sensor_mounts/SENSOR_PLACEMENT_GUIDE.md). The origin is the
// middle of the outer feet's axle, the point it turns about: the leaning body is well ahead of it.
export const R2 = {
  bodyR: 0.25,
  bodyX: 0.34,       // the body's centre, ahead of the axle
  bodyZ: 0.30,       // m from the floor: a sensor lower than this looks under the body
  heightM: 1.09,
  // outer feet and centre foot: centre (x, y), w across (along y), l along x
  feet: [
    { x: 0, y: 0.27, w: 0.18, l: 0.36 },
    { x: 0, y: -0.27, w: 0.18, l: 0.36 },
    { x: 0.35, y: 0, w: 0.18, l: 0.36, h: 0.18 },     // centre foot, under the body; h: its height
  ],
};

export const TYPES = {
  rplidar_c1: { prefix: 'lidar', label: 'RPLIDAR C1', colour: SENSOR_COLOURS.rplidar_c1, fov: [90, 360], range: [1, 12], fovDeg: 200, rangeMax: 12 },
  vl53l0x: { prefix: 'tof', label: 'VL53L0X', colour: SENSOR_COLOURS.vl53l0x, fov: [15, 35], range: [0.3, 2], fovDeg: 25, rangeMax: 1.2 },
  hcsr04: { prefix: 'sonar', label: 'HC-SR04', colour: SENSOR_COLOURS.hcsr04, fov: [15, 40], range: [0.5, 4], fovDeg: 30, rangeMax: 3 },
};
// A type's own beam (as r2_sensors/config.py TYPES): what a new sensor gets, and "Defaults"
export const beamDefaults = (type) => ({
  fov_deg: TYPES[type].fovDeg,
  range_min: type === 'hcsr04' ? 0.02 : type === 'vl53l0x' ? 0.03 : 0.05,
  range_max: TYPES[type].rangeMax,
});
// Pico GPIO a sensor may use: not the VL53L0X's I2C (GP16, GP17), the Pico's own (GP23-25),
// nor the carrier board's status LEDs (GP0, GP1, GP6-9, GP22, GP27, GP28) and button (GP26)
const PICO_RESERVED = [0, 1, 6, 7, 8, 9, 16, 17, 22, 23, 24, 25, 26, 27, 28];
export const PICO_GPIO = Array.from({ length: 29 }, (_, g) => g).filter((g) => !PICO_RESERVED.includes(g));

// The carrier board's connectors (hardware/r2_pico_carrier, firmware Board.h): each one's pins
// are fixed. A sensor on other pins is wired straight to the Pico (no board).
export const CONNECTORS = {
  vl53l0x: [['VL1', { xshut: 2 }], ['VL2', { xshut: 3 }], ['VL3', { xshut: 4 }], ['VL4', { xshut: 5 }]],
  hcsr04: [['US1', { trig: 10, echo: 11 }], ['US2', { trig: 12, echo: 13 }], ['US3', { trig: 14, echo: 15 }],
           ['US4', { trig: 18, echo: 19 }], ['US5', { trig: 20, echo: 21 }]],
};
const samePins = (a, b) => !!a && Object.keys(b).length === Object.keys(a).length && Object.entries(b).every(([k, g]) => a[k] === g);
/** The connector a sensor sits on ('VL1'...'US5'), or null if its pins are not one of the board's. */
export function connectorOf(s) {
  const c = (CONNECTORS[s.type] || []).find(([, pins]) => samePins(s.pico, pins));
  return c ? c[0] : null;
}
/** The first connector of that type no other sensor uses any pin of, or null if all are taken. */
export function freeConnector(type, sensors) {
  const used = new Set(sensors.flatMap((s) => Object.values(s.pico || {})));
  const c = (CONNECTORS[type] || []).find(([, pins]) => Object.values(pins).every((g) => !used.has(g)));
  return c ? c[0] : null;
}
/** A connector's pins, as sensors.yaml writes them ({xshut} or {trig, echo}). */
export const connectorPins = (type, name) => ({ ...CONNECTORS[type].find(([n]) => n === name)[1] });

export const isLidar = (s) => s.type === 'rplidar_c1';

const rad = (d) => d * Math.PI / 180;

// ---------- the floor rule: r2_sensors/floor.py in JS (both run r2_sensors/test/floor_cases.json) ----------
// A floor sensor looks down at the floor: shorter than its floor = something low, longer or no echo = a
// step down. Margins in cm of height, turned into reading with the angle. Every page asks here.
export const MARGIN_CM = 3;
export const FLOOR_MIN_PITCH = 10;
/** The mode a sensor has when sensors.yaml does not say one. */
export const modeForAngle = (pitch) => ((pitch || 0) > 30 ? 'floor' : 'free');
export const isFloor = (s) => (s.mode || modeForAngle(s.pitch_deg)) === 'floor';
/** What it reads on a flat floor, from its height and angle (m). */
export const computedFloor = (s) => s.z / Math.sin(rad(s.pitch_deg));
/** It has a floor_normal made where it is now. */
export const calibrated = (s) => s.floor_normal != null && !!s.floor_at
  && Math.abs(s.floor_at.z - s.z) <= 0.005 && Math.abs(s.floor_at.pitch_deg - s.pitch_deg) <= 0.5;
export const floorNormal = (s) => (calibrated(s) ? s.floor_normal : computedFloor(s));
/** [low, high]: the readings (m) between which the floor is normal. */
export function floorLimits(s) {
  const k = Math.sin(rad(s.pitch_deg)), n = floorNormal(s);
  return [n - (s.obstacle_cm ?? MARGIN_CM) / 100 / k, n + (s.step_cm ?? MARGIN_CM) / 100 / k];
}
/** 'something low' | 'no floor' | null, for a reading (null or Infinity: no echo). */
export function floorProblem(s, d) {
  const [lo, hi] = floorLimits(s);
  if (d == null || d > hi) return 'no floor';
  return d < lo ? 'something low' : null;
}
/** The card's line about its calibration. */
export function floorText(s) {
  const by = `${formatCm(computedFloor(s))} from its height and angle`;
  if (calibrated(s)) return `calibrated: ${formatCm(s.floor_normal)} (${by})`;
  return s.floor_normal != null ? `calibrated at another angle: calibrate again (using ${by})` : `not calibrated: using ${by}`;
}
/** Outside its limits for 5 s with R2 still: what to tell, else ''. st: this sensor's own {} (since when);
 *  d: m, Infinity for no echo, undefined when it is not reporting. */
export function driftText(st, s, d, still, now) {
  const why = still && d !== undefined ? floorProblem(s, d) : null;
  if (!why) { st.since = null; return ''; }
  if (st.since == null) st.since = now;
  if (now - st.since < 5000) return '';
  return `${Number.isFinite(d) ? `reads ${formatCm(d)}` : 'no echo'} with R2 still (${why}): if the floor is flat and clear there, calibrate again`;
}
/** The mode after tilting it from `was` degrees: it follows the angle when that crosses from one to the other. */
export function modeAfterTilt(s, was) {
  const now = modeForAngle(s.pitch_deg);
  if (now !== modeForAngle(was)) return now;
  return isFloor(s) && s.pitch_deg < FLOOR_MIN_PITCH ? 'free' : (s.mode || now);
}
/** Fields sensors.yaml does not need: the ones that say what it already means without them. */
export const impliedField = (s, k) => (k === 'mode' && s.mode === modeForAngle(s.pitch_deg))
  || ((k === 'step_cm' || k === 'obstacle_cm') && (!isFloor(s) || s[k] === MARGIN_CM));

const deg = (r) => r * 180 / Math.PI;
/** Angle in (-180, 180]. */
export const norm = (a) => { const n = ((a % 360) + 540) % 360 - 180; return n === -180 ? 180 : n; };

/** ROS (x, y) -> SVG map in metres, front up, left on the left. */
export const toMap = (x, y) => [-y, -x];
export const fromMap = (sx, sy) => ({ x: -sy, y: -sx });
/** ROS (x, y, z) -> three.js (X left, Y up, Z forward). */
export const toThree = (x, y, z) => [y, z, x];

export function sideText(yawDeg) {
  const a = norm(yawDeg);
  if (Math.abs(a) < 0.5) return 'ahead';
  if (Math.abs(a) > 179.5) return 'behind';
  return `${Math.round(Math.abs(a))}° ${a > 0 ? 'left' : 'right'}`;
}

const onFoot = (f, x, y) => Math.abs(x - f.x) <= f.l / 2 && Math.abs(y - f.y) <= f.w / 2;

/** (x, y) is under R2: its body, a foot or the gap between the outer feet. */
export function inRobot(x, y) {
  if (Math.hypot(x - R2.bodyX, y) <= R2.bodyR || R2.feet.some((f) => onFoot(f, x, y))) return true;
  const f = R2.feet[0];
  return Math.abs(x - f.x) <= f.l / 2 && Math.abs(y) <= f.y;
}

/** R2 itself is in the way at (x, y) of a beam z above the floor. */
const hides = (x, y, z) => (z >= R2.bodyZ && Math.hypot(x - R2.bodyX, y) <= R2.bodyR) ||
  R2.feet.some((f) => z < (f.h ?? Infinity) && onFoot(f, x, y));

/**
 * The free circle: distance from the droid's centre to the nearest lidar point, in metres, or
 * null with no points. Points on the droid itself (body, feet: its own reflections) are skipped.
 * points: [[x, y], ...] in base_link.
 */
export const freeText = (r) => `${formatCm(r)} free`;

/** Metres from the sensor, along its beam, to the navigation's safety circle (0 if the beam never
 *  crosses it: the sensor is outside and looks away). The same sum as nav_core.to_circle. */
export function circleStop(s, radius) {
  const yaw = ((s.yaw_deg ?? 0) * Math.PI) / 180;
  const pu = s.x * Math.cos(yaw) + s.y * Math.sin(yaw);
  const pp = s.x * s.x + s.y * s.y;
  return Math.max(0, -pu + Math.sqrt(Math.max(0, pu * pu - (pp - radius * radius))));
}

/** The sensor card's "stop when closer" text: R2 stops for a sensor at the larger of its own
 *  distance and the safety circle (nav_core.stop_distances, 2026-12-19). radius 0 = the circle is
 *  not known (api/nav failed): the old text, with no made-up circle. */
export function stopText(stop, circle, radius) {
  const own = stop ? formatCm(stop) : 'never';
  if (!radius) return own;
  if (!circle) return `${own} (its beam does not cross the circle)`;
  if (stop > circle) return `${own} (the circle is at ${formatCm(circle)})`;
  const at = `at the circle, ${formatCm(circle)}`;
  return stop ? `${at} (its own ${own} is less)` : at;
}

export function freeRadius(points) {
  const n = nearestPoint(points);
  return n ? n.r : null;
}

/**
 * Where each distance sensor sees something: [[x, y], ...] in base_link, from the sensor's own
 * place and direction (its reading is measured from the sensor, not from the droid's centre).
 * Left out: the lidar (it has its own points), floor sensors (isFloor: they
 * watch the floor, not obstacles), ignored sensors and those that see nothing.
 * readings: { name: metres or null }, as the navigator's /nav/state "filtered".
 */
export function sensorHits(sensors, readings) {
  const hits = [];
  for (const [key, s] of Object.entries(sensors || {})) {   // { name: sensor } or [sensor with .name]
    if (isLidar(s) || s.enabled === false || isFloor(s)) continue;
    const d = readings ? readings[s.name ?? key] : null;
    if (typeof d !== 'number' || !Number.isFinite(d)) continue;
    const yaw = rad(s.yaw_deg || 0), flat = d * Math.cos(rad(s.pitch_deg || 0));
    hits.push([(s.x || 0) + flat * Math.cos(yaw), (s.y || 0) + flat * Math.sin(yaw)]);
  }
  return hits;
}

/** The nearest lidar point or sensor hit off the droid: { x, y, r } in base_link (r from the centre), or null. */
export function nearestPoint(points) {
  let best = null;
  for (const [x, y] of points || []) {
    if (inRobot(x, y)) continue;
    const r = Math.hypot(x, y);
    if (!best || r < best.r) best = { x, y, r };
  }
  return best;
}

/** Distance from (x, y) to the droid's outline (body circle or a foot). */
export function edgeDistance(x, y) {
  return Math.min(Math.hypot(x - R2.bodyX, y) - R2.bodyR,
    ...R2.feet.map((f) => Math.hypot(Math.max(Math.abs(x - f.x) - f.l / 2, 0), Math.max(Math.abs(y - f.y) - f.w / 2, 0))));
}

// Vertical half-angle of the beam: the lidar is a flat slice, the others are cones
const vHalf = (s) => (isLidar(s) ? 0 : s.fov_deg / 2);

/** How far it reaches over the floor: a sensor tilted down hits the floor sooner. */
export function reach(s) {
  const down = s.pitch_deg + vHalf(s);
  if (s.pitch_deg <= 0 || down <= 0) return s.range_max;
  return Math.min(s.range_max, s.z / Math.tan(rad(Math.min(down, 89.9))) + s.z * Math.tan(rad(vHalf(s))));
}

/**
 * Distance the sensor would read to something at (x, y) of width `size` and `heightTop`
 * tall, or null if it cannot see it (outside its cone or range, behind the droid, or
 * the beam passes over it).
 */
export function sees(s, x, y, size = 0, heightTop = Infinity) {
  const dx = x - s.x, dy = y - s.y;
  const d = Math.max(0, Math.hypot(dx, dy) - size / 2);
  if (d > reach(s)) return null;
  const pad = size ? deg(Math.atan2(size / 2, Math.max(d, 1e-3))) : 0;
  if (isLidar(s)) {
    // the lidar: what it really sees (field of view minus blind sectors); R2's body in its way is
    // what its blind sectors say, it often sits inside R2's outline (under the skirt)
    const a = deg(Math.atan2(dy, dx));
    if (!visibleArcs(s).some(({ start, width }) => (((a - start + pad) % 360) + 360) % 360 <= width + 2 * pad)) return null;
  } else {
    if (Math.abs(norm(deg(Math.atan2(dy, dx)) - s.yaw_deg)) > s.fov_deg / 2 + pad) return null;
    for (let k = 0.15; k < 1; k += 0.05) {
      if (Math.hypot(dx * k, dy * k) > 0.04 && hides(s.x + dx * k, s.y + dy * k, s.z)) return null;
    }
  }
  if (heightTop !== Infinity) {
    const lowest = s.z - d * Math.tan(rad(s.pitch_deg + vHalf(s)));
    if (lowest > heightTop) return null;
  }
  return d;
}

/**
 * What the sensors cover around the droid, on a grid: near = share of the ground up to
 * 0.5 m from the outline, far = up to 1 m (0..1). gaps: [x, y, edgeDistance] not seen.
 * blind: [from, to] sectors (screen degrees: 0 front, + right) uncovered within 0.5 m.
 * Sensors with found === false do not count.
 */
export function coverage(sensors, step = 0.05) {
  const live = sensors.filter((s) => s.found !== false && s.enabled !== false);   // ignored ones leave their gap
  let n50 = 0, c50 = 0, n100 = 0, c100 = 0;
  const gaps = [];
  const bins = new Array(36).fill(0);
  for (let x = -1.2; x <= 1.6 + 1e-9; x += step) {
    for (let y = -1.4; y <= 1.4 + 1e-9; y += step) {
      if (inRobot(x, y)) continue;
      const e = edgeDistance(x, y);
      if (e > 1.0) continue;
      const ok = live.some((s) => sees(s, x, y) !== null);
      n100++; if (ok) c100++;
      if (e <= 0.5) { n50++; if (ok) c50++; }
      if (!ok) {
        gaps.push([x, y, e]);
        if (e <= 0.5) bins[Math.floor((norm(-deg(Math.atan2(y, x))) + 180) / 10) % 36]++;
      }
    }
  }
  const blind = [];
  let start = null;
  for (let i = 0; i <= 36; i++) {
    const g = i < 36 && bins[i] > 2;
    if (g && start === null) start = i;
    if (!g && start !== null) { blind.push([start * 10 - 180, i * 10 - 180]); start = null; }
  }
  return { near: n50 ? c50 / n50 : 0, far: n100 ? c100 / n100 : 0, gaps, blind };
}

const SITES = [[10, 'front'], [67.5, 'front_left'], [112.5, 'left'], [170, 'rear_left'], [180.1, 'rear']];

/** Default name type_site: where it points (or where it sits, when it points straight ahead). */
export function defaultName(s, taken) {
  const prefix = TYPES[s.type].prefix;
  let base = prefix;
  if (!isLidar(s)) {
    let site;
    if (isFloor(s)) site = 'floor';
    else {
      const a = Math.abs(norm(s.yaw_deg)) >= 10 ? norm(s.yaw_deg) : norm(deg(Math.atan2(s.y, s.x)));
      site = SITES.find(([lim]) => Math.abs(a) < lim)[1];
      if (a < 0) site = site.replace('left', 'right');
    }
    base = `${prefix}_${site}`;
  }
  if (!taken.has(base)) return base;
  for (let i = 2; ; i++) if (!taken.has(`${base}_${i}`)) return `${base}_${i}`;
}

/** A name typed by hand, trimmed, or null if empty, invalid or already used. */
export function uniqueName(name, taken) {
  const n = String(name).trim();
  return /^[a-z][a-z0-9_]*$/.test(n) && !taken.has(n) ? n : null;
}

// ---------- the lidar's own settings (sensors.yaml: motor, scan_mode, inverted, blind_sectors) ----------
export const LIDAR_MOTOR = [['always', 'Always'], ['with_modes', 'Only with an automatic mode'], ['off', 'Off']];
const FALLBACK_MODES = ['Standard', 'DenseBoost'];

/** The scan modes the lidar says it has (/lidar/info), or the C1's two while it has not said. */
export function lidarModes(info) {
  const names = (info?.modes || []).map((m) => m.name).filter(Boolean);
  return names.length ? names : [...FALLBACK_MODES];
}

/** One line about the lidar: what /lidar/info says plus the turns per second and points per turn measured on /scan. */
export function lidarInfoText(info, hz, points) {
  const u = (v) => (v === null || v === undefined || v === '' ? 'unknown' : v);
  const mode = !info ? 'unknown' : info.scan_mode === null ? 'its scan mode did not start' : u(info.scan_mode);
  return `RPLIDAR ${u(info?.model)} · firmware ${u(info?.firmware)} · hardware ${u(info?.hardware)} · health ${u(info?.health)}`
    + ` · ${mode} · ${hz ? hz.toFixed(1) : 'unknown'} turns/s · ${points ?? 'unknown'} points/turn`;
}

const wrap180 = (a) => ((((a + 180) % 360) + 360) % 360) - 180;

/** The blind sectors in base_link degrees, to draw: mirrored when mounted upside down, turned by its yaw. */
export function blindSectorsBase(s) {
  return (s.blind_sectors || []).map(([a, b]) => {
    const [lo, hi] = s.inverted ? [-b, -a] : [a, b];
    return [wrap180(lo + (s.yaw_deg || 0)), wrap180(hi + (s.yaw_deg || 0))];
  });
}

/** What the lidar really sees, to draw: its field of view round where it points, minus its blind
 *  sectors, as arcs in base_link degrees ({start, width}, counter-clockwise from start). Worked out
 *  on half degrees: it is for drawing, not for the navigation. */
export function visibleArcs(s) {
  const STEP = 0.5, N = 720;
  const yaw = s.yaw_deg || 0, fov = Math.min(s.fov_deg ?? 360, 360);
  const blind = blindSectorsBase(s).map(([lo, hi]) => [lo, (((hi - lo) % 360) + 360) % 360]);
  const inArc = (a, start, width) => ((((a - start) % 360) + 360) % 360) <= width + 1e-9;
  const seen = [];
  for (let i = 0; i < N; i++) {
    const a = -180 + i * STEP + STEP / 2;                 // the middle of each half degree
    seen.push((fov >= 360 || inArc(a, yaw - fov / 2, fov)) && !blind.some(([lo, w]) => inArc(a, lo, w)));
  }
  if (seen.every(Boolean)) return [{ start: -180, width: 360 }];
  const arcs = [];
  for (let i = 0; i < N; i++) {
    if (!seen[i] || seen[(i + N - 1) % N]) continue;      // only where a run starts
    let n = 0;
    while (n < N && seen[(i + n) % N]) n++;
    arcs.push({ start: wrap180(-180 + i * STEP), width: n * STEP });
  }
  return arcs.sort((p, q) => p.start - q.start);
}

/** Why Adjust cannot run now, or null. The Pi measures with the saved settings: an unsaved "upside
 *  down" has not mirrored the scan yet, and the proposal would come out turned 180 deg. */
export function adjustBlocked(dirty) {
  return dirty ? 'Save your changes first: the lidar measures with the saved settings (upside down mirrors its scan).' : null;
}

/** The sensors in use ({name: sensor}): those ticked "ignored" (enabled: false) are left out. */
export function inUseSensors(sensors) {
  return Object.fromEntries(Object.entries(sensors || {}).filter(([, s]) => s && s.enabled !== false));
}

/** What Adjust proposes, in words, and what to do next. */
export function proposalText(p) {
  const [[a, b]] = p.blind_sectors;
  return `Proposal: points to ${p.yaw_deg}°, blind ${a}° to ${b}°. Check it on the map and press Save.`;
}

/** The lidar's card after Adjust (/lidar/auto_align): the proposal's yaw_deg, fov_deg and blind_sectors,
 *  everything else as it was (upside down too: the measure cannot tell it). A new object. */
export function applyAutoAlign(s, p) {
  return { ...s, yaw_deg: p.yaw_deg, fov_deg: p.fov_deg, blind_sectors: p.blind_sectors.map((b) => [...b]) };
}

/** A lidar setting as sensors.yaml writes it (lists in flow style). */
/** The colours a sensor can take in the console: one each for the 9 Pico connectors. */
export const PALETTE = SENSOR_PALETTE;

/** A sensor's own colour (colour: "#rrggbb" in sensors.yaml), else its type's. */
export const COLOUR_RE = /^#[0-9a-fA-F]{6}$/;
export function sensorColour(s) {
  return s && typeof s.colour === 'string' && COLOUR_RE.test(s.colour) ? s.colour.toLowerCase() : TYPES[s.type].colour;
}

export function lidarYamlValue(v) {
  if (v && typeof v === 'object' && !Array.isArray(v)) return `{${Object.entries(v).map(([k, x]) => `${k}: ${x}`).join(', ')}}`;
  return Array.isArray(v) ? JSON.stringify(v).replace(/,/g, ', ') : String(v);
}

/** Ignoring sensor `name` leaves nothing in use looking ahead (no lidar, no sensor within 90 deg of ahead)? */
export function lastFrontInUse(sensors, name) {
  // a floor sensor does not count: navigation does not see ahead with it
  const ahead = (s) => isLidar(s) || (!isFloor(s) && Math.abs(((((s.yaw_deg || 0) + 180) % 360) + 360) % 360 - 180) < 90);
  const target = sensors.find((s) => s.name === name);
  if (!target || !ahead(target)) return false;
  return !sensors.some((s) => s.name !== name && s.enabled !== false && ahead(s));
}

/** The colours of the lidar's points (its card in Setup -> Sensors, sensors.yaml points_colour and
 *  near_colour): far = they count, outside the navigation's safety circle; near = inside it;
 *  ignored = outside its field of view, in a blind sector or past its range (always grey). */
export { LIDAR_POINTS };
export function lidarPointColours(sensors) {
  const l = Object.values(sensors || {}).find((s) => s && s.type === 'rplidar_c1') || {};
  const pick = (v, d) => (typeof v === 'string' && COLOUR_RE.test(v) ? v.toLowerCase() : d);
  return { far: pick(l.points_colour, LIDAR_POINTS.far), near: pick(l.near_colour, LIDAR_POINTS.near), ignored: LIDAR_POINTS.ignored };
}

/** Does a ray of the raw scan count (r2_sensors scan_crop keeps it)? angle in radians in the lidar's
 *  own frame: inside +-fov_deg/2, outside every blind sector (mirrored when inverted), within range_max. */
export function rayCounts(s, angle, range) {
  const deg = wrap180(angle * 180 / Math.PI);
  if (Math.abs(deg) > s.fov_deg / 2 + 1e-6) return false;
  if (range > s.range_max) return false;
  for (const [a0, b0] of s.blind_sectors || []) {
    const [a, b] = s.inverted ? [-b0, -a0] : [a0, b0];
    const inside = a <= b ? deg >= a && deg <= b : deg >= a || deg <= b;
    if (inside) return false;
  }
  return true;
}

/** The lidar's points inside the safety circle round the droid (drawn red) and the rest. */
export function splitScan(scan, pose, radius) {
  if (!pose || !(radius > 0)) return { inside: [], outside: scan };
  const inside = [], outside = [];
  for (const p of scan) (Math.hypot(p[0] - pose.x, p[1] - pose.y) < radius ? inside : outside).push(p);
  return { inside, outside };
}
