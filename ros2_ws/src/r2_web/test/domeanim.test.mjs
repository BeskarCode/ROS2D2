// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';

test('the dome eases the short way round and settles', async () => {
  const { easeDome } = await import('../www/domeanim.js');
  const a = easeDome(0, 90);
  assert.ok(Math.abs(a.shown - 31.5) < 1e-9 && a.moving);     // 90 * 0.35 is 31.499999999999996 in JS
  const w = easeDome(170, -170);                 // 20 degrees the short way, not 340
  assert.ok(Math.abs(w.shown - 177) < 1e-9 && w.moving);
  assert.deepEqual(easeDome(89.99, 90), { shown: 90, moving: false });
});
