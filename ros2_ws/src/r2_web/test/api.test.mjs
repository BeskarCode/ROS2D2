// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { getJson, postJson, poll } from '../www/api.js';

let last = null;
function fetchAnswers({ status, body }) {
  globalThis.fetch = async (url, opts = {}) => { last = { url, ...opts };
    return { ok: status >= 200 && status < 300, status, json: async () => body }; };
}
function fetchThrows(err) { globalThis.fetch = async () => { throw err; }; }
const lastRequest = () => last;

test('postJson sends JSON and reports a server error as error', async () => {
  fetchAnswers({ status: 400, body: { error: 'not saved: bad yaml' } });
  const r = await postJson('api/nav', { yaml: 'x' });
  assert.deepEqual(lastRequest().headers, { 'Content-Type': 'application/json' });
  assert.equal(lastRequest().body, JSON.stringify({ yaml: 'x' }));
  assert.deepEqual(r, { ok: false, data: { error: 'not saved: bad yaml' }, error: 'not saved: bad yaml' });
});
test('no answer is an error, never a throw', async () => {
  fetchThrows(new TypeError('Failed to fetch'));
  assert.deepEqual(await getJson('api/modes'), { ok: false, data: null, error: 'the Pi does not answer' });
  assert.deepEqual(await postJson('api/modes', {}), { ok: false, data: null, error: 'the Pi does not answer' });
});
test('a 200 with {error} is not ok', async () => {
  fetchAnswers({ status: 200, body: { error: 'no file' } });
  assert.equal((await getJson('api/modes')).ok, false);
});
test('getJson never uses the cache and a good answer is ok', async () => {
  fetchAnswers({ status: 200, body: { a: 1 } });
  const r = await getJson('api/modes');
  assert.equal(lastRequest().cache, 'no-store');
  assert.deepEqual(r, { ok: true, data: { a: 1 }, error: null });
});
test('an answer that is not JSON is an error', async () => {
  globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => { throw new SyntaxError('x'); } });
  assert.equal((await getJson('api/modes')).ok, false);
});
test('poll skips hidden pages', (t) => {
  t.mock.timers.enable({ apis: ['setInterval'] });
  globalThis.document = { visibilityState: 'hidden' };
  let n = 0; const stop = poll(() => n++, 1000);
  assert.equal(n, 0);                                // hidden: not even the first call
  t.mock.timers.tick(3000); assert.equal(n, 0);
  document.visibilityState = 'visible';
  t.mock.timers.tick(1000); assert.equal(n, 1);
  stop(); t.mock.timers.tick(5000); assert.equal(n, 1);
});

test('getJson with onProgress reads by parts and says how much has come', async () => {
  globalThis.fetch = async () => new Response('{"a":[1,2,3]}', { headers: { 'X-Full-Length': '13' } });
  const seen = [];
  assert.deepEqual(await getJson('api/runs/x', (n, all) => seen.push([n, all])), { ok: true, data: { a: [1, 2, 3] }, error: null });
  assert.deepEqual(seen.at(-1), [13, 13]);
});
