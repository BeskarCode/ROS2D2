// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { goalRefusal, locateView, ROUTE_MAX, gridToImageData, mapActions, mapName, onKnownMap, mapOdomTf, mapStateNow, mapToCanvas, mapToOdom, matchOdom, odomToMap, routeCommand, saveEnd,
  statusLine, tierLine } from '../www/maplogic.js';
import { createPiClock } from '../www/piclock.js';

const near = (a, b, eps = 1e-9) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) < eps, `${a} vs ${b}`));

test('gridToImageData colours free, occupied and unknown', () => {
  const img = gridToImageData({ width: 3, height: 1 }, [0, 100, -1]);
  assert.ok(img.rgba[3] > 0 && img.rgba[7] > 0 && img.rgba[11] === 0);
  assert.ok(img.rgba[0] > img.rgba[4]);
});
test('gridToImageData: the size, and a short data array leaves the rest unknown', () => {
  const img = gridToImageData({ width: 2, height: 2 }, [0]);
  assert.equal(img.width, 2); assert.equal(img.height, 2); assert.equal(img.rgba.length, 16);
  assert.equal(img.rgba[7], 0); assert.equal(img.rgba[15], 0);
});
test('routeCommand rounds to cm', () => assert.equal(routeCommand([[1.234, -0.005]]), '[[1.23,-0.01]]'));
test('routeCommand: an empty route clears it', () => assert.equal(routeCommand([]), '[]'));
test('cannot save or route while localizing is not ok', () => {
  assert.deepEqual(mapActions({ loc: 'lost' }, { slam: 'localize' }), { canMap: true, canSave: false, canLocalize: true, canRoute: false });
});
test('mapping can always save: loc only gates goals and the route', () => {
  assert.deepEqual(mapActions({ loc: 'lost' }, { slam: 'mapping' }), { canMap: false, canSave: true, canLocalize: true, canRoute: false });
});
test('saveEnd: a save is done when the count goes up, not when the old note is still there', () => {
  const asked = { name: 'casa', n: 1 };
  assert.equal(saveEnd({ saved: 1, why: 'map saved as casa' }, asked), '');
  assert.equal(saveEnd({ saved: 2, why: 'map saved as casa' }, asked), 'saved');
  assert.equal(saveEnd({ saved: 1, why: 'map not saved: slam is off' }, asked), 'failed');
  assert.equal(saveEnd({ saved: 1, why: 'map saved as casa, not all of what goes with it: x' }, asked), 'failed');
  assert.equal(saveEnd(null, asked), '');
  assert.equal(saveEnd({ saved: 2 }, null), '');
});
test('mapActions: mapping and localized; slam off; nothing known yet', () => {
  assert.deepEqual(mapActions({ loc: 'ok' }, { slam: 'mapping' }), { canMap: false, canSave: true, canLocalize: true, canRoute: true });
  assert.deepEqual(mapActions({ loc: 'ok' }, { slam: 'off' }), { canMap: true, canSave: false, canLocalize: true, canRoute: false });
  assert.deepEqual(mapActions(null, null), { canMap: false, canSave: false, canLocalize: false, canRoute: false });
});
test('status line in cm', () => {
  assert.equal(statusLine({ state: 'following', route: [[0, 0], [1, 1], [2, 2], [3, 3]], route_i: 1, remaining: 1.2 }),
    'following · point 2 of 4 · 120 cm to go');
  assert.equal(statusLine({ state: 'no path', why: 'goal inside a wall' }), 'no path: goal inside a wall');
});
test('status line with nothing yet', () => assert.equal(statusLine(null), 'map: no data'));
test('status line: no "0 cm to go" when there is nothing to follow', () => {
  assert.equal(statusLine({ state: 'off', why: 'autonomous mode is off', remaining: 0, route: [], route_i: null }), 'off: autonomous mode is off');
});
test('tier line: the Pi 4 says why there is no Nav2', () => {
  assert.equal(tierLine({ tier: 'light' }, { profile: 'pi4', caps: { nav2: false } }), 'Planner: built-in A* · Nav2: needs Raspberry Pi 5');
  assert.equal(tierLine({ tier: 'nav2' }, { profile: 'sim', caps: { nav2: true } }), 'Planner: Nav2');
  assert.equal(tierLine({ tier: 'light' }, { profile: 'pi5_8gb', caps: { nav2: true } }), 'Planner: built-in A*');
});
test('map -> odom from the pose in both frames, and back', () => {
  // R2 at (1, 0) facing +y in the map, at the origin facing +x in odom: odom is the map turned 90 deg, moved 1 m
  const tf = mapOdomTf([1, 0, Math.PI / 2], { x: 0, y: 0, th: 0 });
  near(odomToMap(tf, 0, 0), [1, 0]);
  near(odomToMap(tf, 1, 0), [1, 1]);
  near(mapToOdom(tf, 1, 1), [1, 0]);
  near(mapToOdom(tf, ...odomToMap(tf, 0.3, -2)), [0.3, -2]);
  const t2 = mapOdomTf([2, 3, 0.5], { x: -1, y: 0.4, th: 0.2 });
  near(odomToMap(t2, -1, 0.4), [2, 3]);
});
test('mapToCanvas: a cell of the grid on the canvas, through the map -> odom transform', () => {
  const info = { resolution: 0.05, width: 10, height: 10, origin: { position: { x: -1, y: -1 }, orientation: { x: 0, y: 0, z: 0, w: 1 } } };
  const view = { x0: -2, y1: 2, scale: 100, tf: null };
  near(mapToCanvas(info, 0, 0, view), [100, 300]);           // (-1, -1) m
  near(mapToCanvas(info, 20, 20, view), [200, 200]);         // (0, 0) m
  near(mapToCanvas(info, 20, 20, { ...view, tf: { x: 0.5, y: 0, th: 0 } }), [150, 200]);   // the map is 0.5 m ahead of odom
});
test('a route holds at most 50 points', () => assert.equal(ROUTE_MAX, 50));
test('the map panel talks through rosbridge.js only', () => {
  const src = ['navdata.js', 'tab_motion.js', 'navmap.js', 'maplogic.js'].map((f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8')).join('\n');
  assert.doesNotMatch(src, /new WebSocket|:9090/);
});
test('Live and Setup -> Motion: /map every 5 s, map goals, the route and the slam switch behind its confirmation', () => {
  const src = ['navdata.js', 'tab_motion.js'].map((f) => readFileSync(new URL(`../www/${f}`, import.meta.url), 'utf8')).join('\n');
  assert.match(src, /subscribe\('\/map', 'nav_msgs\/msg\/OccupancyGrid', \(m\) => \{[\s\S]*?\n  \}, 5000\);/);
  assert.match(src, /frame_id: frame/);
  assert.match(src, /publish\('\/nav\/route', 'std_msgs\/msg\/String'/);
  assert.match(src, /publish\('\/map_nav\/cmd', 'std_msgs\/msg\/String'/);
  assert.match(src, /confirmDialog\(CONFIRM\.slam\)/);
  assert.match(src, /postJson\('api\/system\/slam'/);
});
test('tier line before the hardware is known says so, never hides it', () => {
  assert.equal(tierLine({ tier: 'light' }, null), 'Planner: built-in A* · Nav2: checking the hardware…');
  assert.equal(tierLine(null, { profile: null, caps: {} }), 'Planner: built-in A* · Nav2: checking the hardware…');
});
test('map_nav state counts only while current by its Pi stamp (piclock rule)', () => {
  const clock = createPiClock();
  clock.add(0, 0, 100);                       // the Pi said 100 s at browser 0 ms: offset +100 s
  const st = { loc: 'ok', stamp: 100.2 };
  assert.equal(mapStateNow(st, clock, 400), st);           // 0.2 s old
  assert.equal(mapStateNow(st, clock, 1000), null);        // 0.8 s old: stale, whenever it arrived
  assert.equal(mapStateNow({ loc: 'ok' }, clock, 400), null);            // no stamp: not current
  assert.equal(mapStateNow(st, createPiClock(), 400), null);             // the Pi's clock unknown yet
  assert.equal(mapStateNow(null, clock, 400), null);
});
test('a stale or missing state is not localized: no map goal, no route point', () => {
  const clock = createPiClock();
  clock.add(0, 0, 100);
  const st = mapStateNow({ loc: 'ok', stamp: 99 }, clock, 400);
  assert.equal(mapActions(st, { slam: 'localize' }).canRoute, false);
});
test('matchOdom: the /odom sample closest to the stamp, none further than 0.5 s', () => {
  const s = [{ t: 10.0, x: 0 }, { t: 10.1, x: 1 }, { t: 10.2, x: 2 }];
  assert.equal(matchOdom(s, 10.12).x, 1);
  assert.equal(matchOdom(s, 10.65).x, 2);
  assert.equal(matchOdom(s, 10.8), null);                  // /odom stopped
  assert.equal(matchOdom([{ t: null, x: 0 }], 10), null);  // undated
  assert.equal(matchOdom([], 10), null);
  assert.equal(matchOdom(s, undefined), null);
});

test('locateView: under 60 % it offers nothing, and yes is only for an offer', () => {
  const not = locateView({ state: 'not found', percent: 41, why: 'cannot find where R2 is: another place on the map looks the same' });
  assert.match(not.text, /^Cannot find where R2 is: .* \(41 %, not enough\)\. Press Place R2/);
  assert.deepEqual([not.tone, not.offer, not.buttons.yes, not.buttons.place, not.buttons.turn, not.buttons.find], ['bad', false, false, true, true, true]);
  const found = locateView({ state: 'offer', percent: 87, hand: false });
  assert.match(found.text, /^87 %: /);
  assert.ok(found.buttons.yes && found.buttons.no && found.buttons.place);
  assert.match(locateView({ state: 'offer', hand: true, fitted: false }).text, /does not match the walls/);
  assert.match(locateView({ state: 'turning', turned: 120 }).text, /120° of 360°/);
  for (const state of ['waiting', 'searching', 'turning', 'confirming', 'placed', 'not found']) assert.equal(locateView({ state }).buttons.yes, false, state);
  assert.equal(locateView(null).buttons.yes, false);
});

test('goalRefusal: on a saved map no goal until R2 is placed and localized', () => {
  const on = { slam: 'localize' }, ok = { loc: 'ok', placed: true };
  assert.equal(goalRefusal(ok, on, { state: 'placed' }), '');
  assert.notEqual(goalRefusal(ok, on, { state: 'offer' }), '');
  assert.notEqual(goalRefusal({ loc: 'ok', placed: false }, on, null), '');
  assert.notEqual(goalRefusal({ loc: 'lost', placed: true }, on, null), '');
  assert.notEqual(goalRefusal(null, on, null), '');
  assert.equal(goalRefusal(null, { slam: 'off' }, null), '');
  assert.equal(goalRefusal({ loc: 'unknown' }, { slam: 'mapping' }, null), '');
});

test('mapName: whatever is typed becomes a name the Pi takes', () => {
  assert.equal(mapName('Salón de Muñoz 2!'), 'salon-de-munoz-2');
  assert.equal(mapName('-_ Casa/../x'), 'casax');
  assert.equal(mapName('ÑÑ'), 'nn');
  assert.equal(mapName('mapa_3-b'), 'mapa_3-b');
  const py = readFileSync(new URL('../../r2_nav/r2_nav/slam_plan.py', import.meta.url), 'utf8');
  const rule = new RegExp(`^${py.match(/_NAME = re\.compile\(r"([^"]+)"\)/)[1]}$`);
  for (const t of ['Salón', ' - Z', 'É', 'x'.repeat(50), 'a b  c', '9 _']) assert.match(mapName(t), rule, t);
});

test('onKnownMap: a route point off the map or never seen is not one', () => {
  const map = { info: { width: 3, height: 2, resolution: 1, origin: { position: { x: -1, y: -1 } } }, data: [0, 100, -1, 0, 0, 0] };
  assert.equal(onKnownMap(map, -0.5, -0.5), true);
  assert.equal(onKnownMap(map, 1.5, -0.5), false);        // -1: never seen
  assert.equal(onKnownMap(map, 15, 7), false);
  assert.equal(onKnownMap(map, -1.5, 0), false);
  assert.equal(onKnownMap(null, 15, 7), true);
});
