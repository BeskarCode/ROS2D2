// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The Pi's clock seen from the browser, to tell how old each message is. Telemetry is only valid
// while it is current: when rosbridge falls behind ("Write queue full"), messages keep arriving
// seconds late and, timed by when they arrive, would look current. So each page times them by
// their own stamp (when the Pi made them) against the Pi's clock.
//
// The two clocks do not agree (the droid's Pi has no internet to set its time), so every
// api/ping (plain HTTP: not held up behind rosbridge) brings the Pi's time; the answer was made
// somewhere inside the round trip, taken as halfway, and the quickest of the last few round trips
// is trusted most (it can be off by at most half of it).

export const STALE_S = 0.5;     // s: older than this is not current
const KEEP = 8;                 // ping answers kept (one every 4 s: the last half minute)

export function createPiClock() {
  let samples = [];             // { rtt, offset }: offset = Pi ms - browser ms
  const best = () => samples.reduce((a, b) => (b.rtt < a.rtt ? b : a));
  const c = {
    /** One ping: browser Date.now() when asked (t0) and answered (t1), the Pi's time in s. */
    add(t0, t1, piSec) {
      if (typeof piSec !== 'number' || !Number.isFinite(piSec) || !(t1 >= t0)) return;
      samples = [...samples, { rtt: t1 - t0, offset: piSec * 1000 - (t0 + t1) / 2 }].slice(-KEEP);
    },
    /** The Pi's time in s now (browser Date.now() ms), or null before the first answer. */
    now(browserMs = Date.now()) {
      return samples.length ? (browserMs + best().offset) / 1000 : null;
    },
    /** s since the Pi stamped a message (never below 0), or null if unknown. */
    age(stampSec, browserMs = Date.now()) {
      const n = c.now(browserMs);
      if (n == null || typeof stampSec !== 'number' || !Number.isFinite(stampSec)) return null;
      return Math.max(0, n - stampSec);
    },
    /** True for a message that took more than STALE_S to get here (judge it as it arrives: how
     *  often a page asks for a topic is another matter), or whose age cannot be told. */
    late(stampSec, browserMs = Date.now()) {
      const a = c.age(stampSec, browserMs);
      return a == null || a > STALE_S;
    },
    /** Forget every sample: after the Pi's clock moved, they are wrong. */
    reset() { samples = []; },
    /** True only for a message known to be at most STALE_S old: unknown is not current. */
    current(stampSec, browserMs = Date.now()) {
      const a = c.age(stampSec, browserMs);
      return a != null && a <= STALE_S;
    },
  };
  return c;
}

// Inside the droid the Pi has no internet and (a Pi 4) no clock with a battery: it starts from the
// time it had when it went off. The browser's clock is right, so offline.js sends it (api/system/clock)
// when the two differ by this much or more.
export const CLOCK_TOLERANCE_MS = 60000;

/** ms the browser is ahead of the Pi, from one ping (asked at t0, answered at t1, the Pi said piSec
 *  halfway), or null if the answer had no time. */
export function clockOffMs(t0, t1, piSec) {
  if (typeof piSec !== 'number' || !Number.isFinite(piSec)) return null;
  return (t0 + t1) / 2 - piSec * 1000;
}

/** The page's one clock, fed by offline.js's ping. */
export const piClock = createPiClock();

/** A ROS message's header stamp in s, or null. */
export function stampOf(m) {
  const s = m && m.header && m.header.stamp;
  return s && typeof s.sec === 'number' ? s.sec + (s.nanosec || 0) / 1e9 : null;
}

/** What to say over the telemetry for data this old (s, or null: unknown): null while current. */
export function lateNotice(age) {
  if (age == null) return 'No current data: not reliable';
  return age > STALE_S ? `Data ${age.toFixed(1)} s late: not reliable` : null;
}

/** A /ranges summary ({name: m or null, "_stamp": Pi s}) as {name: {range, at}}: "at" is when it
 *  arrived (browser Date.now() ms), so each page ages it at its own rate as before; a summary that
 *  took more than STALE_S to get here (or cannot be dated) gets -Infinity: never current. */
export function rangesOf(d, clock = piClock, browserMs = Date.now()) {
  const at = clock.late(d._stamp, browserMs) ? -Infinity : browserMs;
  const out = {};
  for (const [name, r] of Object.entries(d)) {
    if (!name.startsWith('_')) out[name] = { range: r == null ? Infinity : r, at };
  }
  return out;
}
