// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { briefOf, checkRows, editRows, editedValues, floorFor, nameOf, floorText, liveRows, nextTest, settingRows, valueRows } from '../www/drivecal.js';
import { floorArt, hasArt } from '../www/driveart.js';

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
test('what is measured while it records, and dashes before the sensors speak', () => {
  assert.ok(liveRows({}).every((r) => r.now === '–'));
  const r = Object.fromEntries(liveRows({ speed: 0.2, rate: 0.5, turned_deg: -95, moved: 0.4, drive: 15, turn: -30 }).map((x) => [x.label, x.now]));
  assert.deepEqual([r.Speed, r.Turning, r.Turned, r['Turn power']], ['20 cm/s', '29°/s left', '95° right', '30']);
});
test('each thing a test expects: seen, not yet or not that', () => {
  assert.deepEqual(checkRows([{ what: 'a', state: 'ok' }, { what: 'b', state: 'bad' }, { what: 'c', state: 'wait' }, { what: 'd', state: '?' }]).map((c) => c.state), ['ok', 'bad', 'wait', 'wait']);
  assert.deepEqual(checkRows(undefined), []);
});
test('the list says the two figures that matter', () => {
  assert.equal(briefOf({ turn_start: 43, rate: 0.64, creep: 0.1, turned_deg: 109 }), 'Turns at 37°/s · Power to start turning 43');
  assert.equal(briefOf(undefined), '');
});
test('every test of the Pi has its moving drawing', () => {
  const py = readFileSync(new URL('../../r2_nav/r2_nav/drive_calib.py', import.meta.url), 'utf8');
  const ids = [...py.matchAll(/^ {4}Test\("([a-z_]+)"/gm)].map((m) => m[1]);
  assert.equal(ids.length, 12);
  for (const id of ids) { assert.ok(hasArt(id), id); assert.ok(!/NaN|undefined/.test(floorArt(id)), id); }
});
test('the list says which floor is in use', () => {
  const f = { id: 'garden', name: 'Garden', tests: 3 };
  assert.equal(floorText(f, 12, ['garden']), 'Garden (3 of 12) · in use');
  assert.equal(floorText(f, 12, undefined), 'Garden (3 of 12)');
});

test('by hand: the units of the page, the limits, and only what changed', () => {
  const rows = editRows([{ name: 'accel', now: 0.25, limits: [0.1, 0.5], usual: null }, { name: 'auto_start', now: 13, limits: [4, 20], usual: 0 }]);
  assert.deepEqual([rows[0].value, rows[0].min, rows[0].max, rows[0].unit], [25, 10, 50, 'cm/s²']);
  assert.deepEqual(editedValues(rows, {}), { values: {}, bad: [] });
  assert.deepEqual(editedValues(rows, { accel: '30,5', auto_start: '13' }), { values: { accel: 0.305 }, bad: [] });
  assert.deepEqual(editedValues(rows, { accel: 25, auto_start: '0' }), { values: { auto_start: 0 }, bad: [] });
  assert.deepEqual(editedValues(rows, { accel: '90', auto_start: 'x' }).bad.length, 2);
});

test('from Saved settings: the floor with their name, and the name to save under', () => {
  assert.equal(floorFor([{ id: 'home', name: 'Home' }], ' home '), 'home');
  assert.equal(floorFor([{ id: 'home', name: 'Home' }], 'Garden'), null);
  assert.deepEqual([nameOf({ name: 'Home (edited)' }), nameOf(null)], ['Home', '']);
});
