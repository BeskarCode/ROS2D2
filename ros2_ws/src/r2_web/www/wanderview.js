// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Navigation page: what Patrol and Free roam's head (the wander node, /wander/state) shows. Pure: node --test.
import { formatCm } from './units.js';

const HEAD = { walk: 'walking', look: 'looking around', greet: 'saying hello', turn_away: 'turning away' };

/** Patrol's circle round where it started, in pixels: {cx, cy, r}, or null (Free roam, no start yet).
 *  toPx(x, y) -> [px, py] and toLen(metres) -> px are the map's. */
export function radiusCircle(st, toPx, toLen) {
  if (!st || st.mode !== 'patrol' || !Array.isArray(st.start) || !st.radius) return null;
  const [cx, cy] = toPx(st.start[0], st.start[1]);
  return { cx, cy, r: toLen(st.radius) };
}

/** What the head is doing, in words ('' with no state). */
export function headLabel(st) {
  if (!st || !st.state) return '';
  return HEAD[st.state] || st.state;
}

const COME = { waiting: 'waiting for someone to stare', called: 'called', turning: 'turning to you',
  approaching: 'coming', arrived: 'arrived', lost: 'lost you' };

/** Come here's state in words, from /come/state ({state, why, stare, distance}); '' with no state.
 *  While waiting it says how long the stare has lasted; while coming, how far the lidar says you are. */
export function comeLabel(st) {
  if (!st || !st.state) return '';
  let t = COME[st.state] || st.state;
  if (st.state === 'waiting' && st.stare > 0) t += ` (stare ${st.stare.toFixed(1)} s)`;
  else if (st.distance != null && ['called', 'turning', 'approaching'].includes(st.state)) t += ` · ${formatCm(st.distance)}`;
  if (st.why && st.state !== 'arrived') t += ` · ${st.why}`;
  return t;
}
