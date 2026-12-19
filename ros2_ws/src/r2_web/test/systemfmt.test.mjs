// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { CPU_ZONES, PI_TEMP_ZONES, PICO_TEMP_ZONES, ringBands, ringFill, bytes, displayButtons, firmwareText, level, minMax, pct, throttleText, uptime, versionText, zone } from '../www/systemfmt.js';

test('bytes', () => {
  assert.equal(bytes(12.3e9), '12.3 GB');
  assert.equal(bytes(512e6), '512 MB');
  assert.equal(bytes(900e3), '900 KB');
  assert.equal(bytes(null), '–');
});

test('pct', () => {
  assert.equal(pct(37.4), '37 %');
  assert.equal(pct(null), '–');
});

test('level: the free fraction against its warn and bad limits', () => {
  // SD: warn < 15 % free, bad < 5 %
  assert.equal(level(0.5, 0.15, 0.05), 'ok');
  assert.equal(level(0.10, 0.15, 0.05), 'warn');
  assert.equal(level(0.04, 0.15, 0.05), 'bad');
  // RAM: warn < 20 %, bad < 10 %
  assert.equal(level(0.19, 0.20, 0.10), 'warn');
  assert.equal(level(0.09, 0.20, 0.10), 'bad');
});

test('throttleText: what the Pi warns about', () => {
  assert.deepEqual(throttleText({ undervoltage_now: true, throttled_now: false, undervoltage_since_boot: true, throttled_since_boot: true }),
    ['Under-voltage now', 'Under-voltage since boot', 'Throttled since boot']);
  assert.deepEqual(throttleText({ undervoltage_now: false, throttled_now: null, undervoltage_since_boot: null, throttled_since_boot: null }), []);
  assert.deepEqual(throttleText(null), []);
});

test('versionText', () => {
  assert.equal(versionText({ commit: '265a841', date: '2026-11-11T23:50:00+01:00', dirty: false }), '265a841 · 2026-11-11');
  assert.equal(versionText({ commit: '265a841', date: '2026-11-11T23:50:00+01:00', dirty: true }), '265a841 · 2026-11-11 + local changes');
  assert.equal(versionText({ commit: null }), 'unknown');
  assert.equal(versionText(null), 'unknown');
});

test('zone: where a value sits in its ranges (Pi temperature, CPU load)', () => {
  // Pi 4/5: normal up to 65 °C working (in a box), warm to 80, it slows itself down from 80
  assert.deepEqual(zone(61.3, PI_TEMP_ZONES), { cls: 'ok', label: 'normal' });
  assert.deepEqual(zone(70, PI_TEMP_ZONES), { cls: 'warn', label: 'warm' });
  assert.deepEqual(zone(45, PI_TEMP_ZONES), { cls: 'ok', label: 'normal' });
  assert.deepEqual(zone(82, PI_TEMP_ZONES), { cls: 'bad', label: 'throttling' });
  assert.deepEqual(zone(50, CPU_ZONES), { cls: 'ok', label: 'normal' });
  assert.deepEqual(zone(85, CPU_ZONES), { cls: 'warn', label: 'busy' });
  assert.deepEqual(zone(97, CPU_ZONES), { cls: 'bad', label: 'saturated' });
  assert.deepEqual(zone(70, PICO_TEMP_ZONES), { cls: 'warn', label: 'warm' });
  assert.equal(zone(null, CPU_ZONES), null);
});

test('minMax: the lowest and highest seen', () => {
  let r = minMax(null, 55);
  assert.deepEqual(r, { min: 55, max: 55 });
  r = minMax(r, 61);
  r = minMax(r, 48);
  assert.deepEqual(r, { min: 48, max: 61 });
  assert.deepEqual(minMax(r, null), { min: 48, max: 61 });
});

test('uptime', () => {
  assert.equal(uptime(45), '45 s');
  assert.equal(uptime(3720), '1 h 02 min');
  assert.equal(uptime(600), '10 min');
  assert.equal(uptime(null), '–');
});

test('firmwareText: what the Pico firmware block says', () => {
  const api = (more) => ({ installed: true, internet: true, compare: 'up_to_date', pico_commit: 'a8fc309',
    main: { commit: 'a8fc309', subject: 'Pico firmware 0.2.0', date: '2026-11-12T00:30:00+01:00' }, ...more });
  assert.deepEqual(firmwareText(api({ installed: false })), { cls: 'warn', text: 'Toolchain not installed on the Pi (setup/install_pico_toolchain.sh)' });
  assert.deepEqual(firmwareText(api({ internet: false })), { cls: 'warn', text: "No internet: can't check" });
  assert.deepEqual(firmwareText(api({ compare: 'update' })), { cls: 'ok', text: 'New Pico firmware: a8fc309 Pico firmware 0.2.0 (2026-11-12)' });
  assert.deepEqual(firmwareText(api({})), { cls: '', text: 'Up to date' });
  assert.deepEqual(firmwareText(api({ compare: 'unpublished', pico_commit: '265a841-dirty' })), { cls: 'warn', text: 'Pico runs an unpublished build (265a841-dirty)' });
  assert.deepEqual(firmwareText(api({ compare: 'unknown' })), { cls: '', text: 'Unknown Pico version' });
  assert.deepEqual(firmwareText(api({ internet: null })), { cls: '', text: 'Not checked yet' });
});

test('displayButtons: the On / Off buttons and the screen list follow the board', () => {
  assert.deepEqual(displayButtons('off'), { on: false, screen: null });
  assert.deepEqual(displayButtons('all'), { on: true, screen: 'all' });
  assert.deepEqual(displayButtons('logo'), { on: true, screen: 'all' });
  assert.deepEqual(displayButtons('US3'), { on: true, screen: 'US3' });
  assert.deepEqual(displayButtons(null), { on: false, screen: null });
});

test('ringBands: the zones as fractions of the ring, clipped to [lo, hi]', () => {
  assert.deepEqual(ringBands(CPU_ZONES, 0, 100), [
    { from: 0, to: 0.7, cls: 'ok' }, { from: 0.7, to: 0.9, cls: 'warn' }, { from: 0.9, to: 1, cls: 'bad' }]);
  assert.deepEqual(ringBands(PI_TEMP_ZONES, 30, 90).map((b) => b.to.toFixed(3)), ['0.583', '0.833', '1.000']);
});

test('ringFill: where the value sits on the ring, 0..1', () => {
  assert.equal(ringFill(50, 0, 100), 0.5);
  assert.equal(ringFill(-5, 0, 100), 0);
  assert.equal(ringFill(150, 0, 100), 1);
  assert.equal(ringFill(null, 0, 100), 0);
});

test('dome camera lines and WiFi reasons', async () => {
  const { camLines, wifiReason, RSSI_ZONES, CAM_TEMP_ZONES } = await import('../www/systemfmt.js');
  assert.equal(wifiReason(0), 'never dropped');
  assert.equal(wifiReason(200), 'lost the AP (beacons) (200)');
  assert.equal(wifiReason(999), 'reason (999)');
  const s = { uptime_s: 3700, boots: 7, reset_reason: 'crash', ip: '10.42.0.61', wifi_reconnects: 2, wifi_last_reason: 4,
    detect: 1, faces_fps: 8.5, score1: 30, score2: 40, faces_clients: 1, stream_clients: 0, heap: 225000, psram_free: 24e6,
    fw: 'abc123', built: 'Nov 21 2026 10:20:00', sensor: 'OV5647', sensor_mode: '1280x960' };
  const l = Object.fromEntries(camLines(s, 15).map(([k, v, c]) => [k, [v, c]]));
  assert.equal(l.up[0], '1 h 01 min · start #7 · last: crash');
  assert.equal(l.up[1], 'bad');
  assert.match(l.WiFi[0], /2 drops · last: inactive too long \(4\) · answers in 15 ms/);
  assert.equal(l.WiFi[1], 'warn');
  assert.equal(l.finding[1], 'warn');
  assert.equal(zone(19, RSSI_ZONES).cls, 'ok');
  assert.equal(zone(82, CAM_TEMP_ZONES).cls, 'bad');
});

test('dome camera firmware line: the partition it runs from, on trial after an update', async () => {
  const { camLines } = await import('../www/systemfmt.js');
  const fwOf = (s) => Object.fromEntries(camLines(s).map(([k, v, c]) => [k, [v, c]])).firmware;
  const base = { fw: '1', built: 'Nov 29 2026 08:48:57', sensor: 'OV5647', sensor_mode: '1280x960' };
  assert.equal(fwOf(base)[0], '1 · built Nov 29 2026 08:48:57 · OV5647 1280x960');
  assert.equal(fwOf({ ...base, app: 'ota_1', app_pending: 0 })[0], '1 · built Nov 29 2026 08:48:57 · ota_1 · OV5647 1280x960');
  assert.deepEqual(fwOf({ ...base, app: 'ota_0', app_pending: 1 }),
    ['1 · built Nov 29 2026 08:48:57 · ota_0, on trial · OV5647 1280x960', 'warn']);
});

test('dome camera update progress: upload, send, restart, 100 when done', async () => {
  const { otaProgress } = await import('../www/systemfmt.js');
  assert.equal(otaProgress('done', 0), 100);
  assert.equal(otaProgress('idle', 3), 0);
  assert.equal(otaProgress('uploading', 0), 0);
  assert.ok(otaProgress('sending', 0) >= 20 && otaProgress('sending', 10000) < 75);
  assert.ok(otaProgress('restarting', 0) >= 75 && otaProgress('restarting', 10000) < 100);
});

test('flash progress: each step in its slice, creeping with time, 100 when done', async () => {
  const { flashProgress } = await import('../www/systemfmt.js');
  assert.equal(flashProgress('done', 0), 100);
  assert.equal(flashProgress('idle', 5), 0);
  assert.equal(flashProgress('compiling', 0), 10);
  assert.ok(flashProgress('compiling', 120) > 30 && flashProgress('compiling', 120) < 80);
  assert.ok(flashProgress('compiling', 10000) < 80);
  assert.ok(flashProgress('flashing', 1) >= 85 && flashProgress('waiting', 0) >= 93);
});

test('WiFi channels: a bar each, quieter = greener, the one in use and the best marked', async () => {
  const { wifiRows } = await import('../www/systemfmt.js');
  const rows = wifiRows({ channel: 11, best: 11, busy_dbm: { 1: -35, 6: -29, 11: -85 } });
  assert.deepEqual(rows.map((r) => r.ch), [1, 6, 11]);
  assert.deepEqual(rows.map((r) => r.cls), ['bad', 'bad', 'ok']);
  assert.equal(rows[2].current, true);
  assert.equal(rows[2].best, true);
  assert.equal(rows[0].current, false);
  assert.ok(rows[1].pct > rows[0].pct && rows[0].pct > rows[2].pct);   // busier = longer bar
  assert.equal(wifiRows({ channel: 6, busy_dbm: { 1: -60, 6: -100, 11: -100 } })[0].cls, 'warn');
  assert.equal(wifiRows({ channel: 6, busy_dbm: { 1: -60, 6: -100, 11: -100 } })[1].pct, 0);   // nothing at all
  assert.deepEqual(wifiRows(null), []);
  const r13 = wifiRows({ channel: 13, best: 13, busy_dbm: { 1: -59.6, 6: -34.6, 11: -41.6, 13: -74.6 } });
  assert.deepEqual(r13.map((r) => r.ch), [1, 6, 11, 13]);
  assert.equal(r13[3].current, true);
  assert.equal(r13[3].cls, 'warn');   // -74.6 is just over the -75 line
});

test('WiFi channel test: a row per measured channel, the one being tried and the chosen marked', async () => {
  const { tuneRows, tuneText } = await import('../www/systemfmt.js');
  const running = { running: true, trying: 6, results: { 1: { loss: 29, ms: 16 } } };
  assert.deepEqual(tuneRows(running).map((r) => [r.ch, r.cls, r.trying]), [[1, 'bad', false], [6, '', true]]);
  assert.equal(tuneText(running), 'Testing channel 6 with the camera…');
  const done = { running: false, channel: 13, results: { 1: { loss: 29, ms: 16 }, 6: { loss: 5, ms: 8 }, 11: { loss: 0, ms: 4 }, 13: { loss: 0, ms: 3.9 } } };
  const rows = tuneRows(done);
  assert.deepEqual(rows.map((r) => r.cls), ['bad', 'warn', 'ok', 'ok']);
  assert.deepEqual(rows.map((r) => r.chosen), [false, false, false, true]);
  assert.match(tuneText(done), /channel 13 loses least/);
  assert.match(tuneText({ running: false, kept: true, channel: 13, results: { 13: { loss: 0, ms: 4 } } }), /fine with the camera, kept/);
  assert.match(tuneText({ running: false, error: 'none of R2\'s devices', results: {} }), /none of R2/);
  assert.deepEqual(tuneRows(null), []);
});

test('System -> Pico shows its memory ring; an older firmware (no mem=) shows no data, never an error', async () => {
  const { readFileSync } = await import('node:fs');
  const s = readFileSync(new URL('../www/system.js', import.meta.url), 'utf8');
  assert.match(s, /ring\('pico-mem', 'memory', tm\.mem == null \? '–' : pct\(tm\.mem\), tm\.mem \?\? null, USED_RAM/);
  assert.match(s, /ring\('pico-mem', 'memory', '–', null, USED_RAM/);
});

test('System holds the Mega\'s whole log, followed only while System is on screen', async () => {
  const { readFileSync } = await import('node:fs');
  const h = readFileSync(new URL('../www/setup.html', import.meta.url), 'utf8');
  const j = readFileSync(new URL('../www/setup.js', import.meta.url), 'utf8');
  assert.match(h, /id="sys-megalog"/);
  assert.match(j, /if \(name === 'system'\) \{ systemTab\.show\(\); megaFollow\(true\); \} else \{ systemTab\.hide\(\); megaFollow\(false\); \}/);
});
