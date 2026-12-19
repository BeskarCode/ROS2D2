// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// Setup's one card layout: the basics shown, the rest folded under "Advanced (n)", and the same action
// bar everywhere (design 2026-12-19, 7.4 and 7.5).
import test from 'node:test';
import assert from 'node:assert/strict';
import { ACTIONS, actionOrder, splitBasic } from '../www/configlogic.js';
import { BASIC, FIELDS, GROUPS } from '../www/navsettings.js';

const f = (...keys) => keys.map((key) => ({ key }));

test('splitBasic keeps the order and loses or repeats no key', () => {
  const { basic, advanced } = splitBasic(f('a', 'b', 'c', 'd'), ['c', 'a']);
  assert.deepEqual(basic.map((x) => x.key), ['a', 'c']);
  assert.deepEqual(advanced.map((x) => x.key), ['b', 'd']);
  assert.deepEqual(splitBasic(f('a'), []).advanced.map((x) => x.key), ['a']);
});

test('the action bar is always View/Test, Defaults, unsaved changes, Save, whatever is asked first', () => {
  assert.deepEqual(ACTIONS, ['view', 'test', 'defaults', 'unsaved', 'save']);
  assert.deepEqual(actionOrder({ save: 1, defaults: 1, test: 1 }), ['test', 'defaults', 'unsaved', 'save']);
  assert.deepEqual(actionOrder({ save: 1 }), ['unsaved', 'save']);
  assert.deepEqual(actionOrder({ view: 1 }), ['view']);
});

test('every navigation setting appears exactly once, basic or advanced, in its own group', () => {
  const seen = [];
  for (const [title, , fields] of GROUPS) {
    const { basic, advanced } = splitBasic(fields, BASIC[title] || []);
    seen.push(...basic.map((x) => x.key), ...advanced.map((x) => x.key));
    for (const k of BASIC[title] || []) assert.ok(fields.some((x) => x.key === k), `${title}: ${k} is not in this group`);
  }
  assert.deepEqual([...seen].sort(), FIELDS.map((x) => x.key).sort());
  assert.equal(new Set(seen).size, seen.length);
});

test('the safety basics are the circle and where slowing starts (turn_room is basic in Go forward, its group)', () => {
  assert.deepEqual(BASIC['Safety circle'], ['safety_radius', 'slow_from']);
  assert.deepEqual(BASIC.Speed, ['max_speed', 'max_turn_deg', 'accel']);
  assert.ok(BASIC['Go forward'].includes('turn_room'));
});
