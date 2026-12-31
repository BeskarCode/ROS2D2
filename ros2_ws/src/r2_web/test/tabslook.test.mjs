// Tabs look like folder tabs (one in front, the others behind), never like buttons (owner, 2026-12-20).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8');

test('the sub-switches of a tab are tabs, not a segmented button', () => {
  const h = read('setup.html');
  assert.doesNotMatch(h, /class="seg subseg"/);
  assert.equal((h.match(/<span class="subtabs" role="tablist">/g) || []).length, 6);
  assert.match(read('setup.js'), /\.subtabs button/);
});

test('folder tabs: rounded top, on a baseline, the open one in front and joined to the page', () => {
  const c = read('console.css');
  assert.match(c, /\.tabs, \.subtabs \{[^}]*border-bottom: 1px solid var\(--line2\)/);
  assert.match(c, /\.tabs button, \.subtabs button \{[^}]*border-radius: var\(--r-l\) var\(--r-l\) 0 0/);
  // the ones behind keep the grey line under them
  assert.match(c, /\.tabs button, \.subtabs button \{[^}]*border: 1px solid var\(--line2\); border-radius/);
  assert.match(c, /\.tabs button\.on, \.subtabs button\.on \{[^}]*background: var\(--bg\);[^}]*z-index: var\(--z-raised\)/);
});

test('Motion and Runs scroll on a desktop, where the page itself does not (New map was cut off, 2026-12-31)', () => {
  assert.match(read('setup.html'), /#motion:not\(\[hidden\]\), #runs:not\(\[hidden\]\) \{ overflow: auto; \}/);
});
