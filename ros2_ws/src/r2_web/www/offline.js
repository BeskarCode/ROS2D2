// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// When the ROS2D2 system stops answering, the page that is already loaded says so kindly instead of failing bit by
// bit: a cover with what is down (the Pi's web server, or ROS through rosbridge), for how long, and
// it goes away by itself when both are back. Moving to another section first checks that the Pi
// answers, so the browser's own "can't reach this page" never shows: it waits here and goes on.
//   import './offline.js'                 (each page; the header's section links are handled)
//   reportRos(true | false)               (whoever owns the rosbridge socket: on open / on close)
import { toast } from './savekey.js';
import { CLOCK_TOLERANCE_MS, clockOffMs, piClock } from './piclock.js';

const PING_MS = 4000;          // how often the web server is asked while all is well
const RETRY_MS = 2000;         // and while it is down
const GRACE_MS = 6000;         // a cut shorter than this shows nothing (a reconnect, a restart blip)
const PING_TIMEOUT_MS = 2500;

let webOk = true, rosOk = true, rosDownAt = 0, webFails = 0;
let downSince = 0, shown = false, goTo = null, cover = null, timer = null;
let planned = null;            // {title, what, onBack}: the Pi was shut down or restarted on purpose (expectDown)

function ensureCover() {
  if (cover) return cover;
  cover = document.createElement('div');
  cover.className = 'r2off';
  cover.hidden = true;
  cover.setAttribute('role', 'alertdialog');
  cover.setAttribute('aria-live', 'assertive');
  cover.innerHTML = `<div class="card"><div class="big"><i class="fa-solid fa-plug-circle-exclamation"></i></div>
    <h3></h3><p class="what"></p>
    <p><i class="fa-solid fa-spinner fa-spin"></i> Waiting for it to come back… <span class="secs"></span></p>
    <p class="go" hidden></p>
    <button type="button"><i class="fa-solid fa-rotate-right"></i>Reload now</button></div>`;
  cover.querySelector('button').addEventListener('click', () => location.reload());
  document.body.append(cover);
  return cover;
}

function render() {
  const down = !webOk || !rosOk;
  const now = Date.now();
  if (down && !downSince) downSince = now;
  if (!down) {
    const was = shown;
    downSince = 0;
    shown = false;
    if (was && planned && planned.onBack) planned.onBack();
    if (was) planned = null;     // down and back: a later cut is an ordinary one (a ping that still
                                 // answers just after Restart or Shut down must not forget it)
    if (cover) cover.hidden = true;
    if (goTo) { const u = goTo; goTo = null; location.href = u; return; }
    if (was) toast('ROS2D2 is back: connection recovered', 'ok');
    return;
  }
  // a short cut shows nothing; a page change waiting on it shows at once
  if (!shown && now - downSince < GRACE_MS && !goTo && !planned) return;
  shown = true;
  const c = ensureCover();
  c.querySelector('h3').textContent = planned ? planned.title : 'The ROS2D2 system is not answering';
  c.querySelector('.what').textContent = planned ? planned.what : !webOk
    ? "The Pi's web server does not answer: the Pi may be off, restarting, or out of WiFi range."
    : 'The Pi answers, but ROS does not (ROS2D2 is restarting, or its bridge to the browser is down).';
  c.querySelector('.secs').textContent = `(${Math.round((now - downSince) / 1000)} s)`;
  const go = c.querySelector('.go');
  go.hidden = !goTo;
  if (goTo) go.textContent = `It will open ${new URL(goTo).pathname.replace(/^\//, '') || 'the console'} as soon as it answers.`;
  c.hidden = false;
}

// Inside the droid the Pi has no internet and (a Pi 4) no clock with a battery: it starts from the
// time it had when it went off. This browser's clock is right: when the two differ by a minute or
// more, the Pi takes this one (api/system/clock; refused while an automatic mode drives, then
// tried again a minute later). Once set, the clock samples start again.
let clockTryAt = 0;
async function fixClock(t0, t1, piSec) {
  const off = clockOffMs(t0, t1, piSec);
  if (off == null || Math.abs(off) < CLOCK_TOLERANCE_MS || Date.now() < clockTryAt) return;
  clockTryAt = Date.now() + 60000;
  try {
    const r = await fetch('api/system/clock', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ t: Date.now() / 1000 }) });
    const res = await r.json().catch(() => ({}));
    if (r.ok && res.changed) { piClock.reset(); toast(`The Pi's clock was ${Math.round(Math.abs(off) / 60000)} min off: set from this browser`); }
    else if (!r.ok) console.info('Pi clock not set:', res.error || r.status);
  } catch { /* an older Pi: no api/system/clock */ }
}

async function pingWeb() {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), PING_TIMEOUT_MS);
  try {
    const t0 = Date.now();
    const r = await fetch('api/ping', { cache: 'no-store', signal: ctl.signal });   // alive, and the Pi's clock
    if (r.ok) {
      const t1 = Date.now();
      try { const piSec = (await r.json()).t; piClock.add(t0, t1, piSec); fixClock(t0, t1, piSec); } catch { /* an older Pi: no clock */ }
    }
    return r.ok;
  } catch { return false; } finally { clearTimeout(t); }   // no answer (or the timeout): the Pi is not there
}

async function tick() {
  clearTimeout(timer);
  if (document.visibilityState === 'visible' || goTo) {
    const ok = await pingWeb();
    webFails = ok ? 0 : webFails + 1;
    webOk = webFails < 2;            // one lost answer is not a fall
    if (!rosOk && rosDownAt && Date.now() - rosDownAt < GRACE_MS) { /* give the socket its retry first */ }
    render();
  }
  timer = setTimeout(tick, webOk && rosOk ? PING_MS : RETRY_MS);
}

/** The Pi is being shut down or restarted on purpose: while it does not answer, the cover says so
 * (title, what to do) instead of the usual "not answering", and shows at once; onBack runs when it
 * answers again. */
export function expectDown(title, what, onBack) {
  planned = { title, what, onBack };
  downSince = 0;
}

/** The rosbridge socket opened (true) or closed (false). */
export function reportRos(ok) {
  if (ok === rosOk) return;
  rosOk = ok;
  rosDownAt = ok ? 0 : Date.now();
  render();
  if (!ok) { clearTimeout(timer); timer = setTimeout(tick, RETRY_MS); }
}

// The header's section links: check the Pi answers before leaving this (loaded) page
document.addEventListener('click', async (e) => {
  const a = e.target.closest && e.target.closest('a[href]');
  if (!a || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || a.target === '_blank') return;
  const url = new URL(a.href, location.href);
  if (url.origin !== location.origin || !/\.html$|\/$/.test(url.pathname)) return;
  e.preventDefault();
  if (await pingWeb()) { location.href = url.href; return; }
  webOk = false;
  webFails = 2;
  goTo = url.href;
  render();
  clearTimeout(timer);
  timer = setTimeout(tick, RETRY_MS);
});

document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') tick(); });
timer = setTimeout(tick, 300);      // soon: the Pi's clock is needed to trust any telemetry
