// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';
import { FAR_GOALS, TIME_GOALS, bestRun, byDay, goalText, leftText, records, total, trophies } from '../www/goallogic.js';

const at = (d, h) => new Date(2026, 11, d, h).getTime() / 1000;
const RUNS = [{ id: 'c', mode: 'patrol', start: at(31, 14), s: 284.1, m: 20 }, { id: 'a', mode: 'forward', start: at(28, 10), s: 70, m: 12 },
  { id: 'b', mode: 'forward', start: at(31, 9), s: 200, m: 43.4 }];

test('a trophy is for the first run that got there, and stays', () => {
  const t = trophies(RUNS, TIME_GOALS, 's');
  assert.deepEqual(t.map((x) => x.won?.id ?? null), ['a', 'b', null, null, null]);
  assert.equal(goalText('s', t[2].goal), '5 min');
  assert.equal(leftText('s', t[2].left), '0:16 to go');
  assert.deepEqual(trophies(RUNS, FAR_GOALS, 'm').map((x) => x.won?.id ?? null), ['a', 'b', null, null, null]);
  assert.equal(leftText('m', trophies(RUNS, FAR_GOALS, 'm')[2].left), '7 m to go');
  assert.equal(leftText('m', 0.2), '1 m to go');                        // never 0 before it is won
  assert.equal(trophies([], TIME_GOALS, 's')[0].part, 0);
});
test('the total of all the runs', () => {
  const t = total(RUNS);
  assert.deepEqual([t.runs, +t.s.toFixed(1), +t.m.toFixed(1)], [3, 554.1, 75.4]);
  assert.deepEqual(total([]), { runs: 0, s: 0, m: 0 });
});
test('records by mode, and the days', () => {
  assert.equal(bestRun([], 's'), null);
  assert.deepEqual(records(RUNS).map((r) => [r.mode, r.time.id, r.far.id]), [['all', 'c', 'b'], ['forward', 'b', 'b'], ['patrol', 'c', 'c']]);
  assert.equal(records(RUNS.slice(1)).length, 1);                         // one mode only: not said twice
  const [today, before] = byDay(RUNS);
  assert.deepEqual([today.runs, today.time.id, today.far.id, before.runs], [2, 'c', 'b', 1]);
});
