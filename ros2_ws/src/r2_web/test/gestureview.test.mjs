// Gestures: the card's choices and the indicator under the camera (www/gestureview.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { GESTURES, GESTURE_LABELS, actionOf, actionText, gestureComboChoices, gestureView } from '../www/gestureview.js';
import { MD_ACTIONS } from '../www/shortcuts.js';

test('the nine gestures, in r2_nav/modes.py GESTURES order, each with a label', () => {
  assert.deepEqual(GESTURES, ['one', 'two', 'three', 'four', 'five', 'like', 'dislike', 'ok', 'call']);
  for (const g of GESTURES) assert.ok(GESTURE_LABELS[g], g);
});

test('actions read and written as modes.yaml has them', () => {
  assert.deepEqual(actionOf('combo:DOME_UP'), { kind: 'combo', arg: 'DOME_UP' });
  assert.deepEqual(actionOf('md:S1:$12'), { kind: 'md', arg: 'S1:$12' });
  assert.deepEqual(actionOf('come'), { kind: 'come', arg: '' });
  assert.deepEqual(actionOf(undefined), { kind: 'none', arg: '' });
  assert.deepEqual(actionOf('none'), { kind: 'none', arg: '' });
  for (const a of ['combo:DOME_UP', 'md:S1:$12', 'come', 'none']) assert.equal(actionText(actionOf(a)), a);
  assert.equal(actionText({ kind: 'md', arg: '  ' }), 'none');        // an empty command is nothing
  assert.equal(actionText({ kind: 'combo', arg: '' }), 'none');
});

test('combos a gesture may press: the MarcDuino shortcuts, never a moving mode nor face tracking', () => {
  const modes = { goto: { combo: 'FOOT_PS_L2' }, patrol: { combo: 'FOOT_UP_CROSS' }, gestures: { combo: 'DOME_UP_L1' } };
  const names = gestureComboChoices(modes).map((c) => c.name);
  assert.ok(!names.includes('FOOT_PS_L2') && !names.includes('FOOT_UP_CROSS'));   // modes that drive R2
  assert.ok(!names.includes('DOME_PS_L2'));                                       // face tracking
  assert.ok(!names.includes('DOME_UP_L1'));                                       // gestures' own: would switch it off
  assert.ok(names.includes('FOOT_RIGHT') && names.includes('DOME_UP_CIRCLE'));
  const one = gestureComboChoices(modes).find((c) => c.name === 'FOOT_RIGHT');
  assert.equal(one.what, MD_ACTIONS.FOOT_RIGHT);
  assert.match(one.label, /Foot →/);
  assert.equal(gestureComboChoices({}).length, Object.keys(MD_ACTIONS).length);
});

test('the indicator: holding, fired, lower your hand, no face, why it was not done', () => {
  assert.equal(gestureView(null), null);
  let v = gestureView({ state: 'holding', gesture: 'like', held: 0.42, need: 0.7, last: '', why: '' });
  assert.equal(v.text, 'Gestures: holding like 0.4 / 0.7 s');
  assert.equal(v.cls, 'warn');
  assert.equal(v.pct, 60);
  v = gestureView({ state: 'fired', gesture: 'ok', held: 0.7, need: 0.7, last: 'ok -> combo:DOME_UP', why: '' });
  assert.equal(v.text, 'Gestures: DONE ok -> combo:DOME_UP');
  assert.equal(v.cls, 'ok');
  assert.equal(v.pct, 100);
  v = gestureView({ state: 'lower your hand', gesture: 'ok', held: 2, need: 0.7, last: 'ok -> combo:DOME_UP', why: '' });
  assert.equal(v.text, 'Gestures: done ok -> combo:DOME_UP · lower your hand to do it again');
  v = gestureView({ state: 'no face', gesture: null, held: 0, need: 0.7, last: '', why: '' });
  assert.equal(v.text, 'Gestures: no face (hands only count beside a face)');
  assert.equal(v.cls, '');
  v = gestureView({ state: 'fired', gesture: 'ok', held: 0.7, need: 0.7, last: '', why: 'pad busy' });
  assert.equal(v.text, 'Gestures: ok not done: pad busy');
  assert.equal(v.cls, 'bad');
  v = gestureView({ state: 'not mapped', gesture: 'two', held: 1, need: 0.7, last: '', why: '' });
  assert.equal(v.text, 'Gestures: two has no action (Setup → Modes)');
});

test('the indicator while the camera is not searching hands yet', () => {
  const v = gestureView({ state: 'waiting for the camera', gesture: null, held: 0, need: 0.7, last: '', why: '' });
  assert.equal(v.text, 'Gestures: waiting for the camera to look for hands');
  assert.equal(v.cls, 'warn');
});

test('while Come here (by a gesture) drives, the line says so', () => {
  const v = gestureView({ state: 'come here', gesture: null, held: 0, need: 0.7, last: 'call -> come', why: '' });
  assert.match(v.text, /Come here/);
  assert.match(v.text, /back to gestures/);
  assert.equal(v.cls, 'ok');
});

test('a combo the real Nav cut is shown as not done', () => {
  const v = gestureView({ state: 'no hand', gesture: null, held: 0, need: 0.7, last: 'ok -> combo:DOME_UP',
    why: 'cut: the real Nav was used' });
  assert.equal(v.cls, 'bad');
  assert.match(v.text, /cut: the real Nav was used/);
});
