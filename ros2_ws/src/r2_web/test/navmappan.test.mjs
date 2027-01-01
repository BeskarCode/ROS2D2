// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createNavMap, followView, panBy, zoomAt } from '../www/navmap.js';

const near = (a, b, what) => assert.ok(Math.abs(a - b) < 1e-6, `${what}: ${a} is not ${b}`);

test('zoomAt: what is under the pointer stays there, within limits', () => {
  const v = followView({ x: 5, y: -2 }), z = zoomAt(v, 6, -1, 0.5);
  near((6 - z.x0) / (z.x1 - z.x0), (6 - v.x0) / (v.x1 - v.x0), 'x');
  near((-1 - z.y0) / (z.y1 - z.y0), (-1 - v.y0) / (v.y1 - v.y0), 'y');
  near(z.x1 - z.x0, 3.2, 'half the size');
  let far = v, close = v;
  for (let i = 0; i < 60; i++) { far = zoomAt(far, 0, 0, 1.3); close = zoomAt(close, 5, -2, 0.7); }
  near(far.x1 - far.x0, 60, 'widest'); near(close.x1 - close.x0, 1.6, 'closest');
});

test('panBy moves the view and keeps its size', () => {
  const v = followView(null), p = panBy(v, 1, -2);
  near(p.x0, v.x0 + 1, 'x0'); near(p.y1, v.y1 - 2, 'y1'); near(p.x1 - p.x0, v.x1 - v.x0, 'size');
});

// A canvas that only remembers where R2 was drawn (its last translate) and lets the test move the mouse
function fake() {
  const on = {}, drawn = {};
  const g = new Proxy({}, { get: (_, k) => (k === 'translate' ? (x, y) => { drawn.x = x; drawn.y = y; } : () => {}), set: () => true });
  const cv = { width: 900, height: 600, style: {}, getContext: () => g, setPointerCapture() {}, addEventListener: (n, f) => { on[n] = f; },
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 900, height: 600 }) };
  const ev = (n, x, y, more = {}) => on[n]({ clientX: x, clientY: y, button: 0, pointerId: 1, preventDefault() {}, ...more });
  return { cv, drawn, ev };
}
const state = (pose) => ({ pose, scan: [], sensors: {}, readings: {}, stops: {}, trail: [], showRays: false, showTrail: false });
const calls = () => { const c = { goal: 0 }; return [c, { onGoal() { c.goal++; }, onMove() {}, onSelect() {}, onRemove() {} }]; };

test('Live: R2 far from where it started is out of the picture, and "Centre on R2" brings it back', () => {
  const { cv, drawn } = fake(), map = createNavMap(cv, calls()[1]);
  map.opts.pan = true;
  map.draw(state({ x: 22.9, y: -8.9, th: 0 }));
  assert.ok(drawn.x > 900);
  map.centre(); map.draw(state({ x: 22.9, y: -8.9, th: 0 }));
  near(drawn.x, 450, 'x'); assert.ok(Math.abs(drawn.y - 300) < 1);
  map.draw(state({ x: 23.9, y: -8.9, th: 0 }));         // and it stays there while R2 goes on
  assert.ok(drawn.x > 550);
});

test('Live: dragging moves the map with the mouse, without asking for a goal', () => {
  const { cv, drawn, ev } = fake(), [c, on] = calls(), map = createNavMap(cv, on);
  map.opts.pan = true;
  map.draw(state({ x: 0, y: 0, th: 0 }));
  const x = drawn.x, y = drawn.y;
  ev('pointerdown', 400, 300); ev('pointermove', 460, 270); ev('pointermove', 500, 250); ev('pointerup', 500, 250);
  map.draw(state({ x: 0, y: 0, th: 0 }));
  near(drawn.x, x + 100, 'x'); near(drawn.y, y - 50, 'y');
  assert.equal(c.goal, 0);
});

test('Live: the wheel zooms round the pointer; with "2D follows R2" it zooms and keeps following', () => {
  const { cv, drawn, ev } = fake(), map = createNavMap(cv, calls()[1]);
  map.opts.pan = true;
  map.draw(state({ x: 1, y: 0, th: 0 }));
  const x = drawn.x;
  ev('wheel', 450, 300, { deltaY: -100 }); map.draw(state({ x: 1, y: 0, th: 0 }));
  assert.ok(drawn.x > x);
  map.opts.follow = true;
  ev('wheel', 100, 100, { deltaY: -100 }); map.draw(state({ x: 7, y: 3, th: 0 }));
  near(drawn.x, 450, 'followed x');
});

test('Live: dragging lets go of "2D follows R2" and says so', () => {
  const { cv, ev } = fake(), map = createNavMap(cv, calls()[1]);
  let told = 0;
  Object.assign(map.opts, { pan: true, follow: true, onHand: () => { told++; } });
  map.draw(state({ x: 7, y: 3, th: 0 }));
  ev('pointerdown', 400, 300); ev('pointermove', 401, 300);
  assert.equal(map.opts.follow, true, 'a click that shakes is not a drag');
  ev('pointermove', 460, 300); ev('pointermove', 480, 300);
  assert.equal(map.opts.follow, false); assert.equal(told, 1);
});

test('the simulator and Motion keep their clicks: no pan nor zoom unless asked', () => {
  const { cv, drawn, ev } = fake(), [c, on] = calls(), map = createNavMap(cv, on);
  map.draw(state({ x: 0, y: 0, th: 0 }));
  const x = drawn.x;
  ev('wheel', 450, 300, { deltaY: -100 }); ev('pointerdown', 400, 300); ev('pointermove', 500, 300); ev('pointerup', 500, 300);
  map.redraw(); map.draw(state({ x: 0, y: 0, th: 0 }));
  near(drawn.x, x, 'x'); assert.ok(!c.goal);                // a finger that slides sends R2 nowhere (2027-01-01)
  ev('pointerdown', 400, 300); ev('pointermove', 403, 300); ev('pointerup', 403, 300);
  assert.equal(c.goal, 1);
});

test('Live has the button beside the map, and wires it', () => {
  const read = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
  assert.match(read('index.html'), /<div class="pane2d">.*<button id="centre2d"[^>]*>.*Centre on R2<\/button><\/div>/);
  assert.match(read('live.js'), /map\.opts\.pan = true/);
  assert.match(read('live.js'), /\$\('centre2d'\)\.onclick = \(\) => map\.centre\(\)/);
});

test('Place R2: press where he is and drag to where he looks; it is not a goal', () => {
  const { cv, ev } = fake(), [c, cb] = calls(), map = createNavMap(cv, cb), put = [];
  map.opts.onPlace = (...a) => put.push(a);
  map.draw(state({ x: 0, y: 0, th: 0 }));
  ev('pointerdown', 450, 300); ev('pointermove', 450, 200); ev('pointerup', 450, 200);
  assert.equal(put.length, 1);
  near(put[0][0], 0, 'x'); near(put[0][1], 0, 'y'); near(put[0][2], Math.PI / 2, 'up on the screen is +y');
  ev('pointerdown', 450, 300); ev('pointerup', 451, 300);
  assert.equal(put[1][2], null);
  assert.equal(c.goal, 0);
  map.opts.onPlace = null;
  ev('pointerdown', 450, 300); ev('pointerup', 450, 300);
  assert.equal(c.goal, 1);
});
