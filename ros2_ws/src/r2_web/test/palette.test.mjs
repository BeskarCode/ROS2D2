import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { STATE_COLOURS, SENSOR_COLOURS, hexNumber } from '../www/palette.js';

const src = (f) => readFileSync(new URL('../www/' + f, import.meta.url), 'utf8');

test('the state colours are the CSS tokens', () => {
  const css = readFileSync(new URL('../www/console.css', import.meta.url), 'utf8');
  for (const [k, v] of Object.entries({ ok: '--green', warn: '--amber', bad: '--red' }))
    assert.match(css, new RegExp(`${v}: ${STATE_COLOURS[k]};`));
});
test('one source for the sensor colours', async () => {
  const { TYPES } = await import('../www/sensormath.js');
  for (const [t, c] of Object.entries(SENSOR_COLOURS)) assert.equal(TYPES[t].colour, c);
  for (const f of ['navmap.js', 'navreadings.js', 'navview3d.js', 'domecard.js', 'setup.js'])
    assert.match(src(f), /from '\.\/palette\.js'/, f);
  assert.doesNotMatch(src('navmap.js') + src('navview3d.js'), /'#f85149'|'#39c5cf'/);
});
test('hexNumber', () => assert.equal(hexNumber('#3b82f6'), 0x3b82f6));
