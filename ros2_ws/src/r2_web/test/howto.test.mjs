// Help texts open in a modal window, not folded open in the page (owner, 2026-12-20).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');

test('dialog.js has a help window; howto.js turns every How it works into a button that opens it', () => {
  assert.match(read('dialog.js'), /export function helpDialog\(\{ title, body \}\)/);
  const h = read('howto.js');
  assert.match(h, /export function initHowto\(/);
  assert.match(h, /details\.howto/);
  assert.match(h, /helpDialog\(/);
  assert.match(read('setup.js'), /initHowto\(\)/);
});

test('the ? of a card opens the help window too, it does not fold the text open', () => {
  const c = read('configshell.js');
  assert.match(c, /helpDialog\(/);
  assert.doesNotMatch(c, /helpBox\.hidden = !helpBox\.hidden/);
});
