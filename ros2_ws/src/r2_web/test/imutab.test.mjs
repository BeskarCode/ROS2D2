// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs — Setup → IMU is wired in, with the console's shared pieces
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
const section = (html, id) => { const a = html.indexOf(`<section id="${id}"`); return html.slice(a, html.indexOf('</section>', a)); };

test('the IMU is a part of the Sensors tab, with its icon (Sensors · IMU)', () => {
  const h = read('setup.html');
  assert.match(h, /<section id="imu" role="tabpanel" aria-labelledby="tab-sensors"/);
  assert.match(h, /data-go="imu" title="[^"]+"><i class="fa-solid fa-compass"><\/i>IMU/);
});

test('the tab uses the shared pieces', () => {
  const s = section(read('setup.html'), 'imu');
  for (const k of ['class="card"', 'details class="howto"', 'class="systog"', 'fa-ruler-horizontal', 'fa-compass', 'fa-rotate-left', 'fa-burst'])
    assert.ok(s.includes(k), k);
});

test('setup.js knows the imu tab', () => {
  const j = read('setup.js');
  assert.match(j, /TAB_OF = \{[^}]*imu: 'tab-sensors'/);
  assert.ok(j.includes('imuTab.show()') && j.includes('imuTab.hide()'));
});

test('the tab talks to the node by its names', () => {
  const j = read('imu.js');
  for (const k of ['/imu/status', '/imu/data', '/imu/level_here', '/imu/heading_zero', '/imu/forget_calibration', "setParam('/imu'", 'confirmDialog', 'r2web.telemetry'])
    assert.ok(j.includes(k), k);
});

test('a refused Level here opens a dialog that offers to level again', () => {
  const j = read('imu.js');
  assert.match(j, /title: 'Not levelled'/);
  assert.match(j, /ok: 'Level again'/);
  assert.match(j, /if \(again\) level\(\)/);
});

test('setParam can send text (port, box, front)', () => assert.match(read('rosbridge.js'), /string_value/));

test('the manual has Setup → Sensors → IMU in both languages', () => {
  const md = (f) => readFileSync(new URL(`../../../../${f}`, import.meta.url), 'utf8');
  for (const [f, word] of [['MANUAL.md', 'Level here'], ['MANUAL_es.md', 'nivelar']]) {
    const t = md(f);
    assert.ok(t.includes('### Setup → Sensors → IMU'), f);
    assert.ok(t.includes('media/manual/setup-imu.png'), f);
    assert.ok(t.includes(word), `${f}: ${word}`);
    assert.ok(t.indexOf('### Setup → Sensors\n') < t.indexOf('### Setup → Sensors → IMU') && t.indexOf('### Setup → Sensors → IMU') < t.indexOf('### Setup → Motion'), f);
  }
});
