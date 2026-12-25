// node --test ros2_ws/src/r2_web/test/
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  toMap, fromMap, toThree, sideText, inRobot, sees, coverage, defaultName, uniqueName, freeRadius, nearestPoint, sensorHits, beamDefaults, connectorOf, connectorPins, freeConnector,
} from '../www/sensormath.js';

const near = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, `${a} != ${b}`);
const tof = (o) => ({ type: 'vl53l0x', x: 0.23, y: 0, z: 0.25, yaw_deg: 0, pitch_deg: 0, fov_deg: 25, range_max: 1.2, ...o });
const sonar = (o) => ({ type: 'hcsr04', x: 0.23, y: 0, z: 0.30, yaw_deg: 0, pitch_deg: 0, fov_deg: 30, range_max: 3.0, ...o });
const lidar = (o) => ({ type: 'rplidar_c1', x: 0.17, y: 0, z: 0.11, yaw_deg: 0, pitch_deg: 0, fov_deg: 200, range_max: 12, ...o });

test('left in ROS is left on the map, front is up', () => {
  const [sx, sy] = toMap(0.2, 0.07);
  near(sx, -0.07); near(sy, -0.2);
  const p = fromMap(sx, sy);
  near(p.x, 0.2); near(p.y, 0.07);
});

test('ROS to three.js: X left, Y up, Z forward', () => {
  assert.deepEqual(toThree(0.2, 0.07, 0.25), [0.07, 0.25, 0.2]);
});

test('directions in words, never signs', () => {
  assert.equal(sideText(30), '30° left');
  assert.equal(sideText(-30), '30° right');
  assert.equal(sideText(0), 'ahead');
  assert.equal(sideText(180), 'behind');
  assert.equal(sideText(-180), 'behind');
});

test('the droid outline', () => {
  // the origin is the middle of the outer feet's axle: the body is ahead of it
  assert.equal(inRobot(0, 0), true);           // between the outer feet
  assert.equal(inRobot(0.58, 0), true);        // the front of the body
  assert.equal(inRobot(0.62, 0), false);
  assert.equal(inRobot(0, 0.30), true);        // left foot
  assert.equal(inRobot(-0.25, 0), false);
});

test('under the body the sensors look out, and behind they look between the outer feet', () => {
  assert.notEqual(sees(sonar({ x: 0.49, z: 0.205, pitch_deg: -10 }), 1.0, 0), null);
  assert.notEqual(sees(tof({ x: 0.461, y: 0.095, yaw_deg: 45, pitch_deg: -10 }), 0.9, 0.53), null);
  assert.notEqual(sees(tof({ x: 0.19, z: 0.184, yaw_deg: 180, pitch_deg: -10 }), -0.6, 0), null);
  assert.equal(sees(tof({ x: 0.19, y: 0.1, z: 0.184, yaw_deg: 140 }), -0.3, 0.5), null);      // the outer foot is in the way
});

test('a ToF sees ahead within its cone only', () => {
  assert.notEqual(sees(tof(), 0.6, 0), null);
  near(sees(tof(), 0.6, 0), 0.37);
  assert.equal(sees(tof(), 0.6, 0.4), null);
});

test('yaw + is left', () => {
  assert.notEqual(sees(tof({ yaw_deg: 45 }), 0.6, 0.37), null);
  assert.equal(sees(tof({ yaw_deg: 45 }), 0.6, -0.37), null);
});

test('the lidar does not see behind the droid', () => {
  assert.equal(sees(lidar(), -0.6, 0), null);
  assert.notEqual(sees(lidar(), 1.0, 0), null);
});

test('the body hides what is behind it', () => {
  // a sonar on the left side looking right, across the body
  assert.equal(sees(sonar({ x: 0.34, y: 0.27, yaw_deg: -90 }), 0.34, -0.6), null);
});

test('a low box passes under a high beam close up, not far away', () => {
  assert.equal(sees(sonar({ x: 0.6 }), 0.9, 0, 0, 0.10), null);
  assert.notEqual(sees(sonar({ x: 0.6 }), 2.1, 0, 0, 0.10), null);
});

test('a ToF tilted at the floor reaches the floor, not its full range', () => {
  assert.equal(sees(tof({ pitch_deg: 55, z: 0.28 }), 1.0, 0), null);
  assert.notEqual(sees(tof({ pitch_deg: 55, z: 0.28 }), 0.40, 0), null);
});

test('no sensors, nothing covered', () => {
  const c = coverage([]);
  assert.equal(c.near, 0); assert.equal(c.far, 0);
  assert.ok(c.gaps.length > 0);
  assert.deepEqual(c.blind, [[-180, 180]]);
});

test('sensors not found do not count', () => {
  assert.equal(coverage([lidar({ found: false })]).far, 0);
  assert.ok(coverage([lidar()]).far > 0.3);
});

test('default names: type_site from where it points', () => {
  const none = new Set();
  assert.equal(defaultName(tof({ x: 0.22, y: 0.07, yaw_deg: 30 }), none), 'tof_front_left');
  assert.equal(defaultName(tof({ yaw_deg: 0 }), none), 'tof_front');
  assert.equal(defaultName(tof({ x: 0.2, y: -0.11, yaw_deg: -15 }), none), 'tof_front_right');
  assert.equal(defaultName(sonar({ x: -0.23, yaw_deg: 180 }), none), 'sonar_rear');
  assert.equal(defaultName(sonar({ x: 0, y: 0.25, yaw_deg: 90 }), none), 'sonar_left');
  assert.equal(defaultName(tof({ pitch_deg: 55 }), none), 'tof_floor');
  assert.equal(defaultName(lidar(), none), 'lidar');
  assert.equal(defaultName(tof({ x: 0.22, y: 0.07, yaw_deg: 30 }), new Set(['tof_front_left'])), 'tof_front_left_2');
});

test('names typed by hand must be valid and unique', () => {
  assert.equal(uniqueName('tof_a', new Set(['tof_a'])), null);
  assert.equal(uniqueName('', new Set()), null);
  assert.equal(uniqueName('Bad', new Set()), null);
  assert.equal(uniqueName(' tof_b ', new Set()), 'tof_b');
});

test('the Pico pins offered leave out the I2C and the board\'s own', async () => {
  const { PICO_GPIO } = await import('../www/sensormath.js');
  for (const g of [0, 1, 6, 7, 8, 9, 16, 17, 22, 23, 24, 25, 26, 27, 28]) assert.ok(!PICO_GPIO.includes(g), `GP${g} offered`);
  for (const g of [2, 5, 10, 15, 18, 21]) assert.ok(PICO_GPIO.includes(g), `GP${g} missing`);
  assert.equal(PICO_GPIO.length, 14);
});

test('free circle: the nearest lidar point from the droid centre', () => {
  near(freeRadius([[1.5, 0], [0, -0.8], [-2, 2]]), 0.8);
  near(freeRadius([[0.6, 0.8]]), 1.0);                 // centre distance, not just x
});

test('free circle: points on the droid itself (body, feet) do not count', () => {
  near(freeRadius([[0.05, 0.05], [0, 0.1], [0.9, 0]]), 0.9);
});

test('free circle: no points, no circle', () => {
  assert.equal(freeRadius([]), null);
  assert.equal(freeRadius(null), null);
  assert.equal(freeRadius([[0.01, 0]]), null);          // only the droid's own reflections
});

test('sensor hits: where each distance sensor sees something, in base_link', () => {
  const sensors = {
    lidar: { type: 'rplidar_c1', x: 0.17, y: 0, yaw_deg: 0 },
    right: { type: 'hcsr04', x: 0, y: -0.34, yaw_deg: -90, pitch_deg: 0 },
    back: { type: 'vl53l0x', x: -0.2, y: 0, yaw_deg: 180, pitch_deg: -10 },
    floor: { type: 'vl53l0x', x: 0.23, y: 0, yaw_deg: 0, pitch_deg: 40 },
    off: { type: 'hcsr04', x: 0, y: 0.34, yaw_deg: 90, enabled: false },
    clear: { type: 'hcsr04', x: 0, y: 0.34, yaw_deg: 90 },
  };
  const hits = sensorHits(sensors, { lidar: 1, right: 0.48, back: 0.5, floor: 0.4, off: 0.3, clear: null });
  assert.equal(hits.length, 2);                         // no lidar, floor sensor, ignored or clear one
  near(hits[0][0], 0); near(hits[0][1], -0.82);         // from the sensor, not from the centre
  near(hits[1][0], -0.2 - 0.5 * Math.cos(10 * Math.PI / 180)); near(hits[1][1], 0, 1e-9);
  assert.deepEqual(sensorHits(sensors, null), []);
  assert.deepEqual(sensorHits(null, { right: 0.5 }), []);
  // the setup page keeps them in a list, each with its name
  assert.equal(sensorHits([{ ...sensors.right, name: 'right' }], { right: 0.48 }).length, 1);
});

test('free circle: the nearest of the lidar points and the sensor hits', () => {
  const sensors = { right: { type: 'hcsr04', x: 0, y: -0.34, yaw_deg: -90 } };
  near(freeRadius([[1.06, 0], ...sensorHits(sensors, { right: 0.48 })]), 0.82);
});

test('nearest point: where the free circle touches, for the line to it', () => {
  assert.deepEqual(nearestPoint([[1.5, 0], [0, -0.8], [0.05, 0.05]]), { x: 0, y: -0.8, r: 0.8 });
  assert.equal(nearestPoint([]), null);
});

test('"Defaults" gives each type its own beam (the same as r2_sensors/config.py TYPES)', () => {
  assert.deepEqual(beamDefaults('vl53l0x'), { fov_deg: 25, range_min: 0.03, range_max: 1.2 });
  assert.deepEqual(beamDefaults('hcsr04'), { fov_deg: 30, range_min: 0.02, range_max: 3 });
  assert.deepEqual(beamDefaults('rplidar_c1'), { fov_deg: 200, range_min: 0.05, range_max: 12 });
});

test('the carrier board connectors: which one a sensor is on, and the first free one', () => {
  assert.equal(connectorOf({ type: 'vl53l0x', pico: { xshut: 4 } }), 'VL3');
  assert.equal(connectorOf({ type: 'hcsr04', pico: { trig: 18, echo: 19 } }), 'US4');
  assert.equal(connectorOf({ type: 'hcsr04', pico: { trig: 19, echo: 18 } }), null);     // swapped: not the board's
  assert.equal(connectorOf({ type: 'vl53l0x', pico: { xshut: 11 } }), null);             // wired straight to the Pico
  assert.equal(connectorOf({ type: 'rplidar_c1', port: '/dev/r2-lidar' }), null);
  assert.deepEqual(connectorPins('hcsr04', 'US5'), { trig: 20, echo: 21 });
  const vl = (g) => ({ type: 'vl53l0x', pico: { xshut: g } });
  assert.equal(freeConnector('vl53l0x', [vl(2), vl(4)]), 'VL2');
  assert.equal(freeConnector('vl53l0x', [vl(2), vl(3), vl(4), vl(5)]), null);
  // a pin used by something else (here a sonar wired by hand on GP10) blocks that connector
  assert.equal(freeConnector('hcsr04', [{ type: 'hcsr04', pico: { trig: 3, echo: 10 } }]), 'US2');
});

// ---------- the lidar's own settings ----------
import { lidarModes, lidarInfoText, blindSectorsBase, lidarYamlValue } from '../www/sensormath.js';

test('lidarModes falls back without info', () => {
  assert.deepEqual(lidarModes(null), ['Standard', 'DenseBoost']);
  assert.deepEqual(lidarModes({ modes: [] }), ['Standard', 'DenseBoost']);
  assert.deepEqual(lidarModes({ modes: [{ name: 'Standard' }, { name: 'Express' }] }), ['Standard', 'Express']);
});

test('lidarInfoText without info', () => {
  assert.match(lidarInfoText(null, null, null), /unknown/);
});

test('lidarInfoText with info', () => {
  const t = lidarInfoText({ model: '0x41', firmware: '1.02', hardware: 18, health: 'OK', scan_mode: 'Standard' }, 10.5, 476);
  for (const w of ['0x41', '1.02', '18', 'OK', 'Standard', '10.5', '476']) assert.ok(t.includes(w), w);
});

test('lidarInfoText says when the mode did not start', () => {
  assert.match(lidarInfoText({ model: '0x41', firmware: '1.02', hardware: 18, health: 'OK', scan_mode: null }, null, null), /did not start/);
});

test('blindSectorsBase mirrors when inverted and adds the yaw', () => {
  assert.deepEqual(blindSectorsBase({ yaw_deg: 10, inverted: true, blind_sectors: [[100, 140]] }), [[-130, -90]]);
  assert.deepEqual(blindSectorsBase({ yaw_deg: 0, blind_sectors: [[170, -170]] }), [[170, -170]]);
  assert.deepEqual(blindSectorsBase({ yaw_deg: 20, blind_sectors: [[170, 175]] }), [[-170, -165]]);
  assert.deepEqual(blindSectorsBase({ yaw_deg: 0 }), []);
});

test('lidar settings are written as YAML sensors.yaml reads', () => {
  assert.equal(lidarYamlValue([[100, 140], [170, -170]]), '[[100, 140], [170, -170]]');
  assert.equal(lidarYamlValue([]), '[]');
  assert.equal(lidarYamlValue(true), 'true');
  assert.equal(lidarYamlValue('DenseBoost'), 'DenseBoost');
});

// ---------- ignored sensors (enabled: false) ----------
import { lastFrontInUse } from '../www/sensormath.js';

test('coverage ignores ignored sensors', () => {
  assert.equal(coverage([lidar({ enabled: false })]).far, 0);
  assert.ok(coverage([lidar({ enabled: true })]).far > 0.3);
});

test('lastFrontInUse: the last sensor looking ahead', () => {
  const a = { ...tof({ yaw_deg: 0 }), name: 'tof_front' };
  const back = { ...sonar({ yaw_deg: 180 }), name: 'sonar_rear' };
  assert.equal(lastFrontInUse([a, back], 'tof_front'), true);
  assert.equal(lastFrontInUse([a, back, { ...lidar(), name: 'lidar' }], 'tof_front'), false);
  assert.equal(lastFrontInUse([a, { ...tof({ yaw_deg: 30 }), name: 'tof_left' }], 'tof_front'), false);
  assert.equal(lastFrontInUse([a, { ...tof({ yaw_deg: 30, enabled: false }), name: 'tof_left' }], 'tof_front'), true);
  assert.equal(lastFrontInUse([a, back], 'sonar_rear'), false);   // ignoring a rear one: nothing to warn
});

test('lastFrontInUse: a floor sensor does not count as looking ahead', () => {
  const a = { ...tof({ yaw_deg: 0 }), name: 'tof_front' };
  const floor = { ...tof({ yaw_deg: 0, pitch_deg: 40 }), name: 'tof_floor' };
  assert.equal(lastFrontInUse([a, floor], 'tof_front'), true);
});

import { sensorColour } from '../www/sensormath.js';
test("sensorColour: the sensor's own colour, else its type's", () => {
  assert.equal(sensorColour({ type: 'vl53l0x' }), '#a371f7');
  assert.equal(sensorColour({ type: 'vl53l0x', colour: '#FF8800' }), '#ff8800');
  assert.equal(sensorColour({ type: 'hcsr04', colour: 'red' }), '#f0b429');
});

import { PALETTE } from '../www/sensormath.js';
test('PALETTE: 9 different colours, one per Pico connector', () => {
  assert.equal(PALETTE.length, 9);
  assert.equal(new Set(PALETTE).size, 9);
  for (const c of PALETTE) assert.match(c, /^#[0-9a-f]{6}$/);
});

test("lidar point colours: the card's points / near colours, else green and red", async () => {
  const { lidarPointColours } = await import('../www/sensormath.js');
  assert.deepEqual(lidarPointColours({ lidar: { type: 'rplidar_c1', points_colour: '#58A6FF', near_colour: '#f97316' } }),
    { far: '#58a6ff', near: '#f97316', ignored: '#6e7681' });
  assert.deepEqual(lidarPointColours({ lidar: { type: 'rplidar_c1' } }), { far: '#3fb950', near: '#f85149', ignored: '#6e7681' });
  assert.deepEqual(lidarPointColours(null), { far: '#3fb950', near: '#f85149', ignored: '#6e7681' });
});

test('a lidar ray counts as scan_crop says: inside the fov, outside blind sectors, within range', async () => {
  const { rayCounts } = await import('../www/sensormath.js');
  const d = (deg) => deg * Math.PI / 180;
  const s = { fov_deg: 200, range_max: 3, blind_sectors: [[30, 60]], inverted: false };
  assert.equal(rayCounts(s, d(0), 1), true);
  assert.equal(rayCounts(s, d(99), 1), true);
  assert.equal(rayCounts(s, d(101), 1), false);          // outside the 200 deg it sees
  assert.equal(rayCounts(s, d(-101), 1), false);
  assert.equal(rayCounts(s, d(45), 1), false);           // blind sector
  assert.equal(rayCounts(s, d(-45), 1), true);
  assert.equal(rayCounts(s, d(0), 3.5), false);          // past range_max
  assert.equal(rayCounts({ ...s, inverted: true }, d(-45), 1), false);   // mounted upside down: mirrored
  assert.equal(rayCounts({ ...s, blind_sectors: [[170, -170]], fov_deg: 360 }, d(180), 1), false);   // crossing 180
});

test('lidar points inside the safety circle are split out (they go red)', async () => {
  const { splitScan } = await import('../www/sensormath.js');
  const pose = { x: 1, y: 2, th: 0 };
  const scan = [[1.2, 2], [2, 2], [1, 2.29], [1, 2.31]];
  const { inside, outside } = splitScan(scan, pose, 0.3);
  assert.deepEqual(inside, [[1.2, 2], [1, 2.29]]);
  assert.deepEqual(outside, [[2, 2], [1, 2.31]]);
  assert.deepEqual(splitScan(scan, pose, 0), { inside: [], outside: scan });
  assert.deepEqual(splitScan(scan, null, 0.3), { inside: [], outside: scan });
});

import { visibleArcs } from '../www/sensormath.js';
const round = (arcs) => arcs.map(({ start, width }) => [Math.round(start), Math.round(width)]);
test('visibleArcs: a plain lidar sees its field of view round where it points', () => {
  assert.deepEqual(round(visibleArcs({ yaw_deg: 5, fov_deg: 168 })), [[-79, 168]]);
});
test('visibleArcs: 360 minus a blind sector, turned by the yaw (this droid, 2026-12-19)', () => {
  // lidar 0 deg points 93 right; R2 hides -167..-7 of its own view = 100..260 of the droid's
  assert.deepEqual(round(visibleArcs({ yaw_deg: -93, fov_deg: 360, blind_sectors: [[-167, -7]] })), [[-100, 200]]);
});
test('visibleArcs: upside down mirrors the blind sector first', () => {
  assert.deepEqual(round(visibleArcs({ yaw_deg: -93, fov_deg: 360, inverted: true, blind_sectors: [[7, 167]] })), [[-100, 200]]);
});
test('visibleArcs: a blind sector in the middle splits the view in two', () => {
  assert.deepEqual(round(visibleArcs({ yaw_deg: 0, fov_deg: 200, blind_sectors: [[-10, 10]] })), [[-100, 90], [10, 90]]);
});
test('visibleArcs: everything hidden leaves nothing', () => {
  assert.deepEqual(visibleArcs({ yaw_deg: 0, fov_deg: 90, blind_sectors: [[-60, 60]] }), []);
});

test('a lidar under R2 covers what it sees and nothing behind its blind sector (this droid, 2026-12-19)', () => {
  // hanging upside down at the front, its 0 deg 93 deg left; R2 hides 12..162 of its mirrored view
  const l = lidar({ x: 0.17, z: 0.24, yaw_deg: 93, fov_deg: 360, inverted: true, blind_sectors: [[-167, -7]] });
  assert.notEqual(sees(l, 0.8, 0), null);        // ahead
  assert.notEqual(sees(l, 0.4, 0.5), null);      // ahead left
  assert.notEqual(sees(l, 0.4, -0.5), null);     // ahead right
  assert.equal(sees(l, -0.6, 0), null);          // behind
  assert.equal(sees(l, -0.4, 0.4), null);        // behind left
  const c = coverage([l]);
  assert.ok(c.gaps.every(([x]) => x < 0.17 + 0.05), 'no gaps ahead of the lidar');
});

import { applyAutoAlign } from '../www/sensormath.js';
test('applyAutoAlign takes yaw, fov and blind sectors, keeps the rest', () => {
  const s = { type: 'rplidar_c1', x: 0.17, yaw_deg: -93, fov_deg: 200, inverted: true, blind_sectors: [], colour: '#a371f7' };
  const p = { ok: true, yaw_deg: 93, fov_deg: 360, blind_sectors: [[-167, -7]] };
  assert.deepEqual(applyAutoAlign(s, p), { ...s, yaw_deg: 93, fov_deg: 360, blind_sectors: [[-167, -7]] });
  assert.deepEqual(s.blind_sectors, []);                         // not mutated
});
test('applyAutoAlign twice: the second proposal wins', () => {
  const a = applyAutoAlign({ yaw_deg: 0 }, { yaw_deg: 10, fov_deg: 360, blind_sectors: [[1, 2]] });
  assert.equal(applyAutoAlign(a, { yaw_deg: 20, fov_deg: 360, blind_sectors: [[3, 4]] }).yaw_deg, 20);
});

import { adjustBlocked } from '../www/sensormath.js';
test('Adjust waits for Save: the Pi measures with the saved settings (upside down mirrors the scan)', () => {
  assert.match(adjustBlocked(true), /Save/);
  assert.equal(adjustBlocked(false), null);
});

import { proposalText } from '../www/sensormath.js';
test('proposalText says what Adjust found and what to do next', () => {
  assert.equal(proposalText({ yaw_deg: 92, blind_sectors: [[-167, -8]] }),
    'Proposal: points to 92°, blind -167° to -8°. Check it on the map and press Save.');
});

import { inUseSensors } from '../www/sensormath.js';
test('Navigation shows only the sensors in use: the ignored ones (enabled: false) are left out', () => {
  const all = { lidar: { type: 'rplidar_c1' }, tof_left: { type: 'vl53l0x', enabled: false }, sonar_front: { type: 'hcsr04', enabled: true } };
  assert.deepEqual(Object.keys(inUseSensors(all)), ['lidar', 'sonar_front']);
  assert.deepEqual(inUseSensors(undefined), {});
});

import { circleStop, stopText } from '../www/sensormath.js';

test('circleStop: where the safety circle falls along the beam, as nav_core.to_circle', () => {
  near(circleStop({ x: 0.23, y: 0, yaw_deg: 0 }, 0.55), 0.32, 0.005);        // tof_front
  near(circleStop({ x: 0.215, y: 0.11, yaw_deg: 15 }, 0.55), 0.3115, 0.005); // sonar_front_left
  near(circleStop({ x: 0.3, y: 0, yaw_deg: 0 }, 0.2), 0);                     // already outside, looking away: never crosses it
});

test('stopText: the margin that really counts', () => {
  assert.equal(stopText(0, 0.32, 0.55), 'at the circle, 32 cm');
  assert.equal(stopText(0.05, 0.32, 0.55), 'at the circle, 32 cm (its own 5 cm is less)');
  assert.equal(stopText(0.35, 0.3115, 0.55), '35 cm (the circle is at 31 cm)');
  assert.equal(stopText(0.25, 0, 0.55), '25 cm (its beam does not cross the circle)');
  assert.equal(stopText(0, 0, 0.55), 'never (its beam does not cross the circle)');
  assert.equal(stopText(0.3, 0.32, 0), '30 cm');                              // circle unknown: old text
  assert.equal(stopText(0, 0.32, 0), 'never');
});

// ---------- the floor rule: the same numbers as r2_sensors/floor.py ----------
import { readFileSync, readdirSync } from 'node:fs';
import { calibrated, computedFloor, driftText, floorLimits, floorProblem, floorText, isFloor } from '../www/sensormath.js';

const CASES = JSON.parse(readFileSync(new URL('../../r2_sensors/test/floor_cases.json', import.meta.url), 'utf8'));
const S40 = { z: 0.26, pitch_deg: 40, mode: 'floor', step_cm: 3, obstacle_cm: 3 };

test('the shared floor cases give the same limits and problems as Python', () => {
  assert.ok(CASES.length > 10);
  for (const c of CASES) {
    const [lo, hi] = floorLimits(c.sensor);
    near(lo, c.low, 2e-6); near(hi, c.high, 2e-6);
    assert.equal(floorProblem(c.sensor, c.reading), c.problem, JSON.stringify(c));
  }
});

test('the mode says what a floor sensor is; without one, the angle', () => {
  assert.equal(isFloor({ pitch_deg: 20, mode: 'floor' }), true);
  assert.equal(isFloor({ pitch_deg: 40, mode: 'free' }), false);
  assert.equal(isFloor({ pitch_deg: 40 }), true);
  assert.equal(isFloor({ pitch_deg: 30 }), false);
  assert.equal(isFloor({}), false);
});

test('only sensormath.js knows the 30 degree rule', () => {
  const www = new URL('../www/', import.meta.url);
  for (const f of readdirSync(www).filter((n) => n.endsWith('.js') && n !== 'sensormath.js')) {
    assert.doesNotMatch(readFileSync(new URL(f, www), 'utf8'), /pitch_deg[^;\n]{0,10}[<>]=? ?30\b/, f);
  }
});

test('a floor sensor in 20 degrees mode floor counts as one everywhere here', () => {
  const s = tof({ pitch_deg: 20, mode: 'floor' });
  assert.equal(defaultName(s, new Set()), 'tof_floor');
  assert.equal(sensorHits({ a: s }, { a: 0.4 }).length, 0);
});

test('floorText: the calibration, or what is missing', () => {
  assert.match(floorText(S40), /^not calibrated.* 40\.4? ?cm|^not calibrated.*40 cm/);
  const cal = { ...S40, floor_normal: 0.41, floor_at: { z: 0.26, pitch_deg: 40 } };
  assert.equal(calibrated(cal), true);
  assert.match(floorText(cal), /^calibrated: 41 cm/);
  const moved = { ...cal, pitch_deg: 45 };
  assert.match(floorText(moved), /^calibrated at another angle: calibrate again/);
  near(floorLimits(moved)[0], computedFloor(moved) - 0.03 / Math.sin(45 * Math.PI / 180), 1e-9);
});

test('driftText: only after 5 s outside its limits with the feet still', () => {
  const st = {};
  assert.equal(driftText(st, S40, 0.6, true, 0), '');
  assert.equal(driftText(st, S40, 0.6, true, 4900), '');
  assert.match(driftText(st, S40, 0.6, true, 5100), /60 cm.*calibrate/);
  assert.equal(driftText(st, S40, 0.41, true, 5200), '');           // back to normal
  assert.equal(driftText(st, S40, 0.6, true, 5300), '');
  assert.equal(driftText(st, S40, 0.6, false, 11000), '');          // moving: says nothing, starts again
  assert.equal(driftText(st, S40, undefined, true, 12000), '');     // not reporting is not drift
  assert.equal(driftText(st, S40, Infinity, true, 13000), '');
  assert.match(driftText(st, S40, Infinity, true, 18100), /no floor/);
});

test('Setup -> Sensors: mode, calibration, margins and the check of a free sensor', () => {
  const s = readFileSync(new URL('../www/sensors.js', import.meta.url), 'utf8');
  for (const t of ["'api/sensors/calibrate'", "'api/sensors/check'", 'Calibrate floor', 'step_cm', 'obstacle_cm', 'floorText', 'driftText']) {
    assert.ok(s.includes(t), t);
  }
});

import { impliedField, modeAfterTilt } from '../www/sensormath.js';

test('what sensors.yaml gets: the calibration as a map, and no line that says the default', () => {
  assert.equal(lidarYamlValue({ z: 0.26, pitch_deg: 40 }), '{z: 0.26, pitch_deg: 40}');
  assert.equal(lidarYamlValue([[1, 2]]), '[[1, 2]]');
  assert.equal(impliedField({ pitch_deg: 40, mode: 'floor' }, 'mode'), true);
  assert.equal(impliedField({ pitch_deg: 20, mode: 'floor' }, 'mode'), false);
  assert.equal(impliedField({ pitch_deg: 40, mode: 'floor', step_cm: 3 }, 'step_cm'), true);
  assert.equal(impliedField({ pitch_deg: 40, mode: 'floor', step_cm: 4 }, 'step_cm'), false);
  assert.equal(impliedField({ pitch_deg: 0, mode: 'free', step_cm: 4 }, 'step_cm'), true);
  assert.equal(impliedField({ pitch_deg: 0 }, 'z'), false);
});

test('tilting a sensor past 30 degrees makes it a floor sensor, and back; a chosen mode stays otherwise', () => {
  assert.equal(modeAfterTilt({ pitch_deg: 35, mode: 'free' }, 25), 'floor');
  assert.equal(modeAfterTilt({ pitch_deg: 25, mode: 'floor' }, 35), 'free');
  assert.equal(modeAfterTilt({ pitch_deg: 22, mode: 'floor' }, 20), 'floor');
  assert.equal(modeAfterTilt({ pitch_deg: 8, mode: 'floor' }, 12), 'free');     // under 10 it cannot be one
  assert.equal(modeAfterTilt({ pitch_deg: 50, mode: 'free' }, 45), 'free');
});
