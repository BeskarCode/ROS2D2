// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';
import { changeRows, compareRows, needRestart, readExport } from '../www/savedcfg.js';

test('what loading would change, in the words and units of the page', () => {
  const rows = changeRows([{ name: 'max_speed', now: 0.35, saved: 0.3 }, { name: 'auto_turn_start', now: 20, saved: 14 },
    { name: 'wander.turn_every_s', now: [8, 20], saved: [5, 10] }, { name: 'allow_reverse', now: true, saved: false }, { name: 'body.front', now: 0.58, saved: null }]);
  assert.deepEqual(rows.map((r) => [r.now, r.saved]), [['35 cm/s', '30 cm/s'], ['20', '14'], ['8 to 20 s', '5 to 10 s'], ['on', 'off'], ['0.58', '–']]);
  assert.equal(rows[0].label, 'top speed');
  assert.equal(rows[2].label, 'Patrol: new course every');
});
test('only what the navigator reads at the start asks for a restart', () => {
  assert.equal(needRestart([{ name: 'max_speed' }, { name: 'auto_turn_start' }, { name: 'wander.pause_s' }]), false);
  assert.equal(needRestart([{ name: 'body.front' }]), true);
});
test('readExport: only a file exported from ROS2D2', () => {
  assert.equal(readExport('{"kind":"ROS2D2 motion settings","name":"Home"}').file.name, 'Home');
  for (const t of ['', '[]', 'null', '{"name":"x"}', '{"kind":"ROS2D2 motion settings"}']) assert.match(readExport(t).error, /not settings exported/);
});

test('compareRows: every setting of two sets, the calibration first, and which differ', () => {
  const { motors, rest } = compareRows({ 'wander.radius': 2, accel: 0.25, auto_start: 0 }, { 'wander.radius': 2, accel: 0.4, auto_start: 0 });
  assert.deepEqual(motors.map((r) => [r.a, r.b, r.same]), [['25 cm/s²', '40 cm/s²', false], ['0', '0', true]]);
  assert.equal(rest.length, 1);
  assert.equal(rest[0].same, true);
});
