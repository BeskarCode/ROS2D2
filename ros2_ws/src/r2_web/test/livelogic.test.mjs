// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// Live view: what R2 does and why, its motion, and the warnings list (design 2026-12-19, 7.3 and 12.4).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Alerts, motionLine, runNow, tunedNow, whyLine } from '../www/livelogic.js';

test('whyLine: the reason, and the heading against where R2 faces, left or right', () => {
  const r = whyLine({ state: 'avoiding', why: 'chair ahead', heading: Math.PI / 6 }, 0, 1.2);
  assert.equal(r.text, 'avoiding: chair ahead');
  assert.equal(r.detail, 'heading 30° left · 120 cm free');
  assert.equal(whyLine({ state: 'going', why: '', heading: -Math.PI / 2 }, 0, null).detail, 'heading 90° right');
  assert.equal(whyLine({ state: 'stop', why: 'too close' }, 0, null).detail, '');
  assert.equal(whyLine({}, 0, null).text, 'no data');
  // the heading is in odom: R2 already facing it is straight ahead
  assert.equal(whyLine({ state: 'going', heading: 1 }, 1, null).detail, 'heading ahead');
});

test('motionLine: asked, the real speed from /odom, and the turn, in cm/s and °/s', () => {
  assert.equal(motionLine(0.15, 0.18, 0.2), 'asked 15 cm/s · real 18 cm/s · turn +11°/s');
  assert.equal(motionLine(0, null, -0.1), 'asked 0 cm/s · real — · turn -6°/s');
});

test('a navigator stopping says so once, with its reason', () => {
  const a = new Alerts();
  a.fromNavState({ state: 'going' }, { state: 'stop', why: 'obstacle 30 cm' }, 1000);
  a.fromNavState({ state: 'stop' }, { state: 'stop', why: 'obstacle 30 cm' }, 1100);    // still stopped: nothing new
  assert.deepEqual(a.list().map((x) => [x.text, x.level]), [['stop: obstacle 30 cm', 'bad']]);
  a.fromNavState({ state: 'stop' }, { state: 'going' }, 1200);
  a.fromNavState({ state: 'going' }, { state: 'waiting', why: 'person' }, 1300);
  assert.equal(a.list()[0].text, 'waiting: person');
  assert.equal(a.list()[0].level, 'warn');
});

test('a sensor that goes lost is a warning, once', () => {
  const a = new Alerts();
  a.fromNavState({ state: 'going', lost: [] }, { state: 'going', lost: ['tof_left'] }, 10);
  a.fromNavState({ state: 'going', lost: ['tof_left'] }, { state: 'going', lost: ['tof_left'] }, 20);
  assert.deepEqual(a.list().map((x) => x.text), ['sensor lost: tof_left']);
});

test('a header part going from fine to amber or red is a warning; the first look is not', () => {
  const a = new Alerts();
  a.fromItems(null, [{ key: 'pico', state: 'bad', title: 'Pico' }], 5);
  assert.equal(a.list().length, 0);
  const prev = [{ key: 'pico', state: 'ok', title: 'Pico' }, { key: 'lidar', state: 'ok', title: 'Lidar' }];
  a.fromItems(prev, [{ key: 'pico', state: 'bad', title: 'Pico: not answering' }, { key: 'lidar', state: 'ok', title: 'Lidar' }], 6);
  assert.deepEqual(a.list().map((x) => [x.text, x.level]), [['Pico: not answering', 'bad']]);
});

test('the Mega\'s warning lines become warnings; ordinary ones do not', () => {
  const a = new Alerts();
  for (const [i, l] of ['RUNAWAY: foot stopped', 'impact detected', 'bindings: gave up', 'mode did not confirm', 'ERR bad frame', 'ROS:DOME:40'].entries()) a.fromMegaLine(l, i * 5000);
  assert.equal(a.list().length, 5);
  assert.equal(a.list()[0].text, 'Mega: ERR bad frame');
});

test('the same text within 2 s counts once; the list keeps the newest 50, newest first', () => {
  const a = new Alerts();
  a.fromMegaLine('impact', 0); a.fromMegaLine('impact', 1500); a.fromMegaLine('impact', 3600);
  assert.equal(a.list().length, 2);
  const b = new Alerts();
  for (let i = 0; i < 60; i++) b.push({ text: `n${i}`, level: 'warn' }, i * 3000);
  assert.equal(b.list().length, 50);
  assert.equal(b.list()[0].text, 'n59');
});

test('Tally counts a gesture each time the camera starts seeing it, and knows the last one', async () => {
  const { Tally } = await import('../www/livelogic.js');
  const t = new Tally(['one', 'five', 'like']);
  assert.equal(t.see('five', 1000), true);        // new: counted, the effect plays
  assert.equal(t.see('five', 1200), false);       // the same hand held: not again
  assert.equal(t.see(null, 1400), false);         // hand down
  assert.equal(t.see('five', 1600), true);        // up again: a second time
  assert.equal(t.see('like', 1800), true);
  assert.equal(t.see('wave', 2000), false);       // not one of ours: ignored
  assert.deepEqual(t.counts, { one: 0, five: 2, like: 1 });
  assert.equal(t.last, 'like');
  assert.equal(t.lastAt, 1800);
});

test('every gesture has an icon (and a digit for the finger counts)', async () => {
  const { GESTURE_ICON } = await import('../www/livelogic.js');
  const { GESTURES } = await import('../www/gestureview.js');
  for (const g of GESTURES) assert.match(GESTURE_ICON[g][0], /^fa-/, g);
  assert.equal(GESTURE_ICON.three[1], '3');
  assert.equal(GESTURE_ICON.like[1], '');
});

test('Live shows the gestures and the faces beside the dome dial, with a pop for a new one', () => {
  const h = readFileSync(new URL('../www/index.html', import.meta.url), 'utf8');
  assert.match(h, /<div class="domerow"[\s\S]*?<div class="tally" id="tally"/);
  assert.match(h, /@keyframes tallypop/);
});

test('Live: warnings and the Mega log share a fixed bottom panel with two tabs (one shown at a time)', () => {
  const h = readFileSync(new URL('../www/index.html', import.meta.url), 'utf8');
  assert.match(h, /<section class="card" id="c-alerts">\s*<div class="subtabs" role="tablist" id="bp-tabs">/);
  assert.match(h, /<button type="button" role="tab" data-bp="alerts"/);
  assert.match(h, /<button type="button" role="tab" data-bp="mega"/);
  assert.match(h, /<div class="bp" id="bp-mega" hidden>[\s\S]*id="megalog"/);
  assert.doesNotMatch(h, /<details class="fold"><summary><i class="fa-solid fa-microchip"><\/i> Mega log/);
  const j = readFileSync(new URL('../www/live.js', import.meta.url), 'utf8');
  assert.match(j, /function showBottom\(which\)/);
});

// ---------- which sensor stopped it ----------
import { stoppedText } from '../www/livelogic.js';

test('stoppedText: the sensor, why, and what it read against its limits', () => {
  assert.equal(stoppedText(null), '');
  assert.equal(stoppedText({ sensor: 'tof_floor', why: 'no floor', reading: 0.6, limits: [0.36, 0.45] }),
    'Stopped by tof_floor: no floor (60 cm; the floor is 36 to 45 cm)');
  assert.equal(stoppedText({ sensor: 'tof_floor', why: 'no floor', reading: null, limits: [0.36, 0.45] }),
    'Stopped by tof_floor: no floor (no echo; the floor is 36 to 45 cm)');
  assert.equal(stoppedText({ sensor: 'tof_front', why: 'too close', reading: 0.25, limits: 0.32 }),
    'Stopped by tof_front: too close (25 cm; stops under 32 cm)');
  assert.equal(stoppedText({ sensor: 'memory', why: 'inside the safety circle', reading: 0.5, limits: 0.55 }),
    'Stopped by something it saw a moment ago and no sensor sees now: inside the safety circle (50 cm; stops under 55 cm)');
});

test('Live shows it and lights that sensor, in the navigator\'s modes, Follow and Come here', () => {
  const s = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
  assert.match(s('live.js'), /stoppedText\(stoppedByNow\(\)\)/);
  assert.match(s('navdata.js'), /'\/follow\/state'/);
  assert.match(s('navdata.js'), /stoppedBy: stoppedByNow\(\)/);
  assert.match(s('navmap.js'), /stoppedBy/);
  assert.match(s('navview3d.js'), /stoppedBy/);
});

test('runNow: the mode on with its time and distance, and the last one when it ends', () => {
  assert.equal(runNow(null), null);
  assert.equal(runNow({ on: false, mode: '', s: 0, m: 0 }), null);
  assert.deepEqual(runNow({ on: true, mode: 'forward', s: 241, m: 53.9 }), { on: true, mode: 'forward', time: '4:01', far: '54 m' });
  assert.equal(runNow({ on: false, mode: 'forward', s: 8, m: 0.54 }).far, '54 cm');
});

test('tunedNow: the calibration in use and the saved settings of now, by name', () => {
  const floors = [{ id: 'garden', name: 'Garden' }, { id: 'home', name: 'Home' }];
  assert.equal(tunedNow(null, null), null);
  assert.deepEqual(tunedNow({ floors, calibrated: null }, null), { floor: 'Calibration: none yet', saved: '' });
  const saved = { saved: [{ name: 'Old', changes: [{ name: 'accel' }] }, { name: 'Broken', error: 'x' }, { name: 'Good', changes: [] }] };
  assert.deepEqual(tunedNow({ floors, calibrated: { name: 'Home' } }, saved), { floor: 'Calibration: Home', saved: 'Settings: Good' });
});
