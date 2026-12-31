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

test('Motion scrolls on a desktop, where the page itself does not (New map was cut off, 2026-12-31)', () => {
  assert.match(read('setup.html'), /#motion:not\(\[hidden\]\) \{ overflow: auto; \}/);
});

test('Runs shows a whole run without scrolling on a desktop (owner, 2026-12-31)', () => {
  const h = read('setup.html');
  assert.match(h, /#runs \.rundetail:has\(> \.rungraphs\) \{ display: grid;/);
  assert.match(h, /#runs \.runpanel \{ flex: 1; min-height: 0;/);           // the graphs share the height
  assert.match(h, /'strip view what' 'graphs view what'/);                  // the strip over the graphs: same time axis
});
