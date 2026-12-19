// Every Manual button lands on a heading that exists, in both manuals (GitHub's heading anchors).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const root = new URL('../../../../', import.meta.url);
const slug = (h) => h.trim().toLowerCase().replace(/[^\p{L}\p{N}\s-]/gu, '').replace(/\s/g, '-');
const anchors = (f) => new Set(readFileSync(new URL(f, root), 'utf8').split('\n')
  .filter((l) => /^#{1,6} /.test(l)).map((l) => slug(l.replace(/^#+ /, ''))));

test('the Setup tabs and sections link to headings that exist in both manuals', async () => {
  const { MANUAL_ANCHOR } = await import('../www/viewlogic.js');
  const want = ['sensors', 'imu', 'cameras', 'dome', 'motion', 'modes', 'system', 'advanced', 'file', 'sim']
    .map((k) => MANUAL_ANCHOR(k));
  for (const f of ['MANUAL.md', 'MANUAL_es.md']) {
    const a = anchors(f);
    for (const w of [...want, 'live', 'setup', 'navigation', 'map-and-route']) assert.ok(a.has(w), `${f}: #${w}`);
  }
  assert.equal(MANUAL_ANCHOR('imu'), 'setup--sensors--imu');
  assert.equal(MANUAL_ANCHOR('dome'), 'setup--cameras-and-dome');
  assert.equal(MANUAL_ANCHOR('unknown'), 'setup');
});

test('setup.js takes the Manual link from MANUAL_ANCHOR', () => {
  const s = readFileSync(new URL('../www/setup.js', import.meta.url), 'utf8');
  assert.match(s, /MANUAL\.md#\$\{MANUAL_ANCHOR\(/);
  assert.doesNotMatch(s, /MANUAL_OF/);
});
