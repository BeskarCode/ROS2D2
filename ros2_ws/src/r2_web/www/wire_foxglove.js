// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// rosbridge.js's wire when the Pi runs foxglove_bridge (web_bridge:=foxglove), protocol
// foxglove.sdk.v1. The bridge announces its topics (channels) and services with their definitions;
// a subscription asked for before its channel exists waits for it. Messages come in CDR and leave
// as rosbridge-shaped objects (cdr.js); what the page publishes goes as JSON; service requests go
// in CDR (the bridge takes no JSON for them).
//   makeFoxgloveWire({ send(obj) -> bool, sendBinary(u8) -> bool, deliver(topic, msg),
//                      resolve(id, values | null), nodes() -> Promise<{nodes} | null>,
//                      latched(topic, msg)) })
import { decode, encode } from './cdr.js';

/* foxglove_bridge publishes what a page sends as VOLATILE: nothing stays for a node that starts
 * later, and the first message after an advertise was lost (Pi 5, 2026-12-24). A "latched" topic
 * goes to web_console instead (latched(): POST /api/latched), which publishes it TRANSIENT_LOCAL
 * (r2_web/rosbridge_allow.py LATCHED). */
const OP_MESSAGE = 1, OP_CALL = 2, OP_RESPONSE = 3;

const u32 = (v, at, n) => v.setUint32(at, n, true);

export function makeFoxgloveWire({ send, sendBinary, deliver, resolve, nodes, latched }) {
  let channels, byChannel, subOf, topicOfSub, services, clientChan, calls, waiting, nextSub, nextChan, nextCall;
  const want = new Set();
  let warned = false;

  function reset() {
    channels = new Map();      // topic -> channel
    byChannel = new Map();     // channel id -> topic
    subOf = new Map();         // topic -> subscription id
    topicOfSub = new Map();    // subscription id -> topic
    services = new Map();      // name -> service
    clientChan = new Map();    // topic -> channel id the page publishes on
    calls = new Map();         // call id -> { id, service }
    waiting = [];              // calls for services not announced yet
    nextSub = 1; nextChan = 1; nextCall = 1;
    want.clear();
  }
  reset();

  function startSub(topic) {
    const ch = channels.get(topic);
    if (!ch || subOf.has(topic)) return;
    const id = nextSub++;
    if (send({ op: 'subscribe', subscriptions: [{ id, channelId: ch.id }] })) { subOf.set(topic, id); topicOfSub.set(id, topic); }
  }
  function sendCall(id, service, args) {
    const svc = services.get(service);
    const callId = nextCall++;
    calls.set(callId, { id, svc });
    const payload = encode(svc.request.schemaName, svc.request.schema || '', args || {});
    const b = new Uint8Array(16 + payload.length);
    const v = new DataView(b.buffer);
    b[0] = OP_CALL; u32(v, 1, svc.id); u32(v, 5, callId); u32(v, 9, 3);
    b.set([99, 100, 114], 13);                      // 'cdr'
    b.set(payload, 16);
    sendBinary(b);
  }
  function onText(j) {
    if (j.op === 'advertise') {
      for (const ch of j.channels) {
        const old = channels.get(ch.topic);
        if (old && old.id !== ch.id) {                // a new channel for the topic: the old one is gone
          byChannel.delete(old.id);
          const sub = subOf.get(ch.topic);
          if (sub !== undefined) { subOf.delete(ch.topic); topicOfSub.delete(sub); }
        }
        channels.set(ch.topic, ch);
        byChannel.set(ch.id, ch.topic);
        if (want.has(ch.topic)) startSub(ch.topic);
      }
    } else if (j.op === 'unadvertise') {
      for (const id of j.channelIds) {
        const topic = byChannel.get(id);
        if (topic === undefined) continue;
        byChannel.delete(id);
        channels.delete(topic);
        const sub = subOf.get(topic);
        if (sub !== undefined) { subOf.delete(topic); topicOfSub.delete(sub); }
      }
    } else if (j.op === 'advertiseServices') {
      for (const s of j.services) services.set(s.name, s);
      const ready = waiting.filter((w) => services.has(w.service));
      waiting = waiting.filter((w) => !services.has(w.service));
      for (const w of ready) sendCall(w.id, w.service, w.args);
    } else if (j.op === 'unadvertiseServices') {
      for (const [name, s] of services) if (j.serviceIds.includes(s.id)) services.delete(name);
    } else if (j.op === 'serviceCallFailure') {
      const c = calls.get(j.callId);
      if (c) { calls.delete(j.callId); resolve(c.id, null); }
    }
  }
  function onBinary(b) {
    const v = new DataView(b.buffer, b.byteOffset, b.byteLength);
    try {
      if (b[0] === OP_MESSAGE) {
        const topic = topicOfSub.get(v.getUint32(1, true));
        const ch = topic === undefined ? null : channels.get(topic);
        if (!ch || !want.has(topic)) return;
        deliver(topic, decode(ch.schemaName, ch.schema, b.subarray(13)));
      } else if (b[0] === OP_RESPONSE) {
        const callId = v.getUint32(5, true);
        const c = calls.get(callId);
        if (!c) return;
        calls.delete(callId);
        const enc = v.getUint32(9, true);
        resolve(c.id, decode(c.svc.response.schemaName, c.svc.response.schema || '', b.subarray(13 + enc)));
      }
    } catch (e) {
      if (!warned) { warned = true; console.warn('foxglove_bridge: a message could not be read', e); }
    }
  }

  return {
    protocols: ['foxglove.sdk.v1'],
    binary: true,
    opened() { reset(); },
    message(ev) {
      if (typeof ev.data === 'string') onText(JSON.parse(ev.data));
      else onBinary(new Uint8Array(ev.data));
    },
    subscribe(topic) { want.add(topic); startSub(topic); },
    unsubscribe(topic) {
      want.delete(topic);
      const sub = subOf.get(topic);
      if (sub === undefined) return;
      subOf.delete(topic); topicOfSub.delete(sub);
      send({ op: 'unsubscribe', subscriptionIds: [sub] });
    },
    advertise(topic, type, latch) {
      if (latch || clientChan.has(topic)) return;
      const id = nextChan++;
      if (send({ op: 'advertise', channels: [{ id, topic, encoding: 'json', schemaName: type }] })) clientChan.set(topic, id);
    },
    publish(topic, type, msg, latch) {
      if (latch) { latched(topic, msg); return; }
      this.advertise(topic, type, false);
      const id = clientChan.get(topic);
      if (id === undefined) return;
      const body = new TextEncoder().encode(JSON.stringify(msg));
      const b = new Uint8Array(5 + body.length);
      b[0] = OP_MESSAGE; u32(new DataView(b.buffer), 1, id);
      b.set(body, 5);
      sendBinary(b);
    },
    call(id, service, type, args) {
      if (service === '/rosapi/nodes') { nodes().then((r) => resolve(id, r)); return; }   // web_console answers it
      if (services.has(service)) sendCall(id, service, args);
      else waiting.push({ id, service, args });
    },
  };
}
