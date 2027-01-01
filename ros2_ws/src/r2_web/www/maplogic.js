// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The Map panel of the Navigation page, without the DOM (node --test): slam_toolbox's map as an
// image, where a cell of it falls on the canvas, the route for /nav/route, which buttons work now
// (from map_nav's /map_nav/state and api/system/slam) and the panel's two lines of text.
// The Navigation canvas is drawn in odom; the map and the route are in map. map_nav sends R2's pose
// in map (pose_map) and /odom gives it in odom: the two together give the map -> odom transform.
import { formatCm } from './units.js';
import { gate } from './hardware.js';
import { piClock } from './piclock.js';

export const ROUTE_MAX = 50;          // map_nav's route_core.MAX_ROUTE: a longer route is refused
const SLAMS = ['off', 'mapping', 'localize'];

/** OccupancyGrid info + data -> an RGBA image, one pixel per cell, row 0 = the grid's first row
 *  (y up: the canvas transform flips it). Free is light, occupied dark, unknown transparent. */
export function gridToImageData(info, data) {
  const width = Math.max(0, info.width | 0), height = Math.max(0, info.height | 0);
  const rgba = new Uint8ClampedArray(width * height * 4);
  for (let i = 0; i < width * height; i++) {
    const v = data[i];
    if (v == null || v < 0) continue;                    // unknown: stays transparent
    const occ = Math.min(v, 100) / 100;
    const shade = Math.round(205 - 195 * occ);           // free 205 (light), occupied 10 (dark)
    rgba[i * 4] = shade; rgba[i * 4 + 1] = shade; rgba[i * 4 + 2] = Math.min(255, shade + 10);
    rgba[i * 4 + 3] = Math.round(70 + 185 * occ);        // the free floor faint, a wall solid
  }
  return { width, height, rgba };
}

const yawOf = (q) => (q ? Math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)) : 0);

export const ODOM_GAP_S = 0.5;        // s: an /odom further than this from the state's stamp is no match

/** /map_nav/state while it is current by its own Pi stamp (piclock.js: unknown or older than
 *  STALE_S is not current, whenever it arrived), otherwise null: then R2 is not localized here. */
export function mapStateNow(state, clock = piClock, browserMs = Date.now()) {
  return state && clock.current(state.stamp, browserMs) ? state : null;
}

/** The /odom sample ({t: Pi s, ...}) closest in time to stamp, or null when none is within ODOM_GAP_S. */
export function matchOdom(samples, stamp) {
  if (typeof stamp !== 'number' || !Number.isFinite(stamp)) return null;
  let best = null;
  for (const s of samples) {
    if (typeof s.t !== 'number') continue;
    if (Math.abs(s.t - stamp) <= ODOM_GAP_S && (!best || Math.abs(s.t - stamp) < Math.abs(best.t - stamp))) best = s;
  }
  return best;
}

/** map -> odom from R2's pose in both: poseMap [x, y, th] (map_nav's pose_map), odom {x, y, th}.
 *  The result is where odom sits in map: odomToMap and mapToOdom use it. */
export function mapOdomTf(poseMap, odom) {
  const th = poseMap[2] - odom.th, c = Math.cos(th), s = Math.sin(th);
  return { x: poseMap[0] - (c * odom.x - s * odom.y), y: poseMap[1] - (s * odom.x + c * odom.y), th };
}
export function odomToMap(tf, x, y) {
  const c = Math.cos(tf.th), s = Math.sin(tf.th);
  return [tf.x + c * x - s * y, tf.y + s * x + c * y];
}
export function mapToOdom(tf, x, y) {
  const c = Math.cos(tf.th), s = Math.sin(tf.th), dx = x - tf.x, dy = y - tf.y;
  return [c * dx + s * dy, -s * dx + c * dy];
}

/** A point of the grid in cells (x columns, y rows, fractions allowed) -> canvas pixels. view: the
 *  canvas's { x0, y1, scale } (its left and top edge in m, pixels per m) and tf, map -> odom (null:
 *  the map is drawn as if it were odom). */
export function mapToCanvas(info, x, y, view) {
  const res = info.resolution, o = info.origin || {}, p = o.position || { x: 0, y: 0 }, yaw = yawOf(o.orientation);
  const c = Math.cos(yaw), s = Math.sin(yaw);
  let mx = p.x + (c * x - s * y) * res, my = p.y + (s * x + c * y) * res;
  if (view.tf) [mx, my] = mapToOdom(view.tf, mx, my);
  return [(mx - view.x0) * view.scale, (view.y1 - my) * view.scale];
}

/** Rounded to the cm, halves away from zero (-0.005 -> -0.01). */
const cm = (v) => Math.sign(v) * Math.round(Math.abs(v) * 100) / 100 || 0;

/** The route as /nav/route takes it: JSON [[x, y], ...] in map, 2 decimals (cm). */
export function routeCommand(points) {
  return JSON.stringify(points.map(([x, y]) => [cm(x), cm(y)]));
}

/** What the panel's buttons can do now. state: /map_nav/state (null: none current); slam: the
 *  answer of GET api/system/slam (null: not known yet). Saving is what mapping is for: always while
 *  mapping; R2 localized (loc ok) gates only what is in map coordinates, the route. */
export function mapActions(state, slam) {
  const mode = slam && slam.slam, known = SLAMS.includes(mode);
  const on = mode === 'mapping' || mode === 'localize', ok = !!state && state.loc === 'ok';
  return { canMap: known && mode !== 'mapping', canSave: mode === 'mapping', canLocalize: known, canRoute: on && ok };
}

/** Is (x, y) of the map frame a place the map knows (free or not)? false: outside it, or never seen. */
export function onKnownMap(map, x, y) {
  if (!map || !map.data || !map.info) return true;          // no map here to tell: the Pi decides
  const { width, height, resolution, origin } = map.info;
  const c = Math.floor((x - origin.position.x) / resolution), r = Math.floor((y - origin.position.y) / resolution);
  return c >= 0 && r >= 0 && c < width && r < height && map.data[r * width + c] >= 0;
}

/** What is typed as a map's name -> one the Pi takes (slam_plan._NAME): lower case, no accents, - for a space. */
export function mapName(text) {
  return String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, '-')
    .replace(/[^a-z0-9_-]/g, '').replace(/^[_-]+/, '').slice(0, 32);
}

/** Did the save asked for end? asked: { name, n: state.saved when it was asked }. 'saved', 'failed' or '' (not yet). */
export function saveEnd(state, asked) {
  if (!state || !asked) return '';
  if (Number.isFinite(state.saved) && state.saved > asked.n) return 'saved';
  return /^map not saved|^map saved as .*, not all/.test(state.why || '') ? 'failed' : '';
}

/** Where R2 is on a saved map, for the panel: what it says, how (ok, warn, bad) and which buttons it shows.
 *  loc: /locate/state (null: none current). Under 60 % the Pi offers no place: a person marks it. */
export function locateView(loc) {
  const b = (...on) => ({ find: on.includes('find'), turn: on.includes('turn'), place: on.includes('place'), yes: on.includes('yes'), no: on.includes('no') });
  if (!loc) return { text: 'where R2 is: no data', tone: 'warn', offer: false, buttons: b() };
  const say = (text, tone, ...on) => ({ text, tone, offer: loc.state === 'offer', buttons: b(...on) });
  switch (loc.state) {
    case 'waiting': return say(`Looking for R2 on the map: waiting for ${loc.why || 'the Pi'}`, '', 'turn', 'place');
    case 'searching': return say('Looking for R2 on the map…', '', 'place');
    case 'turning': return say(`Turn R2 right round on the spot with the controller, slowly: ${loc.turned || 0}° of 360°`, 'warn', 'find', 'no');
    case 'offer': {
      const again = loc.why ? ` (${loc.why})` : '';
      if (!loc.hand) return say(`${loc.percent} %: R2 is where the map shows him now. Is it right?${again}`, 'ok', 'yes', 'no', 'turn', 'place');
      if (loc.fitted) return say(`Where you put him, fitted to the walls. Is it right?${again}`, 'ok', 'yes', 'no', 'place');
      return say(`What the lidar sees does not match the walls where you put him. Is he really there?${again}`, 'warn', 'yes', 'no', 'turn', 'place');
    }
    case 'confirming': return say(loc.why || 'Putting R2 there…', '');
    case 'placed': return say('R2 is placed on the map', 'ok', 'find', 'turn', 'place');
    default: {
      const why = loc.why || 'cannot find where R2 is', pc = Number.isFinite(loc.percent) ? ` (${loc.percent} %, not enough)` : '';
      return say(`${why[0].toUpperCase()}${why.slice(1)}${pc}. Press Place R2 and mark on the map where he is, or turn him right round`, 'bad', 'find', 'turn', 'place');
    }
  }
}

/** Why a click on the floor sends no goal now ('' when it may). On a saved map a goal needs R2 placed and
 *  localized: in odometry it would go somewhere else. state: /map_nav/state, slam: what runs, loc: /locate/state. */
export function goalRefusal(state, slam, loc) {
  if (!slam || slam.slam !== 'localize') return '';
  if (loc && loc.state === 'offer') return 'First say whether R2 is where the map shows him';
  if (!state || !state.placed) return 'First say where R2 is on the map';
  return state.loc === 'ok' ? '' : 'R2 is not localized on the map now';
}

/** map_nav's state in one line: "following · point 2 of 4 · 120 cm to go", "no path: goal inside a wall". */
export function statusLine(state) {
  if (!state || !state.state) return 'map: no data';
  const parts = [state.why ? `${state.state}: ${state.why}` : state.state];
  if (Array.isArray(state.route) && state.route.length && Number.isInteger(state.route_i)) {
    parts.push(`point ${state.route_i + 1} of ${state.route.length}`);
  }
  if (Number.isFinite(state.remaining) && state.remaining > 0) parts.push(`${formatCm(state.remaining)} to go`);   // 0: nothing to follow
  return parts.join(' · ');
}

/** Which planner is in use, and on a board without Nav2, why (gate(hw, 'nav2')): shown, never hidden. */
export function tierLine(state, hw) {
  if (state && state.tier === 'nav2') return 'Planner: Nav2';
  const g = gate(hw, 'nav2');
  return 'Planner: built-in A*' + (g.enabled ? '' : ` · Nav2: ${g.reason}`);
}
