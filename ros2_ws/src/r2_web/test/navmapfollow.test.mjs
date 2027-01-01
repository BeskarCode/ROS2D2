// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createFingers, followView, shaped } from '../www/navmap.js';

test('followView: the 2D map centred on R2, the same 6.4 x 4.3 m as the default view', () => {
  const v = followView({ x: 5, y: -2, th: 1 });
  assert.deepEqual([v.x0, v.x1].map((n) => +n.toFixed(2)), [1.8, 8.2]);
  assert.deepEqual([v.y0, v.y1].map((n) => +n.toFixed(2)), [-4.13, 0.13]);
});

test('followView: no pose yet keeps the default view round the origin', () => {
  assert.deepEqual(followView(null), { x0: -3.2, x1: 3.2, y0: -2.13, y1: 2.13 });
});

test('Live: a "2D follows R2" check beside the 3D one, remembered in this browser', () => {
  const h = readFileSync(new URL('../www/index.html', import.meta.url), 'utf8');
  assert.match(h, /<input type="checkbox" id="follow2d"[^>]*>.*2D follows R2/);
  const js = readFileSync(new URL('../www/live.js', import.meta.url), 'utf8');
  assert.match(js, /map\.opts\.follow = \$\('follow2d'\)\.checked/);
  assert.match(js, /keep\('follow2d'/);
});

test('shaped: on a phone held upright, or a wide screen, R2 stays in the middle and nothing is cut', () => {
  const v = followView({ x: 5, y: -2, th: 0 });
  for (const aspect of [0.5, 1, 2.2]) {
    const s = shaped(v, aspect);
    assert.ok(Math.abs((s.x1 - s.x0) / (s.y1 - s.y0) - aspect) < 1e-9);
    assert.ok(Math.abs((s.x0 + s.x1) / 2 - 5) < 1e-9 && Math.abs((s.y0 + s.y1) / 2 + 2) < 1e-9);
    assert.ok(s.x0 <= v.x0 + 1e-9 && s.x1 >= v.x1 - 1e-9 && s.y0 <= v.y0 + 1e-9 && s.y1 >= v.y1 - 1e-9);
    assert.ok(Math.abs(shaped(s, aspect).x0 - s.x0) < 1e-9);     // drawn again, it does not grow
  }
});

test('two fingers on the map are a zoom, never a click: not the first lifted nor the last', () => {
  const f = createFingers();
  assert.equal(f.down(1, 100, 100), false);
  assert.equal(f.down(2, 200, 100), true);
  const m = f.move(2, 300, 100);                           // twice as far apart: half the floor on screen
  assert.deepEqual([m.k, m.x, m.dx], [0.5, 150, 50]);
  assert.equal(f.up(1), 'pinch');
  assert.deepEqual(f.move(2, 310, 100), { k: 1, x: 310, y: 100, dx: 0, dy: 0 });
  assert.equal(f.up(2), 'pinched');
  f.down(3, 50, 50); f.move(3, 53, 50);                    // and then one finger alone is a click again
  assert.equal(f.up(3), 'click');
  f.down(4, 50, 50); f.move(4, 90, 50); f.move(4, 50, 50); // one that slid is not
  assert.equal(f.up(4), 'slide');
});
