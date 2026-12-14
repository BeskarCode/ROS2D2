// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { navStateView, settingsBox } from '../www/wanderview.js';

test('plain words, no raw topic names', () => {
  const v = navStateView({ state: 'avoiding', why: 'chair ahead', v: 0.12, w: 0.2, tries: 1 }, { scanPoints: 450, free: 0.6 });
  assert.equal(v.cls, 'warn');
  assert.equal(v.state, 'avoiding');
  assert.equal(v.why, 'chair ahead');
  assert.doesNotMatch(v.line, /\/foot\/cmd_vel/);
  assert.match(v.line, /^driving 12 cm\/s, 11°\/s · tries 1 · lidar 450 points · 60 cm free$/);
});

test('no free distance: the line leaves it out; unknown or missing state', () => {
  const v = navStateView({ state: 'stop' }, { scanPoints: 0, free: null });
  assert.equal(v.cls, 'bad');
  assert.equal(v.line, 'driving 0 cm/s, 0°/s · tries 0 · lidar 0 points');
  const u = navStateView({}, { scanPoints: 1, free: null });
  assert.equal(u.state, '?');
  assert.equal(u.cls, '');
  assert.equal(u.why, '');
});

test('the settings dialog is not modal: the header STOP stays clickable; Esc closes it', async () => {
  const { readFileSync } = await import('node:fs');
  const src = readFileSync(new URL('../www/navpage.js', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /\$\('settings'\)\.showModal\(/);
  assert.match(src, /\$\('settings'\)\.show\(\)/);
  assert.match(src, /e\.key === 'Escape' && \$\('settings'\)\.open\) \$\('settings'\)\.close\(\)/);
});

test('settingsBox: under the header, scrolling inside, never shorter than 200 px', () => {
  assert.deepEqual(settingsBox(60, 950), { top: 68, maxHeight: 874 });
  assert.deepEqual(settingsBox(355, 844), { top: 363, maxHeight: 473 });
  assert.deepEqual(settingsBox(700, 800), { top: 708, maxHeight: 200 });
});

test('navpage places the settings window from the real header, also on resize', async () => {
  const { readFileSync } = await import('node:fs');
  const src = readFileSync(new URL('../www/navpage.js', import.meta.url), 'utf8');
  assert.match(src, /settingsBox\(document\.querySelector\('header'\)\.getBoundingClientRect\(\)\.bottom/);
  assert.match(src, /addEventListener\('resize'/);
});
