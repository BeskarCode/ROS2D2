// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// One STOP for every page: let the virtual pads go, cancel the go-to goal, switch the automatic
// mode and face tracking off, and say what did not answer. No DOM and no socket here: the page
// passes rosbridge.js's call and publish. The physical controller always wins; this only adds a way
// to stop, and a stop that cannot be confirmed is reported as such, never as "Stopped".

export const STOP_SERVICES = ['/r2/auto_mode/disable', '/r2/track_mode/disable'];
export const STOP_CANCEL = { topic: '/nav/cancel', type: 'std_msgs/msg/Empty' };

const releases = new Set();
/** Register who lets virtual pads go on STOP; returns the function that removes it. */
export function onStop(release) {
  releases.add(release);
  return () => releases.delete(release);
}

/** Everything that stops, in order: releases and the cancel right away (before any wait), then the
 *  two services together. A topic has no answer: the cancel only fails if publish throws. */
export async function stopAll({ call, publish }) {
  const failed = [];
  for (const release of releases) {
    try { release(); } catch { /* one release must not keep the rest from running */ }
  }
  try { publish(STOP_CANCEL.topic, STOP_CANCEL.type, {}); } catch (e) { failed.push(`${STOP_CANCEL.topic}: ${e.message}`); }
  const answers = await Promise.all(STOP_SERVICES.map(async (s) => {
    try {
      const r = await call(s, 'std_srvs/srv/Trigger', {});
      if (r === null || r === undefined) return `${s}: no answer`;
      if (r.success === false) return `${s}: ${r.message || 'failed'}`;
      return null;
    } catch (e) {
      return `${s}: ${e.message}`;
    }
  }));
  for (const a of answers) if (a) failed.push(a);
  return { ok: failed.length === 0, failed };
}

/** What to tell the user after stopAll. */
export function stopMessage({ ok, failed }) {
  if (ok) return { text: 'Stopped: everything let go, goal cancelled, mode and face tracking off', cls: 'warn' };
  return { text: `STOP not confirmed: ${failed.join('; ')}. Use the controller.`, cls: 'bad' };
}
