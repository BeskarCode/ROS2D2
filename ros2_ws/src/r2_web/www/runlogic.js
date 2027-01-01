// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Runs without the DOM (node --test): a run's row in the list, why it ended, and the maths
// of its graphs (scale, SVG points, the sample under the mouse, the events near it).
import { formatDriven, formatFar } from './units.js';
import { RUN_SERIES } from './palette.js';

const NONE = '—';
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const pad = (n) => String(n).padStart(2, '0');
const ok = (x) => x != null && Number.isFinite(x);
// min/max by a loop: Math.min(...v) overflows the stack past ~100 000 values (an hour of every sensor)
const lo = (v) => v.reduce((a, b) => (b < a ? b : a), Infinity);
const hi = (v) => v.reduce((a, b) => (b > a ? b : a), -Infinity);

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

/** A long time: '45 s', '12 min', '2 h 05 min'. */
export function longTime(s) {
  if (!ok(s)) return NONE;
  if (s < 60) return `${Math.round(s)} s`;
  const min = Math.round(s / 60);
  return min < 60 ? `${min} min` : `${Math.floor(min / 60)} h ${pad(min % 60)} min`;
}

/** What R2 has driven by itself (/api/runs "totals") as rows: all of it first, then each mode, the longest time first. */
export function totalRows(t) {
  if (!t || !t.runs) return [];
  const row = (name, x) => ({ name, runs: String(x.runs), time: longTime(x.s), far: formatFar(x.m), longest: `${duration(x.longest_s)} · ${formatFar(x.longest_m)}` });
  const modes = Object.entries(t.modes || {}).sort((a, b) => b[1].s - a[1].s);
  return [row('All', t), ...modes.map(([m, x]) => row(m, x))];
}

/** When a run started, in this browser's time; null when it cannot be told. */
export function runDate(run) {
  if (ok(run.start)) return new Date(run.start * 1000);
  const m = /^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)_/.exec(run.id || '');   // not summarized yet: the id is the local start time
  return m ? new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]) : null;
}

function when(run) {
  const d = runDate(run);
  return d ? `${d.getDate()} ${MONTHS[d.getMonth()]} ${pad(d.getHours())}:${pad(d.getMinutes())}` : NONE;
}

// The finder: a calendar, filters and an order over the runs of /api/runs.
const FULL_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export const WEEKDAYS = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'];
const dayKey = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
/** The day a run belongs to: '2026-12-31' ('' when it cannot be told). */
export const runDay = (run) => { const d = runDate(run); return d ? dayKey(d) : ''; };
/** '2026-12-31' -> '31 Dec 2026' */
export const dayText = (key) => { const [y, m, d] = key.split('-').map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };

/** The runs inside every limit given (metres and seconds, both ends included; null: no limit). A run with
    no measure yet is left out as soon as its measure is asked about. day: only that one. */
export function filterRuns(runs, { day = null, minM = null, maxM = null, minS = null, maxS = null } = {}) {
  const inside = (v, a, b) => (a == null && b == null) || (ok(v) && (a == null || v >= a) && (b == null || v <= b));
  return runs.filter((r) => (!day || runDay(r) === day) && inside(r.distance_m, minM, maxM) && inside(r.duration_s, minS, maxS));
}

const SORT_BY = { date: (r) => runDate(r)?.getTime(), distance: (r) => r.distance_m, time: (r) => r.duration_s };
/** A new list in order of 'date', 'distance' or 'time'; the same value: newest first; no value: at the end. */
export function sortRuns(runs, by = 'date', down = true) {
  const of = SORT_BY[by], date = SORT_BY.date;
  return [...runs].sort((a, b) => {
    const x = of(a), y = of(b);
    if (!ok(x) || !ok(y)) return ok(x) ? -1 : ok(y) ? 1 : 0;
    return (down ? y - x : x - y) || (date(b) || 0) - (date(a) || 0);
  });
}

/** A month (0-11) as the calendar shows it: { title, lead, days: [{ key, day, runs, level }] }. lead: the empty
    cells before the 1st (Monday first). level: 0 with no runs, 1-4 by how many next to the busiest day of them all. */
export function monthDays(runs, year, month) {
  const count = {};
  for (const r of runs) { const k = runDay(r); if (k) count[k] = (count[k] || 0) + 1; }
  const most = Math.max(1, ...Object.values(count));
  const days = Array.from({ length: new Date(year, month + 1, 0).getDate() }, (_, i) => {
    const key = dayKey(new Date(year, month, i + 1)), n = count[key] || 0;
    return { key, day: i + 1, runs: n, level: Math.ceil((n / most) * 4) };
  });
  return { title: `${FULL_MONTHS[month]} ${year}`, lead: (new Date(year, month, 1).getDay() + 6) % 7, days };
}

const size = (b) => (b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round((b || 0) / 1e3))} kB`);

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
    distance: run.ready ? formatDriven(run.distance_m) : NONE,
    size: size(run.bytes),
    badges,
  };
}

/** A y scale for values (nulls left out) on a graph `height` px tall: { min, max, y(v) }.
    The axis takes in 0 (a speed or a distance reads from 0); nothing at all gives 0..1. */
export function scale(values, height) {
  const vs = values.filter(ok);
  let min = vs.length ? Math.min(0, lo(vs)) : 0;
  let max = vs.length ? Math.max(0, hi(vs)) : 1;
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

/** The graphs' share (%) of the room they split with the map, with the divider at x: 25 to 80, so neither disappears. */
export const splitAt = (x, left, right) => Math.min(80, Math.max(25, Math.round(((x - left) / ((right - left) || 1)) * 1000) / 10));

/** The index of the sample nearest to t (-1 with no samples). */
export function indexAt(ts, t) {
  if (!ts.length) return -1;
  let best = 0;
  for (let i = 1; i < ts.length; i++) if (Math.abs(ts[i] - t) < Math.abs(ts[best] - t)) best = i;
  return best;
}

/** What the recorded runs take now, against the limits (/api/runs "limits"). */
export function limitsText({ runs, bytes, kept }) {
  const take = bytes >= 1e6 && bytes < 1e9 ? `${Math.round(bytes / 1e6)} MB` : size(bytes);
  return `${runs} run${runs === 1 ? '' : 's'}, ${take} now${kept ? `, and ${kept} kept` : ''}`;
}

/** The index of the first sample at or after t (the last one past the end, -1 with no samples). */
export function sampleFrom(ts, t) {
  const i = ts.findIndex((x) => x >= t - 1e-9);
  return i < 0 ? ts.length - 1 : i;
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

/** The navigator's states that mean R2 is not driving (as run_summary.py's STOP_STATES). */
export const STOP_STATES = ['waiting', 'stuck', 'gave up', 'sensor lost', 'no data', 'stop', 'localization lost'];

/** The decision strip: runs of the same nav state as sample index ranges (no state -> no segment). */
export function decisionSegments(ts, navState) {
  const out = [];
  const st = navState || [];
  for (let i = 0; i < Math.min(ts.length, st.length); i++) {
    const s = st[i];
    const last = out[out.length - 1];
    if (s && last && last.state === s && last.i1 === i - 1) last.i1 = i;
    else if (s) out.push({ i0: i, i1: i, state: s, stop: STOP_STATES.includes(s) });
  }
  return out;
}

/** The index of the last event, of any kind, at or before t: what the list marks (-1 before the first). */
export function eventAt(events, t) {
  let best = -1;
  (events || []).forEach((e, k) => { if (e.t <= t + 1e-9) best = k; });
  return best;
}

/** The navigator's decision in force at t: the last nav/stop event at or before it, or null. */
export function decisionAt(events, t) {
  let best = null;
  for (const e of events || []) if ((e.kind === 'nav' || e.kind === 'stop') && e.t <= t + 1e-9) best = e;
  return best;
}

/** The decision panel's table: every distance sensor (and the lidar when the decision lists it).
 *  raw from the series at i; filtered and limit (where that sensor stops R2: /nav/state's stops,
 *  0 = never) from the decision; limits = the sensor whose reading (filtered, else raw) is under its
 *  stop distance, the deepest under it when several; inside = raw inside the safety radius.
 *  floors: the sensors that look down at the floor (never "inside"; they also stop R2 when they read
 *  more than FLOOR_FAR_X times their stop distance: no floor). Lidar first, then by name.
 *  A run that says it itself wins over all that: decision.stopped_by (who stopped R2, null: nobody) and
 *  decision.floor (each floor sensor's own limits then: the row's band). */
export const FLOOR_FAR_X = 1.75;     // runs from before 2026-12-24 (no floor limits in them): the ratio R2 used then

export function sensorRows(decision, ranges, i, radius, floors = new Set()) {
  const stops = decision?.stops || {}, filtered = decision?.filtered || {};
  const names = Object.keys(ranges || {});
  if ('lidar' in stops && !names.includes('lidar')) names.push('lidar');
  names.sort((a, b) => (a === 'lidar' ? -1 : b === 'lidar' ? 1 : a.localeCompare(b)));
  const num = (v) => (ok(v) ? v : null);
  const rows = names.map((name) => {
    const raw = num(ranges?.[name]?.[i]);
    const band = decision?.floor?.[name];
    const floor = !!band || floors.has(name);
    return { name, raw, filtered: num(filtered[name]), limit: num(stops[name]), limits: false, floor,
      inside: !floor && raw != null && ok(radius) && raw < radius, ...(band ? { band } : {}) };
  });
  if (decision && 'stopped_by' in decision) {
    for (const r of rows) r.limits = r.name === decision.stopped_by?.sensor;
    return rows;
  }
  const reading = (r) => r.filtered ?? r.raw;
  const under = rows.filter((r) => r.limit > 0 && reading(r) != null
    && (reading(r) < r.limit || (r.floor && reading(r) > r.limit * FLOOR_FAR_X)));
  if (under.length) under.reduce((a, b) => (reading(b) - b.limit < reading(a) - a.limit ? b : a)).limits = true;
  return rows;
}

/** The lidar sample nearest t, as points in R2's frame (x ahead, y left), or null without a scan. */
export function scanAt(scan, t, mount = null) {
  if (!scan?.t?.length) return null;
  const i = indexAt(scan.t, t);
  const a0 = scan.angle_min[i], step = scan.angle_step[i];
  const points = [];
  (scan.ranges[i] || []).forEach((r, k) => {
    if (!ok(r) || r <= 0) return;
    const a = a0 + k * step;
    points.push([r * Math.cos(a), r * Math.sin(a)]);
  });
  return { i, points: mount ? toWorld(points, mount.x, mount.y, mount.yaw) : points };
}

/** R2-frame points -> the odometry frame at pose (x, y, yaw). */
export function toWorld(points, x, y, yaw) {
  const c = Math.cos(yaw), s = Math.sin(yaw);
  return points.map(([px, py]) => [x + c * px - s * py, y + s * px + c * py]);
}

/** R2's pose { x, y, yaw } at t, between the samples either side of it (the one that has a pose when
 *  the other has none), or null. A scan is drawn from where R2 was when it was taken. */
export function poseAt(series, t) {
  const ts = series.t || [];
  const at = (i) => (ok(series.x?.[i]) && ok(series.y?.[i])
    ? { x: series.x[i], y: series.y[i], yaw: ok(series.yaw?.[i]) ? series.yaw[i] : 0 } : null);
  const k = sampleFrom(ts, t);
  const b = at(k), a = k > 0 && ts[k] > t ? at(k - 1) : b;
  if (!a || !b) return a || b;
  const f = a === b ? 0 : (t - ts[k - 1]) / (ts[k] - ts[k - 1]);
  const turn = Math.atan2(Math.sin(b.yaw - a.yaw), Math.cos(b.yaw - a.yaw));     // the short way round
  return { x: a.x + f * (b.x - a.x), y: a.y + f * (b.y - a.y), yaw: a.yaw + f * turn };
}

/** Where the lidar is on R2, { x, y, yaw }: what the run says, else (runs from before 2026-12-31) what Setup -> Sensors says now. */
export function lidarMount(header, sensors) {
  if (header?.lidar && ok(header.lidar.yaw)) return header.lidar;
  const l = Object.values(sensors || {}).find((s) => String(s.type || '').startsWith('rplidar'));
  return l && ok(l.yaw_deg) ? { x: l.x || 0, y: l.y || 0, yaw: l.yaw_deg * Math.PI / 180 } : { x: 0, y: 0, yaw: 0 };
}

/** The nearest lidar point within 30 deg of R2's front at each sample, from the run's scans (one a second): for the
 *  runs whose own front_m took the lidar as looking ahead. */
export function frontFrom(ts, scan, mount) {
  const each = (scan?.t || []).map((_, i) => {
    let best = null;
    (scan.ranges[i] || []).forEach((r, k) => {
      const a = scan.angle_min[i] + k * scan.angle_step[i] + mount.yaw;
      if (ok(r) && r > 0 && Math.cos(a) >= Math.cos(Math.PI / 6) - 1e-9 && (best == null || r < best)) best = r;
    });
    return best;
  });
  return ts.map((t) => (each.length ? each[indexAt(scan.t, t)] : null));
}

export const MAP_RANGE_M = 4;                 // farther than this a scan's points are too spread to say much

/** Each scan's points where R2 was when it was taken: [[[x, y], ...], ...], one list a scan (what the map is
 *  drawn from as the run goes on). A scan with no pose gives none. */
export function scanCloud(series, scan, mount = null) {
  return (scan?.t || []).map((t) => {
    const p = poseAt(series, t), s = p && scanAt(scan, t, mount);
    return s ? toWorld(s.points.filter(([x, y]) => Math.hypot(x, y) <= MAP_RANGE_M), p.x, p.y, p.yaw) : [];
  });
}

/** The samples a key press moves the cursor: 1, -1, or 0 for another key, one a field
 *  uses itself or a browser shortcut (Alt+left: Back). */
export function arrowStep(ev) {
  if (ev.altKey || ev.ctrlKey || ev.metaKey || ev.target?.closest?.('select, input')) return 0;
  return ev.key === 'ArrowRight' ? 1 : ev.key === 'ArrowLeft' ? -1 : 0;
}

/** The play button's clock: from t0 at `speed` times real time, stopping at t1. */
export function playClock(t0, t1, speed) {
  let startMs = 0;
  const at = (nowMs) => Math.min(t1, t0 + ((nowMs - startMs) / 1000) * speed);
  return { start(nowMs) { startMs = nowMs; }, at, done: (nowMs) => at(nowMs) >= t1 };
}

/** The top view's square box (m) round R2's path: at least minM a side, 10 % margin; null without a path. */
export function fitBox(xs, ys, minM = 3) {
  const px = [], py = [];
  for (let i = 0; i < Math.min(xs.length, ys.length); i++) if (ok(xs[i]) && ok(ys[i])) { px.push(xs[i]); py.push(ys[i]); }
  if (!px.length) return null;
  const [x0, x1, y0, y1] = [lo(px), hi(px), lo(py), hi(py)];
  const size = Math.max(minM, Math.max(x1 - x0, y1 - y0) * 1.2);
  return { x0: (x0 + x1) / 2 - size / 2, y0: (y0 + y1) / 2 - size / 2, size };
}

const mb = (n) => (n / 1e6).toFixed(1);
/** What has come of a run: { text, part } (part 0 to 1, null when the Pi does not say how long it is). */
export function loadText(n, all) {
  if (!all) return { text: `Loading the run… ${mb(n)} MB`, part: null };
  const part = Math.min(1, n / all);
  return { text: `Loading the run… ${Math.round(part * 100)} % (${mb(n)} of ${mb(all)} MB)`, part };
}
