// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';

test('the heartbeat gives the time since the last scan', async () => {
  const { scanAgeOf } = await import('../www/statuspills.js');
  assert.equal(scanAgeOf('{"t":1000,"scan_age":0.07}'), 0.07);
  assert.equal(scanAgeOf('{"t":1000,"scan_age":null}'), null);
  assert.equal(scanAgeOf('1796635250'), null);          // an older web_console: only the time
  assert.equal(scanAgeOf('not json'), null);
});
