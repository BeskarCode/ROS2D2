// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';
import { stareView } from '../www/comepreview.js';

test('staring: how far along, as a bar', () => {
  const v = stareView({ state: 'staring', stare: 1.25, need: 2.5, frontal: true, face_m: 1.8 });
  assert.equal(v.text, 'Come here: staring 1.3 / 2.5 s · face at 180 cm');
  assert.equal(v.pct, 50);
  assert.equal(v.cls, 'warn');
});

test('called: green, full bar', () => {
  const v = stareView({ state: 'called', stare: 0, need: 2.5, frontal: true, face_m: 1.5 });
  assert.equal(v.text, 'Come here: CALLED · face at 150 cm');
  assert.equal(v.pct, 100);
  assert.equal(v.cls, 'ok');
});

test('why not, in words', () => {
  const t = (state, extra = {}) => stareView({ state, stare: 0, need: 2.5, frontal: null, face_m: null, ...extra }).text;
  assert.equal(t('no face'), 'Come here: no face');
  assert.equal(t('not frontal', { frontal: false, face_m: 2 }), 'Come here: the face is not looking straight at the camera · face at 200 cm');
  assert.equal(t('too far', { frontal: true, face_m: 5.2 }), 'Come here: too far for a call (how far: Setup → Modes) · face at 520 cm');
  assert.equal(t('look away'), 'Come here: called; look away before calling again');
  assert.equal(t('no frontal data'), 'Come here: this camera does not say whether a face looks straight at it');
  assert.equal(t('no dome angle'), 'Come here: no dome angle (the dome tracker is not running)');
  assert.equal(stareView(null), null);
});
