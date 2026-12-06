// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs — Setup → System: Restart and Shut down for the Pi
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');
const md = (f) => readFileSync(new URL(`../../../../${f}`, import.meta.url), 'utf8');

test('the Raspberry Pi block has Restart and Shut down', () => {
  const h = read('setup.html');
  const a = h.indexOf('fa-raspberry-pi"></i>Raspberry Pi <span');
  const block = h.slice(a, h.indexOf('</div>', h.indexOf('id="sys-pi"', a)) + 200);
  assert.match(block, /id="sys-pi-restart"[^>]*><i class="fa-solid fa-rotate-right"><\/i>Restart/);
  assert.match(block, /id="sys-pi-off"[^>]*><i class="fa-solid fa-power-off"><\/i>Shut down/);
  assert.ok(block.includes('id="sys-pi-power"'), 'the notice line');
});

test('system.js asks first and says what to do next', () => {
  const j = read('system.js');
  assert.ok(j.includes("'api/system/power'"));
  assert.ok(j.includes("title: 'Shut the Pi down?'") && j.includes("title: 'Restart the Pi?'"));
  assert.ok(j.includes("Shutting down. Wait until the Pi's green LED stops blinking (about 20 s), then cut the power. It starts again on its own when the power comes back."));
  assert.ok(j.includes('Restarting: the console comes back in about a minute.'));
});

test('the not-answering cover says why when the Pi was shut down on purpose', () => {
  const o = read('offline.js');
  assert.match(o, /export function expectDown\(title, what(, onBack)?\)/);
  assert.ok(o.includes('planned ? planned.title'), 'the planned title replaces the usual one');
  const j = read('system.js');
  assert.match(j, /import \{ expectDown \} from '\.\/offline\.js'/);
  assert.ok(j.includes("expectDown(off ? 'The Pi is shutting down' : 'The Pi is restarting'"));
});

test('a ping that still answers right after the request does not forget the planned notice', () => {
  const o = read('offline.js');
  assert.ok(o.includes('if (was) planned = null;'), 'only forgotten once the Pi was down and came back');
  assert.ok(!/\n\s*planned = null;/.test(o), 'never cleared unconditionally');
});

test('back after a restart: the buttons work again and the note goes', () => {
  const o = read('offline.js');
  assert.match(o, /export function expectDown\(title, what, onBack\)/);
  assert.ok(o.includes('if (was && planned && planned.onBack) planned.onBack();'));
  const j = read('system.js');
  assert.ok(j.includes("$('sys-pi-restart').disabled = $('sys-pi-off').disabled = false;"));
});

test('both manuals explain it', () => {
  for (const [f, words] of [['MANUAL.md', ['Shut down', 'Restart', 'starts again on its own']],
    ['MANUAL_es.md', ['Shut down', 'Restart', 'arranca sola']]]) {
    const t = md(f);
    for (const w of words) assert.ok(t.includes(w), `${f}: ${w}`);
  }
});
