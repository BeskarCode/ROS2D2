// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// 3D view of the Navigation page: the droid (either model) moving in the odom frame, the room
// and its obstacles (in simulation), the lidar's point cloud at its height, each distance
// sensor as a cone as long as what it reads (red inside its stop distance), the safety ring,
// the goal and the heading the navigator chose. Draws only when something changed; the point cloud
// and the cones are made once and updated in place (no new geometry for each scan or reading).
import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { loadModelMetres } from './models.js';
import { textSprite } from './label3d.js';
import { freeText, lidarPointColours, splitScan } from './sensormath.js';
import { applyPixelRatio, onHardware, renderSettings } from './hardware.js';
import { sameRef } from './drawkeys.js';
import { CANVAS, SENSOR_COLOURS, STATE_COLOURS } from './palette.js';

const COL = SENSOR_COLOURS;
const rad = (d) => d * Math.PI / 180;
// odom/base_link (x forward, y left, z up) -> three.js (X left, Y up, Z forward)
const V = (x, y, z) => new THREE.Vector3(y, z, x);
// room for this many lidar points per colour; doubled when a scan does not fit
export const MAX_POINTS = 2048;

export function createNavView3d(container) {
  container.textContent = '';
  const renderer = new THREE.WebGLRenderer({ antialias: renderSettings(undefined).antialias });
  applyPixelRatio(renderer);   // antialias is fixed at creation
  renderer.localClippingEnabled = true;
  container.append(renderer.domElement);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(CANVAS);
  const cam = new THREE.PerspectiveCamera(45, 4 / 3, 0.01, 100);
  cam.position.set(-1.5, 3.0, -4.5);
  const orbit = new OrbitControls(cam, renderer.domElement);
  orbit.target.set(-1.2, 0.3, -2.2);
  orbit.update();
  scene.add(new THREE.HemisphereLight('#cfe3ff', '#202833', 2.2));
  const sun = new THREE.DirectionalLight('#ffffff', 1.3);
  sun.position.set(2, 5, 3);
  scene.add(sun);
  scene.add(new THREE.GridHelper(10, 20, '#2a313c', '#1a2029'));
  const floor = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);

  const room = new THREE.Group(); scene.add(room);
  const droid = new THREE.Group(); scene.add(droid);       // at the pose; children in base_link
  const mounted = new THREE.Group(); droid.add(mounted);   // sensor cones, made again only with a new sensors list
  const world = new THREE.Group(); scene.add(world);       // point cloud, goal, arrow (odom)
  let model = null, dirty = true;
  let keys = { worldRef: undefined, world: '', sensors: null, readings: null, stops: null, scan: null, cloudSensors: null,
    cloudRadius: null, goal: '', model: '', radius: -1, free: null, arrow: null };
  const opts = { follow: true, room: true };
  orbit.addEventListener('change', () => { dirty = true; });
  onHardware(() => { dirty = true; });   // a new pixel ratio (applyPixelRatio) clears the canvas: draw it again

  function dispose(g) { g.traverse((o) => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose?.(); }); g.clear(); }

  function buildRoom(w) {
    dispose(room);
    if (!w) return;
    const wall = new THREE.MeshStandardMaterial({ color: '#30363d', transparent: true, opacity: 0.35 });
    const [x0, x1, y0, y1] = w.room;
    for (const [ax, ay, bx, by] of [[x0, y0, x1, y0], [x1, y0, x1, y1], [x1, y1, x0, y1], [x0, y1, x0, y0]]) {
      const len = Math.hypot(bx - ax, by - ay);
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.5, len), wall);
      m.position.copy(V((ax + bx) / 2, (ay + by) / 2, 0.25));
      m.rotation.y = Math.atan2(by - ay, bx - ax);
      room.add(m);
    }
    for (const [ax, ay, bx, by] of w.drops || []) {        // a step down, marked on the floor
      const m = new THREE.Mesh(new THREE.BoxGeometry(by - ay, 0.01, bx - ax),
        new THREE.MeshStandardMaterial({ color: '#d29922', transparent: true, opacity: 0.35 }));
      m.position.copy(V((ax + bx) / 2, (ay + by) / 2, 0.005));
      room.add(m);
    }
    for (const o of w.obstacles) {
      const mat = new THREE.MeshStandardMaterial({ color: o.kind === 'low' ? STATE_COLOURS.bad : o.kind === 'wall' ? '#c9d1d9' : o.kind === 'post' && o.r > 0.1 ? '#8b949e' : '#6e7681' });
      const m = o.kind === 'post' ? new THREE.Mesh(new THREE.CylinderGeometry(o.r, o.r, o.height, 20), mat)
        : new THREE.Mesh(new THREE.BoxGeometry(o.h, o.height, o.w), mat);
      m.position.copy(V(o.x, o.y, o.height / 2));
      room.add(m);
    }
  }

  // one cone per distance sensor (name -> mesh), 1 m long: a reading only scales and colours it
  const cones = new Map();
  function buildCones(sensors) {
    for (const m of cones.values()) { mounted.remove(m); m.geometry.dispose(); m.material.dispose(); }
    cones.clear();
    for (const [name, s] of Object.entries(sensors)) {
      if (s.type === 'rplidar_c1') continue;
      const geo = new THREE.ConeGeometry(Math.tan(rad(s.fov_deg / 2)), 1, 24, 1, true);
      geo.translate(0, -0.5, 0);
      const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ transparent: true, side: THREE.DoubleSide, depthWrite: false, clippingPlanes: [floor] }));
      const p = rad(s.pitch_deg), y = rad(s.yaw_deg);
      m.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), V(Math.cos(p) * Math.cos(y), Math.cos(p) * Math.sin(y), -Math.sin(p)).normalize());
      m.position.copy(V(s.x, s.y, s.z));
      mounted.add(m);
      cones.set(name, m);
    }
  }
  // each cone as long as what it reads (red inside its stop distance), faint while it reads nothing
  function updateCones(sensors, readings, stops, stoppedBy) {
    for (const [name, m] of cones) {
      const s = sensors[name], d = readings[name], stop = stops[name] || 0;
      m.scale.setScalar(Math.max(d ?? Math.min(s.range_max, 1.5), 1e-4));   // the radius grows with the length
      m.material.color.set(name === stoppedBy || (d != null && stop && d < stop) ? STATE_COLOURS.bad : COL[s.type]);
      m.material.opacity = name === stoppedBy ? 0.5 : d != null ? 0.3 : 0.08;
    }
  }

  // the lidar's points: two clouds (outside / inside the safety circle) made once, refilled with each scan
  function cloudGeometry(cap) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(cap * 3), 3).setUsage(THREE.DynamicDrawUsage));
    g.setDrawRange(0, 0);
    return g;
  }
  const clouds = [0, 1].map(() => {
    const c = new THREE.Points(cloudGeometry(MAX_POINTS), new THREE.PointsMaterial({ size: 0.05 }));
    c.frustumCulled = false;             // its bounds change with every scan
    c.userData.cap = MAX_POINTS;
    world.add(c);
    return c;
  });
  function fillCloud(c, list, colour, lidarZ) {
    if (list.length > c.userData.cap) {
      let cap = c.userData.cap;
      while (cap < list.length) cap *= 2;
      c.geometry.dispose();
      c.geometry = cloudGeometry(cap);
      c.userData.cap = cap;
    }
    const pos = c.geometry.attributes.position, a = pos.array;
    for (let i = 0; i < list.length; i++) { a[3 * i] = list[i][1]; a[3 * i + 1] = lidarZ; a[3 * i + 2] = list[i][0]; }
    pos.needsUpdate = true;
    c.geometry.setDrawRange(0, list.length);
    c.material.color.set(colour);
  }
  function updateCloud(st, lidarZ) {
    const pts = splitScan(st.scan, st.pose, st.radius), pc = lidarPointColours(st.sensors);
    fillCloud(clouds[0], pts.outside, pc.far, lidarZ);
    fillCloud(clouds[1], pts.inside, pc.near, lidarZ);
  }
  // the goal's flag, moved or hidden
  const goalFlag = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.6, 8), new THREE.MeshBasicMaterial({ color: STATE_COLOURS.ok }));
  goalFlag.visible = false;
  world.add(goalFlag);

  let arrow = null, ring = null, freeRing = null;
  function draw(st) {
    if (!st.pose) return;
    const lidar = Object.values(st.sensors).find((s) => s.type === 'rplidar_c1');
    // the room: each /sim/world is a new object (once a second, and after each change); built again only if it differs
    if (st.world !== keys.worldRef || opts.room !== keys.room) {
      keys.worldRef = st.world;
      const wk = st.world ? JSON.stringify([st.world.room, st.world.obstacles, st.world.drops]) : '';
      if (wk !== keys.world || opts.room !== keys.room) { keys.world = wk; keys.room = opts.room; buildRoom(opts.room ? st.world : null); dirty = true; }
    }
    if (st.sensors !== keys.sensors) { keys.sensors = st.sensors; keys.readings = null; buildCones(st.sensors); }
    if (!sameRef(st.readings, keys.readings) || !sameRef(st.stops, keys.stops) || st.stoppedBy !== keys.stoppedBy) {
      keys.readings = st.readings; keys.stops = st.stops; keys.stoppedBy = st.stoppedBy; updateCones(st.sensors, st.readings, st.stops, st.stoppedBy); dirty = true;
    }
    if (!sameRef(st.scan, keys.scan) || st.sensors !== keys.cloudSensors || st.radius !== keys.cloudRadius) {
      keys.scan = st.scan; keys.cloudSensors = st.sensors; keys.cloudRadius = st.radius;
      updateCloud(st, lidar ? lidar.z : 0.1); dirty = true;
    }
    const gk = JSON.stringify(st.goal);
    if (gk !== keys.goal) {
      keys.goal = gk;
      goalFlag.visible = !!st.goal;
      if (st.goal) goalFlag.position.copy(V(st.goal[0], st.goal[1], 0.3));
      dirty = true;
    }
    // the droid at its (interpolated) pose
    const { x, y, th } = st.pose;
    if (droid.position.x !== y || droid.position.z !== x || droid.rotation.y !== th) {
      droid.position.copy(V(x, y, 0));
      droid.rotation.y = th;
      dirty = true;
      if (opts.follow) {
        const d = V(x, y, 0.3).sub(orbit.target);
        orbit.target.add(d); cam.position.add(d); orbit.update();
      }
    }
    // the free circle (green), rebuilt when it changes by a centimetre
    const fk = st.near ? [Math.round(st.near.x * 100), Math.round(st.near.y * 100)].join() : '';
    if (fk !== keys.free) {
      keys.free = fk;
      if (freeRing) {
        for (const o of freeRing.userData.extra || []) {
          droid.remove(o); if (o.material.map) o.material.map.dispose(); o.material.dispose(); if (!o.isSprite) o.geometry?.dispose();
        }
        droid.remove(freeRing); dispose(freeRing); freeRing = null;
      }
      if (fk) {
        freeRing = new THREE.Mesh(new THREE.RingGeometry(st.free - 0.015, st.free + 0.015, 96),
          new THREE.MeshBasicMaterial({ color: '#56d364', side: THREE.DoubleSide }));
        freeRing.rotation.x = -Math.PI / 2; freeRing.position.y = 0.004;
        // the size on the ring, straight ahead of R2 (in the droid group: three.js Z is forward)
        const label = textSprite(freeText(st.free)); label.position.set(0, 0.06, st.free);
        // and a line from R2 to the nearest point (base_link -> three.js: X = y, Z = x)
        const nx = st.near.y, nz = st.near.x;
        const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0.012, 0), new THREE.Vector3(nx, 0.012, nz)]),
          new THREE.LineBasicMaterial({ color: '#ffa657', depthTest: false }));
        const dot = new THREE.Mesh(new THREE.SphereGeometry(0.018, 16, 8), new THREE.MeshBasicMaterial({ color: '#ffa657', depthTest: false }));
        dot.position.set(nx, 0.018, nz);
        line.renderOrder = dot.renderOrder = 9;        // over the droid, however close
        freeRing.userData.extra = [label, line, dot]; droid.add(label, line, dot);
        droid.add(freeRing);
      }
      dirty = true;
    }
    // the safety ring and the heading arrow are rebuilt only when they change
    if ((st.radius || 0) !== keys.radius) {
      keys.radius = st.radius || 0;
      if (ring) { droid.remove(ring); dispose(ring); ring = null; }
      if (st.radius) {
        ring = new THREE.Mesh(new THREE.RingGeometry(st.radius - 0.01, st.radius + 0.01, 64),
          new THREE.MeshBasicMaterial({ color: STATE_COLOURS.bad, side: THREE.DoubleSide, transparent: true, opacity: 0.8 }));
        ring.rotation.x = -Math.PI / 2; ring.position.y = 0.005;
        droid.add(ring);
      }
      dirty = true;
    }
    const moving = st.heading != null && st.state && !['idle', 'manual', 'gave up', 'arrived', 'no data', 'sensor lost', 'no odom'].includes(st.state);
    const ak = moving ? [st.state, st.heading.toFixed(3), (st.v || 0).toFixed(3), x.toFixed(3), y.toFixed(3)].join() : '';
    if (ak !== keys.arrow) {
      keys.arrow = ak;
      if (arrow) { scene.remove(arrow); arrow.dispose?.(); arrow = null; }
      if (moving) {
        const col = { stop: STATE_COLOURS.bad, avoiding: STATE_COLOURS.warn, turning: STATE_COLOURS.warn, reversing: STATE_COLOURS.warn, waiting: STATE_COLOURS.warn }[st.state] || STATE_COLOURS.ok;
        arrow = new THREE.ArrowHelper(V(Math.cos(st.heading), Math.sin(st.heading), 0), V(x, y, 0.02), 0.4 + 1.5 * Math.abs(st.v || 0), col, 0.15, 0.1);
        scene.add(arrow);
      }
      dirty = true;
    }
    if (dirty) { renderer.render(scene, cam); dirty = false; }
  }

  async function setModel(key) {
    if (keys.model === key) return;
    keys.model = key;
    const next = await loadModelMetres(key);
    if (keys.model !== key) return;            // another one was asked for meanwhile
    if (model) { droid.remove(model.root); dispose(model.root); }
    model = next;
    droid.add(model.root);
    dirty = true;
  }

  function resize() {
    const w = container.clientWidth, h = container.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    cam.aspect = w / h;
    cam.updateProjectionMatrix();
    dirty = true;
  }
  new ResizeObserver(resize).observe(container);
  return { draw, setModel, resize, opts, redraw: () => { dirty = true; } };
}
