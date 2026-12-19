// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Live view, as pure logic: what R2 does and why (/nav/state), its motion (asked and measured), and
// the warnings worked out in the browser while the page is open (design 2026-12-19, 7.3 and 12.4).
import { formatCm, formatCmPerS } from './units.js';

const deg = (rad) => Math.round(rad * 180 / Math.PI);
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

/** /nav/state in one sentence (text) and, under it, the heading against where R2 faces and the free
 *  room (detail). heading is in odom, like th (R2's yaw); free in m or null. */
export function whyLine(st, th, free) {
  if (!st || !st.state) return { text: 'no data', detail: '' };
  const text = st.why ? `${st.state}: ${st.why}` : st.state;
  const parts = [];
  if (typeof st.heading === 'number') {
    const rel = deg(wrap(st.heading - (th || 0)));
    parts.push(rel === 0 ? 'heading ahead' : `heading ${Math.abs(rel)}° ${rel > 0 ? 'left' : 'right'}`);
  }
  if (free != null && Number.isFinite(free) && parts.length) parts.push(`${formatCm(free)} free`);
  return { text, detail: parts.join(' · ') };
}

/** The speed asked for and the one measured (/odom twist; null: not known), m/s, and the turn, rad/s, as
 *  the console shows them (cm/s and °/s). */
export function motionLine(asked, seen, w) {
  const t = Math.round((w || 0) * 180 / Math.PI);
  return `asked ${formatCmPerS(asked)} · real ${formatCmPerS(seen)} · turn ${t > 0 ? '+' : ''}${t}°/s`;
}

// the navigator states worth a warning, and how bad
const NAV_LEVEL = { stop: 'bad', 'gave up': 'bad', 'no odom': 'bad', 'sensor lost': 'bad', 'no data': 'bad', stuck: 'bad',
  waiting: 'warn' };
const MEGA_WARN = /runaway|impact|gave up|did not confirm|\bERR\b/i;
const MAX = 50, SAME_MS = 2000;

/** The last warnings, newest first: { t, text, level: 'warn' | 'bad' }. */
export class Alerts {
  constructor() { this.items = []; }

  push(ev, now) {
    const last = this.items[0];
    if (last && last.text === ev.text && now - last.t < SAME_MS) return false;
    this.items.unshift({ t: now, text: ev.text, level: ev.level || 'warn' });
    if (this.items.length > MAX) this.items.length = MAX;
    return true;
  }

  list() { return this.items; }

  /** A change of /nav/state into a stop-like state, and each sensor newly lost. */
  fromNavState(prev, cur, now) {
    if (!cur) return;
    const p = prev || {};
    if (cur.state !== p.state && NAV_LEVEL[cur.state]) {
      this.push({ text: cur.why ? `${cur.state}: ${cur.why}` : cur.state, level: NAV_LEVEL[cur.state] }, now);
    }
    const was = new Set(p.lost || []);
    for (const n of cur.lost || []) if (!was.has(n)) this.push({ text: `sensor lost: ${n}`, level: 'bad' }, now);
  }

  /** A header part (headerlogic.itemStates) going from fine to amber or red. prev null: the first look. */
  fromItems(prev, cur, now) {
    if (!prev) return;
    const before = Object.fromEntries(prev.map((i) => [i.key, i.state]));
    for (const i of cur) {
      if (before[i.key] === 'ok' && (i.state === 'warn' || i.state === 'bad')) this.push({ text: i.title, level: i.state }, now);
    }
  }

  /** A /mega/log line the bridge marks as trouble. */
  fromMegaLine(line, now) {
    if (MEGA_WARN.test(line)) this.push({ text: `Mega: ${line}`, level: /runaway|impact|\bERR\b/i.test(line) ? 'bad' : 'warn' }, now);
  }
}
