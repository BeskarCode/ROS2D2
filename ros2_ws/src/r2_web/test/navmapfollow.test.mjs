// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { followView } from '../www/navmap.js';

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
