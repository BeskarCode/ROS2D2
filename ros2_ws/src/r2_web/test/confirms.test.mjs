// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CONFIRM } from '../www/confirms.js';

test('the seven confirmations', () => {
  assert.deepEqual(Object.keys(CONFIRM), ['restart', 'navDefaults', 'resetRoom', 'slam', 'useMap', 'trimRuns', 'deleteRun']);
  assert.equal(CONFIRM.trimRuns(3, 'a', 'b').ok, 'Save and delete 3'); assert.match(CONFIRM.trimRuns(1, 'a', 'a').warn, /cannot be undone/);
  assert.equal(CONFIRM.deleteRun.ok, 'Delete'); assert.match(CONFIRM.deleteRun.warn, /cannot be undone/);
  assert.equal(CONFIRM.restart.title, 'Save and restart ROS2D2?'); assert.equal(CONFIRM.restart.ok, 'Save and restart');
  assert.match(CONFIRM.restart.warn, /automatic mode/);
  assert.equal(CONFIRM.navDefaults.ok, 'Use the defaults'); assert.equal(CONFIRM.resetRoom.ok, 'Reset');
  assert.equal(CONFIRM.slam.ok, 'Stop mapping'); assert.match(CONFIRM.slam.lines[0], /not saved/);
  assert.equal(CONFIRM.useMap('casa').ok, 'Use this map now'); assert.equal(CONFIRM.useMap('casa').cancel, 'Keep mapping');
});
test('the pages ask before acting', () => {
  const src = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
  assert.match(src('setup.js'), /confirmDialog\(CONFIRM\.restart\)/);
  assert.match(src('tab_motion.js'), /confirmDialog\(CONFIRM\.navDefaults\)/);
  assert.match(src('tab_sim.js'), /confirmDialog\(CONFIRM\.resetRoom\)/);
  assert.match(src('tab_motion.js'), /confirmDialog\(CONFIRM\.slam\)/);
  assert.match(src('runs.js'), /confirmDialog\(CONFIRM\.deleteRun\)/);
  assert.match(src('setup.js'), /Saved, but not restarted: /);
});

test('Navigation: the map draws only the sensors in use, the list keeps the ignored ones marked', () => {
  const src = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
  assert.match(src('navdata.js'), /sensors: inUseSensors\(P\.sensors\)/);
  assert.match(src('navdata.js'), /sensorHits\(inUseSensors\(P\.sensors\)/);
  assert.match(src('navreadings.js'), /s\.enabled === false \? 'ignored'/);
});
