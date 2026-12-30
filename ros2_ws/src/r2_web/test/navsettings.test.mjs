// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FIELDS, ORDER, WANDER_ORDER, changedKeys, toNavYaml } from '../www/navsettings.js';

// r2_nav's DEFAULTS as parse_nav("") gives them (test_nav_api.py checks the file is current)
const DEFAULTS = JSON.parse(readFileSync(new URL('./fixtures/nav_defaults.json', import.meta.url), 'utf8'));
const CFG = JSON.parse(JSON.stringify(DEFAULTS));
const HIDDEN = {                                              // key: why it has no field on the page
  reaction_s: 'null = automatic from the sonar count; edit it in File',
  body: 'R2 measured: body block, set in File',
  map: 'map block: set in File; the Map panel (B11) shows the tier',
};

test('every nav.yaml setting is on the page once', () => {
  const keys = FIELDS.map((f) => f.key);
  assert.equal(new Set(keys).size, keys.length);
  const flat = Object.keys(CFG).filter((k) => k !== 'sounds' && k !== 'wander' && k !== 'explore' && !(k in HIDDEN));
  // the wander block: numbers one field each, a [min, max] pair two (.0 and .1); its sounds are not on the page
  const wander = Object.entries(CFG.wander).flatMap(([k, v]) => (Array.isArray(v) && k !== 'idle_sounds' ? [`wander.${k}.0`, `wander.${k}.1`]
    : typeof v === 'number' ? [`wander.${k}`] : []));
  assert.deepEqual([...keys].sort(), [...flat, ...wander, ...Object.keys(CFG.explore).map((k) => `explore.${k}`)].sort());
});

test('saving from the page keeps the body block', () => {
  const y = toNavYaml({ ...CFG, body: { front: 0.63, front_half_width: 0.25, feet_front: 0.18, feet_back: 0.18, margin: 0.08 } });
  assert.match(y, /^body:\n  front: 0\.63\n  front_half_width: 0\.25\n  feet_front: 0\.18\n  feet_back: 0\.18\n  margin: 0\.08$/m);
  assert.match(toNavYaml(CFG), /^body: null$/m);
});

test('toNavYaml writes every key and the sounds', () => {
  const y = toNavYaml({ ...CFG, search_turn: 0.75, on_blocked: 'reverse' });
  assert.match(y, /^search_turn: 0\.75$/m);
  assert.match(y, /^on_blocked: reverse$/m);
  assert.match(y, /^filter: true$/m);
  assert.match(toNavYaml({ ...CFG, accel: 1 }), /^accel: 1\.0$/m);          // stays a decimal for ROS
  assert.match(toNavYaml(CFG), /^max_turn_deg: 15$/m);
  assert.match(y, /^ {2}arrived: "S1:\$W"$/m);
});

test('the explore block: go_back stays true or false', () => {
  const y = toNavYaml({ ...CFG, explore: { max_speed: 0.15, radius: 5, max_minutes: 10, go_back: false } });
  assert.match(y, /^explore:\n  max_speed: 0\.15\n  radius: 5\n  max_minutes: 10\n  go_back: false$/m);
});

test('changedKeys: the ones away from the defaults', () => {
  assert.deepEqual(changedKeys({ ...CFG, max_speed: 0.2 }, CFG), ['max_speed']);
  assert.deepEqual(changedKeys(CFG, CFG), []);
});

import { getK, setK, liveParam } from '../www/navsettings.js';
test('the wander block: written as its own block, pairs as [min, max], sounds kept', () => {
  const y = toNavYaml({ ...CFG, wander: { ...CFG.wander, radius: 3.5, idle_sounds: ['S1:$15'] } });
  assert.match(y, /^wander:$/m);
  assert.match(y, /^ {2}radius: 3\.5$/m);
  assert.match(y, /^ {2}turn_every_s: \[8, 20\]$/m);
  assert.match(y, /^ {2}hello: "S1:\$12"$/m);
  assert.match(y, /^ {2}idle_sounds: \["S1:\$15"\]$/m);
  assert.match(toNavYaml(CFG), /^ {2}idle_sounds: \[\]$/m);
});
test('getK / setK reach into the wander block and its pairs', () => {
  const c = JSON.parse(JSON.stringify(CFG));
  assert.equal(getK(c, 'wander.radius'), 2);
  assert.equal(getK(c, 'wander.turn_every_s.1'), 20);
  setK(c, 'wander.turn_every_s.0', 5);
  assert.deepEqual(c.wander.turn_every_s, [5, 20]);
  setK(c, 'max_speed', 0.2);
  assert.equal(c.max_speed, 0.2);
});
test('liveParam: the ROS parameter a field changes (a pair sends the whole list)', () => {
  const c = JSON.parse(JSON.stringify(CFG));
  assert.deepEqual(liveParam(c, 'wander.turn_every_s.1'), { name: 'wander.turn_every_s', value: [8, 20] });
  assert.deepEqual(liveParam(c, 'wander.radius'), { name: 'wander.radius', value: 2 });
  assert.deepEqual(liveParam(c, 'max_speed'), { name: 'max_speed', value: 0.35 });
});
test('toNavYaml writes the fixture that parse_nav accepts (test_nav_api.py reads it back)', () => {
  const want = readFileSync(new URL('./fixtures/nav_from_form.yaml', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  const c = JSON.parse(JSON.stringify(CFG));
  Object.assign(c.wander, { radius: 3.5, turn_every_s: [5, 12], idle_sounds: ['S1:$15', 'S1:$16'] });
  assert.equal(toNavYaml(c), want);
});

test('toNavYaml keeps the keys and blocks it does not show', () => {
  const y = toNavYaml({ ...CFG, future_s: 1.5, future_auto: null, future: { a: 1, b: null, c: 'x' } });
  assert.match(y, /^future_s: 1\.5$/m);
  assert.match(y, /^future_auto: null$/m);
  assert.match(y, /^future:\n {2}a: 1\n {2}b: null\n {2}c: "x"$/m);
});

test('every r2_nav DEFAULTS key is written: in ORDER or kept', () => {
  const y = toNavYaml(DEFAULTS);
  for (const [k, v] of Object.entries(DEFAULTS)) {
    assert.match(y, new RegExp(`^${k}:`, 'm'), k);
    if (v && typeof v === 'object' && !Array.isArray(v))
      for (const sub of Object.keys(v)) assert.match(y, new RegExp(`^ {2}${sub}:`, 'm'), `${k}.${sub}`);
  }
  assert.deepEqual(ORDER.filter((k) => !(k in DEFAULTS)), []);              // no stale ORDER entry
  assert.deepEqual(WANDER_ORDER.filter((k) => !(k in DEFAULTS.wander)), []);
});

test('a DEFAULTS key without a field is listed in HIDDEN with its reason', () => {
  const shown = new Set(FIELDS.map((f) => f.key));
  const missing = Object.keys(DEFAULTS).filter((k) => !['wander', 'explore', 'sounds'].includes(k) && !shown.has(k));
  assert.deepEqual(missing.sort(), Object.keys(HIDDEN).sort());
});

import { liveOrder } from '../www/navsettings.js';
test('liveOrder: the body width goes first when it shrinks, last when it grows (the node checks each step)', () => {
  const keys = FIELDS.map((f) => f.key);
  const down = liveOrder({ half_width: 0.45 }, { half_width: 0.36 });
  const up = liveOrder({ half_width: 0.30 }, { half_width: 0.36 });
  for (const o of [down, up]) assert.deepEqual([...o].sort(), [...keys].sort());
  assert.equal(down[0], 'half_width');
  assert.equal(up[up.length - 1], 'half_width');
  // every step stays valid: safety_radius > half_width and turn_room >= half_width
  const check = (from, to, order) => {
    const cur = { ...from };
    for (const k of order) {
      if (k in to) cur[k] = to[k];
      assert.ok(cur.safety_radius > cur.half_width && cur.turn_room >= cur.half_width, `${k}: ${JSON.stringify(cur)}`);
    }
  };
  const user = { half_width: 0.45, safety_radius: 0.5, turn_room: 0.5 }, defs = { half_width: 0.36, safety_radius: 0.4, turn_room: 0.4 };
  check(user, defs, liveOrder(user, defs));
  check(defs, user, liveOrder(defs, user));
});
