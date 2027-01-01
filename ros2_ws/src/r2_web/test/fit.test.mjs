// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';
import { nextZoom } from '../www/fit.js';
import { loadText } from '../www/runlogic.js';

test('nextZoom: as it is when it fits, smaller when it does not, never too small to read', () => {
  assert.equal(nextZoom(1, 500, 500), 1);
  assert.equal(nextZoom(1, 1000, 900), 0.9);
  assert.equal(nextZoom(0.9, 1000, 950), 0.855);
  assert.equal(nextZoom(1, 1000, 100), 0.7);
  assert.equal(nextZoom(1, 1000, 0), 1);
});
test('loadText: how much of a run has come', () => {
  assert.deepEqual(loadText(1450000, 2900000), { text: 'Loading the run… 50 % (1.4 of 2.9 MB)', part: 0.5 });
  assert.equal(loadText(5, null).part, null);
  assert.equal(loadText(9, 3).part, 1);
});
