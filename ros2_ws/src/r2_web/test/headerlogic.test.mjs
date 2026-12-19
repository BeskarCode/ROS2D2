// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { iconClass, itemStates, legacyHref, loadBars, modePills } from '../www/headerlogic.js';
import { statusPills } from '../www/statuspills.js';

const now = 100000;
const all = { ros: true, mega: true, picoAt: now - 500, pico: { connected: true, firmware: '0.3.0', commit: 'abc' },
  scanAt: now - 300, cams: { cam1: now - 400 }, auto: false, mode: '', track: false,
  pads: { mega: true, supported: true, F: 'real', D: 'real' },
  imu: { connected: true, levelled: true, in_use: true }, imuAt: now - 200 };
const byKey = (list) => Object.fromEntries(list.map((p) => [p.key, p]));

test('itemStates: the parts in order, each with an icon, a title and where to set it', () => {
  const items = itemStates(all, now);
  assert.deepEqual(items.map((x) => x.key), ['run', 'hw', 'ros', 'mega', 'pico', 'lidar', 'imu', 'cam', 'padF', 'padD']);
  for (const x of items) assert.ok(x.icon.startsWith('fa-') && x.title, x.key);
  const k = byKey(items);
  assert.equal(k.pico.href, '#config/system');
  assert.equal(k.imu.href, '#config/sensors/imu');
  assert.equal(k.cam.href, '#config/cameras');
});

test('itemStates: all fine → every state ok and every icon quiet grey', () => {
  const k = byKey(itemStates(all, now));
  for (const key of ['ros', 'mega', 'pico', 'lidar', 'imu', 'cam', 'padF', 'padD']) {
    assert.equal(k[key].state, 'ok', key);
    assert.equal(iconClass(k[key].state), 'fine', key);
  }
  assert.equal(k.run.state, 'unknown');           // not asked yet: not known
  assert.equal(k.hw.state, 'unknown');
  assert.equal(iconClass('unknown'), 'fine');
});

test('a foot pad real and a dome pad none → padF ok, padD off', () => {
  const k = byKey(itemStates({ ...all, pads: { mega: true, supported: true, F: 'real', D: 'none' } }, now));
  assert.equal(k.padF.state, 'ok');
  assert.equal(k.padD.state, 'off');
  assert.equal(iconClass('off'), 'off');
});

test('Pico not heard for 4 s → bad; never heard → unknown', () => {
  assert.equal(byKey(itemStates({ ...all, picoAt: now - 4000 }, now)).pico.state, 'bad');
  assert.equal(byKey(itemStates({ ...all, picoAt: null }, now)).pico.state, 'unknown');
  assert.equal(iconClass('bad'), 'bad');
});

test('the IMU: fresh and levelled ok, not levelled warn, silent or with an error bad', () => {
  const imu = (over, at = now - 200) => byKey(itemStates({ ...all, imu: { ...all.imu, ...over }, imuAt: at }, now)).imu.state;
  assert.equal(imu({}), 'ok');
  assert.equal(imu({ levelled: false }), 'warn');
  assert.equal(imu({}, now - 4000), 'bad');
  assert.equal(imu({ connected: false }), 'bad');
  assert.equal(imu({ error: 'no frames' }), 'bad');
  assert.equal(imu({ in_use: false }), 'off');
  assert.equal(byKey(itemStates({ ...all, imu: null, imuAt: null }, now)).imu.state, 'unknown');
});

test('the simulation is amber, a simulated dome too; no camera at all is off', () => {
  const k = byKey(itemStates({ ...all, run: 'sim', simdome: true, cams: {} }, now));
  assert.equal(k.run.state, 'warn');
  assert.equal(k.simdome.state, 'warn');
  assert.equal(k.cam.state, 'off');
  assert.equal(byKey(itemStates({ ...all, run: 'real' }, now)).run.state, 'ok');
});

test('legacyHref: until the one-page console, the new places open the pages of today', () => {
  assert.equal(legacyHref('#config/system'), 'setup.html#system');
  assert.equal(legacyHref('#config/sensors'), 'setup.html#sensors');
  assert.equal(legacyHref('#config/sensors/imu'), 'setup.html#imu');
  assert.equal(legacyHref('#config/cameras'), 'setup.html#cameras');
  assert.equal(legacyHref('#config/modes'), 'setup.html#modes');
  assert.equal(legacyHref(undefined), undefined);
});

test('loadBars: the Pico without mem (older firmware) → no data, never an error', () => {
  const k = byKey(loadBars(null, { c0: 12, c1: 48, temp_c: 31.2, mem: null }));
  assert.equal(k['pico-mem'].value, null);
  assert.equal(k['pico-mem'].state, 'none');
  assert.equal(k['pico-c1'].value, 48);
  assert.equal(k['pico-c1'].state, 'fine');
  assert.equal(k['pi-cpu'].state, 'none');      // no api/system yet
  assert.deepEqual(loadBars(null, null).map((b) => b.key),
    ['pi-cpu', 'pi-ram', 'pi-temp', 'pico-c0', 'pico-c1', 'pico-temp', 'pico-mem']);
});

test('loadBars: the same zones as the System rings', () => {
  const sys = (cpu, used, temp) => ({ cpu: [cpu, cpu], mem: { total: 100, available: 100 - used }, temp_c: temp });
  assert.equal(byKey(loadBars(sys(10, 50, 72), null))['pi-temp'].state, 'warn');
  assert.equal(byKey(loadBars(sys(95, 50, 50), null))['pi-cpu'].state, 'bad');
  const k = byKey(loadBars(sys(10, 50, 50), { c0: 1, c1: 2, temp_c: 30, mem: 92 }));
  assert.equal(k['pi-ram'].state, 'fine');
  assert.equal(k['pi-ram'].value, 50);
  assert.equal(k['pico-mem'].state, 'bad');
});

test('modePills: one automatic mode at most, plus face tracking', () => {
  assert.deepEqual(modePills({ auto: false, mode: 'forward', track: false }), []);
  const two = modePills({ auto: true, mode: 'forward', track: true });
  assert.deepEqual(two.map((p) => [p.key, p.text]), [['mode', 'Go forward'], ['track', 'Face tracking']]);
  assert.equal(modePills({ auto: true, mode: 'gestures', gesture: 'come here' })[0].text, 'Gestures · come here');
  assert.equal(modePills({ auto: true, mode: 'gestures', gesture: 'watching' })[0].text, 'Gestures');
});

test('the phone keeps its nine pills, the same as before', () => {
  assert.deepEqual(statusPills(all, now).map((x) => x.key), ['run', 'hw', 'ros', 'mega', 'navs', 'pico', 'lidar', 'cam', 'mode']);
});

import { headerView } from '../www/headerlogic.js';

test('headerView: what statusbar.js draws comes from here, titles and all', () => {
  const st = { ...all, auto: true, mode: 'forward', pico: { ...all.pico, telemetry: { c0: 12, c1: 48, temp_c: 31.2, mem: null } } };
  const v = headerView(st, { cpu: [95], mem: { total: 100, available: 50 }, temp_c: 50 }, now);
  assert.deepEqual(v.modes.map((m) => m.text), ['Go forward']);
  const icons = byKey(v.icons);
  assert.equal(icons.pico.cls, 'st-fine');
  assert.equal(icons.pico.href, 'setup.html#system');            // today's pages until phase 2
  assert.match(icons.pico.title, /^Pico: 0\.3\.0/);
  const bars = byKey([...v.pi, ...v.pico]);
  assert.equal(bars['pi-cpu'].cls, 'bar-bad');
  assert.equal(bars['pi-cpu'].title, 'Pi CPU: 95 %');
  assert.equal(bars['pi-cpu'].fill, 0.95);
  assert.equal(bars['pico-mem'].title, 'Pico memory used: no data (Pico firmware older than 2026-12-19)');
  assert.equal(bars['pico-mem'].fill, 0);
  assert.equal(bars['pico-temp'].title, 'Pico temperature: 31 °C');
  assert.ok(bars['pico-temp'].fill > 0 && bars['pico-temp'].fill < 1);
});
