// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// REV-T1 (WEB-1): rosbridge.js against a pretend WebSocket: what reaches rosbridge when two parts of
// a page want the same topic at different rates, the order unsubscribe -> subscribe, and the
// subscriptions sent again after a reconnect.
import test from 'node:test';
import assert from 'node:assert/strict';

// ---- the browser bits rosbridge.js and offline.js touch when they load
const realSetTimeout = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms, ...a) => { const t = realSetTimeout(fn, ms, ...a); t.unref?.(); return t; };
globalThis.location = { hostname: 'r2pi', href: 'http://r2pi:8080/' };
globalThis.document = { addEventListener() {}, visibilityState: 'hidden', createElement: () => ({}), head: { append() {} }, body: { append() {} } };
globalThis.fetch = async () => ({ ok: true, json: async () => ({}) });
const winListeners = {};
globalThis.window = { addEventListener: (type, fn) => { (winListeners[type] ||= []).push(fn); } };
const fire = (type, ev) => (winListeners[type] || []).forEach((fn) => fn(ev));

const sockets = [];
class FakeWS {
  static CONNECTING = 0; static OPEN = 1; static CLOSING = 2; static CLOSED = 3;
  constructor(url) { this.url = url; this.readyState = FakeWS.CONNECTING; this.sent = []; sockets.push(this); }
  send(s) { this.sent.push(JSON.parse(s)); }
  open() { this.readyState = FakeWS.OPEN; this.onopen?.(); }
  drop() { this.readyState = FakeWS.CLOSED; this.onclose?.(); }
  publish(topic, msg) { this.onmessage?.({ data: JSON.stringify({ op: 'publish', topic, msg }) }); }
}
globalThis.WebSocket = FakeWS;

const rb = await import('../www/rosbridge.js');
const subOps = (ws, topic) => ws.sent.filter((m) => m.topic === topic && (m.op === 'subscribe' || m.op === 'unsubscribe'));

rb.connect();
const ws = sockets[0];
ws.open();

test('a slow subscriber first, a fast one after: rosbridge is asked again at the fast rate', () => {
  const slow = [], fast = [];
  const fSlow = (m) => slow.push(m), fFast = (m) => fast.push(m);
  rb.subscribe('/scan', 'sensor_msgs/msg/LaserScan', fSlow, 2000);       // the status bar
  rb.subscribe('/scan', 'sensor_msgs/msg/LaserScan', fFast, 200);        // Navigation
  const ops = subOps(ws, '/scan');
  assert.deepEqual(ops.map((m) => [m.op, m.throttle_rate]), [['subscribe', 2000], ['unsubscribe', undefined], ['subscribe', 200]]);
  ws.publish('/scan', 1);
  assert.deepEqual([slow.length, fast.length], [1, 1]);
  ws.publish("/scan", 2);                       // straight after: each callback waits for its own rate
  assert.deepEqual([slow.length, fast.length], [1, 1]);
  rb.unsubscribe('/scan', fFast);               // the fast one leaves: back to 2 s
  rb.unsubscribe('/scan', fSlow);               // the last one leaves: unsubscribed
  const after = subOps(ws, '/scan').slice(3).map((m) => [m.op, m.throttle_rate]);
  assert.deepEqual(after, [['unsubscribe', undefined], ['subscribe', 2000], ['unsubscribe', undefined]]);
});

test('a slower subscriber after a faster one sends nothing', () => {
  const before = ws.sent.length;
  const a = () => {}, b = () => {};
  rb.subscribe('/pico/state', 'std_msgs/msg/String', a, 0);
  rb.subscribe('/pico/state', 'std_msgs/msg/String', b, 1000);
  assert.deepEqual(ws.sent.slice(before).map((m) => [m.op, m.throttle_rate]), [['subscribe', 0]]);
  rb.unsubscribe('/pico/state', a);
  rb.unsubscribe('/pico/state', b);
});

test('after a reconnect the subscriptions are sent again, at the rate in force', () => {
  const f = () => {};
  rb.subscribe('/range/tof_front', 'sensor_msgs/msg/Range', f, 100);
  ws.drop();
  rb.connect();                                 // the page reconnects (its 2 s retry, done by hand here)
  const ws2 = sockets.at(-1);
  assert.notEqual(ws2, ws);
  ws2.open();
  assert.deepEqual(subOps(ws2, '/range/tof_front').map((m) => [m.op, m.throttle_rate]), [['subscribe', 100]]);
  rb.unsubscribe('/range/tof_front', f);
});


test('leaving the page lets every topic go at once, and back from the browser cache asks again', () => {
  // a page Chrome keeps frozen in its back-forward cache reads nothing: rosbridge must not keep
  // sending to it ("Write queue full"); its visibility timer never runs once it is frozen
  const ws = sockets[sockets.length - 1];            // the one open now (an earlier test reconnected)
  if (ws.readyState !== FakeWS.OPEN) ws.open();
  rb.subscribe('/nav/state', 'std_msgs/msg/String', () => {}, 100);
  const before = ws.sent.length;
  fire('pagehide', { persisted: true });
  const gone = ws.sent.slice(before);
  assert.ok(gone.some((m) => m.op === 'unsubscribe' && m.topic === '/nav/state'));
  assert.ok(!gone.some((m) => m.op === 'subscribe'));
  // what the page publishes as it goes still goes out (padlink lets the virtual controller go)
  rb.publish('/pad/release', 'std_msgs/msg/Empty', {});
  assert.ok(ws.sent.some((m) => m.op === 'publish' && m.topic === '/pad/release'));
  const mid = ws.sent.length;
  fire('pageshow', { persisted: true });
  assert.ok(ws.sent.slice(mid).some((m) => m.op === 'subscribe' && m.topic === '/nav/state'));
});

test('the socket goes to the web server, same origin, not to :9090', () => {
  assert.equal(rb.wsUrl({ protocol: 'http:', host: 'r2pi:8080' }), 'ws://r2pi:8080/rosbridge');
  assert.equal(rb.wsUrl({ protocol: 'https:', host: 'r2pi.local' }), 'wss://r2pi.local/rosbridge');
  assert.equal(sockets[0].url, 'ws://localhost:8080/rosbridge');      // the fake location has no host: the default
  assert.ok(sockets.every((s) => s.url === sockets[0].url));          // every reconnect goes to the same place
});

const current = () => { const w = sockets.at(-1); if (w.readyState !== FakeWS.OPEN) w.open(); return w; };
const lastOp = (w, op, topic) => w.sent.filter((m) => m.op === op && m.topic === topic).at(-1);
const lastCall = (w) => w.sent.filter((m) => m.op === 'call_service').at(-1);

test('advertise with latch says so, and says it again after a reconnect', () => {
  const w = current();
  rb.advertise('/r2/track_mode', 'std_msgs/msg/Bool', { latch: true });
  assert.deepEqual(lastOp(w, 'advertise', '/r2/track_mode'), { op: 'advertise', topic: '/r2/track_mode', type: 'std_msgs/msg/Bool', latch: true });
  w.drop();
  rb.connect();                                  // the page's 2 s retry, done by hand
  const ws2 = sockets.at(-1);
  assert.notEqual(ws2, w);
  ws2.open();                                    // onopen empties `advertised`, not the latch Map
  rb.publish('/r2/track_mode', 'std_msgs/msg/Bool', { data: true });
  assert.equal(lastOp(ws2, 'advertise', '/r2/track_mode').latch, true);
});
test('advertise without options sends no latch key', () => {
  const w = current();
  rb.advertise('/dome/angle_reset', 'std_msgs/msg/Empty');
  assert.equal('latch' in lastOp(w, 'advertise', '/dome/angle_reset'), false);
});
test('setParam with a kind: a whole double still goes as a double', () => {
  const w = current();
  rb.setParam('/dome_tracker', 'deg_per_s_at_80', 90, 'double');
  assert.equal(lastCall(w).service, '/dome_tracker/set_parameters');
  assert.deepEqual(lastCall(w).args.parameters[0].value, { type: 3, double_value: 90 });
  rb.setParam('/dome_tracker', 'deg_per_s_at_80', 90);                       // no kind: as today
  assert.deepEqual(lastCall(w).args.parameters[0].value, { type: 2, integer_value: 90 });
});

// ---- scope(owner): a view or tab follows its topics and lets them all go at once
test('a scope lets go of its own topics and no one else\'s', () => {
  const a = rb.scope('live'), b = rb.scope('setup');
  const fa = () => {}, fb = () => {};
  a.subscribe('/scoped/one', 'std_msgs/msg/String', fa);
  a.subscribe('/scoped/shared', 'std_msgs/msg/String', fa);
  b.subscribe('/scoped/shared', 'std_msgs/msg/String', fb);
  assert.equal(a.count(), 2);
  a.unsubscribeAll();
  assert.equal(a.count(), 0);
  const last = (t) => subOps(sockets.at(-1), t).at(-1);
  assert.equal(last('/scoped/one').op, 'unsubscribe');
  assert.equal(last('/scoped/shared').op, 'subscribe');     // b still wants it
  const got = [];
  b.unsubscribeAll();
  assert.equal(last('/scoped/shared').op, 'unsubscribe');
  sockets.at(-1).publish('/scoped/shared', { data: 'x' });
  assert.deepEqual(got, []);
});

test('mounting, unmounting and mounting again does not double the callbacks', () => {
  const s = rb.scope('tab');
  const seen = [];
  const mount = () => s.subscribe('/scoped/again', 'std_msgs/msg/String', (m) => seen.push(m.data));
  mount(); s.unsubscribeAll(); mount();
  sockets.at(-1).publish('/scoped/again', { data: 'once' });
  assert.deepEqual(seen, ['once']);
  s.unsubscribeAll();
});
