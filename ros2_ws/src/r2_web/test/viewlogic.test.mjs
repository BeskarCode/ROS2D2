// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// The console's two views (Live = index.html, Setup = setup.html) and where the old addresses lead.
import test from 'node:test';
import assert from 'node:assert/strict';
import { SETUP_TABS, legacyRedirect, setupRoute } from '../www/viewlogic.js';

test('Setup has its eight tabs, in this order', () => {
  assert.deepEqual(SETUP_TABS, ['sensors', 'cameras', 'motion', 'modes', 'system', 'runs', 'goals', 'advanced']);
});

test('every old address leads to its new place (spec section 8)', () => {
  assert.equal(legacyRedirect('/nav.html', ''), './');
  assert.equal(legacyRedirect('/r2/nav.html', '#map'), './');
  assert.equal(legacyRedirect('/nav.html', '#settings'), 'setup.html#motion');
  assert.equal(legacyRedirect('/index.html', ''), null);        // already the new place
  assert.equal(legacyRedirect('/setup.html', '#sensors'), null);  // Setup keeps its address
});

test('Setup reads its tab and section from the address, old names included', () => {
  assert.deepEqual(setupRoute(''), { tab: 'cameras', section: null });
  assert.deepEqual(setupRoute('#cameras'), { tab: 'cameras', section: null });
  assert.deepEqual(setupRoute('#sensors'), { tab: 'sensors', section: null });
  assert.deepEqual(setupRoute('#imu'), { tab: 'sensors', section: 'imu' });
  assert.deepEqual(setupRoute('#sensors/imu'), { tab: 'sensors', section: 'imu' });
  assert.deepEqual(setupRoute('#motion'), { tab: 'motion', section: null });
  assert.deepEqual(setupRoute('#modes'), { tab: 'modes', section: null });
  assert.deepEqual(setupRoute('#system'), { tab: 'system', section: null });
  assert.deepEqual(setupRoute('#runs'), { tab: 'runs', section: null });
  assert.deepEqual(setupRoute('#file'), { tab: 'advanced', section: 'file' });
  assert.deepEqual(setupRoute('#advanced/sim'), { tab: 'advanced', section: 'sim' });
  assert.deepEqual(setupRoute('#nonsense'), { tab: 'cameras', section: null });
});
