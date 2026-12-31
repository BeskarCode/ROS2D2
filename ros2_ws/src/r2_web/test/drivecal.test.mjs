// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { nextTest, settingRows, valueRows } from '../www/drivecal.js';

test('a test shows what was measured, with the kept one beside it', () => {
  assert.deepEqual(valueRows({ speed: 0.25, creep: 0.1 }), [{ label: 'Speed', now: '25 cm/s', before: null }]);
  assert.equal(valueRows({ speed: 0.25 }, { speed: 0.2 })[0].before, '20 cm/s');
  assert.deepEqual(valueRows(undefined), []);
});
test('the settings, now and new', () => {
  const [a, b] = settingRows([{ name: 'max_speed', now: 0.35, new: 0.2 }, { name: 'auto_start', now: 0, new: 0 }, { name: 'who', now: 1, new: 2 }]);
  assert.deepEqual([a.now, a.next, a.same, b.same], ['35 cm/s', '20 cm/s', false, true]);
});
test('every setting the Pi may give has a name here', () => {
  const py = readFileSync(new URL('../../r2_nav/r2_nav/drive_store.py', import.meta.url), 'utf8');
  const names = [...py.slice(py.indexOf('NAV = ('), py.indexOf('MAX_S')).matchAll(/"([a-z_]+)"/g)].map((m) => m[1]);
  assert.equal(names.length, 11);
  assert.equal(settingRows(names.map((name) => ({ name, now: 1, new: 2 }))).length, 11);
});
test('the next test is the first one with nothing kept', () => {
  const T = [{ id: 'a' }, { id: 'b' }];
  assert.equal(nextTest(T, { a: {} }), 'b');
  assert.equal(nextTest(T, { a: {}, b: {} }), null);
});
