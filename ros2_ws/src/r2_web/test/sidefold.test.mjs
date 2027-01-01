// IDE-like side panels: a list on the left and an inspector on the right, each folding to a strip.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');

test('the fold state is remembered per panel, open by default', async () => {
  const { foldedFrom, foldKey } = await import('../www/sidefold.js');
  assert.equal(foldKey('sensors-list'), 'r2web.fold.sensors-list');
  assert.equal(foldedFrom(null), false);
  assert.equal(foldedFrom('1'), true);
  assert.equal(foldedFrom('0'), false);
});

test('Setup -> Sensors: the list and the inspector are folding side panels around the map', () => {
  const h = read('setup.html');
  const s = h.slice(h.indexOf('<section id="sensors"'), h.indexOf('<section id="imu"'));
  assert.match(s, /<aside class="side" id="s-side" data-fold="sensors-list" data-label="Sensors">/);
  assert.match(s, /<aside class="side right" id="s-inspect" data-fold="sensors-card" data-label="Selected sensor">[\s\S]*id="sinspect"/);
  assert.ok(s.indexOf('id="s-side"') < s.indexOf('id="viewer"') && s.indexOf('id="viewer"') < s.indexOf('id="s-inspect"'));
  assert.match(read('setup.js'), /initFolds\(\)/);
});

test('sensors.js puts the selected card in the inspector and finds cards in the whole tab', () => {
  const j = read('sensors.js');
  assert.match(j, /\(s\.name === selected \? \$\('sinspect'\) : box\)\.append\(el\)/);
  assert.doesNotMatch(j, /#slist \.sensor/);
  assert.doesNotMatch(j, /\$\('slist'\)\.children\]\.find/);
});

test('Modes: the right column is an accordion (one section open at a time, remembered), no scroll', async () => {
  const { accKey } = await import('../www/sidefold.js');
  assert.equal(accKey('modes-side'), 'r2web.acc.modes-side');
  const h = read('setup.html');
  assert.match(h, /<div class="mcol" data-accordion="modes-side">/);
  assert.match(read('sidefold.js'), /export function initAccordions\(/);
  assert.match(read('setup.js'), /initAccordions\(\)/);
});

test('Modes: one mode open at a time in the list (its drawing and note), the rest one line each; the gesture map in two columns', () => {
  const js = read('modes.js');
  assert.match(js, /row\.className = 'mrow' \+ \(active === m \? ' active' : ''\) \+ \(openMode === m \? ' open' : ''\)/);
  assert.match(js, /localStorage\.setItem\('r2web\.modeopen', m\)/);
  const h = read('setup.html');
  assert.match(h, /\.mrow:not\(\.open\) \.mdiag, \.mrow:not\(\.open\) \.mnote, \.mrow:not\(\.open\) \.mname code \{ display: none; \}/);
  assert.match(h, /#m-g-map \{ display: grid; grid-template-columns: 1fr 1fr;/);
  // each gesture on one line: its icon and short name, the full description on hover
  assert.match(js, /lab\.title = GESTURE_LABELS\[gesture\]/);
  // the come here and gestures explanations open in a window, like every How it works
  assert.match(h, /<div class="mcard" id="m-come">\s*<h4>[^<]*<i[^>]*><\/i>Come here<\/h4>\s*<details class="howto">/);
  assert.match(h, /<div class="mcard" id="m-gestures">\s*<h4>[^<]*<i[^>]*><\/i>Gestures<\/h4>\s*<details class="howto">/);
});

test('System: the Pico board keeps its shape when the Mega log takes room (it was squashed, its labels on top of each other)', () => {
  const h = read('setup.html');
  assert.match(h, /\.syslive \.pcb \{ flex: none; \}/);
  // and about as tall as the room left, its shape kept (never stretched by the column)
  assert.match(read('boardview.js'), /<div class="pcbfit"><div class="pcb" id="bv-pcb">/);
  assert.match(h, /#system \.syscols \.pcb \{ width: min\(100%, 500px, max\(360px, \(100vh - 650px\) \* 80 \/ 90\)\); \}/);
  assert.doesNotMatch(h, /(syslive|pcb)[^}]*container-type: size/);
});
