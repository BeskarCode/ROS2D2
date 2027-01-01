// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The trophies of Setup -> Goals, without the page: from /api/goals' runs [{ id, mode, start (s), s, m, here }].
// A trophy is for one run: that long, or that far, by itself, with nobody touching the controller.
import { duration } from './runlogic.js';
import { formatFar } from './units.js';

export const KEY = { time: 's', far: 'm' };                             // the runs' fields
export const TIME_GOALS = [1, 3, 5, 10, 15].map((min) => min * 60);     // s
export const FAR_GOALS = [10, 25, 50, 100, 250];                        // m

/** [{ goal, won: the first run that got there or null, part: 0..1 of the way for the best one, left }] */
export function trophies(runs, goals, key) {
  const old = [...runs].sort((a, b) => a.start - b.start);
  const best = old.reduce((x, r) => Math.max(x, r[key] || 0), 0);
  return goals.map((goal) => ({ goal, won: old.find((r) => r[key] >= goal) || null, part: Math.min(1, best / goal), left: Math.max(0, goal - best) }));
}
/** The run with the most of key (the first one of a tie), or null. */
export const bestRun = (runs, key) => runs.reduce((x, r) => ((r[key] || 0) > (x ? x[key] : 0) ? r : x), null);

const dayOf = (r) => { const d = new Date(r.start * 1000); return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime(); };
/** The days R2 drove by itself, the newest first: [{ day (ms), runs, s, m, time: its longest run, far: its furthest }] */
export function byDay(runs) {
  const days = new Map();
  for (const r of runs) days.set(dayOf(r), [...(days.get(dayOf(r)) || []), r]);
  const sum = (v, k) => v.reduce((a, r) => a + (r[k] || 0), 0);
  return [...days].sort((a, b) => b[0] - a[0]).map(([day, v]) => ({ day, runs: v.length, s: sum(v, KEY.time), m: sum(v, KEY.far), time: bestRun(v, KEY.time), far: bestRun(v, KEY.far) }));
}
/** All R2 has driven by himself: { runs, s, m } */
export const total = (runs) => runs.reduce((t, r) => ({ runs: t.runs + 1, s: t.s + (r.s || 0), m: t.m + (r.m || 0) }), { runs: 0, s: 0, m: 0 });
/** The records: all the modes first, then each one: [{ mode, time, far }] */
export function records(runs) {
  const modes = [...new Set(runs.map((r) => r.mode))].sort();
  return [{ mode: 'all', runs }, ...(modes.length > 1 ? modes.map((mode) => ({ mode, runs: runs.filter((r) => r.mode === mode) })) : [])]
    .map(({ mode, runs: v }) => ({ mode, time: bestRun(v, KEY.time), far: bestRun(v, KEY.far) }));
}
export const goalText = (key, goal) => (key === KEY.time ? `${goal / 60} min` : formatFar(goal));
export const valueText = (key, v) => (key === KEY.time ? duration(v) : formatFar(v));
/** What is still missing: rounded up, so that it never says 0 before the trophy is won. */
export const leftText = (key, left) => `${valueText(key, Math.ceil(left))} to go`;
