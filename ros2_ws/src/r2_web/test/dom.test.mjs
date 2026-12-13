// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { esc } from '../www/dom.js';

test('esc escapes & < > " and the apostrophe', () => {
  assert.equal(esc('<a href="x">&\''), '&lt;a href=&quot;x&quot;&gt;&amp;&#39;');
});
test('esc turns null and undefined into an empty string', () => {
  assert.equal(esc(null), ''); assert.equal(esc(undefined), ''); assert.equal(esc(5), '5');
});
