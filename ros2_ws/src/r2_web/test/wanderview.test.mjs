// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { headLabel, radiusCircle } from '../www/wanderview.js';

const toPx = (x, y) => [100 + x * 50, 200 - y * 50];      // 50 px a metre, y up
const toLen = (m) => m * 50;

test('radiusCircle: Patrol\'s circle round its start, in pixels', () => {
  assert.deepEqual(radiusCircle({ mode: 'patrol', start: [1, 2], radius: 2 }, toPx, toLen), { cx: 150, cy: 100, r: 100 });
});

test('radiusCircle: nothing for Free roam, before a start or with no state', () => {
  assert.equal(radiusCircle({ mode: 'free', start: [1, 2], radius: null }, toPx, toLen), null);
  assert.equal(radiusCircle({ mode: 'patrol', start: null, radius: 2 }, toPx, toLen), null);
  assert.equal(radiusCircle(null, toPx, toLen), null);
});

test('headLabel: what the head is doing, in words', () => {
  assert.equal(headLabel({ state: 'walk' }), 'walking');
  assert.equal(headLabel({ state: 'look' }), 'looking around');
  assert.equal(headLabel({ state: 'greet' }), 'saying hello');
  assert.equal(headLabel({ state: 'turn_away' }), 'turning away');
  assert.equal(headLabel({ state: 'dancing' }), 'dancing');
  assert.equal(headLabel(null), '');
});

import { comeLabel } from '../www/wanderview.js';
test('comeLabel: Come here\'s state in words', () => {
  assert.equal(comeLabel(null), '');
  assert.equal(comeLabel({ state: 'waiting', why: 'no face', stare: 0 }), 'waiting for someone to stare · no face');
  assert.equal(comeLabel({ state: 'waiting', why: 'stared at', stare: 1.234 }), 'waiting for someone to stare (stare 1.2 s) · stared at');
  assert.equal(comeLabel({ state: 'approaching', why: '', distance: 2.04 }), 'coming · 204 cm');
  assert.equal(comeLabel({ state: 'arrived', why: 'arrived', distance: 1 }), 'arrived');
});

import { exploreLabel } from '../www/wanderview.js';
test('exploreLabel: what it does, how long, why; without its node, what is missing', () => {
  assert.equal(exploreLabel({ state: 'exploring', why: 'going to an edge 2.6 m away, 3 left', seconds: 125.4 }), 'exploring · 2:05 · going to an edge 2.6 m away, 3 left');
  assert.equal(exploreLabel({ state: 'waiting', why: 'waiting for the map', seconds: 0 }), 'getting ready · waiting for the map');
  assert.match(exploreLabel(null), /needs the map on/);
});
