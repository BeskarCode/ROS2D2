// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COMBOS, comboChoices, comboLabel, hsvToRgb, losesAction, pickToColor, toYaml } from '../www/modesform.js';

const DEFAULTS = {
  goto: { combo: 'FOOT_PS_L2', sound_on: '', sound_off: '' },
  forward: { combo: null, sound_on: '', sound_off: '' },
  patrol: { combo: null, sound_on: '', sound_off: '' },
  follow: { combo: null, sound_on: 'S1:$12', sound_off: 'S1:$13', sound_lost: 'S1:$22', camera: 'cam1', color: null,
            hue_tol: 12, light_tol: 70, area_ref: null, distance: 1.5, max_speed: 0.3, search_s: 5 },
  free: { combo: null, sound_on: '', sound_off: '' },
  come: { combo: null, sound_on: 'S1:$12', sound_off: 'S1:$13', sound_lost: 'S1:$22', sound_called: 'S1:$12',
          sound_arrived: 'S1:$13', camera: 'cam1', stare_s: 2.5, cooldown_s: 5, max_call_m: 4, distance: 1,
          max_speed: 0.3, search_s: 5, still_frac: 0.04 },
  explore: { combo: null, sound_on: '', sound_off: '' },
  gestures: { combo: null, sound_on: '', sound_off: '', sound_recognized: '', camera: 'cam1', hold_s: 0.7,
              cooldown_s: 2, map: { call: 'come' } },
};
const cfg = () => JSON.parse(JSON.stringify(DEFAULTS));

// The case the Python test reads back with parse_modes (test_modes_api.py)
function fixedCfg() {
  let c = cfg();
  c.follow.combo = 'FOOT_UP_PS';
  c.patrol.combo = 'DOME_LEFT_L2_CROSS';
  c.free.combo = 'FOOT_DOWN_L1';
  c.forward.sound_on = 'MD:$PS1';
  c.come.stare_s = 3;
  c.gestures.map = { call: 'come', like: 'md:S1:$12', ok: 'combo:DOME_UP' };
  c.gestures.sound_recognized = 'S1:$12';
  Object.assign(c.follow, { hue_tol: 8, light_tol: 55, distance: 2.2, max_speed: 0.25, search_s: 0 });
  c = pickToColor({ h: 104, s: 201, v: 87.6, rgb: [20, 60, 88], warning: '', match: 0.21, area: 0.0712345 }, c);
  return c;
}

test('the 61 combos, in the firmware order', () => {
  assert.equal(COMBOS.length, 61);
  assert.equal(new Set(COMBOS).size, 61);
  assert.deepEqual(COMBOS.slice(0, 3), ['FOOT_PS_L2', 'FOOT_UP', 'FOOT_UP_CROSS']);
  assert.equal(COMBOS[25], 'DOME_UP');
  assert.equal(COMBOS.at(-1), 'DOME_RIGHT_L2_CIRCLE');
});

test('combo labels read like the controller', () => {
  assert.equal(comboLabel('FOOT_UP_PS'), 'Foot ↑ + Dome PS');
  assert.equal(comboLabel('FOOT_PS_L2'), 'Foot PS + Foot L2');
  assert.equal(comboLabel('DOME_LEFT_L2_CROSS'), 'Dome ← + Dome L2 + Foot Cross');
  assert.equal(comboLabel('DOME_RIGHT'), 'Dome →');
  assert.equal(comboLabel('FOOT_RIGHT_L3'), 'Foot → + Dome L3');
});

test('comboChoices marks the combos other modes have and never offers face tracking', () => {
  const c = cfg();
  c.patrol.combo = 'FOOT_DOWN_CIRCLE';
  const choices = comboChoices(c, 'follow');
  assert.equal(choices.length, 61);
  assert.ok(!choices.some((x) => x.name === 'DOME_PS_L2'));
  const by = Object.fromEntries(choices.map((x) => [x.name, x]));
  assert.equal(by.FOOT_PS_L2.taken_by, 'goto');
  assert.equal(by.FOOT_DOWN_CIRCLE.taken_by, 'patrol');
  assert.equal(by.FOOT_UP_PS.taken_by, null);
  assert.equal(by.FOOT_UP_PS.label, 'Foot ↑ + Dome PS');
  // its own combo is free for itself
  assert.equal(comboChoices(c, 'goto').find((x) => x.name === 'FOOT_PS_L2').taken_by, null);
  // even if a server list carried it, face tracking is left out
  assert.deepEqual(comboChoices(c, 'follow', ['DOME_PS_L2', 'DOME_UP']).map((x) => x.name), ['DOME_UP']);
});

test('only a combo other than PS + L2 loses its MarcDuino action', () => {
  assert.equal(losesAction(null), false);
  assert.equal(losesAction('FOOT_PS_L2'), false);
  assert.equal(losesAction('FOOT_UP_PS'), true);
});

test('pickToColor copies h, s, v and the area, and keeps cfg as it was', () => {
  const c = cfg();
  const out = pickToColor({ h: 10.4, s: 200, v: 150, rgb: [1, 2, 3], warning: 'grey', match: 0.3, area: 0.12 }, c);
  assert.deepEqual(out.follow.color, { h: 10, s: 200, v: 150 });
  assert.equal(out.follow.area_ref, 0.12);
  assert.equal(c.follow.color, null);
  assert.equal(pickToColor({ h: 1, s: 2, v: 3, area: 0 }, c).follow.area_ref, null);
});

test('toYaml writes the fixture that parse_modes accepts', () => {
  const want = readFileSync(new URL('./fixtures/modes_from_form.yaml', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  assert.equal(toYaml(fixedCfg()), want);
});

test('a saved OpenCV colour shows as RGB', () => {
  assert.deepEqual(hsvToRgb({ h: 0, s: 255, v: 255 }), [255, 0, 0]);
  assert.deepEqual(hsvToRgb({ h: 60, s: 255, v: 255 }), [0, 255, 0]);
  assert.deepEqual(hsvToRgb({ h: 120, s: 255, v: 128 }), [0, 0, 128]);
  assert.deepEqual(hsvToRgb({ h: 10, s: 0, v: 200 }), [200, 200, 200]);
});

import { startMode } from '../www/modesform.js';
test('startMode: the mode PS + L2 starts, or null', () => {
  assert.equal(startMode(DEFAULTS), 'goto');
  assert.equal(startMode({ ...DEFAULTS, goto: { combo: null }, patrol: { combo: 'FOOT_PS_L2' } }), 'patrol');
  assert.equal(startMode({ ...DEFAULTS, goto: { combo: 'FOOT_UP' } }), null);
  assert.equal(startMode({}), null);
});

import { MODES, MODE_LABELS, MODE_ICONS } from '../www/modesform.js';
test('The last modes; Free roam with its label and icon; Patrol has its new icon', () => {
  assert.deepEqual(MODES.slice(-3), ['come', 'gestures', 'explore']);
  assert.equal(MODE_LABELS.free, 'Free roam');
  assert.deepEqual(MODE_ICONS, { goto: 'fa-location-crosshairs', forward: 'fa-arrow-up', patrol: 'fa-bullseye',
    follow: 'fa-shirt', free: 'fa-shuffle', come: 'fa-hand', gestures: 'fa-hand-peace', explore: 'fa-compass' });
  const owners = comboChoices(fixedCfg(), 'goto').filter((c) => c.taken_by).map((c) => [c.name, c.taken_by]);
  assert.deepEqual(owners.find(([n]) => n === 'FOOT_DOWN_L1'), ['FOOT_DOWN_L1', 'free']);
});

import { COME_LIMITS } from '../www/modesform.js';
test('Come here: label, last place and its settings in modes.yaml', () => {
  assert.equal(MODE_LABELS.come, 'Come here');
  const c = cfg();
  c.come.stare_s = 3;
  const y = toYaml(c);
  assert.match(y, /\ncome:\n  combo: null\n/);
  assert.match(y, /\n  stare_s: 3 /);
  // every field of the block is written, in order, and nothing is lost
  assert.ok(y.indexOf('  still_frac: 0.04') > y.indexOf('  search_s: 5', y.indexOf('\ncome:')));
  assert.deepEqual(Object.keys(COME_LIMITS), ['stare_s', 'cooldown_s', 'max_call_m', 'distance', 'max_speed', 'search_s', 'still_frac']);
});
test('Come here: frontal_tol (no slider, the camera\'s) survives a save, after the known fields', () => {
  const c = cfg();
  c.come.frontal_tol = 0.3;
  const y = toYaml(c);
  const come = y.slice(y.indexOf('\ncome:'));
  assert.match(come, /\n {2}frontal_tol: 0\.3\n/);
  assert.ok(come.indexOf('  frontal_tol:') > come.indexOf('  still_frac:'));
});

test('Gestures: label, last place, and the gesture -> action map in modes.yaml', () => {
  assert.equal(MODE_LABELS.gestures, 'Gestures');
  const y = toYaml(fixedCfg());
  const g = y.slice(y.indexOf('\ngestures:'));
  assert.match(g, /\ngestures:\n {2}combo: null\n/);
  assert.match(g, /\n {2}sound_recognized: "S1:\$12"\n/);
  assert.match(g, /\n {2}hold_s: 0\.7 {3}# s held, 0\.3-3\n/);
  assert.match(g, /\n {2}map: \{call: come, like: "md:S1:\$12", ok: "combo:DOME_UP"\} {3}# gesture: none \| come/);
});

import { MD_ACTIONS } from '../www/shortcuts.js';
test('a mode is offered only the combos Shadow leaves free; its own one stays, marked', () => {
  const c = cfg();
  c.follow.combo = 'FOOT_DOWN_PS';                       // Shadow: Close all panels
  const names = comboChoices(c, 'forward', COMBOS, MD_ACTIONS).map((x) => x.name);
  assert.equal(names.length, 20);                        // 19 free in the firmware + Foot PS + L2
  assert.ok(names.includes('FOOT_UP_L3') && names.includes('DOME_LEFT_L2_CIRCLE') && names.includes('FOOT_PS_L2'));
  assert.ok(!names.includes('FOOT_DOWN_PS') && !names.includes('DOME_UP_L3') && !names.includes('FOOT_UP'));
  const own = comboChoices(c, 'follow', COMBOS, MD_ACTIONS).find((x) => x.name === 'FOOT_DOWN_PS');
  assert.equal(own.shadow, 'Close all panels');
});
test('Dome up + L3 plays a random sound in ShadowMD Lite (DOME_UP_L3, function 90)', () => {
  assert.equal(MD_ACTIONS.DOME_UP_L3, 'Random sound');
});
