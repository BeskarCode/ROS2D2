// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';

test('a frame is the same only if nothing it draws changed', async () => {
  const { sameFrame } = await import('../www/drawkeys.js');
  const scan = [[1, 2]], trail = [[0, 0]];
  const a = { pose: { x: 1, y: 2, th: 0 }, scan, trail, world: null, showRays: true };
  assert.equal(sameFrame(a, { ...a, pose: { x: 1, y: 2, th: 0 } }), true);       // new pose object, same values
  assert.equal(sameFrame(a, { ...a, pose: { x: 1.01, y: 2, th: 0 } }), false);
  assert.equal(sameFrame({ ...a, scan: [] }, { ...a, scan: [] }), true);         // frameState gives a new [] each frame
  assert.equal(sameFrame(a, { ...a, scan: [[1, 2]] }), false);                    // a new scan
  assert.equal(sameFrame(a, { ...a, showRays: false }), false);
  assert.equal(sameFrame({ ...a, near: { x: 1, y: 0, r: 1 } }, { ...a, near: { x: 1, y: 0, r: 1 } }), true);   // nearNow() is new each frame
  assert.equal(sameFrame({ ...a, readings: {} }, { ...a, readings: {} }), true);
  assert.equal(sameFrame(null, a), false);
});

test('every other input of the picture counts: near, readings, world, toggles, keys added or gone', async () => {
  const { sameFrame } = await import('../www/drawkeys.js');
  const world = { room: [-3, 3, -2, 2], obstacles: [] }, sensors = { s1: { type: 'hcsr04' } };
  const a = { pose: { x: 0, y: 0, th: 0 }, near: null, world, sensors, readings: { s1: 0.5 }, showTrail: true, free: null };
  assert.equal(sameFrame(a, { ...a }), true);
  assert.equal(sameFrame(a, a), true);
  assert.equal(sameFrame(a, null), false);
  assert.equal(sameFrame(a, { ...a, near: { x: 1, y: 0, r: 1 } }), false);                 // something seen now
  assert.equal(sameFrame({ ...a, near: { x: 1, y: 0, r: 1 } }, { ...a, near: { x: 1, y: 0.2, r: 1 } }), false);
  assert.equal(sameFrame(a, { ...a, pose: null }), false);
  assert.equal(sameFrame({ ...a, pose: null }, { ...a, pose: null }), true);
  assert.equal(sameFrame(a, { ...a, pose: { x: 0, y: 0, th: 0.001 } }), false);
  assert.equal(sameFrame(a, { ...a, world: { ...world } }), false);                        // a new /sim/world: by identity
  assert.equal(sameFrame(a, { ...a, sensors: { ...sensors } }), false);                    // sensors reloaded (colours)
  assert.equal(sameFrame(a, { ...a, readings: { s1: 0.5 } }), false);                      // a new /nav/state
  assert.equal(sameFrame(a, { ...a, readings: {} }), false);                               // went stale
  assert.equal(sameFrame(a, { ...a, scan: [] }), false);                                   // a key only on one side
  assert.equal(sameFrame(a, { ...a, showTrail: false }), false);
  assert.equal(sameFrame(a, { ...a, free: 0.4 }), false);
  assert.equal(sameFrame({ ...a, scan: [] }, { ...a, scan: {} }), false);                 // empty, but not the same kind
});

test('sameRef: identity, or both empty', async () => {
  const { sameRef } = await import('../www/drawkeys.js');
  const s = [[1, 2]];
  assert.equal(sameRef(s, s), true);
  assert.equal(sameRef(s, [[1, 2]]), false);
  assert.equal(sameRef([], []), true);
  assert.equal(sameRef({}, {}), true);
  assert.equal(sameRef({}, { a: 1 }), false);
  assert.equal(sameRef(null, null), true);
  assert.equal(sameRef(null, []), false);
  assert.equal(sameRef('a', 'a'), true);
  assert.equal(sameRef(1, 2), false);
});
