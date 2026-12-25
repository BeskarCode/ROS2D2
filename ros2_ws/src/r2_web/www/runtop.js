// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Runs: the run seen from above, in the odometry frame (north up): R2's whole path faint,
// R2 at the cursor with its safety circle, and the lidar points of the scan nearest that moment.
import { el } from './dom.js';
import { fitBox, poseAt, scanAt, toWorld } from './runlogic.js';

const SVG = 'http://www.w3.org/2000/svg';
const BODY_M = 0.30;                          // R2's body radius, as the simulator draws it
const svg = (tag, attrs = {}) => {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};
const f = (v) => v.toFixed(3);

/** The top view of a run. show(i) puts R2 and the lidar at sample i. */
export function makeTopView(series, scan, radius) {
  const xs = series.x || [], ys = series.y || [], yaws = series.yaw || [], ts = series.t || [];
  const box = fitBox(xs, ys);
  if (!box) {
    return { el: el('figure', { class: 'runtop empty' }, el('p', { class: 'muted' }, 'This run was recorded before the top view.')),
      show() {} };
  }
  // y is flipped (SVG grows down): a point (x, y) is drawn at (x, -y).
  const g = svg('svg', { viewBox: `${f(box.x0)} ${f(-(box.y0 + box.size))} ${f(box.size)} ${f(box.size)}`, class: 'runtopsvg',
    role: 'img', 'aria-label': 'The run from above: R2, its path and what the lidar saw' });
  let grid = '';
  for (let x = Math.ceil(box.x0); x <= box.x0 + box.size; x++) grid += `M${x} ${f(-(box.y0 + box.size))}V${f(-box.y0)}`;
  for (let y = Math.ceil(box.y0); y <= box.y0 + box.size; y++) grid += `M${f(box.x0)} ${-y}H${f(box.x0 + box.size)}`;
  g.append(svg('path', { d: grid, class: 'runtopgrid' }));
  const pts = [];
  for (let i = 0; i < xs.length; i++) if (xs[i] != null && ys[i] != null) pts.push(`${f(xs[i])},${f(-ys[i])}`);
  g.append(svg('polyline', { points: pts.join(' '), class: 'runtoppath' }));
  const lidar = svg('path', { d: '', class: 'runtoplidar' });
  const r2 = svg('g', { class: 'runtopr2', visibility: 'hidden' });
  if (radius != null) r2.append(svg('circle', { r: radius, class: 'runtopsafe' }));
  r2.append(svg('circle', { r: BODY_M, class: 'runtopbody' }), svg('line', { x1: 0, y1: 0, x2: BODY_M * 1.5, y2: 0, class: 'runtopheading' }));
  g.append(lidar, r2);
  const note = el('figcaption', { class: 'muted' }, 'From above · 1 m grid');

  return {
    el: el('figure', { class: 'runtop' }, g, note),
    show(i) {
      const x = xs[i], y = ys[i];
      if (x == null || y == null) { r2.setAttribute('visibility', 'hidden'); lidar.setAttribute('d', ''); return; }
      const yaw = yaws[i] ?? 0;
      r2.setAttribute('transform', `translate(${f(x)} ${f(-y)}) rotate(${f(-yaw * 180 / Math.PI)})`);
      r2.setAttribute('visibility', 'visible');
      const s = scanAt(scan, ts[i]);
      const p = s && poseAt(series, scan.t[s.i]);          // where R2 was at the scan, not at the cursor
      lidar.setAttribute('d', p ? toWorld(s.points, p.x, p.y, p.yaw).map(([px, py]) => `M${f(px)} ${f(-py)}h0`).join('') : '');
      note.textContent = s ? `From above · 1 m grid · lidar at ${scan.t[s.i].toFixed(0)} s` : 'From above · 1 m grid · no lidar in this run';
    },
  };
}
