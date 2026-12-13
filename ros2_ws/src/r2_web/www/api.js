// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The one way the pages talk to the Pi's web server.
//   getJson(url)        -> { ok, data, error }   always cache: 'no-store'
//   postJson(url, body) -> { ok, data, error }   always Content-Type: application/json
//   poll(fn, ms)        -> stop()                fn now and every ms, only while the page is visible
// Never throws. `error` is the server's own text as it comes (the server already says "not saved: ..."),
// or 'the Pi does not answer'. A user action ends in toast(error, 'bad'), without adding a prefix.

const NO_ANSWER = 'the Pi does not answer';

async function request(url, opts) {
  let r, data;
  try { r = await fetch(url, opts); } catch { return { ok: false, data: null, error: NO_ANSWER }; }
  try { data = await r.json(); } catch { return { ok: false, data: null, error: r.ok ? NO_ANSWER : `HTTP ${r.status}` }; }
  const error = data && typeof data === 'object' && data.error ? String(data.error) : (r.ok ? null : `HTTP ${r.status}`);
  return { ok: r.ok && !error, data, error };
}

export const getJson = (url) => request(url, { cache: 'no-store' });

export const postJson = (url, body) => request(url, {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

export function poll(fn, ms) {
  const tick = () => { if (document.visibilityState === 'visible') fn(); };
  tick();
  const id = setInterval(tick, ms);
  return () => clearInterval(id);
}
