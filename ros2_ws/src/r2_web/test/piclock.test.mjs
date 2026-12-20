// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';
import { createPiClock, STALE_S, stampOf } from '../www/piclock.js';

const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) < eps, `${a} != ${b}`);

test('no ping answered yet: the Pi time and every age are unknown', () => {
  const c = createPiClock();
  assert.equal(c.now(1000), null);
  assert.equal(c.age(5, 1000), null);
  assert.equal(c.current(5, 1000), false);          // unknown is not current
});

test('the Pi time from one ping: its answer sits halfway through the round trip', () => {
  const c = createPiClock();
  c.add(10000, 10200, 500.0);                       // the Pi said 500 s at browser 10.1 s
  near(c.now(10100), 500.0);
  near(c.now(11100), 501.0);
});

test('the quickest round trip wins: a slow answer says little about the clock', () => {
  const c = createPiClock();
  c.add(0, 4000, 102.0);                            // 4 s round trip: could be off by 2 s
  c.add(10000, 10020, 110.0);                       // 20 ms: good to 10 ms
  near(c.now(10010), 110.0);
});

test('age: how long ago the Pi stamped a message, by the Pi clock', () => {
  const c = createPiClock();
  c.add(0, 0, 100.0);
  near(c.age(99.8, 0), 0.2);
  near(c.age(97.5, 0), 2.5);
  assert.equal(c.age(null, 0), null);
  assert.equal(c.age(100.1, 0), 0);                 // a clock a hair ahead is not "from the future"
});

test(`current: stamped no more than ${STALE_S} s ago`, () => {
  const c = createPiClock();
  c.add(0, 0, 100.0);
  assert.equal(c.current(99.6, 0), true);
  assert.equal(c.current(99.4, 0), false);
  assert.equal(c.current(undefined, 0), false);     // a message without a stamp is never current
});

test('a broken answer is not a sample', () => {
  const c = createPiClock();
  c.add(0, 10, undefined);
  c.add(10, 0, 100);                                // answer before the question
  assert.equal(c.now(0), null);
});

test('stampOf: a ROS header stamp in seconds', () => {
  near(stampOf({ header: { stamp: { sec: 100, nanosec: 500000000 } } }), 100.5);
  assert.equal(stampOf({}), null);
  assert.equal(stampOf(null), null);
});

test('the notice over the telemetry: nothing while current, how late otherwise', async () => {
  const { lateNotice } = await import('../www/piclock.js');
  assert.equal(lateNotice(0.1), null);
  assert.equal(lateNotice(0.5), null);
  assert.equal(lateNotice(2.34), 'Data 2.3 s late: not reliable');
  assert.equal(lateNotice(null), 'No current data: not reliable');
});

test('late: what matters is how long a message took to get here, not how often a page asks', () => {
  const c = createPiClock();
  c.add(0, 0, 100.0);
  assert.equal(c.late(99.8, 0), false);             // 0.2 s on the way
  assert.equal(c.late(99.0, 0), true);              // 1 s on the way: rosbridge fell behind
  assert.equal(c.late(undefined, 0), true);         // no stamp: cannot tell, so not trusted
  assert.equal(createPiClock().late(99.9, 0), true); // no clock yet
});

test('/ranges: readings that came in time count from their arrival, late ones never', async () => {
  const { rangesOf } = await import('../www/piclock.js');
  const c = createPiClock();
  c.add(0, 0, 100.0);                               // Pi 100 s at browser 0 ms
  const r = rangesOf({ tof_front: 0.43, sonar_left: null, _stamp: 99.8 }, c, 0);
  assert.deepEqual(Object.keys(r).sort(), ['sonar_left', 'tof_front']);
  assert.equal(r.tof_front.range, 0.43);
  assert.equal(r.sonar_left.range, Infinity);       // nothing in range
  assert.equal(r.tof_front.at, 0);                  // in time: it ages from now, as each page expects
  assert.equal(rangesOf({ tof_front: 0.43, _stamp: 98.0 }, c, 0).tof_front.at, -Infinity);   // 2 s late
  // no stamp (an older bridge) or no clock yet: never current
  assert.equal(rangesOf({ tof_front: 0.43 }, c, 0).tof_front.at, -Infinity);
  assert.equal(rangesOf({ tof_front: 0.43, _stamp: 99.9 }, createPiClock(), 0).tof_front.at, -Infinity);
});

test('the console sets the Pi clock when it is a minute or more off, judged from one ping', async () => {
  const { clockOffMs, CLOCK_TOLERANCE_MS } = await import('../www/piclock.js');
  assert.equal(CLOCK_TOLERANCE_MS, 60000);
  // asked at 1000, answered at 1200: the Pi said its time halfway, at 1100
  assert.equal(clockOffMs(1000, 1200, 1.1), 0);
  assert.equal(clockOffMs(1_789_570_948_000, 1_789_570_948_200, 1_773_000_000), 1_789_570_948_100 - 1_773_000_000_000);
  assert.equal(clockOffMs(1000, 1200, 'x'), null);
  const c = createPiClock();
  c.add(0, 100, 5);
  assert.notEqual(c.now(50), null);
  c.reset();
  assert.equal(c.now(50), null);          // after the Pi's clock moved, the old samples are wrong
});

test('offline.js sends the browser time when the Pi clock is off, and starts the clock samples again', async () => {
  const { readFileSync } = await import('node:fs');
  const src = readFileSync(new URL('../www/offline.js', import.meta.url), 'utf8');
  assert.match(src, /clockOffMs\(t0, t1, piSec\)/);
  assert.match(src, /fetch\('api\/system\/clock', \{ method: 'POST'/);
  assert.match(src, /piClock\.reset\(\)/);
});
