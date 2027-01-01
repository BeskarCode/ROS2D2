// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Top-down map of the Navigation page (canvas, odom frame: x right, y up on screen).
// Draws slam_toolbox's map and the patrol route (both in map, put in odom by map -> odom),
// the room (in simulation), the droid at its pose, the safety circle, each distance
// sensor's beam as long as its reading, the lidar's points, the goal, the chosen heading and
// the trail. Click the floor = goal; drag an obstacle = move it; right-click = remove it.
// With opts.pan (Live, where nothing is edited) dragging moves the map and the wheel zooms.
// Draws only when something it shows changed (drawkeys.js), or after redraw().
import { sameFrame } from './drawkeys.js';
import { R2, freeText, isFloor, lidarPointColours, splitScan } from './sensormath.js';
import { radiusCircle } from './wanderview.js';
import { SENSOR_COLOURS, STATE_COLOURS } from './palette.js';
import { mapToCanvas, mapToOdom } from './maplogic.js';

const COL = SENSOR_COLOURS;
const rad = (d) => d * Math.PI / 180;

// "2D follows R2": the default view's size (6.4 x 4.3 m), centred on R2 (round the origin with no pose yet)
const HALF_X = 3.2, HALF_Y = 2.13;
export function followView(pose, zoom = 1) {
  const cx = pose ? pose.x : 0, cy = pose ? pose.y : 0;
  return { x0: cx - HALF_X * zoom, x1: cx + HALF_X * zoom, y0: cy - HALF_Y * zoom, y1: cy + HALF_Y * zoom };
}
// the view by hand: from 1.6 m wide (R2 and little else) to 60 m
const HALF_MIN = 0.8, HALF_MAX = 30;
const clampHalf = (h) => Math.min(HALF_MAX, Math.max(HALF_MIN, h));
/** The view k times as wide, with the point (x, y) of the floor at the same place of the screen. */
export function zoomAt(v, x, y, k) {
  const half = (v.x1 - v.x0) / 2, q = clampHalf(half * k) / half;
  return { x0: x - (x - v.x0) * q, x1: x + (v.x1 - x) * q, y0: y - (y - v.y0) * q, y1: y + (v.y1 - y) * q };
}
/** The view for a canvas aspect times as wide as high: nothing of it is left out, and its middle stays in the middle. */
export function shaped(v, aspect) {
  const cx = (v.x0 + v.x1) / 2, cy = (v.y0 + v.y1) / 2;
  const hx = Math.max((v.x1 - v.x0) / 2, (v.y1 - v.y0) / 2 * aspect), hy = hx / aspect;
  return { x0: cx - hx, x1: cx + hx, y0: cy - hy, y1: cy + hy };
}
export function panBy(v, dx, dy) {
  return { x0: v.x0 + dx, x1: v.x1 + dx, y0: v.y0 + dy, y1: v.y1 + dy };
}

/** The fingers on a map, by pointer: two or more at once are a pinch, and none of them is a click, not even the last
 *  one lifted. 2027-01-01, on a phone: each finger of a pinch left a route point, 17 m away; with Goal on, R2 would
 *  have been sent there. A finger that slides is no click either. */
export function createFingers(slide = 8) {
  const at = new Map();                  // pointer -> [x, y] now
  let many = false, from = null, slid = false;
  const two = () => { const [a, b] = at.values(); return { x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2, d: Math.max(1, Math.hypot(a[0] - b[0], a[1] - b[1])) }; };
  return {
    /** true: this finger makes it a pinch (or it already was one) */
    down(id, x, y) {
      if (!at.size) { many = false; slid = false; from = [x, y]; }
      at.set(id, [x, y]);
      if (at.size > 1) many = true;
      return many;
    },
    /** null: no pinch. Else what it did since the last move: { k: the view's new size over the old, x, y: between the
     *  fingers before, dx, dy: how far that went }; k 1 and no way when only one finger is left */
    move(id, x, y) {
      if (!at.has(id)) return null;
      const was = many && at.size === 2 ? two() : null;
      at.set(id, [x, y]);
      if (!many) { slid ||= Math.hypot(x - from[0], y - from[1]) > slide; return null; }
      if (!was) return { k: 1, x, y, dx: 0, dy: 0 };
      const now = two();
      return { k: was.d / now.d, x: was.x, y: was.y, dx: now.x - was.x, dy: now.y - was.y };
    },
    /** A finger lifted: 'click', 'slide', 'pinch' (some still down) or 'pinched' (the last one). */
    up(id) {
      if (!at.delete(id)) return 'slide';
      return many ? (at.size ? 'pinch' : 'pinched') : slid ? 'slide' : 'click';
    },
    clear() { at.clear(); many = false; },
  };
}

export function createNavMap(cv, { onGoal, onMove, onSelect, onRemove }) {
  const g = cv.getContext('2d');
  let view = followView(null);
  // follow: centred on R2 as it moves (Live's "2D follows R2"). pan: the mouse moves and zooms the map;
  // onHand: told when dragging lets go of follow
  // onPlace: set while Place R2 waits for a drag: (x, y, th) in odom, th null when it was only a click
  const opts = { follow: false, pan: false, onHand: null, onPlace: null };
  let put = null;                        // Place R2: [x0, y0, x, y] (odom) while dragging where he is and where he looks
  let hand = null, zoom = 1;             // the view left by hand (null: the default one), and follow's zoom
  let last = null;                       // the frame on screen
  let stale = true, drawnW = 0, drawnH = 0; // stale: draw the next frame even if it is the same
  const S = () => cv.width / (view.x1 - view.x0);
  const P = (x, y) => [(x - view.x0) * S(), (view.y1 - y) * S()];
  const W = (px, py) => [view.x0 + px / S(), view.y1 - py / S()];

  // the map's corners in odom (m): mapToCanvas on a 1 px/m canvas with its corner at the origin
  function mapBounds(map, tf) {
    const { width: w, height: h } = map.info, v = { x0: 0, y1: 0, scale: 1, tf };
    const pts = [[0, 0], [w, 0], [0, h], [w, h]].map(([i, j]) => mapToCanvas(map.info, i, j, v)).map(([px, py]) => [px, -py]);
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    return [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  }
  // the simulated room; on the droid, the map if there is one (at least the 6 x 4 m round the origin)
  function fit(world, map, tf) {
    let b = [-3, 3, -2, 2];
    if (map && tf) { const m = mapBounds(map, tf); b = [Math.min(b[0], m[0]), Math.max(b[1], m[1]), Math.min(b[2], m[2]), Math.max(b[3], m[3])]; }
    const [x0, x1, y0, y1] = world ? world.room : b;
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    const half = Math.max((x1 - x0) / 2 + 0.2, ((y1 - y0) / 2 + 0.2) * 1.5);
    view = { x0: cx - half, x1: cx + half, y0: cy - half / 1.5, y1: cy + half / 1.5 };
  }

  const toOdom = (pose, f, l) => [pose.x + f * Math.cos(pose.th) - l * Math.sin(pose.th),
                                  pose.y + f * Math.sin(pose.th) + l * Math.cos(pose.th)];

  function draw(st) {
    if (!stale && cv.width === drawnW && cv.height === drawnH && sameFrame(last, st)) return;
    stale = false; drawnW = cv.width; drawnH = cv.height;
    last = st;
    if (opts.follow && st.pose) view = followView(st.pose, zoom); else if (hand) view = hand; else fit(st.world, st.map, st.mapTf);
    view = shaped(view, cv.width / cv.height);
    g.clearRect(0, 0, cv.width, cv.height);
    g.strokeStyle = '#1a2029'; g.lineWidth = 1;
    for (let x = Math.ceil(view.x0 * 2) / 2; x <= view.x1; x += 0.5) { g.beginPath(); g.moveTo(...P(x, view.y0)); g.lineTo(...P(x, view.y1)); g.stroke(); }
    for (let y = Math.ceil(view.y0 * 2) / 2; y <= view.y1; y += 0.5) { g.beginPath(); g.moveTo(...P(view.x0, y)); g.lineTo(...P(view.x1, y)); g.stroke(); }
    // slam_toolbox's map: its image, one pixel per cell, turned and moved onto odom (map -> odom);
    // without a current map -> odom it is not drawn at all, and neither is the route
    if (st.map && st.mapTf) {
      const v = { x0: view.x0, y1: view.y1, scale: S(), tf: st.mapTf }, info = st.map.info;
      const [ox, oy] = mapToCanvas(info, 0, 0, v), [ax, ay] = mapToCanvas(info, 1, 0, v), [bx, by] = mapToCanvas(info, 0, 1, v);
      g.save(); g.imageSmoothingEnabled = false;
      g.transform(ax - ox, ay - oy, bx - ox, by - oy, ox, oy);
      g.drawImage(st.map.canvas, 0, 0);
      g.restore();
    }
    if (st.world) {
      const [x0, x1, y0, y1] = st.world.room;
      g.strokeStyle = '#8b949e'; g.lineWidth = 3; g.strokeRect(...P(x0, y1), (x1 - x0) * S(), (y1 - y0) * S());
      for (const [dx0, dy0, dx1, dy1, depth] of st.world.drops || []) {        // a step down: the floor is lower there
        g.fillStyle = 'rgba(210,153,34,.18)'; g.strokeStyle = 'rgba(210,153,34,.8)'; g.lineWidth = 1.5;
        const [x, y] = P(dx0, dy1), w = (dx1 - dx0) * S(), h = (dy1 - dy0) * S();
        g.fillRect(x, y, w, h); g.strokeRect(x, y, w, h);
        g.fillStyle = '#d29922'; g.font = '12px sans-serif'; g.textAlign = 'center';
        g.fillText(`step down ${Math.round(depth * 100)} cm`, x + w / 2, y + h / 2); g.textAlign = 'start';
      }
      for (const o of st.world.obstacles) {
        const sel = o.id === st.selected;
        g.fillStyle = o.kind === 'low' ? 'rgba(248,81,73,.35)' : o.kind === 'wall' ? '#8b949e' : '#2b3340';
        g.strokeStyle = sel ? '#3b82f6' : o.kind === 'low' ? STATE_COLOURS.bad : '#8b949e'; g.lineWidth = sel ? 3 : 1.5;
        if (o.kind === 'post') { g.beginPath(); g.arc(...P(o.x, o.y), Math.max(o.r * S(), 4), 0, 7); g.fill(); g.stroke(); }
        else { const [x, y] = P(o.x - o.w / 2, o.y + o.h / 2); g.fillRect(x, y, o.w * S(), o.h * S()); g.strokeRect(x, y, o.w * S(), o.h * S()); }
        if (o.marker) { g.strokeStyle = '#ff4fa3'; g.lineWidth = 3; g.beginPath(); g.arc(...P(o.x, o.y), Math.max((o.r || 0.15) * S(), 4) + 5, 0, 7); g.stroke(); }
      }
    }
    if (st.showTrail && st.trail.length > 1) {
      g.strokeStyle = 'rgba(59,130,246,.5)'; g.lineWidth = 2; g.beginPath(); g.moveTo(...P(...st.trail[0]));
      for (const t of st.trail) g.lineTo(...P(...t));
      g.stroke();
    }
    // the patrol route (map): numbered points joined in a loop, the one it heads for filled
    if (st.route && st.route.length && st.mapTf) {
      const RP = (p) => P(...mapToOdom(st.mapTf, p[0], p[1]));
      g.setLineDash([6, 6]); g.strokeStyle = 'rgba(210,153,34,.8)'; g.lineWidth = 2; g.beginPath();
      st.route.forEach((p, i) => (i ? g.lineTo(...RP(p)) : g.moveTo(...RP(p))));
      if (st.route.length > 2) g.closePath();
      g.stroke(); g.setLineDash([]);
      g.font = 'bold 12px system-ui, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
      st.route.forEach((p, i) => {
        const [px, py] = RP(p);
        g.fillStyle = i === st.routeI ? '#d29922' : '#0d1117'; g.strokeStyle = '#d29922'; g.lineWidth = 2;
        g.beginPath(); g.arc(px, py, 10, 0, 7); g.fill(); g.stroke();
        g.fillStyle = i === st.routeI ? '#0d1117' : '#d29922'; g.fillText(String(i + 1), px, py + 1);
      });
      g.textAlign = 'start'; g.textBaseline = 'alphabetic';
    }
    // Patrol: the circle round where it started
    const c = radiusCircle(st.wander, P, (m) => m * S());
    if (c) {
      g.setLineDash([6, 5]); g.strokeStyle = 'rgba(210,153,34,.8)'; g.fillStyle = 'rgba(210,153,34,.06)'; g.lineWidth = 2;
      g.beginPath(); g.arc(c.cx, c.cy, c.r, 0, 7); g.fill(); g.stroke(); g.setLineDash([]);
    }
    if (put) {
      const [ax, ay] = P(put[0], put[1]), a = Math.atan2(put[3] - put[1], put[2] - put[0]), L = 46;
      const bx = ax + L * Math.cos(a), by = ay - L * Math.sin(a);
      g.strokeStyle = '#ff4fa3'; g.fillStyle = '#ff4fa3'; g.lineWidth = 3;
      g.beginPath(); g.arc(ax, ay, Math.max(R2.bodyR * S(), 6), 0, 7); g.stroke();
      if (moved) {
        g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke();
        g.beginPath(); g.arc(bx, by, 6, 0, 7); g.fill();
      }
    }
    if (st.goal) {
      const [gx, gy] = P(...st.goal);
      g.strokeStyle = STATE_COLOURS.ok; g.lineWidth = 2; g.beginPath(); g.arc(gx, gy, 12, 0, 7); g.stroke();
      g.beginPath(); g.moveTo(gx, gy); g.lineTo(gx, gy - 26); g.stroke(); g.fillStyle = STATE_COLOURS.ok; g.fillRect(gx, gy - 26, 14, 9);
    }
    const pose = st.pose;
    if (!pose) return;
    // distance sensors: a beam as long as what it reads (red inside its stop distance)
    if (st.showRays) {
      for (const [name, s] of Object.entries(st.sensors)) {
        if (s.type === 'rplidar_c1') continue;
        const d = st.readings[name], stop = st.stops[name] || 0;
        const floor = isFloor(s), stopped = name === st.stoppedBy;
        const len = floor && !stopped ? 0.2 : floor ? 0.45 : d ?? Math.min(s.range_max, 1.5);
        const [sx, sy] = toOdom(pose, s.x, s.y);
        const a = pose.th + rad(s.yaw_deg), h = rad(s.fov_deg) / 2;
        g.fillStyle = (stopped || (d != null && stop && d < stop) ? STATE_COLOURS.bad : COL[s.type]) + (stopped ? '88' : d != null && !floor ? '55' : '22');
        g.beginPath(); g.moveTo(...P(sx, sy)); g.arc(...P(sx, sy), len * S(), -(a + h), -(a - h)); g.closePath(); g.fill();
      }
    }
    // the lidar's points: its card's colours (Setup -> Sensors), outside / inside the safety circle
    const pts = splitScan(st.scan, pose, st.radius), pc = lidarPointColours(st.sensors);
    for (const [list, colour] of [[pts.outside, pc.far], [pts.inside, pc.near]]) {
      g.fillStyle = colour;
      for (const [x, y] of list) { g.beginPath(); g.arc(...P(x, y), 2.3, 0, 7); g.fill(); }
    }
    // the free circle: as far as the nearest thing the lidar sees
    if (st.free && st.near) {
      g.setLineDash([12, 6]); g.strokeStyle = '#56d364'; g.lineWidth = 3;
      g.beginPath(); g.arc(...P(pose.x, pose.y), st.free * S(), 0, 7); g.stroke(); g.setLineDash([]);
      g.fillStyle = 'rgba(86,211,100,.10)'; g.fill();
      g.fillStyle = '#56d364'; g.font = 'bold 14px system-ui, sans-serif'; g.textAlign = 'center';
      const [cx, cy] = P(pose.x, pose.y);
      g.fillText(freeText(st.free), cx, cy - st.free * S() - 6);
      g.textAlign = 'start';
    }
    // the safety circle and the droid
    if (st.radius) {
      g.setLineDash([8, 6]); g.strokeStyle = 'rgba(248,81,73,.8)'; g.lineWidth = 2;
      g.beginPath(); g.arc(...P(pose.x, pose.y), st.radius * S(), 0, 7); g.stroke(); g.setLineDash([]);
    }
    g.save(); g.translate(...P(pose.x, pose.y)); g.rotate(-pose.th);
    g.fillStyle = '#202833'; g.strokeStyle = '#8b949e'; g.lineWidth = 1.5;
    for (const f of R2.feet) {
      g.fillRect((f.x - f.l / 2) * S(), (-f.y - f.w / 2) * S(), f.l * S(), f.w * S());
      g.strokeRect((f.x - f.l / 2) * S(), (-f.y - f.w / 2) * S(), f.l * S(), f.w * S());
    }
    g.fillStyle = '#161b22'; g.beginPath(); g.arc(R2.bodyX * S(), 0, R2.bodyR * S(), 0, 7); g.fill(); g.stroke();
    g.fillStyle = '#e6edf3'; g.beginPath(); const tip = (R2.bodyX + R2.bodyR) * S(); g.moveTo(tip - 4, 0); g.lineTo(tip - 16, -7); g.lineTo(tip - 16, 7); g.fill();
    g.restore();
    // a line from R2 to the nearest point, on top of the droid
    if (st.free && st.near) {
      const [cx, cy] = P(pose.x, pose.y);
      const [px, py] = toOdom(pose, st.near.x, st.near.y);
      g.strokeStyle = '#ffa657'; g.lineWidth = 2.5;
      g.beginPath(); g.moveTo(cx, cy); g.lineTo(...P(px, py)); g.stroke();
      g.fillStyle = '#ffa657'; g.beginPath(); g.arc(...P(px, py), 4.5, 0, 7); g.fill();
    }
    if (st.heading != null && st.state && !['idle', 'manual', 'gave up', 'arrived', 'no data', 'sensor lost', 'no odom', 'searching'].includes(st.state)) {
      const [x0, y0] = P(pose.x, pose.y), L = 30 + 160 * Math.abs(st.v || 0);
      g.strokeStyle = { stop: STATE_COLOURS.bad, avoiding: STATE_COLOURS.warn, turning: STATE_COLOURS.warn, reversing: STATE_COLOURS.warn, waiting: STATE_COLOURS.warn }[st.state] || STATE_COLOURS.ok;
      g.lineWidth = 4; g.beginPath(); g.moveTo(x0, y0);
      const x1 = x0 + L * Math.cos(st.heading), y1 = y0 - L * Math.sin(st.heading);
      g.lineTo(x1, y1); g.stroke(); g.beginPath(); g.arc(x1, y1, 5, 0, 7); g.fillStyle = g.strokeStyle; g.fill();
    }
  }

  // ---------- mouse ----------
  let drag = null, moved = false, pan = null;       // pan: [the floor's x, y under the pointer, its px, py] at the start
  // the canvas is drawn whole and centred in its box (object-fit: contain), with bands beside it when the box is wider
  const evW = (e) => {
    const r = cv.getBoundingClientRect(), k = Math.min(r.width / cv.width, r.height / cv.height);
    return W((e.clientX - r.left - (r.width - cv.width * k) / 2) / k, (e.clientY - r.top - (r.height - cv.height * k) / 2) / k);
  };
  const fingers = createFingers();
  // two fingers: what is between them stays between them, nearer or farther
  function pinch(m) {
    if (opts.follow && last && last.pose) { zoom = clampHalf(HALF_X * zoom * m.k) / HALF_X; stale = true; return; }
    const a = evW({ clientX: m.x, clientY: m.y }), b = evW({ clientX: m.x + m.dx, clientY: m.y + m.dy });
    hand = view = panBy(zoomAt(view, ...a, m.k), (a[0] - b[0]) * m.k, (a[1] - b[1]) * m.k);
    stale = true;
  }
  // Setup's map has no centre button: pinched back to its whole size, it is the whole map again
  function pinched() {
    if (opts.pan || !hand || !last) return;
    fit(last.world, last.map, last.mapTf);
    if (hand.x1 - hand.x0 >= 0.95 * (view.x1 - view.x0)) hand = null; else view = hand;
    stale = true;
  }
  const hit = (x, y) => (last && last.world ? last.world.obstacles.find((o) => (o.kind === 'post'
    ? Math.hypot(x - o.x, y - o.y) < Math.max(o.r, 0.08) : Math.abs(x - o.x) < o.w / 2 && Math.abs(y - o.y) < o.h / 2)) : null);
  cv.addEventListener('contextmenu', (e) => e.preventDefault());
  cv.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    if (fingers.down(e.pointerId, e.clientX, e.clientY)) { pan = put = drag = null; stale = true; cv.setPointerCapture(e.pointerId); return; }
    const [x, y] = evW(e);
    if (opts.onPlace) { if (e.button === 0) { put = [x, y, x, y, e.clientX, e.clientY]; moved = false; stale = true; cv.setPointerCapture(e.pointerId); } return; }
    if (opts.pan) { if (e.button === 0) { pan = [x, y, e.clientX, e.clientY]; moved = false; cv.setPointerCapture(e.pointerId); } return; }
    const o = hit(x, y);
    moved = false;
    if (e.button === 2) { if (o) onRemove(o.id); return; }
    onSelect(o ? o.id : null);
    if (o) { drag = o; cv.setPointerCapture(e.pointerId); }
  });
  cv.addEventListener('pointermove', (e) => {
    const two = fingers.move(e.pointerId, e.clientX, e.clientY);
    if (two) { pinch(two); return; }
    if (put) {
      [put[2], put[3]] = evW(e);
      moved = Math.hypot(e.clientX - put[4], e.clientY - put[5]) > 8;
      stale = true;
      return;
    }
    if (pan) {
      if (!moved && Math.hypot(e.clientX - pan[2], e.clientY - pan[3]) < 4) return;       // a click that shakes
      moved = true;
      if (opts.follow) { opts.follow = false; if (opts.onHand) opts.onHand(); }
      const [x, y] = evW(e);
      hand = view = panBy(view, pan[0] - x, pan[1] - y);
      stale = true;
      return;
    }
    if (!drag) return;
    const [x, y] = evW(e);
    drag.x = x; drag.y = y; moved = true;
    stale = true;                        // moved here, in the world on screen: show it now
    onMove(drag.id, x, y, false);
  });
  cv.addEventListener('wheel', (e) => {
    if (!opts.pan) return;
    e.preventDefault();
    const k = e.deltaY > 0 ? 1.15 : 1 / 1.15;
    if (opts.follow && last && last.pose) zoom = clampHalf(HALF_X * zoom * k) / HALF_X;
    else hand = view = zoomAt(view, ...evW(e), k);
    stale = true;
  }, { passive: false });
  cv.addEventListener('pointercancel', () => { fingers.clear(); pan = null; put = null; stale = true; });
  cv.addEventListener('pointerup', (e) => {
    const what = fingers.up(e.pointerId);
    if (what === 'pinched') pinched();
    if (what === 'pinch' || what === 'pinched') return;
    if (put) {
      const [x0, y0, x, y] = put;
      put = null; stale = true;
      if (opts.onPlace) opts.onPlace(x0, y0, moved ? Math.atan2(y - y0, x - x0) : null);
      return;
    }
    if (pan) { pan = null; return; }
    if (drag && moved) onMove(drag.id, drag.x, drag.y, true);
    else if (!drag && e.button === 0 && what === 'click') onGoal(...evW(e));
    drag = null;
  });
  /** R2 in the middle at the usual size (with no pose yet, the default view). */
  function centre() {
    zoom = 1; hand = last && last.pose ? followView(last.pose) : null; stale = true;
  }
  return { draw, opts, centre, redraw: () => { stale = true; } };
}
