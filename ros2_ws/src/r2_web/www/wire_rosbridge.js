// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// rosbridge.js's wire when the Pi runs rosbridge (web_bridge:=rosbridge): rosbridge's JSON protocol.
// rosbridge.js keeps who wants what; this only turns it into rosbridge's messages and back.
//   makeRosbridgeWire({ send(obj) -> bool, deliver(topic, msg), resolve(id, values | null) })

export function makeRosbridgeWire({ send, deliver, resolve }) {
  const advertised = new Set();      // emptied on every (re)connection
  return {
    protocols: undefined,
    binary: false,
    opened() { advertised.clear(); },
    message(ev) {
      const m = JSON.parse(ev.data);
      if (m.op === 'publish') deliver(m.topic, m.msg);
      if (m.op === 'service_response') resolve(m.id, m.result ? m.values : null);
    },
    subscribe(topic, type, rate) { send({ op: 'subscribe', topic, type, throttle_rate: rate, queue_length: 1 }); },
    unsubscribe(topic) { send({ op: 'unsubscribe', topic }); },
    advertise(topic, type, latch) {
      if (advertised.has(topic)) return;
      const msg = { op: 'advertise', topic, type };
      if (latch) msg.latch = true;
      if (send(msg)) advertised.add(topic);
    },
    publish(topic, type, msg) { send({ op: 'publish', topic, msg }); },
    call(id, service, type, args) { send({ op: 'call_service', id, service, type, args }); },
  };
}
