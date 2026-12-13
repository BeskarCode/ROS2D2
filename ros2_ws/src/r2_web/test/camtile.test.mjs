// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';

test('a tile stays online on camera_info alone and goes OFFLINE after 3 s', async () => {
  const { tileOffline, TILE_OFFLINE_MS, INFO_THROTTLE_MS } = await import('../www/camtile.js');
  assert.equal(INFO_THROTTLE_MS, 1000);
  assert.equal(TILE_OFFLINE_MS, 3000);
  assert.equal(tileOffline(null, 10_000), true);
  assert.equal(tileOffline(10_000 - 2_100, 10_000), false);   // one camera_info a little late: no flicker
  assert.equal(tileOffline(10_000 - 3_001, 10_000), true);
});

test('fps shows – for a camera whose detector is idle', async () => {
  const { fpsText } = await import('../www/camtile.js');
  assert.equal(fpsText([15, 0]), '15 · – fps');
  assert.equal(fpsText([]), '– fps');
});

test('the plain picture unless the faces are in use; pixelate never shows raw faces', async () => {
  const { tileTopic } = await import('../www/camtile.js');
  assert.equal(tileTopic('cam1'), '/cameras/cam1/image_raw');
  assert.equal(tileTopic('cam1', { trackOn: true }), '/cameras/cam1/faces/image');
  assert.equal(tileTopic('cam1', { mode: 'patrol' }), '/cameras/cam1/faces/image');   // face_watch: a mode wants faces
  assert.equal(tileTopic('cam1', { pixelate: true }), '/cameras/cam1/faces/image');
  assert.equal(tileTopic('cam1', { showFaces: true }), '/cameras/cam1/faces/image');
});
