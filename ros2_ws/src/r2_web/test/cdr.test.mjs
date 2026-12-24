// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// www/cdr.js against the references captured on the Pi (test/fixtures/cdr): foxglove_bridge's
// bytes must decode to exactly what rosbridge sent, and a request must encode byte for byte as rclpy.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { decode, encode } from '../www/cdr.js';

const here = new URL('.', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const fx = join(here, 'fixtures', 'cdr');
const load = (prefix) => readdirSync(fx).filter((n) => n.startsWith(prefix))
  .map((n) => [n, JSON.parse(readFileSync(join(fx, n), 'utf8'))]);
const bytes = (b64) => new Uint8Array(Buffer.from(b64, 'base64'));

test('decodes every fixture to what rosbridge sent', () => {
  const msgs = load('msg__');
  assert.equal(msgs.length, 13);
  for (const [n, f] of msgs) assert.deepEqual(decode(f.schemaName, f.schema, bytes(f.cdr_b64)), f.rosbridge, n);
});

test('decodes every service response to what rosbridge returned', () => {
  for (const [n, s] of load('srv__')) {
    for (const c of s.cases) {
      assert.deepEqual(decode(s.response.schemaName, s.response.schema, bytes(c.response_cdr_b64)), c.response_json, n);
    }
  }
});

test('encodes every service request byte for byte like rclpy', () => {
  for (const [n, s] of load('srv__')) {
    for (const c of s.cases) {
      assert.deepEqual([...encode(s.request.schemaName, s.request.schema, c.request_json)], [...bytes(c.request_cdr_b64)], n);
    }
  }
});

test('an empty request is one padding byte after the header', () => {
  assert.deepEqual([...encode('std_srvs/srv/Trigger_Request', '', {})], [0, 1, 0, 0, 0]);
});

test('a missing field encodes as its zero value', () => {
  const [, s] = load('srv__rcl_interfaces__SetParameters')[0];
  const partial = { parameters: [{ name: 'box', value: { type: 4, string_value: 'standing' } }] };
  const full = { parameters: [{ name: 'box', value: { type: 4, bool_value: false, integer_value: 0, double_value: 0,
    string_value: 'standing', byte_array_value: [], bool_array_value: [], integer_array_value: [],
    double_array_value: [], string_array_value: [] } }] };
  assert.deepEqual([...encode(s.request.schemaName, s.request.schema, partial)],
    [...encode(s.request.schemaName, s.request.schema, full)]);
});

test('a truncated payload throws, never returns half a message', () => {
  const [, f] = load('msg__nav_msgs__Odometry')[0];
  const b = bytes(f.cdr_b64);
  assert.throws(() => decode(f.schemaName, f.schema, b.subarray(0, b.length - 9)), RangeError);
});
