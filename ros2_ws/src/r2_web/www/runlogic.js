// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Runs without the DOM (node --test): a run's row in the list, why it ended, and the maths
// of its graphs (scale, SVG points, the sample under the mouse, the events near it).
import { formatCm } from './units.js';
import { RUN_SERIES } from './palette.js';

const NONE = '—';
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const pad = (n) => String(n).padStart(2, '0');
const ok = (x) => x != null && Number.isFinite(x);

/** The graphs' two colours (asked / measured), from palette.js. */
export const SERIES_COLOURS = { ...RUN_SERIES };

const ENDS = {
  stick: 'you took the stick',
  button: 'switched off with the button',
  disconnected: 'the Mega was disconnected',
  switched: 'another mode started',
  boot: 'the Mega restarted',
  'power off': 'cut short: power off, or the recorder stopped',
  unknown: 'not known',
};

/** Why a run ended, in words. 'pi': the navigation stopped it, with its last reason when there is one. */
export function endText(reason, lastWhy = '') {
  if (reason === 'pi') return lastWhy || 'the navigation stopped it';
  return ENDS[reason] || reason || ENDS.unknown;
}

/** 'm:ss' */
export function duration(s) {
  if (!ok(s)) return NONE;
  const t = Math.round(s);
  return `${Math.floor(t / 60)}:${pad(t % 60)}`;
}

function when(run) {
  let d = ok(run.start) ? new Date(run.start * 1000) : null;
  if (!d) {                                    // not summarized yet: the id is the local start time
    const m = /^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)_/.exec(run.id || '');
    if (!m) return NONE;
    d = new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]);
  }
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

const size = (b) => (b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round((b || 0) / 1e3))} kB`);

/** A run of /api/runs as the list shows it. */
export function runRow(run) {
  const badges = [];
  if (run.sim) badges.push('sim');
  if (run.keep) badges.push('kept');
  return {
    when: when(run),
    mode: run.mode || NONE,
    duration: run.ready ? duration(run.duration_s) : NONE,
    ended: run.ready ? endText(run.end_reason, run.last_why) : 'recording…',
    distance: run.ready ? formatCm(run.distance_m) : NONE,
    size: size(run.bytes),
    badges,
  };
}

/** A y scale for values (nulls left out) on a graph `height` px tall: { min, max, y(v) }.
    The axis takes in 0 (a speed or a distance reads from 0); nothing at all gives 0..1. */
export function scale(values, height) {
  const vs = values.filter(ok);
  let min = vs.length ? Math.min(0, ...vs) : 0;
  let max = vs.length ? Math.max(0, ...vs) : 1;
  if (max === min) max = min + 1;
  return { min, max, y: (v) => height - ((v - min) / (max - min)) * height };
}

const r1 = (x) => Math.round(x * 10) / 10;

/** SVG polyline points for ts/values over a width px wide graph: a list, one string per run of
    values without a null (a gap in the data is a gap in the line). */
export function polyline(ts, values, width, height, sc) {
  const t0 = ts[0] || 0;
  const span = (ts[ts.length - 1] - t0) || 1;
  const out = [];
  let cur = [];
  ts.forEach((t, i) => {
    const v = values[i];
    if (!ok(v)) {
      if (cur.length) out.push(cur);
      cur = [];
      return;
    }
    cur.push(`${r1(((t - t0) / span) * width)},${r1(sc.y(v))}`);
  });
  if (cur.length) out.push(cur);
  return out.map((pts) => (pts.length === 1 ? `${pts[0]} ${pts[0]}` : pts.join(' ')));
}

/** The index of the sample nearest to t (-1 with no samples). */
export function indexAt(ts, t) {
  if (!ts.length) return -1;
  let best = 0;
  for (let i = 1; i < ts.length; i++) if (Math.abs(ts[i] - t) < Math.abs(ts[best] - t)) best = i;
  return best;
}

/** The events within windowS seconds of t. */
export const eventsNear = (events, t, windowS = 1) => events.filter((e) => Math.abs(e.t - t) <= windowS);

/** The nearest of the distance sensors at each sample (null when none sees anything). */
export function nearestRange(ranges, n) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const vs = Object.values(ranges || {}).map((s) => s[i]).filter(ok);
    out.push(vs.length ? Math.min(...vs) : null);
  }
  return out;
}
