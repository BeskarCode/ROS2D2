// The phone view's logic without the page: the sticks, the mode buttons and the action grid
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ACTION_GROUPS, actionGrid, actionGroup, groupActions, modeButtons, phonePills, stickValue } from '../www/phonelogic.js';

const src = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');

test('stickValue: centre, the edge, kept inside the circle; up is a smaller y', () => {
  assert.deepEqual(stickValue(0, 0, 50), { x: 128, y: 128 });
  assert.equal(stickValue(100, 0, 50).x, 255);           // past the edge: the edge
  assert.equal(stickValue(-50, 0, 50).x, 1);
  assert.equal(stickValue(0, -50, 50).y, 1);              // finger up = stick forward
  assert.equal(stickValue(0, 50, 50).y, 255);
  const d = stickValue(50, 50, 50);                       // a diagonal stays on the circle
  assert.ok(Math.abs(d.x - 218) <= 1 && Math.abs(d.y - 218) <= 1);
});

test('modeButtons: no Go to a point on the droid, face tracking last, no combo = no start', () => {
  const modes = { goto: { combo: 'FOOT_PS_L2' }, forward: { combo: 'FOOT_UP_PS' }, patrol: { combo: null }, follow: { combo: 'DOME_UP_L2' } };
  const droid = modeButtons(modes, false);
  assert.deepEqual(droid.map((b) => b.mode), ['forward', 'patrol', 'follow', 'free', 'come', 'gestures', 'explore', 'tracking']);
  assert.equal(droid.find((b) => b.mode === 'gestures').label, 'Gestures');
  assert.equal(droid.find((b) => b.mode === 'patrol').combo, null);
  assert.equal(droid.find((b) => b.mode === 'free').label, 'Free roam');
  assert.equal(droid.find((b) => b.mode === 'come').label, 'Come here');
  assert.equal(droid.at(-1).combo, 'DOME_PS_L2');
  assert.equal(droid.at(-1).label, 'Face tracking');
  const sim = modeButtons(modes, true);
  assert.equal(sim[0].mode, 'goto');
  assert.equal(sim[0].label, 'Go to a point');
  assert.deepEqual(modeButtons({}, false).map((b) => b.combo), [null, null, null, null, null, null, null, 'DOME_PS_L2']);
});

test('actionGrid: favourites on top with their names, the rest without them, a search', () => {
  const g = actionGrid([{ combo: 'FOOT_UP_CROSS', name: 'Vol +' }], '');
  assert.equal(g.favs[0].name, 'Vol +');
  assert.equal(g.favs[0].what, 'Volume up');
  assert.ok(!g.rest.some((a) => a.combo === 'FOOT_UP_CROSS'));
  assert.ok(g.rest.length > 30);
  const holo = actionGrid([], 'holo').rest;
  assert.ok(holo.length >= 2 && holo.every((a) => /holo/i.test(a.what)));
  assert.deepEqual(actionGrid([], 'zzz').rest, []);
});

test('actionGrid: a combination given to a mode starts the mode, so it is no action', () => {
  const g = actionGrid([], '', { patrol: { combo: 'FOOT_UP_CROSS' } });
  assert.ok(!g.rest.some((a) => a.combo === 'FOOT_UP_CROSS'));
  assert.ok(!g.rest.some((a) => a.combo === 'DOME_PS_L2'));    // face tracking is in Modes
});

test('the phone header speaks only when there is something to say', () => {
  assert.deepEqual(phonePills({ run: 'real', ros: true, mega: true }, 0), []);
  assert.deepEqual(phonePills({ run: 'sim', ros: false, mega: true }, 0).map((p) => p.key), ['run', 'ros']);
  assert.match(phonePills({ run: 'sim', ros: true, mega: true }, 0)[0].text, /simulation/i);
});
test('groupActions: every action in one group, each with a few, a repeated one once', () => {
  const { rest } = actionGrid([], '');
  const keys = ACTION_GROUPS.map(([k]) => k).filter((k) => k !== 'fav');
  for (const a of rest) assert.ok(keys.includes(actionGroup(a.what)), a.what);
  const shown = keys.map((k) => groupActions(rest, k));
  for (const g of shown) assert.ok(g.length >= 3 && g.length <= 18);
  assert.equal(shown.flat().length, new Set(rest.map((a) => a.what)).size);
  assert.equal(actionGroup('Use the gripper'), 'arm');
  assert.equal(actionGroup('Ping-pong body doors'), 'show');
});
test('the phone no longer blocks zoom', () => assert.doesNotMatch(src('phone.html'), /user-scalable=no/));
test('sticks, pads and the drive/stop controls take no pinch or double-tap while driving', () => {
  const css = src('phone.html');
  for (const sel of ['.ph-stick', '.ph-b', '.ph-stop']) {
    assert.match(css, new RegExp(`${sel.replace('.', '\\.')}[^{}]*\\{[^}]*touch-action: none`), sel);
  }
});
test('the phone gets sim from the API, not from /sim/world', () => {
  assert.doesNotMatch(src('phone.js'), /\/sim\/world/);
  assert.match(src('phone.js'), /api\/system\/mode/);
});
