// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';

test('the camera setup offers at most the profile fps', async () => {
  const { capFps, CAMERA_FPS } = await import('../www/cammode.js');
  assert.equal(CAMERA_FPS, 15);
  assert.equal(capFps('640x480@30'), '640x480@15');
  assert.equal(capFps('640x480@30', 30), '640x480@30');
  assert.equal(capFps('640x480@15'), '640x480@15');
  assert.equal(capFps('1280x720@7.5'), '1280x720@7.5');
  assert.equal(capFps('weird'), 'weird');
});
