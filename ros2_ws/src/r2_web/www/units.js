// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// What the console shows for a length, a speed or an acceleration (node --test): centimetres, cm/s and cm/s².
// ROS and the YAML files keep metres, as ROS does; the conversion happens only here, on the way to the screen.

const NONE = '—';
const bad = (x) => x == null || !Number.isFinite(x);

/** A distance given in metres, as text in cm: '3.5 cm' under 10 cm (no '.0'), a whole number above ('42 cm'). */
export function formatCm(m, { none = NONE } = {}) {
  if (bad(m)) return none;
  const cm = m * 100;
  return Math.abs(cm) < 10 ? `${Math.round(cm * 10) / 10} cm` : `${Math.round(cm)} cm`;
}

/** What R2 has driven, in all ('461 m') or in a run, and the runs' distance filter: the only distances not in cm, 46100 cm says nothing. */
export const FAR_UNIT = 'm';
export const formatFar = (m) => (bad(m) ? NONE : `${Math.round(m)} ${FAR_UNIT}`);

/** What R2 drove in one run: '196 m', with a decimal under 10 m ('3.8 m'). */
export const formatDriven = (m) => (bad(m) || m >= 9.95 ? formatFar(m) : `${Math.round(m * 10) / 10} ${FAR_UNIT}`);

/** Like formatCm, but a value that is not a whole cm keeps one decimal ('12.5 cm', '13 cm'): for 0.5 cm steps. */
export function formatCmHalf(m, { none = NONE } = {}) {
  if (bad(m)) return none;
  const cm = Math.round(m * 1000) / 10;
  return Number.isInteger(cm) ? formatCm(m) : `${cm} cm`;
}

/** A speed given in m/s, as text in cm/s ('15 cm/s'). */
export function formatCmPerS(mps) {
  return bad(mps) ? NONE : `${Math.round(mps * 100)} cm/s`;
}

const SCALE = { m: 'cm', 'm/s': 'cm/s', 'm/s²': 'cm/s²' };
/** How a field's SI unit looks on screen: { factor, unit }. Anything else (°, s, tries) is left alone. */
export function uiScale(unit) {
  return unit in SCALE ? { factor: 100, unit: SCALE[unit] } : { factor: 1, unit };
}

/** A value in the field's SI unit -> the number the screen shows. */
export const toUi = (f, v) => Math.round(v * uiScale(f.unit).factor * 1e6) / 1e6;
/** The number on the screen -> the field's SI unit (4 decimals, so that fromUi(f, toUi(f, v)) === v on every step). */
export const fromUi = (f, x) => Math.round((x / uiScale(f.unit).factor) * 1e4) / 1e4;
