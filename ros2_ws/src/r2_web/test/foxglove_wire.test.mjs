// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// rosbridge.js when the Pi runs foxglove_bridge (web_bridge:=foxglove): against a pretend
// foxglove_bridge that speaks its protocol (advertise, binary messages, services in CDR), with the
// CDR captured on the Pi (test/fixtures/cdr). The pages call the same functions as with rosbridge.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const here = new URL('.', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const fixture = (n) => JSON.parse(readFileSync(join(here, 'fixtures', 'cdr', n), 'utf8'));

// ---- the browser bits
const realSetTimeout = globalThis.setTimeout;
const timers = [];
globalThis.setTimeout = (fn, ms, ...a) => { const t = realSetTimeout(fn, ms, ...a); t.unref?.(); timers.push(t); return t; };
globalThis.location = { hostname: 'r2pi', href: 'http://r2pi:8080/' };
const docListeners = {};
globalThis.document = { addEventListener: (t, fn) => { (docListeners[t] ||= []).push(fn); }, hidden: false,
  visibilityState: 'visible', createElement: () => ({}), head: { append() {} }, body: { append() {} } };
const winListeners = {};
globalThis.window = { addEventListener: (type, fn) => { (winListeners[type] ||= []).push(fn); } };
const fetched = [];
const posted = [];
globalThis.fetch = async (url, opts = {}) => {
  fetched.push(url);
  if (url === '/api/bridge') return { ok: true, json: async () => ({ bridge: 'foxglove' }) };
  if (url === '/api/nodes') return { ok: true, json: async () => ({ nodes: ['/fake_lidar', '/web_console'] }) };
  if (url === '/api/latched') { posted.push(JSON.parse(opts.body)); return { ok: true, json: async () => ({ ok: true }) }; }
  return { ok: true, json: async () => ({}) };
};
const tick = () => new Promise((r) => realSetTimeout(r, 0));
const wait = (ms) => new Promise((r) => realSetTimeout(r, ms));

const sockets = [];
class FakeFox {
  static CONNECTING = 0; static OPEN = 1; static CLOSING = 2; static CLOSED = 3;
  constructor(url, protocols) {
    this.url = url; this.protocols = protocols; this.readyState = FakeFox.CONNECTING;
    this.text = []; this.bin = []; sockets.push(this);
  }
  send(d) { if (typeof d === 'string') this.text.push(JSON.parse(d)); else this.bin.push(new Uint8Array(d)); }
  close() { this.readyState = FakeFox.CLOSED; this.onclose?.(); }
  open() { this.readyState = FakeFox.OPEN; this.onopen?.(); }
  drop() { this.close(); }
  json(o) { this.onmessage?.({ data: JSON.stringify(o) }); }
  binary(u8) { this.onmessage?.({ data: u8.buffer.slice(u8.byteOffset, u8.byteOffset + u8.byteLength) }); }
  advertise(id, topic, f) {
    this.json({ op: 'advertise', channels: [{ id, topic, encoding: 'cdr', schemaName: f.schemaName, schema: f.schema, schemaEncoding: 'ros2msg' }] });
  }
  message(subId, f) {
    const payload = Buffer.from(f.cdr_b64, 'base64');
    const b = new Uint8Array(13 + payload.length);
    const v = new DataView(b.buffer);
    v.setUint8(0, 1); v.setUint32(1, subId, true); v.setBigUint64(5, 0n, true);
    b.set(payload, 13);
    this.binary(b);
  }
  subscribed(topicChannelId) {
    return this.text.filter((m) => m.op === 'subscribe').flatMap((m) => m.subscriptions).filter((s) => s.channelId === topicChannelId);
  }
}
globalThis.WebSocket = FakeFox;

const STRING = fixture('msg__std_msgs__String.json');
const ODOM = fixture('msg__nav_msgs__Odometry.json');
const SETP = fixture('srv__rcl_interfaces__SetParameters.json');
const TRIG = fixture('srv__std_srvs__Trigger.json');

const rb = await import('../www/rosbridge.js');
rb.connect();
await tick(); await tick();                 // /api/bridge said foxglove: a new socket with its subprotocol
const fox = () => { const w = sockets.at(-1); if (w.readyState !== FakeFox.OPEN) w.open(); return w; };

test('the socket asks for the foxglove.sdk.v1 subprotocol', () => {
  assert.ok(fetched.includes('/api/bridge'));
  assert.deepEqual(fox().protocols, ['foxglove.sdk.v1']);
  assert.equal(fox().url, 'ws://localhost:8080/rosbridge');
});

test('a subscription made before the channel is advertised starts when it is', () => {
  const w = fox();
  const got = [];
  rb.subscribe('/nav/state', 'std_msgs/msg/String', (m) => got.push(m));
  assert.equal(w.text.filter((m) => m.op === 'subscribe').length, 0);
  w.advertise(7, '/nav/state', STRING);
  const s = w.subscribed(7);
  assert.equal(s.length, 1);
  w.message(s[0].id, STRING);
  assert.deepEqual(got, [STRING.rosbridge]);
});

test('an unadvertised channel that comes back with a new id is subscribed again', () => {
  const w = fox();
  const got = [];
  rb.subscribe('/odom', 'nav_msgs/msg/Odometry', (m) => got.push(m));
  w.advertise(11, '/odom', ODOM);
  assert.equal(w.subscribed(11).length, 1);
  w.json({ op: 'unadvertise', channelIds: [11] });
  w.advertise(12, '/odom', ODOM);
  const s = w.subscribed(12);
  assert.equal(s.length, 1);
  w.message(s[0].id, ODOM);
  assert.deepEqual(got, [ODOM.rosbridge]);
});

test('a binary message reaches the callback decoded, and unsubscribe asks the bridge to stop', () => {
  const w = fox();
  const got = [];
  const cb = (m) => got.push(m.data);
  rb.subscribe('/mega/log', 'std_msgs/msg/String', cb);
  w.advertise(20, '/mega/log', STRING);
  const [s] = w.subscribed(20);
  w.message(s.id, STRING);
  assert.equal(got.length, 1);
  rb.unsubscribe('/mega/log', cb);
  assert.ok(w.text.some((m) => m.op === 'unsubscribe' && m.subscriptionIds.includes(s.id)));
  w.message(s.id, STRING);                   // one already on its way: nobody gets it
  assert.equal(got.length, 1);
});

test('a throttled callback gets the latest message once its time is up', async () => {
  const w = fox();
  const got = [];
  const cb = (m) => got.push(m.data);
  rb.subscribe('/ranges', 'std_msgs/msg/String', cb, 80);
  w.advertise(30, '/ranges', STRING);
  const [s] = w.subscribed(30);
  const enc = (text) => {
    const body = new TextEncoder().encode(text);
    const p = new Uint8Array(4 + 4 + body.length + 1);
    const v = new DataView(p.buffer);
    p.set([0, 1, 0, 0]); v.setUint32(4, body.length + 1, true); p.set(body, 8);
    return Buffer.from(p).toString('base64');
  };
  for (const n of ['1', '2', '3', '4', '5']) w.message(s.id, { cdr_b64: enc(n) });
  assert.deepEqual(got, ['1']);
  await wait(120);
  assert.deepEqual(got, ['1', '5']);
  rb.unsubscribe('/ranges', cb);
});

test('publish advertises a json channel once and sends op 1 with its id', () => {
  const w = fox();
  rb.publish('/pad/foot', 'std_msgs/msg/String', { data: 'a' });
  rb.publish('/pad/foot', 'std_msgs/msg/String', { data: 'b' });
  const ads = w.text.filter((m) => m.op === 'advertise').flatMap((m) => m.channels).filter((c) => c.topic === '/pad/foot');
  assert.equal(ads.length, 1);
  assert.equal(ads[0].encoding, 'json');
  assert.equal(ads[0].schemaName, 'std_msgs/msg/String');
  const last = w.bin.at(-1);
  assert.equal(last[0], 1);
  assert.equal(new DataView(last.buffer).getUint32(1, true), ads[0].id);
  assert.deepEqual(JSON.parse(new TextDecoder().decode(last.subarray(5))), { data: 'b' });
});

test('a latched publish is posted to the web server, not sent to the bridge', async () => {
  const w = fox();
  rb.advertise('/r2/track_mode', 'std_msgs/msg/Bool', { latch: true });
  rb.publish('/r2/track_mode', 'std_msgs/msg/Bool', { data: true }, { latch: true });
  await tick();
  assert.deepEqual(posted.at(-1), { topic: '/r2/track_mode', msg: { data: true } });
  const topics = w.text.filter((m) => m.op === 'advertise').flatMap((m) => m.channels).map((c) => c.topic);
  assert.ok(!topics.some((t) => t.includes('track_mode')));
});

const advertiseServices = (w) => w.json({ op: 'advertiseServices', services: [
  { id: 5, name: '/imu/set_parameters', type: SETP.type, request: SETP.request, response: SETP.response },
  { id: 6, name: '/imu/level_here', type: TRIG.type, request: TRIG.request, response: TRIG.response },
] });
const answer = (w, payloadB64) => {
  const req = w.bin.at(-1);
  const v = new DataView(req.buffer);
  const sid = v.getUint32(1, true), cid = v.getUint32(5, true);
  const payload = Buffer.from(payloadB64, 'base64');
  const b = new Uint8Array(16 + payload.length);
  const bv = new DataView(b.buffer);
  b[0] = 3; bv.setUint32(1, sid, true); bv.setUint32(5, cid, true); bv.setUint32(9, 3, true);
  b.set([99, 100, 114], 13); b.set(payload, 16);
  w.binary(b);
  return { sid, req };
};

test('a service call is encoded in cdr and its response decoded; a failure gives null', async () => {
  const w = fox();
  advertiseServices(w);
  const p = rb.call('/imu/level_here', 'std_srvs/srv/Trigger', {});
  const { sid, req } = answer(w, TRIG.cases[0].response_cdr_b64);
  assert.equal(sid, 6);
  assert.equal(new TextDecoder().decode(req.subarray(13, 16)), 'cdr');
  assert.deepEqual([...req.subarray(16)], [...Buffer.from(TRIG.cases[0].request_cdr_b64, 'base64')]);
  assert.deepEqual(await p, TRIG.cases[0].response_json);
  const q = rb.call('/imu/level_here', 'std_srvs/srv/Trigger', {});
  const cid = new DataView(w.bin.at(-1).buffer).getUint32(5, true);
  w.json({ op: 'serviceCallFailure', serviceId: 6, callId: cid, message: 'no' });
  assert.equal(await q, null);
});

test('a call to a service the bridge does not know gives null after 3 s', async () => {
  fox();
  assert.equal(await rb.call('/nobody/here', 'std_srvs/srv/Trigger', {}), null);
});

test('setParam returns rosbridge\'s shape', async () => {
  const w = fox();
  advertiseServices(w);
  const p = rb.setParam('/imu', 'box', 'standing');
  answer(w, SETP.cases[0].response_cdr_b64);
  const r = await p;
  assert.deepEqual(r, SETP.cases[0].response_json);
  assert.equal(r.results[1].reason, 'out of range');
});

test('call(\'/rosapi/nodes\') asks the web server instead', async () => {
  fox();
  assert.deepEqual(await rb.call('/rosapi/nodes', 'rosapi_msgs/srv/Nodes', {}), { nodes: ['/fake_lidar', '/web_console'] });
  assert.ok(fetched.includes('/api/nodes'));
});

test('leaving the page lets every subscription go, coming back takes them again', () => {
  const w = fox();
  rb.subscribe('/wander/state', 'std_msgs/msg/String', () => {});
  w.advertise(40, '/wander/state', STRING);
  const [s] = w.subscribed(40);
  (winListeners.pagehide || []).forEach((fn) => fn({ persisted: true }));
  assert.ok(w.text.some((m) => m.op === 'unsubscribe' && m.subscriptionIds.includes(s.id)));
  (winListeners.pageshow || []).forEach((fn) => fn({ persisted: true }));
  assert.equal(w.subscribed(40).length, 2);
});

test('after a reconnect the channels are learned again and the subscriptions sent again', async () => {
  const w = fox();
  const got = [];
  rb.subscribe('/pico/state', 'std_msgs/msg/String', (m) => got.push(m.data));
  w.advertise(50, '/pico/state', STRING);
  w.drop();
  rb.connect();                              // the page's 2 s retry, done by hand
  await tick(); await tick();
  const w2 = fox();
  assert.notEqual(w2, w);
  assert.deepEqual(w2.protocols, ['foxglove.sdk.v1']);
  assert.equal(w2.text.filter((m) => m.op === 'subscribe').length, 0);   // no channel known yet
  w2.advertise(3, '/pico/state', STRING);
  const [s] = w2.subscribed(3);
  w2.message(s.id, STRING);
  assert.equal(got.length, 1);
});

test('a channel advertised again with a new id, without an unadvertise, is followed on its new id', () => {
  const w = fox();
  const got = [];
  rb.subscribe('/come/state', 'std_msgs/msg/String', (m) => got.push(m.data));
  w.advertise(60, '/come/state', STRING);
  assert.equal(w.subscribed(60).length, 1);
  w.advertise(61, '/come/state', STRING);
  const s = w.subscribed(61);
  assert.equal(s.length, 1);
  w.message(s[0].id, STRING);
  assert.equal(got.length, 1);
});
