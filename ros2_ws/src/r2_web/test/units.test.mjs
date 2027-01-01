// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { formatCm, formatCmHalf, formatCmPerS, formatDriven, uiScale, toUi, fromUi } from '../www/units.js';
import { FIELDS, toNavYaml } from '../www/navsettings.js';

const WWW = new URL('../www/', import.meta.url);
const src = (f) => readFileSync(new URL(f, WWW), 'utf8');
const DEFAULTS = JSON.parse(readFileSync(new URL('./fixtures/nav_defaults.json', import.meta.url), 'utf8'));
const CFG = JSON.parse(JSON.stringify(DEFAULTS));
Object.assign(CFG.wander, { radius: 3.5, turn_every_s: [5, 12], idle_sounds: ['S1:$15', 'S1:$16'] });

/** Visible text in www/*.js and *.html (not vendor/, not the IMU) that still shows metres or millimetres. */
function metreLiterals() {
  const out = [];
  const res = [/\}\s*m\/s/g, /\$\{[^}]*\}\s*m(?![\w/²])/g, /\}\s*mm\b/g, /[\d)]\s*mm\b(?!\))/g, /'\s*m'(?!\s*[,}])/g];
  for (const file of readdirSync(WWW).filter((f) => /\.(js|html)$/.test(f) && !/^imu/.test(f))) {
    src(file).split('\n').forEach((line, i) => {
      if (/^\s*(\/\/|\*|\/\*)/.test(line) || /unit: '|\/\/.*\bmm\b/.test(line)) return;
      if (file === 'units.js' && /export const (formatFar|FAR_UNIT)/.test(line)) return;      // R2's totals and the runs' filter, the only distances in metres
      if (file === 'boardview.js' && /\d+(\.\d+)? x \d+(\.\d+)? mm|\(80 x 90 mm|mm\b.*cqw/.test(line)) return;
      if (res.some((re) => { re.lastIndex = 0; return re.test(line); })) out.push(`${file}:${i + 1}`);
    });
  }
  return out;
}

test('formatCm', () => {
  assert.equal(formatCm(0.42), '42 cm'); assert.equal(formatCm(0.035), '3.5 cm'); assert.equal(formatCm(2.04), '204 cm');
  assert.equal(formatCm(16), '1600 cm');
  assert.equal(formatCm(0), '0 cm'); assert.equal(formatCm(0.05), '5 cm');
  assert.equal(formatCm(null), '—'); assert.equal(formatCm(undefined), '—'); assert.equal(formatCm(NaN), '—');
  assert.equal(formatCm(Infinity, { none: 'nothing in range' }), 'nothing in range');
});
test('formatCmHalf keeps a half cm', () => {
  assert.equal(formatCmHalf(0.125), '12.5 cm'); assert.equal(formatCmHalf(0.13), '13 cm'); assert.equal(formatCmHalf(0.035), '3.5 cm');
  assert.equal(formatCmHalf(0.5), '50 cm'); assert.equal(formatCmHalf(null), '—');
});
test('every nav slider round-trips through cm', () => {
  for (const f of FIELDS.filter((x) => uiScale(x.unit).factor !== 1))
    for (let v = f.min; v <= f.max + 1e-9; v += f.step) assert.equal(fromUi(f, toUi(f, Math.round(v * 1e4) / 1e4)), Math.round(v * 1e4) / 1e4, f.key);
});
test('the YAML stays in metres', () => {
  assert.equal(toNavYaml(CFG), readFileSync(new URL('./fixtures/nav_from_form.yaml', import.meta.url), 'utf8').replace(/\r\n/g, '\n'));
});
test('speeds in cm/s, nav acceleration in cm/s², the IMU stays in m/s²', () => {
  assert.equal(formatCmPerS(0.15), '15 cm/s'); assert.equal(formatCmPerS(0.125), '13 cm/s');
  assert.deepEqual(uiScale('m/s'), { factor: 100, unit: 'cm/s' });
  assert.deepEqual(uiScale('m/s²'), { factor: 100, unit: 'cm/s²' });
  assert.deepEqual(uiScale('m'), { factor: 100, unit: 'cm' });
  assert.deepEqual(uiScale('°'), { factor: 1, unit: '°' });
  for (const f of FIELDS.filter((x) => x.unit === 'm/s' || x.unit === 'm/s²')) assert.equal(uiScale(f.unit).factor, 100, f.key);
  assert.match(src('setup.html'), /bump <b id="imu-bump">–<\/b> m\/s²/);          // the IMU's own unit, not a droid setting
  assert.doesNotMatch(src('imulogic.js'), /cm\/s/);
});
test('no metre or millimetre distance left on screen', () => {
  assert.deepEqual(metreLiterals(), []);
});
test('formatDriven: a run in metres, a decimal only when it is short', () => {
  assert.deepEqual([196.38, 9.96, 3.801, 0.026, null].map(formatDriven), ['196 m', '10 m', '3.8 m', '0 m', '—']);
});
