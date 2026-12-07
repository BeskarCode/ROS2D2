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

test('the first pill says whether ROS2D2 runs the real droid or the simulation, on every page', async () => {
  const { statusPills } = await import('../www/statuspills.js');
  const sim = statusPills({ run: 'sim' }, 0)[0];
  assert.equal(sim.key, 'run');
  assert.equal(sim.text, 'SIMULATION');
  assert.equal(sim.cls, 'warn');
  assert.equal(sim.href, 'setup.html#system');                  // where it is switched
  const real = statusPills({ run: 'real' }, 0)[0];
  assert.equal(real.text, 'REAL DROID');
  assert.equal(real.cls, 'ok');
  assert.equal(statusPills({}, 0)[0].text, 'Droid: …');           // not known yet
});
