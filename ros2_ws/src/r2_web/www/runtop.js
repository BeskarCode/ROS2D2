// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Runs: the run seen from above, in the odometry frame (north up): R2's whole path faint,
// R2 at the cursor with its safety circle, the lidar points of the scan nearest that moment and, in grey,
// the map they make: everything the lidar had seen up to then. Drag moves it, the wheel zooms, as in Live;
// zoomed in, Play keeps R2 in the middle.
import { el } from './dom.js';
import { panBy, zoomAt } from './navmap.js';
import { fitBox, poseAt, scanAt, scanCloud, toWorld } from './runlogic.js';

const SVG = 'http://www.w3.org/2000/svg';
const BODY_M = 0.30;                          // R2's body radius, as the simulator draws it
const svg = (tag, attrs = {}) => {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};
const f = (v) => v.toFixed(3);

/** The view with R2 in it: zoomed in, centred on R2 while playing, or when it would be out of the picture. */
export function followedView(v, x, y, playing) {
  const out = x < v.x0 || x > v.x1 || y < v.y0 || y > v.y1;
  return playing || out ? panBy(v, x - (v.x0 + v.x1) / 2, y - (v.y0 + v.y1) / 2) : v;
}

/** The top view of a run. show(i) puts R2 and the lidar at sample i; playing(on): Play started or stopped. */
export function makeTopView(series, scan, radius, mount = null) {
  const xs = series.x || [], ys = series.y || [], yaws = series.yaw || [], ts = series.t || [];
  const cloud = scanCloud(series, scan, mount), seen = cloud.flat();
  // room for the whole path and nearly all the map: a few far points must not make it all tiny
  const most = (k) => { const v = seen.map((p) => p[k]).sort((a, b) => a - b); return [v[Math.floor(v.length * 0.03)], v[Math.floor(v.length * 0.97)]]; };
  const box = xs.some((x) => x != null) ? fitBox([...xs, ...most(0)], [...ys, ...most(1)]) : null;
  if (!box) {
    return { el: el('figure', { class: 'runtop empty' }, el('p', { class: 'muted' }, 'This run was recorded before the top view.')),
      show() {}, playing() {} };
  }
  // y is flipped (SVG grows down): a point (x, y) is drawn at (x, -y).
  const whole = { x0: box.x0, x1: box.x0 + box.size, y0: box.y0, y1: box.y0 + box.size };
  const g = svg('svg', { class: 'runtopsvg',
    role: 'img', 'aria-label': 'The run from above: R2, its path and what the lidar saw' });
  let grid = '';
  const G = { x0: Math.floor(whole.x0 - box.size), x1: Math.ceil(whole.x1 + box.size), y0: Math.floor(whole.y0 - box.size), y1: Math.ceil(whole.y1 + box.size) };
  for (let x = G.x0; x <= G.x1; x++) grid += `M${x} ${-G.y1}V${-G.y0}`;
  for (let y = G.y0; y <= G.y1; y++) grid += `M${G.x0} ${-y}H${G.x1}`;
  g.append(svg('path', { d: grid, class: 'runtopgrid' }));
  // a path a scan, shown up to the cursor: moving it only touches the scans in between
  const map = cloud.map((points) => svg('path', { d: points.map(([px, py]) => `M${f(px)} ${f(-py)}h0`).join(''), class: 'runtopmap', visibility: 'hidden' }));
  g.append(...map);
  let shown = 0;
  const showMap = (n) => {
    for (; shown < n; shown++) map[shown].setAttribute('visibility', 'visible');
    while (shown > n) map[--shown].setAttribute('visibility', 'hidden');
  };
  const pts = [];
  for (let i = 0; i < xs.length; i++) if (xs[i] != null && ys[i] != null) pts.push(`${f(xs[i])},${f(-ys[i])}`);
  g.append(svg('polyline', { points: pts.join(' '), class: 'runtoppath' }));
  const lidar = svg('path', { d: '', class: 'runtoplidar' });
  const r2 = svg('g', { class: 'runtopr2', visibility: 'hidden' });
  if (radius != null) r2.append(svg('circle', { r: radius, class: 'runtopsafe' }));
  r2.append(svg('circle', { r: BODY_M, class: 'runtopbody' }), svg('line', { x1: 0, y1: 0, x2: BODY_M * 1.5, y2: 0, class: 'runtopheading' }));
  g.append(lidar, r2);
  const note = el('figcaption', { class: 'muted' }, 'From above · 1 m grid');

  // view: what is seen (null: the whole run). byHand: dragged while playing, so it does not pull back to R2.
  let view = null, playing = false, byHand = false, at = null, drag = null;
  const back = el('button', { class: 'runtopwhole', hidden: true, title: 'The whole run again', onclick: () => { view = null; byHand = false; look(); } },
    el('i', { class: 'fa-solid fa-expand' }), 'Whole run');
  function look() {
    const v = view || whole;
    g.setAttribute('viewBox', `${f(v.x0)} ${f(-v.y1)} ${f(v.x1 - v.x0)} ${f(v.y1 - v.y0)}`);
    back.hidden = !view;
  }
  // the box is wider than the drawing, which keeps its shape: the SVG itself says where the pointer is
  const world = (ev) => { const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(g.getScreenCTM().inverse()); return [p.x, -p.y]; };
  g.addEventListener('wheel', (ev) => {
    ev.preventDefault();
    const [x, y] = playing && !byHand && at ? at : world(ev);          // following R2, it stays in the middle
    view = zoomAt(view || whole, x, y, ev.deltaY > 0 ? 1.15 : 1 / 1.15);
    look();
  }, { passive: false });
  g.addEventListener('pointerdown', (ev) => { if (ev.button) return; drag = world(ev); g.setPointerCapture(ev.pointerId); });
  g.addEventListener('pointermove', (ev) => {
    if (!drag) return;
    const [x, y] = world(ev);
    view = panBy(view || whole, drag[0] - x, drag[1] - y);
    byHand = playing;
    look();
  });
  for (const e of ['pointerup', 'pointercancel']) g.addEventListener(e, () => { drag = null; });
  g.addEventListener('dblclick', () => back.click());
  look();

  return {
    el: el('figure', { class: 'runtop' }, g, back, note),
    playing(on) { playing = on; if (on) byHand = false; },
    show(i) {
      showMap((scan?.t || []).filter((t) => t <= ts[i]).length);
      const x = xs[i], y = ys[i];
      if (x == null || y == null) { r2.setAttribute('visibility', 'hidden'); lidar.setAttribute('d', ''); return; }
      at = [x, y];
      if (view && !byHand && !drag) { view = followedView(view, x, y, playing); look(); }
      const yaw = yaws[i] ?? 0;
      r2.setAttribute('transform', `translate(${f(x)} ${f(-y)}) rotate(${f(-yaw * 180 / Math.PI)})`);
      r2.setAttribute('visibility', 'visible');
      const s = scanAt(scan, ts[i], mount);
      const p = s && poseAt(series, scan.t[s.i]);          // where R2 was at the scan, not at the cursor
      lidar.setAttribute('d', p ? toWorld(s.points, p.x, p.y, p.yaw).map(([px, py]) => `M${f(px)} ${f(-py)}h0`).join('') : '');
      note.textContent = s ? `From above · 1 m grid · lidar at ${scan.t[s.i].toFixed(0)} s` : 'From above · 1 m grid · no lidar in this run';
    },
  };
}
