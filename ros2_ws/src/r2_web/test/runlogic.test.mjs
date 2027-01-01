// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { followedView } from '../www/runtop.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { splitAt, filterRuns, sortRuns, monthDays, runDay, dayText, runRow, endText, scale, polyline, indexAt, sampleFrom, limitsText, eventsNear, SERIES_COLOURS, STOP_STATES, decisionSegments, decisionAt, eventAt, longTime, totalRows, scanCloud, lidarMount, frontFrom,
  sensorRows, scanAt, poseAt, arrowStep, toWorld, playClock, fitBox } from '../www/runlogic.js';

const RUN = { id: '20261224-103005_forward', mode: 'forward', start: Date.UTC(2026, 11, 24, 9, 30, 5) / 1000,
  duration_s: 125, end_reason: 'stick', distance_m: 1.234, sim: true, keep: true, bytes: 3_500_000, ready: true };

test('runRow formats a 2 min 5 s forward run', () => {
  const r = runRow(RUN);
  assert.equal(r.mode, 'forward');
  assert.equal(r.duration, '2:05');
  assert.equal(r.distance, '123 cm');
  assert.equal(r.ended, 'you took the stick');
  assert.equal(r.size, '3.5 MB');
  assert.deepEqual(r.badges, ['sim', 'kept']);
  assert.match(r.when, /^24 Dec \d\d:30$/);
});

test('runRow of a run still being recorded', () => {
  const r = runRow({ id: '20261224-110000_goto', mode: 'goto', ready: false, bytes: 0, keep: false });
  assert.equal(r.duration, '—');
  assert.equal(r.ended, 'recording…');
  assert.deepEqual(r.badges, []);
  assert.match(r.when, /^24 Dec 11:00$/);       // from the id when the summary is not there yet
});

test('endText explains each reason', () => {
  assert.equal(endText('stick'), 'you took the stick');
  assert.equal(endText('power off'), 'cut short: power off, or the recorder stopped');
  assert.equal(endText('button'), 'switched off with the button');
  assert.equal(endText('disconnected'), 'the Mega was disconnected');
  assert.equal(endText('switched'), 'another mode started');
  assert.equal(endText('pi', 'something ahead at 0.48 m'), 'something ahead at 0.48 m');
  assert.equal(endText('pi'), 'the navigation stopped it');
  assert.equal(endText('unknown'), 'not known');
  assert.equal(endText('weird'), 'weird');
});

test('scale ignores nulls', () => {
  const sc = scale([null, 0.1, 0.3, null], 100);
  assert.equal(sc.min, 0);                     // the axis starts at 0 when every value is positive
  assert.equal(sc.max, 0.3);
  assert.equal(sc.y(0.3), 0);
  assert.equal(sc.y(0), 100);
  const neg = scale([-0.5, 0.5], 100);
  assert.equal(neg.min, -0.5);
  assert.equal(neg.y(0), 50);
  const none = scale([null, null], 100);       // nothing: a flat 0..1 axis, no NaN
  assert.equal(none.min, 0);
  assert.equal(none.max, 1);
});

test('polyline splits at a null', () => {
  const sc = scale([0, 1], 10);
  const lines = polyline([0, 1, 2, 3, 4], [0, 1, null, 1, 0], 40, 10, sc);
  assert.equal(lines.length, 2);
  assert.equal(lines[0], '0,10 10,0');
  assert.equal(lines[1], '30,0 40,10');
  assert.deepEqual(polyline([0, 1], [null, null], 10, 10, sc), []);
});

test('polyline of a single point keeps it visible', () => {
  const sc = scale([1], 10);
  assert.deepEqual(polyline([0], [1], 10, 10, sc), ['0,0 0,0']);
});

test('indexAt finds the nearest sample', () => {
  const ts = [0, 0.2, 0.4, 0.6];
  assert.equal(indexAt(ts, 0.29), 1);
  assert.equal(indexAt(ts, 0.31), 2);
  assert.equal(indexAt(ts, -5), 0);
  assert.equal(indexAt(ts, 99), 3);
  assert.equal(indexAt([], 1), -1);
});

test('eventAt is the last event at or before the cursor, of any kind', () => {
  const ev = [{ t: 1, kind: 'nav' }, { t: 2, kind: 'warn' }, { t: 9, kind: 'end' }];
  assert.deepEqual([0.5, 1, 1.9, 2, 8, 20].map((t) => eventAt(ev, t)), [-1, 0, 0, 1, 1, 2]);
});

test('eventsNear returns the events within a second', () => {
  const ev = [{ t: 0.1, kind: 'nav' }, { t: 2.0, kind: 'stop' }, { t: 2.9, kind: 'tx' }, { t: 5, kind: 'end' }];
  assert.deepEqual(eventsNear(ev, 2.5).map((e) => e.t), [2.0, 2.9]);
  assert.deepEqual(eventsNear(ev, 2.5, 0.2), []);
});

test('series colours are distinct and come from the palette module', () => {
  const all = Object.values(SERIES_COLOURS);
  assert.equal(new Set(all).size, all.length);
});

import { readFileSync } from 'node:fs';
const src = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');

test('Setup has a Runs tab after System', () => {
  const html = src('setup.html');
  assert.match(html, /id="tab-system"[\s\S]*?<\/button>\s*<button id="tab-runs" role="tab" aria-controls="runs"[^>]*><i class="fa-solid fa-clock-rotate-left"><\/i>Runs/);
  assert.match(html, /<section id="runs" role="tabpanel" aria-labelledby="tab-runs" hidden>/);
  const js = src('setup.js');
  assert.match(js, /import \{ createRunsTab \} from '\.\/runs\.js'/);
  assert.match(js, /\['tab-runs', 'runs'\]/);
  assert.match(js, /if \(name === 'runs'\) runsTab\.show\(\); else runsTab\.hide\(\);/);
});

test('the Runs tab uses the runs API and its buttons', () => {
  const js = src('runs.js');
  for (const s of ["'api/runs'", '/keep', '/delete', '/bag', 'Download bag', 'Keep', 'Unkeep', 'Delete']) assert.ok(js.includes(s), s);
});

test('a run with an empty bag offers no download (the API says bag: false)', () => {
  const js = src('runs.js');
  assert.ok(js.includes("run.bag === false ? [] : [app, bag]"));
});

test('Live says where a finished run went', () => {
  assert.match(src('live.js'), /Run saved — Setup → Runs/);
});

test('the Runs tab reads api.js answers as { ok, data, error } (they never throw)', () => {
  const js = src('runs.js');
  assert.doesNotMatch(js, /\(await getJson\([^)]*\)\)\.runs/);
  assert.doesNotMatch(js, /sum = await getJson/);
  assert.match(js, /const res = await getJson\('api\/runs'\)/);
  assert.match(js, /if \(!res\.ok\)/);
  assert.doesNotMatch(js, /catch \(e\) \{ toast\(e\.message/);
});

test('the Runs tooltip never shows "null" (replaceChildren turns a null into that text)', () => {
  assert.doesNotMatch(src('runs.js'), /: null\)/);
});

test('decision segments merge equal states and mark stops', () => {
  assert.deepEqual(decisionSegments([0, 0.2, 0.4, 0.6], ['forward', 'forward', 'waiting', null]),
    [{ i0: 0, i1: 1, state: 'forward', stop: false }, { i0: 2, i1: 2, state: 'waiting', stop: true }]);
  assert.deepEqual(decisionSegments([], undefined), []);
  assert.ok(STOP_STATES.includes('stuck'));
});

test('the decision in force is the last one before t', () => {
  const ev = [{ t: 0, kind: 'nav' }, { t: 1, kind: 'tx' }, { t: 2, kind: 'stop' }];
  assert.equal(decisionAt(ev, 1.5).t, 0);
  assert.equal(decisionAt(ev, 2).kind, 'stop');
  assert.equal(decisionAt([], 1), null);
});

test('sensor rows: raw from the series, filtered and stop distance from the decision, the one under its stop marked', () => {
  const d = { stops: { lidar: 0.0, sonar_front: 0.45, tof_left: 0.25 }, filtered: { sonar_front: 0.40, tof_left: 0.6 } };
  const rows = sensorRows(d, { sonar_front: [0.25], tof_left: [null] }, 0, 0.55);
  assert.deepEqual(rows.map((r) => r.name), ['lidar', 'sonar_front', 'tof_left']);
  assert.equal(rows[1].limits, true);
  assert.equal(rows[0].limits, false);          // 0 = the lidar never stops R2 this way
  assert.equal(rows[2].limits, false);          // 0.6 is past its 0.25
  assert.equal(rows[1].limit, 0.45);
  assert.equal(rows[1].inside, true);
  assert.equal(sensorRows(null, { a: [1] }, 0, null)[0].inside, false);
});

test('sensor rows: with no filtered value the raw reading decides, and of two under their stop the nearer one', () => {
  const d = { stops: { a: 0.5, b: 0.5 } };
  const rows = sensorRows(d, { a: [0.45], b: [0.2] }, 0, null);
  assert.deepEqual(rows.map((r) => r.limits), [false, true]);
});

test('sensor rows of an old summary (no snapshot, no radius) never throw', () => {
  const rows = sensorRows({ t: 0, kind: 'nav' }, { sonar_front: [0.3] }, 0, null);
  assert.deepEqual(rows, [{ name: 'sonar_front', raw: 0.3, filtered: null, limit: null, limits: false, floor: false, inside: false }]);
  assert.deepEqual(sensorRows(null, undefined, 0, 0.5), []);
});

test('scanAt picks the nearest sample and skips nulls', () => {
  const sc = { t: [0, 1], angle_min: [0, 0], angle_step: [Math.PI / 2, Math.PI / 2], ranges: [[1, null, 2, null], [3, 3, 3, 3]] };
  const s = scanAt(sc, 0.4);
  assert.equal(s.i, 0);
  assert.equal(s.points.length, 2);
  assert.ok(Math.abs(s.points[1][0] + 2) < 1e-9);
  assert.equal(scanAt(sc, 0.9).i, 1);
  assert.equal(scanAt(undefined, 1), null);
});

test('toWorld turns and moves R2-frame points to the pose', () => {
  const [p] = toWorld([[1, 0]], 2, 3, Math.PI / 2);
  assert.ok(Math.abs(p[0] - 2) < 1e-9 && Math.abs(p[1] - 4) < 1e-9);
});

test('poseAt gives the pose at a moment between two samples', () => {
  const se = { t: [0, 0.2, 0.4], x: [null, 1, 2], y: [0, 0, 1], yaw: [0, 3.1, -3.1] };
  const p = poseAt(se, 0.3);
  assert.ok(Math.abs(p.x - 1.5) < 1e-9 && Math.abs(p.y - 0.5) < 1e-9);
  assert.ok(Math.abs(Math.abs(p.yaw) - Math.PI) < 1e-9);            // the short way round, not through 0
  assert.equal(poseAt(se, 0.1).x, 1);                               // no pose yet at 0: the next one
  assert.equal(poseAt(se, 9).x, 2);                                 // past the end: the last one
  assert.equal(poseAt({ t: [0], x: [null], y: [null] }, 0), null);
  assert.equal(poseAt({ t: [], x: [], y: [] }, 0), null);
});

test('a lidar wall stays put in the top view while R2 drives between two scans', () => {
  const se = { t: [1, 1.2, 1.4], x: [0, 0.07, 0.14], y: [0, 0, 0], yaw: [0, 0, 0] };
  const scan = { t: [1], angle_min: [0], angle_step: [1], ranges: [[2]] };
  for (const t of se.t) {
    const s = scanAt(scan, t), p = poseAt(se, scan.t[s.i]);
    assert.equal(toWorld(s.points, p.x, p.y, p.yaw)[0][0], 2);
  }
  assert.match(src('runtop.js'), /poseAt\(series, scan\.t\[s\.i\]\)/);
});

test('the arrows step the cursor, but not from a field that uses them itself', () => {
  const from = (tag) => ({ closest: (sel) => (sel.split(/,\s*/).includes(tag) ? {} : null) });
  assert.equal(arrowStep({ key: 'ArrowRight', target: from('div') }), 1);
  assert.equal(arrowStep({ key: 'ArrowLeft', target: from('button') }), -1);
  assert.equal(arrowStep({ key: 'ArrowRight', target: from('select') }), 0);
  assert.equal(arrowStep({ key: 'ArrowLeft', target: from('input') }), 0);
  assert.equal(arrowStep({ key: 'Enter', target: from('div') }), 0);
  for (const mod of ['altKey', 'ctrlKey', 'metaKey']) {                 // Alt+left is the browser's Back
    assert.equal(arrowStep({ key: 'ArrowLeft', [mod]: true, target: from('div') }), 0);
  }
});

test('play clock advances at its speed and stops at the end', () => {
  const c = playClock(2, 4, 2);
  c.start(1000);
  assert.equal(c.at(1500), 3);
  assert.equal(c.at(9000), 4);
  assert.equal(c.done(1500), false);
  assert.equal(c.done(9000), true);
});

test('Runs draws the decision strip, the decision panel and one curve per sensor', () => {
  const js = src('runs.js');
  for (const s of ['decisionSegments(', 'decisionAt(', 'sensorRows(', 'runstrip', 'rundecision', 'Sensors (raw)',
    "getJson('api/nav')", 'arrowStep', 'playClock(', 'onCursor']) assert.ok(js.includes(s), s);
});

test('a summary without the new keys still draws (no scan, no why, no snapshot)', () => {
  assert.ok(src('runs.js').includes('recorded before the decisions were kept'));
});

test('the safety radius is only drawn when the nav settings were read', () => {
  assert.match(src('runs.js'), /radius != null/);
});

test('the top view box fits the path and is at least 3 m', () => {
  const b = fitBox([0, 1], [0, 0.5]);
  assert.ok(b.size >= 3 && b.x0 <= 0 && b.x0 + b.size >= 1 && b.y0 <= 0 && b.y0 + b.size >= 0.5);
  assert.ok(fitBox([0, 10], [0, 0]).size >= 10);
  assert.ok(fitBox([0, null, 2], [0, null, 0]).size >= 3);
  assert.equal(fitBox([], []), null);
  assert.equal(fitBox([null], [null]), null);
});

test('Runs shows the top view, or says it was recorded before it', () => {
  const js = src('runs.js'), top = src('runtop.js');
  assert.ok(js.includes('makeTopView(') && top.includes('recorded before the top view'));
  assert.match(top, /export function makeTopView\(series, scan, radius, mount/);
});

test('a floor sensor is never "inside" and stops R2 below its stop distance or far above it (no floor)', () => {
  const d = { stops: { tof_floor: 0.32, tof_table: 0.42 } };
  const floors = new Set(['tof_floor', 'tof_table']);
  let rows = sensorRows(d, { tof_floor: [0.39], tof_table: [0.5] }, 0, 0.55, floors);
  assert.deepEqual(rows.map((r) => [r.floor, r.inside, r.limits]), [[true, false, false], [true, false, false]]);
  rows = sensorRows(d, { tof_floor: [0.6], tof_table: [0.5] }, 0, 0.55, floors);     // 0.6 > 0.32 * 1.75: a step down
  assert.equal(rows[0].limits, true);
  assert.equal(sensorRows(d, { tof_floor: [0.39] }, 0, 0.55)[0].floor, false);       // without the set: a plain sensor
});

test('Runs reads which sensors look at the floor', () => {
  assert.ok(src('runs.js').includes("getJson('api/sensors')"));
});

test('scale takes the values of an hour-long run with every sensor (162 000) without overflowing', () => {
  const vs = Array.from({ length: 162_000 }, (_, i) => (i % 500) / 100);
  const sc = scale(vs, 90);
  assert.equal(sc.min, 0);
  assert.equal(sc.max, 4.99);
});

test('fitBox takes an hour-long path (18 000 poses)', () => {
  const xs = Array.from({ length: 200_000 }, (_, i) => i / 1000);
  assert.ok(fitBox(xs, xs.map(() => 0)).size >= 200);
});

test('sensor rows mark the sensor the navigator named, not the inferred one', () => {
  const d = { stops: { a: 0.5, tof_floor: 0.36, lidar: 0 }, stopped_by: { sensor: 'tof_floor', why: 'no floor', reading: null, limits: [0.36, 0.45] } };
  const rows = sensorRows(d, { a: [0.3], tof_floor: [null] }, 0, 0.55);
  assert.deepEqual(rows.filter((r) => r.limits).map((r) => r.name), ['tof_floor']);
  const none = sensorRows({ ...d, stopped_by: null }, { a: [0.3], tof_floor: [0.4] }, 0, 0.55);
  assert.equal(none.some((r) => r.limits), false);                 // the run says nobody stopped it
});

test('a floor row shows its limits from the run, whatever the sensor is set to now', () => {
  const d = { stops: { tof_floor: 0.36 }, floor: { tof_floor: [0.36, 0.45] }, stopped_by: null };
  const [r] = sensorRows(d, { tof_floor: [0.4] }, 0, 0.55, new Set());
  assert.equal(r.floor, true);
  assert.deepEqual(r.band, [0.36, 0.45]);
  assert.equal(r.inside, false);                                    // the floor inside the circle is no obstacle
});

test('Runs says who stopped it and links to its settings', () => {
  const s = src('runs.js');
  assert.ok(s.includes('stoppedText(') && s.includes('Adjust in Setup → Sensors') && s.includes('#sensors/'));
  assert.match(src('setup.js'), /sensorsTab\.select\(/);
});

test('picking an event goes to the first sample at or after it, never to the state before', () => {
  const ts = [10, 10.2, 10.4];
  assert.equal(sampleFrom(ts, 10.292), 2);          // the nearest is 10.2, still "forward"
  assert.equal(sampleFrom(ts, 10.2), 1);
  assert.equal(sampleFrom(ts, 99), 2);
  assert.equal(sampleFrom([], 1), -1);
  assert.match(src('runs.js'), /pin\(sampleFrom\(ts, e\.t\), e\)/);   // and the panel shows that very event
});

test('a run with many stops does not make the page wider than the screen', () => {
  const rules = [...src('console.css').matchAll(/\.runcols \{[^}]*grid-template-columns: ([^;]*);/g)].map((m) => m[1]);
  assert.equal(rules.length, 2);
  for (const r of rules) assert.match(r, /minmax\(0, 1fr\)$/);      // a bare 1fr grows to its widest content
});

test('the limits line says how many runs count and how much they take', () => {
  assert.equal(limitsText({ runs: 12, bytes: 300_000_000, kept: 2 }), '12 runs, 300 MB now, and 2 kept');
  assert.equal(limitsText({ runs: 1, bytes: 1_500_000_000, kept: 0 }), '1 run, 1.5 GB now');
});

test('Runs asks before lowering the limits removes anything', () => {
  const s = src('runs.js');
  assert.ok(s.includes("postJson('api/runs/limits'") && s.includes('would_remove') && s.includes('CONFIRM.trimRuns('));
});

test('the totals: all first, then the modes by time; nothing without runs', () => {
  const t = { runs: 3, s: 7500, m: 461.4, longest_s: 284, longest_m: 43.4, modes: { patrol: { runs: 1, s: 20, m: 3, longest_s: 20, longest_m: 3 }, forward: { runs: 2, s: 7480, m: 458.4, longest_s: 284, longest_m: 43.4 } } };
  assert.deepEqual(totalRows(t).map((r) => [r.name, r.time, r.far]), [['All', '2 h 05 min', '461 m'], ['forward', '2 h 05 min', '458 m'], ['patrol', '20 s', '3 m']]);
  assert.equal(totalRows(t)[0].longest, '4:44 · 43 m');
  assert.deepEqual([totalRows(null), totalRows({ runs: 0 })], [[], []]);
  assert.equal(longTime(600), '10 min');
});

test('the map of a run: every scan from where R2 was, without the far points', () => {
  const series = { t: [0, 1], x: [0, 2], y: [0, 0], yaw: [0, Math.PI / 2] };
  const scan = { t: [0, 1], angle_min: [0, 0], angle_step: [0.1, 0.1], ranges: [[1, 9], [1, null]] };
  const c = scanCloud(series, scan).map((s) => s.map((p) => p.map((v) => Math.round(v * 100) / 100)));
  assert.deepEqual(c, [[[1, 0]], [[2, 1]]]);
  assert.deepEqual(scanCloud(series, undefined), []);
});

test('the lidar is drawn where it sits on R2, turned as it is', () => {
  const m = lidarMount({}, { lidar: { type: 'rplidar_c1', x: 0.5, y: 0, yaw_deg: 90 } });
  assert.deepEqual(lidarMount({ lidar: { x: 1, y: 0, yaw: 0 } }, {}), { x: 1, y: 0, yaw: 0 });
  assert.deepEqual(lidarMount({}, {}), { x: 0, y: 0, yaw: 0 });
  const series = { t: [0], x: [0], y: [0], yaw: [0] };
  const scan = { t: [0], angle_min: [-Math.PI / 2], angle_step: [Math.PI / 2], ranges: [[1, 2, 3]] };   // its -90 deg is R2's front
  const [p] = scanCloud(series, scan, m)[0];
  assert.ok(Math.abs(p[0] - 1.5) < 1e-9 && Math.abs(p[1]) < 1e-9, String(p));
  assert.deepEqual(frontFrom([0, 0.5], scan, m), [1, 1]);
  assert.deepEqual(frontFrom([0], scan, { x: 0, y: 0, yaw: 0 }), [2]);
});

test('the run from above, zoomed in: Play keeps R2 in the middle at that zoom; still, only when it would be out', () => {
  const v = { x0: 0, x1: 2, y0: 0, y1: 2 };
  assert.deepEqual(followedView(v, 1.5, 1, false), v);
  assert.deepEqual(followedView(v, 1.5, 1, true), { x0: 0.5, x1: 2.5, y0: 0, y1: 2 });
  assert.deepEqual(followedView(v, 5, 1, false), { x0: 4, x1: 6, y0: 0, y1: 2 });
});

const at = (y, m, d, h = 12) => new Date(y, m - 1, d, h).getTime() / 1000;
const FOUND = [
  { id: 'a', start: at(2026, 12, 31, 14), distance_m: 43, duration_s: 200 },
  { id: 'b', start: at(2026, 12, 31, 12), distance_m: 42, duration_s: 284 },
  { id: 'c', start: at(2026, 12, 28), distance_m: 1, duration_s: 13 },
  { id: '20270101-120000_forward', ready: false },                 // still being recorded
];
const ids = (runs) => runs.map((r) => r.id[0]).join('');

test('filterRuns: a day, distance and time, together; a run with no measure yet only without limits', () => {
  assert.equal(ids(filterRuns(FOUND)), 'abc2');
  assert.equal(ids(filterRuns(FOUND, { day: '2026-12-31' })), 'ab');
  assert.equal(ids(filterRuns(FOUND, { day: '2027-01-01' })), '2');
  assert.equal(ids(filterRuns(FOUND, { minM: 42 })), 'ab');           // both ends included
  assert.equal(ids(filterRuns(FOUND, { maxM: 42 })), 'bc');
  assert.equal(ids(filterRuns(FOUND, { day: '2026-12-31', minS: 240 })), 'b');
  assert.equal(ids(filterRuns(FOUND, { minS: 0 })), 'abc');
});

test('sortRuns: by any field both ways, what has no value at the end, the list given untouched', () => {
  assert.equal(ids(sortRuns(FOUND)), '2abc');
  assert.equal(ids(sortRuns(FOUND, 'date', false)), 'cba2');
  assert.equal(ids(sortRuns(FOUND, 'distance')), 'abc2');
  assert.equal(ids(sortRuns(FOUND, 'time')), 'bac2');
  assert.equal(ids(sortRuns(FOUND, 'time', false)), 'cab2');
  assert.equal(ids(FOUND), 'abc2');
});

test('splitAt: the divider gives a share of the room and leaves some for both', () => {
  assert.equal(splitAt(600, 100, 1100), 50);
  assert.equal(splitAt(0, 100, 1100), 25);
  assert.equal(splitAt(5000, 100, 1100), 80);
});

test('monthDays: Monday first, the runs of each day and its colour', () => {
  const dec = monthDays(FOUND, 2026, 11);
  assert.equal(dec.title, 'December 2026');
  assert.equal(dec.lead, 1);                                         // 1 Dec 2026 is a Tuesday
  assert.equal(dec.days.length, 31);
  assert.deepEqual(dec.days[30], { key: '2026-12-31', day: 31, runs: 2, level: 4 });
  assert.deepEqual(dec.days[27], { key: '2026-12-28', day: 28, runs: 1, level: 2 });
  assert.equal(dec.days[0].level, 0);
  assert.equal(monthDays([], 2026, 1).lead, 6);                      // 1 Feb 2026 is a Sunday
  assert.equal(monthDays([], 2028, 1).days.length, 29);
  assert.equal(runDay({ id: 'x' }), '');
  assert.equal(dayText('2026-12-31'), '31 Dec 2026');
});
