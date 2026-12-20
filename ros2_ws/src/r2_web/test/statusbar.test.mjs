// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { headerParts, statusPills } from '../www/statuspills.js';

const now = 100000;
const all = { ros: true, mega: true, picoAt: now - 500, pico: { connected: true, firmware: '0.3.0', commit: 'abc' },
  scanAt: now - 300, cams: { cam1: now - 400 }, auto: false, mode: '', track: false,
  pads: { mega: true, supported: true, F: 'real', D: 'real' } };
const byKey = (list) => Object.fromEntries(list.map((p) => [p.key, p]));

test('the same ten pills in order: real droid or simulation first, then "Name: state"', () => {
  const p = statusPills(all, now);
  assert.deepEqual(p.map((x) => x.key), ['run', 'hw', 'wifi', 'ros', 'mega', 'navs', 'pico', 'lidar', 'cam', 'mode']);
  const k = byKey(p);
  assert.equal(k.ros.text, 'ROS: connected'); assert.equal(k.ros.cls, 'ok');
  assert.equal(k.mega.text, 'Mega: connected');
  assert.equal(k.navs.text, 'Navs: foot real · dome real'); assert.equal(k.navs.cls, 'ok');
  assert.equal(k.pico.text, 'Pico: 0.3.0');               // short: the version only
  assert.equal(k.lidar.text, 'Lidar: scanning');
  assert.equal(k.cam.text, 'Camera: online');
  assert.equal(k.mode.text, 'Mode: off'); assert.equal(k.mode.cls, '');
});

test('things gone go red; nothing known yet is neutral', () => {
  const k = byKey(statusPills({ ...all, ros: false, mega: false, picoAt: now - 5000, scanAt: now - 9000, cams: { cam1: now - 9000 } }, now));
  assert.equal(k.ros.text, 'ROS: not connected'); assert.equal(k.ros.cls, 'bad');
  assert.equal(k.mega.text, 'Mega: not connected'); assert.equal(k.mega.cls, 'bad');
  assert.equal(k.pico.text, 'Pico: not connected'); assert.equal(k.pico.cls, 'bad');
  assert.equal(k.lidar.text, 'Lidar: no scans'); assert.equal(k.lidar.cls, 'warn');
  assert.equal(k.cam.text, 'Camera: offline'); assert.equal(k.cam.cls, 'bad');
  const fresh = byKey(statusPills({ ros: null }, now));
  assert.equal(fresh.ros.text, 'ROS: …'); assert.equal(fresh.cam.text, 'Camera: none');
});

test('two cameras: how many answer', () => {
  const k = byKey(statusPills({ ...all, cams: { cam1: now - 100, cam2: now - 9000 } }, now));
  assert.equal(k.cam.text, 'Cameras: 1 of 2 online'); assert.equal(k.cam.cls, 'warn');
});

test('mode: the automatic one on, or face tracking', () => {
  assert.equal(byKey(statusPills({ ...all, auto: true, mode: 'patrol' }, now)).mode.text, 'Mode: Patrol');
  assert.equal(byKey(statusPills({ ...all, auto: true, mode: 'patrol' }, now)).mode.cls, 'ok');
  assert.equal(byKey(statusPills({ ...all, track: true }, now)).mode.text, 'Mode: face tracking');
});

test('a source never heard after the wait (time 0) reads as gone, not as unknown', () => {
  const k = Object.fromEntries(statusPills({ ...all, picoAt: 0, scanAt: 0 }, now).map((p) => [p.key, p]));
  assert.equal(k.pico.text, 'Pico: not connected');
  assert.equal(k.lidar.text, 'Lidar: no scans');
});

test('each pill takes you to the Setup tab about it', () => {
  const k = Object.fromEntries(statusPills(all, now).map((p) => [p.key, p]));
  assert.equal(k.pico.href, 'setup.html#system');
  assert.equal(k.lidar.href, 'setup.html#sensors');
  assert.equal(k.cam.href, 'setup.html#cameras');
  assert.equal(k.mode.href, 'setup.html#modes');
});

test('navs: which controller is on each slot, real or the console virtual one', () => {
  const navs = (pads) => byKey(statusPills({ ...all, pads }, now)).navs;
  const on = { mega: true, supported: true };
  assert.equal(navs({ ...on, F: 'real', D: 'virtual' }).text, 'Navs: foot real · dome virtual');
  assert.equal(navs({ ...on, F: 'real', D: 'virtual' }).cls, 'ok');
  assert.equal(navs({ ...on, F: 'none', D: 'virtual' }).text, 'Navs: foot none · dome virtual');
  assert.equal(navs({ ...on, F: 'none', D: 'virtual' }).cls, 'warn');     // one missing
  assert.equal(navs({ ...on, F: 'none', D: 'none' }).text, 'Navs: none');
  assert.equal(navs({ ...on, F: 'none', D: 'none' }).cls, 'bad');
});

test('navs: not known yet, no Mega, or a firmware that does not say', () => {
  const navs = (pads) => byKey(statusPills({ ...all, pads }, now)).navs;
  assert.equal(navs(undefined).text, 'Navs: …'); assert.equal(navs(undefined).cls, '');
  assert.equal(navs({ mega: false, supported: null, F: 'none', D: 'none' }).text, 'Navs: …');
  assert.equal(navs({ mega: true, supported: false, F: 'none', D: 'none' }).text, 'Navs: ?');
  assert.equal(navs({ mega: true, supported: false, F: 'none', D: 'none' }).cls, '');
});

test('mode pill: Free roam', () => {
  assert.equal(byKey(statusPills({ ...all, auto: true, mode: 'free' }, now)).mode.text, 'Mode: Free roam');
});

test('the same header on every page, the current one marked', () => {
  for (const p of ['console', 'nav', 'setup']) {
    const h = headerParts(p);
    assert.deepEqual(h.logo, { src: 'ros2d2-logo.png', alt: 'ROS2D2', href: './' });
    assert.deepEqual(h.links.map((l) => l.text), ['Live', 'Setup']);      // no Manual link (owner, 2026-12-20)
    assert.equal(h.links.filter((l) => l.on).length, 1);
  }
});

test('the header keeps the Astromech Spain logo; the old page names are Live', () => {
  assert.equal(headerParts('nav').links.find((l) => l.on).text, 'Live');
  assert.equal(headerParts('setup').astromech.src, 'astromech-spain-logo.png');
  assert.ok(!headerParts('setup').links.some((l) => l.id === 'manual'));
});

test('the simulated dome pill only while the tracker turns a simulated dome', () => {
  assert.equal(statusPills(all, now).some((p) => p.key === 'simdome'), false);
  const k = byKey(statusPills({ ...all, simdome: true }, now));
  assert.equal(k.simdome.text, 'simulated dome'); assert.equal(k.simdome.cls, 'warn');
});

test('hardware pill: the profile, or "Hardware: …" until it is known', () => {
  const k = byKey(statusPills({ ...all, hw: 'pi5_8gb' }, now));
  assert.equal(k.hw.text, 'Pi 5 8 GB');
  assert.equal(statusPills({ ...all, hw: 'pi5_8gb' }, now)[1].key, 'hw');
  assert.equal(byKey(statusPills(all, now)).hw.text, 'Hardware: …');
});

test('the WiFi pill: this browser\'s link to the Pi, by its bitrate (the Pi 4 AP gives no dBm)', async () => {
  const { wifiPill } = await import('../www/statuspills.js');
  assert.equal(wifiPill(undefined).text, 'WiFi: …');
  assert.deepEqual([wifiPill({ mode: 'ap', you: { tx_mbit: 72.2 } }).cls, wifiPill({ mode: 'ap', you: { tx_mbit: 72.2 } }).text], ['ok', 'WiFi: 72 Mbit/s']);
  assert.equal(wifiPill({ mode: 'ap', you: { tx_mbit: 19.5 } }).cls, 'warn');
  assert.equal(wifiPill({ mode: 'ap', you: { tx_mbit: 6.5 } }).cls, 'bad');
  const cable = wifiPill({ mode: 'ap', you: null, stations: [{ ip: '10.42.0.61', tx_mbit: 58.5 }] });
  assert.equal(cable.text, 'WiFi: cable'); assert.equal(cable.cls, '');
  assert.match(cable.title, /10\.42\.0\.61: 59 Mbit\/s/);
  assert.equal(wifiPill({ mode: 'client', link: { signal_dbm: -61, tx_mbit: 86.7, ssid: 'casa' } }).text, 'WiFi: -61 dBm');
  assert.equal(wifiPill({ mode: 'client', link: { signal_dbm: -80, tx_mbit: 6 } }).cls, 'bad');
  assert.equal(wifiPill({ mode: null }).text, 'WiFi: none');
});
