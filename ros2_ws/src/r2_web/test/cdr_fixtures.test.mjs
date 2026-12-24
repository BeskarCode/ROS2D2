// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// Every message and service type a page uses has its reference in test/fixtures/cdr (captured from
// foxglove_bridge and rosbridge by make_cdr_fixtures.py): a new type in a page needs a new capture.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const here = new URL('.', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const www = join(here, '..', 'www');
const fx = join(here, 'fixtures', 'cdr');

export function typesInPages() {
  const types = new Set();
  for (const f of readdirSync(www).filter((n) => n.endsWith('.js'))) {
    const src = readFileSync(join(www, f), 'utf8');
    for (const m of src.matchAll(/'([a-z_]+\/(?:msg|srv)\/[A-Za-z0-9]+)'/g)) types.add(m[1]);
  }
  return [...types].sort();
}

test('every message type the pages use has a fixture', () => {
  const types = typesInPages();
  assert.ok(types.length >= 15, `only ${types.length} types found: the scan is broken`);
  const missing = types.filter((t) => {
    const [pkg, kind, name] = t.split('/');
    return !existsSync(join(fx, `${kind}__${pkg}__${name}.json`));
  });
  assert.deepEqual(missing, []);
});

test('every fixture starts with the little-endian CDR header', () => {
  for (const f of readdirSync(fx).filter((n) => n.startsWith('msg__'))) {
    const d = JSON.parse(readFileSync(join(fx, f), 'utf8'));
    assert.equal(Buffer.from(d.cdr_b64, 'base64').subarray(0, 4).toString('hex'), '00010000', f);
  }
});
