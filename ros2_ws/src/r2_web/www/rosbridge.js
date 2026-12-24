// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The pages' one way to ROS: one websocket, service calls, parameters and throttled subscriptions
// (sent again after a reconnect). The Pi runs rosbridge or foxglove_bridge (web_bridge:=, GET
// /api/bridge says which); the wire (wire_rosbridge.js, wire_foxglove.js) speaks its protocol and
// these functions stay the same for every page.
import { reportRos } from './offline.js';
import { topicWants } from './subthrottle.js';
import { makeRosbridgeWire } from './wire_rosbridge.js';
import { makeFoxgloveWire } from './wire_foxglove.js';

/** The bridge only listens inside the Pi: the page reaches it through its own web server (the
 *  relay of r2_web/ws_relay.py), same host and port as the page. */
export function wsUrl(loc = location) {
  return `${loc.protocol === 'https:' ? 'wss' : 'ws'}://${loc.host || 'localhost:8080'}/rosbridge`;
}
const WS_URL = wsUrl();

let ws = null;
let callId = 0;
const pending = {};
const wants = topicWants(); // topic -> callbacks, each at its own rate (two tabs may follow the same topic)
const subs = {};           // topic -> { type, rate }, to send again on reconnect

/** Send if the socket is open; true if it went. */
function send(o) {
  if (!ws || ws.readyState !== WebSocket.OPEN) return false;
  ws.send(JSON.stringify(o));
  return true;
}
function sendBinary(u8) {
  if (!ws || ws.readyState !== WebSocket.OPEN) return false;
  ws.send(u8);
  return true;
}
function resolve(id, values) {
  if (pending[id]) { pending[id](values); delete pending[id]; }
}
const deliver = (topic, msg) => wants.deliver(topic, msg, performance.now());
const nodes = () => fetch('/api/nodes').then((r) => (r.ok ? r.json() : null)).catch(() => null);
const latchedPost = (topic, msg) => fetch('/api/latched', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ topic, msg }),
}).catch(() => {});
const WIRES = {
  rosbridge: () => makeRosbridgeWire({ send, deliver, resolve }),
  foxglove: () => makeFoxgloveWire({ send, sendBinary, deliver, resolve, nodes, latched: latchedPost }),
};

// Which bridge: the one the page last found (so the socket opens with the right subprotocol at
// once), checked with GET /api/bridge on every connection; a different answer reconnects at once.
const STORE = 'r2.bridge';
const stored = () => { try { return globalThis.localStorage?.getItem(STORE); } catch { return null; } };
let kind = stored() === 'foxglove' ? 'foxglove' : 'rosbridge';
let wire = WIRES[kind]();
function checkBridge(sock) {
  fetch('/api/bridge').then((r) => (r.ok ? r.json() : null)).then((j) => {
    if (!j) return;
    const k = j.bridge === 'foxglove' ? 'foxglove' : 'rosbridge';
    if (k === kind) return;
    kind = k;
    try { globalThis.localStorage?.setItem(STORE, k); } catch { /* private mode: asked again next time */ }
    if (ws !== sock) return;
    sock.onclose = null;
    sock.close();
    ws = null;
    reportRos(false);
    connect();
  }).catch(() => {});
}

const onOpens = [];
/** One socket per page, shared by everyone who calls this (the page, the status pills, the Remote
 *  window); onOpen runs on every (re)connection. */
export function connect(onOpen) {
  if (onOpen) onOpens.push(onOpen);
  if (ws && ws.readyState <= WebSocket.OPEN) {      // already connecting or open: just join it
    if (ws.readyState === WebSocket.OPEN && onOpen) onOpen();
    return;
  }
  wire = WIRES[kind]();
  const sock = wire.protocols ? new WebSocket(WS_URL, wire.protocols) : new WebSocket(WS_URL);
  ws = sock;
  if (wire.binary) sock.binaryType = 'arraybuffer';
  sock.onopen = () => {
    reportRos(true); wire.opened();
    if (!paused) for (const [topic, s] of Object.entries(subs)) wire.subscribe(topic, s.type, s.rate);
    onOpens.forEach((f) => f());
  };
  sock.onmessage = (ev) => wire.message(ev);
  sock.onclose = () => { reportRos(false); setTimeout(() => connect(), 2000); };
  checkBridge(sock);
}

// A page nobody looks at (another browser tab in front, the phone locked) lets its topics go after
// HIDDEN_MS and asks for them again as soon as it shows. The bridge receives and deserializes every
// message of every topic a page subscribes to, throttled or not: the Setup page alone kept it at
// ~40 % of a Pi 4 core, on screen or not (2026-12-07).
const HIDDEN_MS = 5000;
let paused = false;
let hideTimer = null;
function pauseAll() {
  paused = true;
  for (const topic of Object.keys(subs)) wire.unsubscribe(topic);
}
function resumeAll() {
  clearTimeout(hideTimer);
  if (!paused) return;
  paused = false;
  for (const [topic, s] of Object.entries(subs)) wire.subscribe(topic, s.type, s.rate);
}
if (typeof document !== 'undefined') {
  document.addEventListener('visibilitychange', () => {
    clearTimeout(hideTimer);
    if (document.hidden) hideTimer = setTimeout(pauseAll, HIDDEN_MS); else resumeAll();
  });
}
// Leaving the page for another one: all topics go at once. Chrome may keep the page frozen in its
// back-forward cache with the socket still open; frozen, it reads nothing (and the timer above never
// runs), so rosbridge kept queueing for it ("Write queue full", 2026-12-07: three sockets from one
// tab, two stuck with 128 KB unread). The socket itself stays open: what the page publishes as it
// goes (padlink lets the virtual controller go on pagehide) must still get out. Back from that
// cache, the topics are asked for again.
if (typeof window !== 'undefined') {
  window.addEventListener('pagehide', () => { clearTimeout(hideTimer); if (!paused) pauseAll(); });
  window.addEventListener('pageshow', (e) => { if (e && e.persisted) resumeAll(); });
}

export function call(service, type, args) {
  return new Promise((resolve) => {
    const id = 'c' + (++callId);
    pending[id] = resolve;
    wire.call(id, service, type, args);
    setTimeout(() => { if (pending[id]) { delete pending[id]; resolve(null); } }, 3000);
  });
}

/** kind 'bool' | 'int' | 'double' | 'string' names the ROS parameter type (a whole 90 can be a
 *  double); null picks by the JS type. */
export function setParam(node, name, value, kind = null) {
  const v = kind === 'bool' ? { type: 1, bool_value: value }
    : kind === 'int' ? { type: 2, integer_value: value }
    : kind === 'double' ? { type: 3, double_value: value }
    : kind === 'string' ? { type: 4, string_value: value }
    : typeof value === 'boolean' ? { type: 1, bool_value: value }
    : typeof value === 'string' ? { type: 4, string_value: value }
    : Number.isInteger(value) ? { type: 2, integer_value: value } : { type: 3, double_value: value };
  return call(`${node}/set_parameters`, 'rcl_interfaces/srv/SetParameters', { parameters: [{ name, value: v }] });
}

/** rosbridge is asked for the fastest rate anyone on the page wants (a slower subscriber first
 *  must not slow down a faster one after it); each callback gets the topic at its own rate. */
export function subscribe(topic, type, cb, throttleMs = 0) {
  const rate = wants.add(topic, cb, throttleMs);
  if (rate === null) return;           // already subscribed fast enough: the new callback shares it
  if (subs[topic] && !paused) wire.unsubscribe(topic);
  subs[topic] = { type, rate };
  if (!paused) wire.subscribe(topic, type, rate);
}

/** Stop one callback; the last one gone, stop the topic (a tab that is not on screen reads nothing).
 *  If the fastest one left wants it slower, rosbridge is asked for that rate. */
export function unsubscribe(topic, cb) {
  const r = wants.remove(topic, cb);
  if (r === null || !subs[topic]) return;
  if (!paused) wire.unsubscribe(topic);
  if (r.gone) { delete subs[topic]; return; }
  subs[topic] = { ...subs[topic], rate: r };
  if (!paused) wire.subscribe(topic, subs[topic].type, r);
}

const latched = new Map();         // topic -> true; survives reconnects, so the latch is asked again
/** Advertise a topic ahead of its first message: ROS needs a moment to match publisher and
 *  subscriber, and a message published along with the advertise can be lost. With latch, a
 *  subscriber that arrives later still gets the last message. */
export function advertise(topic, type, { latch = false } = {}) {
  if (latch) latched.set(topic, true);
  wire.advertise(topic, type, latched.has(topic));
}
/** Open the socket if this page has not (the console page talks to rosbridge on its own). */
export function ensureConnected() {
  if (!ws) connect(() => {});
}

export function publish(topic, type, msg, { latch } = {}) {
  advertise(topic, type, { latch });
  wire.publish(topic, type, msg, latched.has(topic));
}

/** One view's or tab's subscriptions, to let them all go at once when it leaves the screen (the Pi
 *  only sends what is on screen). Another scope following the same topic keeps it. */
export function scope(owner) {
  let mine = [];
  return {
    owner,
    subscribe(topic, type, cb, throttleMs = 0) { subscribe(topic, type, cb, throttleMs); mine.push([topic, cb]); },
    unsubscribeAll() { const was = mine; mine = []; for (const [t, cb] of was) unsubscribe(t, cb); },
    count: () => mine.length,
  };
}
