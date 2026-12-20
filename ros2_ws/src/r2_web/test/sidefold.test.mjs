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
