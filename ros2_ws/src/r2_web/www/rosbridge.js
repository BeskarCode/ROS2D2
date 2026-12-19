// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// rosbridge for the setup page: one websocket, service calls, parameters and throttled
// subscriptions (sent again after a reconnect).
import { reportRos } from './offline.js';
import { topicWants } from './subthrottle.js';

/** rosbridge only listens inside the Pi: the page reaches it through its own web server (the
 *  relay of r2_web/ws_relay.py), same host and port as the page. */
export function wsUrl(loc = location) {
  return `${loc.protocol === 'https:' ? 'wss' : 'ws'}://${loc.host || 'localhost:8080'}/rosbridge`;
}
const WS_URL = wsUrl();

let ws = null;
let callId = 0;
const pending = {};
const wants = topicWants(); // topic -> callbacks, each at its own rate (two tabs may follow the same topic)
const subs = {};           // topic -> subscribe message, to send again on reconnect

const onOpens = [];
/** One socket per page, shared by everyone who calls this (the page, the status pills, the Remote
 *  window); onOpen runs on every (re)connection. */
export function connect(onOpen) {
  if (onOpen) onOpens.push(onOpen);
  if (ws && ws.readyState <= WebSocket.OPEN) {      // already connecting or open: just join it
    if (ws.readyState === WebSocket.OPEN && onOpen) onOpen();
    return;
  }
  ws = new WebSocket(WS_URL);
  ws.onopen = () => {
    reportRos(true); advertised.clear();
    if (!paused) Object.values(subs).forEach(send);
    onOpens.forEach((f) => f());
  };
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.op === 'publish') wants.deliver(m.topic, m.msg, performance.now());
    if (m.op === 'service_response' && pending[m.id]) { pending[m.id](m.result ? m.values : null); delete pending[m.id]; }
  };
  ws.onclose = () => { reportRos(false); setTimeout(() => connect(), 2000); };
}

/** Send if the socket is open; true if it went. */
function send(o) {
  if (!ws || ws.readyState !== WebSocket.OPEN) return false;
  ws.send(JSON.stringify(o));
  return true;
}

// A page nobody looks at (another browser tab in front, the phone locked) lets its topics go after
// HIDDEN_MS and asks for them again as soon as it shows. rosbridge receives and deserializes every
// message of every topic a page subscribes to, throttled or not: the Setup page alone kept it at
// ~40 % of a Pi 4 core, on screen or not (2026-12-07).
const HIDDEN_MS = 5000;
let paused = false;
let hideTimer = null;
function pauseAll() {
  paused = true;
  for (const topic of Object.keys(subs)) send({ op: 'unsubscribe', topic });
}
function resumeAll() {
  clearTimeout(hideTimer);
  if (!paused) return;
  paused = false;
  Object.values(subs).forEach(send);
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
    send({ op: 'call_service', id, service, type, args });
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
  if (subs[topic] && !paused) send({ op: 'unsubscribe', topic });
  subs[topic] = { op: 'subscribe', topic, type, throttle_rate: rate, queue_length: 1 };
  if (!paused) send(subs[topic]);
}

/** Stop one callback; the last one gone, stop the topic (a tab that is not on screen reads nothing).
 *  If the fastest one left wants it slower, rosbridge is asked for that rate. */
export function unsubscribe(topic, cb) {
  const r = wants.remove(topic, cb);
  if (r === null || !subs[topic]) return;
  if (!paused) send({ op: 'unsubscribe', topic });
  if (r.gone) { delete subs[topic]; return; }
  subs[topic] = { ...subs[topic], throttle_rate: r };
  if (!paused) send(subs[topic]);
}

const advertised = new Set();      // emptied on every (re)connection
const latched = new Map();         // topic -> true; survives reconnects, so the latch is asked again
/** Advertise a topic ahead of its first message: ROS needs a moment to match publisher and
 *  subscriber, and a message published along with the advertise can be lost. With latch, a
 *  subscriber that arrives later still gets the last message. */
export function advertise(topic, type, { latch = false } = {}) {
  if (latch) latched.set(topic, true);
  if (advertised.has(topic)) return;
  const msg = { op: 'advertise', topic, type };
  if (latched.get(topic)) msg.latch = true;
  if (send(msg)) advertised.add(topic);
}
/** Open the socket if this page has not (the console page talks to rosbridge on its own). */
export function ensureConnected() {
  if (!ws) connect(() => {});
}

export function publish(topic, type, msg, { latch } = {}) {
  advertise(topic, type, { latch });
  send({ op: 'publish', topic, msg });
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
