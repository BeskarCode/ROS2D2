// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// Live is for watching: it sends nothing but STOP and the Pico's telemetry request (both from the
// header, statusbar.js). Wiring, read as text: live.js and what it draws with never publish, advertise,
// call a service or set a parameter, and never send a simulator command.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
const SENDS = /\b(publish|advertise|call|setParam|worldCmd)\s*\(/;

test('live.js sends nothing', () => {
  const s = src('live.js');
  assert.doesNotMatch(s, SENDS);
  const rb = s.match(/import \{([^}]*)\} from '\.\/rosbridge\.js'/)[1].split(',').map((x) => x.trim()).sort();
  assert.deepEqual(rb, ['connect', 'scope']);
  assert.match(s, /export const LIVE_PUBLISHES = \[\];/);
});

test('what Live draws and lists with does not even reach rosbridge', () => {
  for (const f of ['navmap.js', 'navview3d.js', 'navreadings.js', 'megalog.js', 'livelogic.js', 'camtile.js', 'mjpeg.js', 'wanderview.js', 'gestureview.js']) {
    assert.doesNotMatch(src(f), /from '\.\/rosbridge\.js'/, f);
  }
});

test('the navigator\'s data only follows topics', () => {
  const s = src('navdata.js');
  assert.match(s, /import \{ scope \} from '\.\/rosbridge\.js'/);
  assert.doesNotMatch(s, SENDS);
});

test('the Live page loads live.js and holds no command buttons', () => {
  const h = src('index.html');
  assert.match(h, /<script type="module" src="live\.js"><\/script>/);
  for (const id of ['modepick', 'track', 'zero', 'cancel', 'reset', 'map-on', 'addpost', 'simulate']) assert.doesNotMatch(h, new RegExp(`id="${id}"`), id);
});
