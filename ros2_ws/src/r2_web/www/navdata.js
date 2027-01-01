// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// What the navigator shows, shared by Live (what R2 sees) and Setup -> Motion and Advanced -> Simulator:
// R2's pose, the lidar, /nav/state, Patrol/Free roam's and Come here's state, slam_toolbox's map and
// map_nav, the simulated room. start() follows the topics, stop() lets them all go (a tab out of sight
// costs the Pi nothing). Every message calls the page's listeners (onNav); the frame to draw comes from
// frameState(). (It was the top of navpage.js, 2026-12-20.)
import { getJson } from './api.js';
import { scope } from './rosbridge.js';
import { formatCm } from './units.js';
import { inUseSensors, nearestPoint, sensorHits } from './sensormath.js';
import { STALE_S, piClock, stampOf } from './piclock.js';
import { gridToImageData, mapOdomTf, mapStateNow, matchOdom } from './maplogic.js';

export const P = {
  // until /odom arrives (it needs the Mega or the simulator) the droid stands at the origin,
  // so the lidar and the sensors still show with R2 on the bench
  sensors: {}, nav: {}, navDefaults: {}, navSaved: false, navError: '', world: null, simSensors: null,
  pose: { x: 0, y: 0, th: 0 }, prevPose: null, poseAt: 0, seenV: null,
  scan: [], state: {}, wander: null, wanderAt: 0, come: null, comeAt: 0, follow: null, followAt: 0, trail: [], stateTimes: [],
  // the map: map_nav's state, the map image, map -> odom, R2's last odom poses, the route (map)
  mapNav: null, mapNavAt: 0, mapKey: '', map: null, mapTf: null, odomSeen: [], route: [], routeAt: 0,
};

const listeners = [];
/** fn(kind) on every message: 'odom', 'scan', 'state', 'world', 'sensors', 'mapnav', 'map', 'wander', 'come', 'files'. */
export function onNav(fn) { listeners.push(fn); }
const tell = (kind) => { for (const fn of listeners) fn(kind); };

/** sensors.yaml and nav.yaml from the web server (no answer = restarting: keep what we had). */
export async function loadFiles() {
  const sens = (await getJson('api/sensors')).data;
  if (sens) P.sensors = sens.sensors || {};
  const api = (await getJson('api/nav')).data;
  if (api) {
    P.nav = api.nav || {};
    P.navDefaults = api.defaults || {};
    P.navSaved = api.saved;
    P.navError = api.error;
  }
  tell('files');
}

const yawOf = (q) => Math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z));
const json = (m) => { try { return JSON.parse(m.data); } catch { return null; } };   // a frame that is not JSON is not ours

const bus = scope('nav');
let users = 0;

/** Follow the navigator's topics (each user calls start once and stop once). map: also slam_toolbox's map. */
export function start() {
  if (users++) return;
  bus.subscribe('/odom', 'nav_msgs/msg/Odometry', (m) => {
    const p = m.pose.pose;
    P.prevPose = interpolatedPose() || { x: p.position.x, y: p.position.y, th: yawOf(p.orientation) };
    P.pose = { x: p.position.x, y: p.position.y, th: yawOf(p.orientation) };
    P.poseAt = performance.now();
    P.seenV = m.twist && m.twist.twist ? m.twist.twist.linear.x : null;
    P.odomSeen = [...P.odomSeen.slice(-19), { t: stampOf(m), ...P.pose }];   // the last 2 s, for map -> odom
    const t = P.trail[P.trail.length - 1];
    if (!t || Math.hypot(t[0] - P.pose.x, t[1] - P.pose.y) > 0.05) { P.trail.push([P.pose.x, P.pose.y]); if (P.trail.length > 400) P.trail.shift(); }
    tell('odom');
  }, 100);
  bus.subscribe('/scan', 'sensor_msgs/msg/LaserScan', (m) => {
    const lidar = Object.values(P.sensors).find((s) => s.type === 'rplidar_c1');
    if (!lidar || !P.pose) return;
    P.scanStamp = stampOf(m);
    P.scanLate = piClock.late(P.scanStamp);
    if (P.scanLate) return;               // came late: keep it out of the picture
    const { x, y, th } = P.pose, pts = [], base = [];
    let nearest = Infinity;
    for (let i = 0; i < m.ranges.length; i++) {
      const r = m.ranges[i];
      if (r == null || !Number.isFinite(r) || r < m.range_min || r > m.range_max) continue;
      nearest = Math.min(nearest, r);
      const a = m.angle_min + i * m.angle_increment + lidar.yaw_deg * Math.PI / 180;
      const lx = lidar.x + r * Math.cos(a), ly = lidar.y + r * Math.sin(a);
      base.push([lx, ly]);
      pts.push([x + lx * Math.cos(th) - ly * Math.sin(th), y + lx * Math.sin(th) + ly * Math.cos(th)]);
    }
    P.scan = pts;
    P.near = nearestPoint(base);
    P.lidarNearest = nearest;
    P.scanAt = performance.now();
    tell('scan');
  }, 200);
  // Patrol and Free roam's head (the wander node): its state, and Patrol's start and radius
  bus.subscribe('/wander/state', 'std_msgs/msg/String', (m) => {
    const w = json(m);
    if (w) { P.wander = w; P.wanderAt = performance.now(); tell('wander'); }
  });
  // Explore (the explore node): what it is doing, only while the mode is on
  bus.subscribe('/explore/state', 'std_msgs/msg/String', (m) => {
    const e = json(m);
    if (e) { P.explore = e; P.exploreAt = performance.now(); tell('explore'); }
  });
  // Come here (the follow node): what it is doing, only while it publishes
  bus.subscribe('/come/state', 'std_msgs/msg/String', (m) => {
    const c = json(m);
    if (c) { P.come = c; P.comeAt = performance.now(); tell('come'); }
  });
  // Follow a colour (the follow node): only who stopped it, only while it publishes
  bus.subscribe('/follow/state', 'std_msgs/msg/String', (m) => {
    const f = json(m);
    if (f) { P.follow = f; P.followAt = performance.now(); }
  });
  // slam_toolbox's map, at most every 5 s: made into an image once per message, drawn from it every frame
  bus.subscribe('/map', 'nav_msgs/msg/OccupancyGrid', (m) => {
    const img = gridToImageData(m.info, m.data);
    if (!img.width || !img.height) return;
    const c = document.createElement('canvas');
    c.width = img.width; c.height = img.height;
    c.getContext('2d').putImageData(new ImageData(img.rgba, img.width, img.height), 0, 0);
    P.map = { canvas: c, info: m.info, data: m.data, at: performance.now() };
    tell('map');
  }, 5000);
  // map_nav: localized or not, R2 on the map, the route and the plan's state
  bus.subscribe('/map_nav/state', 'std_msgs/msg/String', (m) => {
    const st = json(m);
    if (!st) return;
    const key = `${st.slam} ${st.map}`;               // another map: the drawing of the old one goes
    if (P.mapKey && P.mapKey !== key && P.map && P.map.at <= P.mapNavAt + 500) P.map = null;
    P.mapKey = key;
    P.mapNavAt = performance.now();
    P.mapNav = st;
    // map -> odom from R2 in both frames: the /odom closest in time to the one map_nav used
    const odom = Array.isArray(st.pose_map) ? matchOdom(P.odomSeen, st.stamp) : null;
    P.mapTf = odom ? mapOdomTf(st.pose_map, odom) : null;
    // map_nav's copy of the route wins (another browser may have changed it), but not over a click just made
    if (Array.isArray(st.route) && performance.now() - P.routeAt > 1500 && JSON.stringify(st.route) !== JSON.stringify(P.route)) {
      P.route = st.route;
    }
    tell('mapnav');
  }, 200);
  // the locate node, on a saved map: where it thinks R2 is, until a person says yes
  bus.subscribe('/locate/state', 'std_msgs/msg/String', (m) => {
    const l = json(m);
    if (!l) return;
    P.locate = l;
    const t = l.tf, was = P.locateTf;                // the same object while it is the same place (drawkeys.js)
    P.locateTf = !Array.isArray(t) ? null : was && was.x === t[0] && was.y === t[1] && was.th === t[2] ? was : { x: t[0], y: t[1], th: t[2] };
    tell('mapnav');
  }, 200);
  bus.subscribe('/nav/state', 'std_msgs/msg/String', (m) => {
    const st = json(m);
    if (!st) return;
    P.prevState = P.state;
    P.state = st;
    P.stateDelay = piClock.age(P.state.stamp);   // how long it took to get here (null: cannot tell)
    P.stateAt = performance.now();
    const now = performance.now();
    P.stateTimes = [...P.stateTimes.filter((t) => now - t < 2000), now];
    tell('state');
  }, 100);
  bus.subscribe('/sim/world', 'std_msgs/msg/String', (m) => {
    const w = json(m);
    if (w) { P.world = w; tell('world'); }
  });
  bus.subscribe('/sim/sensors', 'std_msgs/msg/String', (m) => { const s = json(m); if (s) { P.simSensors = s; tell('sensors'); } });
}

/** The last user gone: every topic let go. */
export function stop() {
  if (!users || --users) return;
  bus.unsubscribeAll();
}

// Telemetry is only valid while it is current: each message checked by its Pi stamp (piclock.js); one
// that took over 0.5 s is not current, and none for a second is not current either.
export const fresh = (at) => !!at && performance.now() - at < 1000;
export const scanCurrent = () => fresh(P.scanAt) && !P.scanLate;
export const stateCurrent = () => fresh(P.stateAt) && P.stateDelay != null && P.stateDelay <= STALE_S;
export const wanderNow = () => (P.wander && performance.now() - P.wanderAt < 1000 ? P.wander : null);
export const exploreNow = () => (P.explore && performance.now() - P.exploreAt < 2500 ? P.explore : null);   // sent at 2 Hz
export const comeNow = () => (P.come && performance.now() - P.comeAt < 1000 ? P.come : null);
/** The sensor that holds R2 now ({ sensor, why, reading, limits }), whatever mode drives, or null. */
export const stoppedByNow = () => (stateCurrent() && P.state.stopped_by)
  || (fresh(P.followAt) && P.follow.stopped_by) || (comeNow() && comeNow().stopped_by) || null;
// current by its own Pi stamp: a late map_nav state is no state (not localized, transform not used)
export const mapNavNow = () => mapStateNow(P.mapNav);
export const mapTfNow = () => (mapNavNow() ? P.mapTf : null);
export const locateNow = () => mapStateNow(P.locate);
/** map -> odom as drawn: the place on offer while there is one, so the walls are seen round R2 there. */
export const mapTfShown = () => (locateNow() && P.locateTf ? P.locateTf : mapTfNow());
const lidarNear = () => (scanCurrent() ? P.near : null);
/** The nearest thing the lidar or any distance sensor sees, from R2's centre (or null). */
export const nearNow = () => {
  const ln = lidarNear();
  return nearestPoint([...(ln ? [[ln.x, ln.y]] : []), ...(stateCurrent() ? sensorHits(inUseSensors(P.sensors), P.state.filtered) : [])]);
};
export const freeNow = () => (nearNow() ? nearNow().r : null);

/** R2 sliding between the 10 Hz poses, for drawing at the screen's rate. */
export function interpolatedPose() {
  if (!P.pose) return null;
  if (!P.prevPose) return P.pose;
  const k = Math.min(1, (performance.now() - P.poseAt) / 100);
  const dth = Math.atan2(Math.sin(P.pose.th - P.prevPose.th), Math.cos(P.pose.th - P.prevPose.th));
  return { x: P.prevPose.x + (P.pose.x - P.prevPose.x) * k, y: P.prevPose.y + (P.pose.y - P.prevPose.y) * k, th: P.prevPose.th + dth * k };
}

const MAP_GONE_MS = 5000;        // map_nav silent this long: no map runs, its drawing goes
/** What navmap.js and navview3d.js draw. view: { showRays, showTrail, showMap, selected }. */
export function frameState(view = {}) {
  const mapOn = view.showMap !== false;
  return {
    world: P.world, pose: interpolatedPose(), scan: scanCurrent() ? P.scan : [], free: freeNow(), near: nearNow(), sensors: inUseSensors(P.sensors),
    readings: stateCurrent() ? P.state.filtered || {} : {},
    stoppedBy: stoppedByNow()?.sensor ?? null, stops: P.state.stops || {}, radius: P.nav.safety_radius, goal: P.state.goal, heading: P.state.heading, wander: wanderNow(),
    state: P.state.state, v: P.state.v, selected: view.selected ?? null, trail: P.trail,
    map: mapOn && performance.now() - P.mapNavAt < MAP_GONE_MS ? P.map : null, mapTf: mapOn ? mapTfShown() : null, route: mapOn ? P.route : [], routeI: mapOn && mapNavNow() ? mapNavNow().route_i : null,
    showRays: view.showRays !== false, showTrail: view.showTrail !== false,
  };
}

/** R2's pose in words, for a card's title. */
export const poseText = () => `x ${formatCm(P.pose.x)} · y ${formatCm(P.pose.y)} · ${Math.round(P.pose.th * 180 / Math.PI)}°`;
