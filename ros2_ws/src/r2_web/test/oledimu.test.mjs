// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs — the board display's IMU page (Pico fw 0.4.0) in the console
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { displayButtons } from '../www/systemfmt.js';

const read = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
const md = (f) => readFileSync(new URL(`../../../../${f}`, import.meta.url), 'utf8');

test('the screen picker offers the IMU page after the connectors', () => {
  const j = read('system.js');
  const at = j.indexOf("$('brd-screen').innerHTML");
  const stmt = j.slice(at, j.indexOf(';', at));
  assert.ok(stmt.includes('CONNECTORS.map'), 'connectors first');
  assert.ok(stmt.indexOf('value="IMU"') > stmt.indexOf('CONNECTORS.map'), 'IMU after them');
});

test('DS IMU lights On with IMU picked', () => assert.deepEqual(displayButtons('IMU'), { on: true, screen: 'IMU' }));

test('both manuals put the IMU page after US5 in the DISPLAY cycle', () => {
  for (const f of ['MANUAL.md', 'MANUAL_es.md']) assert.ok(md(f).includes('US5 → IMU'), f);
});
