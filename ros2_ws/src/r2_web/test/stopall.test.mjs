// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { STOP_SERVICES, onStop, stopAll, stopMessage } from '../www/stopall.js';
import { STOP_CANCEL } from '../www/stopall.js';
const okCall = (log) => async (s, t, a) => { log.push(s); assert.equal(t, 'std_srvs/srv/Trigger'); assert.deepEqual(a, {}); return { success: true, message: 'sent' }; };
const okPub = (log) => (topic, type, msg) => { log.push('pub ' + topic); assert.equal(type, 'std_msgs/msg/Empty'); assert.deepEqual(msg, {}); };
const noPub = () => {};

test('lets the pads go first, cancels the goal, then switches the mode and face tracking off', async () => {
  const log = []; const off = onStop(() => log.push('release'));
  assert.deepEqual(await stopAll({ call: okCall(log), publish: okPub(log) }), { ok: true, failed: [] });
  assert.deepEqual(log, ['release', 'pub /nav/cancel', ...STOP_SERVICES]); off();
  assert.deepEqual(STOP_CANCEL, { topic: '/nav/cancel', type: 'std_msgs/msg/Empty' });
});
test('no answer (socket dead: call gives null) is a failure, never "Stopped"', async () => {
  const r = await stopAll({ call: async () => null, publish: noPub });
  assert.deepEqual(r, { ok: false, failed: ['/r2/auto_mode/disable: no answer', '/r2/track_mode/disable: no answer'] });
  assert.equal(stopMessage(r).cls, 'bad');
  assert.match(stopMessage(r).text, /^STOP not confirmed: .*Use the controller\.$/);
});
test('success false carries the node message', async () => {
  const r = await stopAll({ publish: noPub, call: async (s) => (s === STOP_SERVICES[0] ? { success: false, message: 'Mega not connected' } : { success: true }) });
  assert.deepEqual(r.failed, ['/r2/auto_mode/disable: Mega not connected']);
});
test('a release, the cancel or a call that throws does not keep the rest from running', async () => {
  const off = onStop(() => { throw new Error('x'); }); const log = [];
  const r = await stopAll({ publish: () => { throw new Error('socket closed'); },
    call: async (s) => { log.push(s); if (s === STOP_SERVICES[1]) throw new Error('closed'); return { success: true }; } });
  assert.deepEqual(log, STOP_SERVICES);
  assert.deepEqual(r.failed, ['/nav/cancel: socket closed', '/r2/track_mode/disable: closed']); off();
});
test('the success text', () => assert.deepEqual(stopMessage({ ok: true, failed: [] }),
  { text: 'Stopped: everything let go, goal cancelled, mode and face tracking off', cls: 'warn' }));
