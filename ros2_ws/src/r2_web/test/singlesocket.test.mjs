// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// One rosbridge socket per page: every page talks through the shared one in rosbridge.js.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const WWW = join(dirname(fileURLToPath(import.meta.url)), '..', 'www');

test('only rosbridge.js opens a WebSocket', () => {
  const offenders = readdirSync(WWW).filter((f) => f.endsWith('.js') && f !== 'rosbridge.js')
    .filter((f) => /new WebSocket\(/.test(readFileSync(join(WWW, f), 'utf8')));
  assert.deepEqual(offenders, []);
});
