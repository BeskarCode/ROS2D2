// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CONFIRM } from '../www/confirms.js';

test('the three confirmations', () => {
  assert.deepEqual(Object.keys(CONFIRM), ['restart', 'navDefaults', 'resetRoom']);
  assert.equal(CONFIRM.restart.title, 'Save and restart ROS2D2?'); assert.equal(CONFIRM.restart.ok, 'Save and restart');
  assert.match(CONFIRM.restart.warn, /automatic mode/);
  assert.equal(CONFIRM.navDefaults.ok, 'Use the defaults'); assert.equal(CONFIRM.resetRoom.ok, 'Reset');
});
test('the pages ask before acting', () => {
  const src = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
  assert.match(src('setup.js'), /confirmDialog\(CONFIRM\.restart\)/);
  assert.match(src('navpage.js'), /confirmDialog\(CONFIRM\.navDefaults\)/);
  assert.match(src('navpage.js'), /confirmDialog\(CONFIRM\.resetRoom\)/);
  assert.match(src('setup.js'), /Saved, but not restarted: /);
});
