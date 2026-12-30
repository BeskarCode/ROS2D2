// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Navigation page: what Patrol and Free roam's head (the wander node, /wander/state) shows. Pure: node --test.
import { formatCm, formatCmPerS } from './units.js';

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

const EXPLORE = { waiting: 'getting ready', exploring: 'exploring', strolling: 'all seen, still going round', returning: 'going back', done: 'finished', stopped: 'stopped' };

/** Explore's state in words, from /explore/state ({state, why, seconds}). st null: nothing comes from its
 *  node, which only runs with the map on. */
export function exploreLabel(st) {
  if (!st || !st.state) return 'needs the map on: Setup → Motion → Map and route → New map';
  const s = Math.round(st.seconds || 0);
  const time = s ? ` · ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` : '';
  return `${EXPLORE[st.state] || st.state}${time}${st.why ? ` · ${st.why}` : ''}`;
}

const STATE_CLASS = { going: 'ok', arrived: 'ok', forward: 'ok', avoiding: 'warn', turning: 'warn', reversing: 'warn', waiting: 'warn',
  searching: 'warn', stop: 'bad', 'gave up': 'bad', 'no data': 'bad', 'sensor lost': 'bad', 'no odom': 'bad' };

/** The navigator's state card, in plain words: the state, its colour class ('ok' | 'warn' | 'bad' | ''), why,
 *  and one line with the speed, the tries, the lidar points and (when known) how far the nearest thing is. */
export function navStateView(st, { scanPoints, free }) {
  const state = st.state || '?';
  const parts = [`driving ${formatCmPerS(st.v ?? 0)}, ${Math.round((st.w ?? 0) * 180 / Math.PI)}°/s`,
    `tries ${st.tries ?? 0}`, `lidar ${scanPoints} points`];
  if (free != null) parts.push(`${formatCm(free)} free`);
  return { state, cls: STATE_CLASS[state] || '', why: st.why || '', line: parts.join(' · ') };
}
