// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { PROFILE_LABELS, gate, onHardware, parseHardware, renderSettings, setHardware } from '../www/hardware.js';

const sys = (profile, capabilities) => ({ info: { hardware: { profile, capabilities } } });
const pi4 = parseHardware(sys('pi4', { nav2: false, slam: true, waypoint_patrol: true, web_3d_quality: 'standard' }));
test('pi4 keeps everything but Nav2', () => {
  for (const f of ['goto', 'forward', 'patrol', 'follow', 'free', 'come', 'gestures', 'slam', 'waypoint_patrol', 'face_tracking'])
    assert.deepEqual(gate(pi4, f), { enabled: true, reason: '' }, f);
  assert.deepEqual(gate(pi4, 'nav2'), { enabled: false, reason: 'needs Raspberry Pi 5' });
});
test('Pi 5 and the simulation have Nav2', () => {
  for (const p of ['pi5_8gb', 'sim']) assert.equal(gate(parseHardware(sys(p, { nav2: true })), 'nav2').enabled, true);
});
test('unknown hardware hides nothing; Nav2 waits and says why', () => {
  for (const b of [null, {}, 'x', { info: {} }, { info: { hardware: { profile: 'pi4' } } }]) {
    const hw = parseHardware(b);
    assert.equal(gate(hw, 'patrol').enabled, true);
    assert.notEqual(gate(hw, 'nav2').reason, '');
  }
});
test('3D quality', () => {
  assert.deepEqual(renderSettings('standard'), { pixelRatioMax: 2, antialias: true });   // today's render: no visual downgrade on a Pi 4
  assert.deepEqual(renderSettings('high'), { pixelRatioMax: 2, antialias: true });
  assert.deepEqual(renderSettings(undefined), { pixelRatioMax: 2, antialias: true });
  assert.deepEqual(renderSettings('ultra'), { pixelRatioMax: 2, antialias: true });
});
test('labels and the shared profile reach late listeners', () => {
  assert.equal(PROFILE_LABELS.pi5_8gb, 'Pi 5 8 GB');
  const seen = [];
  setHardware(pi4);
  onHardware((hw) => seen.push(hw.profile));     // already known: called now
  setHardware(parseHardware(sys('pi5_8gb', { nav2: true })));
  assert.deepEqual(seen, ['pi4', 'pi5_8gb']);
});

test('applyPixelRatio: onChange never runs while it is called; a later ratio change calls it', async () => {
  const { applyPixelRatio } = await import('../www/hardware.js');
  globalThis.devicePixelRatio = 2;
  let ratio = 1, sets = 0, redraws = 0;
  const r = { getPixelRatio: () => ratio, setPixelRatio: (v) => { ratio = v; sets++; } };
  applyPixelRatio(r, () => redraws++);          // ratio 1 -> 2 here, silently (and a known profile replays synchronously)
  assert.deepEqual([sets, redraws, ratio], [1, 0, 2]);
  setHardware(parseHardware(sys('pi4', { web_3d_quality: 'standard' })));   // same ratio: untouched
  assert.deepEqual([sets, redraws], [1, 0]);
  globalThis.devicePixelRatio = 1;
  setHardware(parseHardware(sys('pi5_8gb', { web_3d_quality: 'high' })));   // ratio changes later: redraw
  assert.equal(ratio, 1);
  assert.equal(redraws >= 1, true);
});
