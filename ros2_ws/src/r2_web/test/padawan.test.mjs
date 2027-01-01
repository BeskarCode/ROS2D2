// A Mega with padawan360: its controller's bits, its combinations, and what the console shows
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PADAWAN_ACTIONS, PADAWAN_COMBOS, PADAWAN_TRACKING, XBUTTONS, firmwareName, isPadawan, padawanShortcuts, padawanSteps } from '../www/padawan.js';
import { closeWarning, createPad, maskOf } from '../www/padlogic.js';
import { comboLabel } from '../www/modesform.js';
import { modeButtons } from '../www/phonelogic.js';
import { itemStates } from '../www/headerlogic.js';

test('the combinations are the ones of r2_nav/modes.py', () => {
  const py = readFileSync(new URL('../../r2_nav/r2_nav/modes.py', import.meta.url), 'utf8');
  assert.deepEqual([...py.match(/PADAWAN_COMBOS = \(([^)]*)\)/)[1].matchAll(/"([^"]+)"/g)].map((m) => m[1]), PADAWAN_COMBOS);
});
test('every button of every combination and action is one of the controller', () => {
  for (const c of [...PADAWAN_COMBOS, PADAWAN_TRACKING, ...Object.keys(PADAWAN_ACTIONS)]) for (const b of c.split('_')) assert.ok(XBUTTONS.includes(b), c);
  assert.equal(maskOf(['START'], XBUTTONS), 0x800);           // the bit the firmware test reads as START
  assert.equal(maskOf(['Y'], XBUTTONS), 0x10000);
});
test('the trigger goes down before the d-pad; labels', () => {
  assert.deepEqual(padawanSteps('L2_R2_LEFT'), { first: ['L2', 'R2'], then: ['L2', 'R2', 'LEFT'] });
  assert.equal(comboLabel('R2_UP'), 'R2 + ↑');
  assert.equal(comboLabel('FOOT_PS_L2'), 'Foot PS + Foot L2');
});
test('a pad with two sticks: each on its own, and at rest again', () => {
  const p = createPad({ list: XBUTTONS, two: true });
  p.stick(200, 128); p.stick(128, 10, 'R'); p.force(maskOf(['START'], XBUTTONS));
  assert.deepEqual(p.state(0), { buttons: 0x800, x: 200, y: 128, rx: 128, ry: 10 });
  p.stickUp(); p.force(0);
  assert.ok(p.active(0));                                      // the right one is still pushed
  p.stickUp('R');
  assert.ok(!p.active(0));
  assert.deepEqual(createPad().state(0), { buttons: 0, x: 128, y: 128 });     // a Nav's is as before
});
test('only the combinations of the firmware the Mega runs start a mode', () => {
  const modes = { forward: { combo: 'R2_UP' }, patrol: { combo: 'FOOT_UP_PS' } };
  const of = (padawan) => Object.fromEntries(modeButtons(modes, false, padawan).map((m) => [m.mode, m.combo]));
  assert.equal(of(true).forward, 'R2_UP'); assert.equal(of(true).patrol, null); assert.equal(of(true).tracking, PADAWAN_TRACKING);
  assert.equal(of(false).forward, null); assert.equal(of(false).patrol, 'FOOT_UP_PS'); assert.equal(of(false).tracking, 'DOME_PS_L2');
  assert.deepEqual(padawanShortcuts(modes).slice(0, 2).map((s) => s.combo), ['R2_UP', PADAWAN_TRACKING]);
});
test('the header says which firmware it is, with its controllers', () => {
  const pads = { mega: true, supported: true, firmware: 'padawan360', F: 'none', D: 'none', X: 'virtual' };
  assert.ok(isPadawan(pads));
  const by = (p) => Object.fromEntries(itemStates({ mega: true, pads: p, cams: {} }, 0).map((i) => [i.key, i]));
  const x = by(pads);
  assert.equal(x.mega.value, 'Padawan360'); assert.equal(x.padX.state, 'ok'); assert.equal(x.padF, undefined);
  const s = by({ ...pads, firmware: 'shadow', F: 'real', X: 'none' });
  assert.equal(s.mega.value, 'Shadow'); assert.equal(s.padF.state, 'ok'); assert.equal(s.padX, undefined);
  assert.equal(firmwareName({ mega: true, firmware: null }), '');
  assert.equal(firmwareName({ mega: false, firmware: 'shadow' }), '');
  assert.deepEqual(closeWarning(pads, { auto: true, mode: 'forward', track: true }), ['the mode Go forward', 'face tracking']);
});
