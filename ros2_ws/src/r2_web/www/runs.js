// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Runs: every automatic run the Pi recorded (run_recorder, ~/r2_runs/), newest first. A run
// opens its summary: why it ended, four graphs on one time axis (speed, turn, motor units, distances)
// with one line under the mouse across all four, and the timeline of what happened. Download bag
// gives the .mcap to replay on a PC (tools/replay_run.py); Keep saves it from the automatic clean-up.
import { $, el } from './dom.js';
import { getJson, postJson } from './api.js';
import { confirmDialog } from './dialog.js';
import { CONFIRM } from './confirms.js';
import { toast } from './savekey.js';
import { formatCm, formatCmPerS } from './units.js';
import { SERIES_COLOURS, duration, endText, eventsNear, indexAt, nearestRange, polyline, runRow, scale } from './runlogic.js';

const SVG = 'http://www.w3.org/2000/svg';
const W = 600, H = 90;                       // each graph's drawing box (the SVG scales to the panel's width)
const svg = (tag, attrs = {}) => {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};
const deg = (rad) => (rad == null ? '—' : `${Math.round(rad * 180 / Math.PI)}°/s`);
const num = (v) => (v == null ? '—' : String(Math.round(v)));

// The four graphs: [title, unit text, asked series, measured series, how a value reads]
const PANELS = [
  { key: 'speed', title: 'Speed', asked: ['v_want', 'asked'], measured: ['v_seen', 'measured (lidar)'], fmt: formatCmPerS },
  { key: 'turn', title: 'Turn', asked: ['w_want', 'asked'], measured: ['w_gyro', 'measured (IMU)'], fmt: deg },
  { key: 'units', title: 'Motor units', asked: ['drive', 'drive'], measured: ['turn', 'turn'], fmt: num },
  { key: 'dist', title: 'Distance ahead', asked: ['front_m', 'lidar ±30°'], measured: ['_near', 'nearest sensor'], fmt: formatCm },
];
const KIND_ICON = { nav: 'fa-route', stop: 'fa-hand', loop: 'fa-gauge-high', tx: 'fa-paper-plane', mega: 'fa-microchip', end: 'fa-flag-checkered' };

export function createRunsTab() {
  const root = $('runs');
  const list = el('div', { class: 'runlist', role: 'list' });
  const detail = el('div', { class: 'rundetail' }, el('p', { class: 'muted' }, 'Pick a run on the left.'));
  root.replaceChildren(el('div', { class: 'runcols' }, list, detail));
  let runs = [], openId = null, visible = false;

  async function load() {
    const res = await getJson('api/runs');
    if (!res.ok) {
      list.replaceChildren(el('p', { class: 'bad' }, `Could not read the runs: ${res.error}`));
      return;
    }
    runs = res.data.runs || [];
    drawList();
  }

  function drawList() {
    if (!runs.length) {
      list.replaceChildren(el('p', { class: 'muted' },
        'No runs yet. Every automatic mode is recorded from the moment it starts until it stops.'));
      return;
    }
    list.replaceChildren(...runs.map((run) => {
      const r = runRow(run);
      return el('button', { class: `runrow${run.id === openId ? ' sel' : ''}`, 'aria-current': run.id === openId ? 'true' : null, role: 'listitem', onclick: () => open(run.id) },
        el('span', { class: 'runwhen' }, r.when),
        el('span', { class: 'runmode' }, r.mode),
        el('span', { class: 'runmeta' }, `${r.duration} · ${r.distance} · ${r.size}`),
        el('span', { class: 'runend' }, r.ended),
        ...r.badges.map((b) => el('span', { class: `pill${b === 'kept' ? ' ok' : ''}` }, b)));
    }));
  }

  async function open(id) {
    openId = id;
    drawList();
    const run = runs.find((r) => r.id === id);
    if (!run || !run.ready) {
      detail.replaceChildren(el('p', { class: 'muted' }, 'This run is still being recorded or summarized.'));
      return;
    }
    detail.replaceChildren(el('p', { class: 'muted' }, 'Loading…'));
    const res = await getJson(`api/runs/${id}`);
    if (openId !== id) return;                 // another run was picked meanwhile
    if (!res.ok) {
      detail.replaceChildren(el('p', { class: 'bad' }, `Could not read this run: ${res.error}`));
      return;
    }
    drawDetail(run, res.data);
  }

  function buttons(run) {
    const keep = el('button', { onclick: async () => {
      const res = await postJson(`api/runs/${run.id}/keep`, { keep: !run.keep });
      if (!res.ok) return toast(res.error, 'bad', 5000);
      toast(run.keep ? 'No longer kept' : 'Kept: it is never removed to make room');
      await load();
      return open(run.id);
    } }, el('i', { class: `fa-solid ${run.keep ? 'fa-lock-open' : 'fa-lock'}` }), run.keep ? 'Unkeep' : 'Keep');
    const del = el('button', { class: 'danger', onclick: async () => {
      if (!await confirmDialog(CONFIRM.deleteRun)) return;
      const res = await postJson(`api/runs/${run.id}/delete`, {});
      if (!res.ok) return toast(res.error, 'bad', 5000);
      openId = null;
      detail.replaceChildren(el('p', { class: 'muted' }, 'Deleted.'));
      return load();
    } }, el('i', { class: 'fa-solid fa-trash' }), 'Delete');
    const bag = el('a', { class: 'btn', href: `api/runs/${run.id}/bag`, download: `${run.id}.mcap`,
      title: 'The whole recording (.mcap): replay it on a PC with tools/replay_run.py, or open it in Lichtblick (free, no account)' },
    el('i', { class: 'fa-solid fa-download' }), 'Download bag');
    return el('div', { class: 'runbtns' }, run.bag === false ? null : bag, keep, del);   // empty bag: nothing to download
  }

  function drawDetail(run, sum) {
    const h = sum.header || {}, se = sum.series || {}, events = sum.events || [];
    const ts = se.t || [];
    const data = { ...se, _near: nearestRange(se.ranges, ts.length) };
    const head = el('div', { class: 'runhead' },
      el('h3', {}, `${runRow(run).when} · ${h.mode || run.mode}`),
      el('p', {}, el('b', {}, 'Ended: '), endText(h.end_reason, h.last_why)),
      el('p', { class: 'muted' }, `${duration(h.duration_s)} · ${formatCm(h.distance_m)} driven · top speed ${formatCmPerS(h.max_speed_mps)}`
        + `${h.sim ? ' · simulator' : ''}${h.version ? ` · ${h.version}` : ''}`),
      h.recorder_error ? el('p', { class: 'warn' }, `Recorder: ${h.recorder_error}`) : null,
      buttons(run));

    const cursors = [], tip = el('div', { class: 'runtip', hidden: true });
    const timeline = el('ol', { class: 'runevents' }, ...events.map((e) => el('li', { dataset: { t: e.t, kind: e.kind } },
      el('i', { class: `fa-solid ${KIND_ICON[e.kind] || 'fa-circle'}` }),
      el('span', { class: 'runt' }, `${e.t.toFixed(1)} s`), el('span', {}, e.text))));

    const panels = PANELS.map((p) => {
      const a = data[p.asked[0]] || [], m = data[p.measured[0]] || [];
      const sc = scale([...a, ...m], H);
      const g = svg('svg', { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', class: 'rungraph', role: 'img',
        'aria-label': `${p.title}: ${p.asked[1]} and ${p.measured[1]} over the run` });
      if (sc.min < 0) g.append(svg('line', { x1: 0, x2: W, y1: sc.y(0), y2: sc.y(0), class: 'runzero' }));
      for (const [vals, colour] of [[a, SERIES_COLOURS.asked], [m, SERIES_COLOURS.measured]]) {
        for (const pts of polyline(ts, vals, W, H, sc)) g.append(svg('polyline', { points: pts, stroke: colour, class: 'runline' }));
      }
      const cur = svg('line', { y1: 0, y2: H, class: 'runcursor', visibility: 'hidden' });
      g.append(cur);
      cursors.push(cur);
      const key = (name, colour) => el('span', { class: 'runkey' }, el('i', { class: 'runswatch', style: { background: colour } }), name);
      return el('figure', { class: 'runpanel' },
        el('figcaption', {}, el('b', {}, p.title),
          key(p.asked[1], SERIES_COLOURS.asked), key(p.measured[1], SERIES_COLOURS.measured),
          el('span', { class: 'muted' }, `${p.fmt(sc.min)} … ${p.fmt(sc.max)}`)),
        g);
    });

    const graphs = el('div', { class: 'rungraphs' }, ...panels, tip);
    const span = (ts[ts.length - 1] - ts[0]) || 1;
    const at = (clientX) => {
      const box = graphs.querySelector('svg').getBoundingClientRect();
      return ts[0] + Math.min(1, Math.max(0, (clientX - box.left) / box.width)) * span;
    };
    graphs.addEventListener('pointermove', (ev) => {
      const i = indexAt(ts, at(ev.clientX));
      if (i < 0) return;
      const x = ((ts[i] - ts[0]) / span) * W;
      for (const c of cursors) { c.setAttribute('x1', x); c.setAttribute('x2', x); c.setAttribute('visibility', 'visible'); }
      const near = new Set(eventsNear(events, ts[i]));
      timeline.querySelectorAll('li').forEach((li, k) => li.classList.toggle('near', near.has(events[k])));
      const rows = PANELS.map((p) => `${p.title}: ${p.fmt(data[p.asked[0]]?.[i] ?? null)} / ${p.fmt(data[p.measured[0]]?.[i] ?? null)}`);
      const sensors = Object.entries(se.ranges || {}).map(([n, v]) => `${n} ${formatCm(v[i])}`);
      tip.replaceChildren(el('b', {}, `${ts[i].toFixed(1)} s${se.nav_state?.[i] ? ` · ${se.nav_state[i]}` : ''}`),
        ...rows.map((r) => el('div', {}, r)), ...(sensors.length ? [el('div', { class: 'muted' }, sensors.join(' · '))] : []));
      tip.hidden = false;
      const gb = graphs.getBoundingClientRect();
      const left = ev.clientX - gb.left;
      tip.classList.toggle('flip', left > gb.width * 0.6);
      tip.style.setProperty('--x', `${left}px`);
    });
    graphs.addEventListener('pointerleave', () => {
      for (const c of cursors) c.setAttribute('visibility', 'hidden');
      tip.hidden = true;
      timeline.querySelectorAll('li.near').forEach((li) => li.classList.remove('near'));
    });
    timeline.addEventListener('click', (ev) => {
      const li = ev.target.closest('li');
      if (!li) return;
      const x = ((Number(li.dataset.t) - ts[0]) / span) * W;
      for (const c of cursors) { c.setAttribute('x1', x); c.setAttribute('x2', x); c.setAttribute('visibility', 'visible'); }
    });
    detail.replaceChildren(head, graphs, el('h3', {}, 'What happened'), timeline);
  }

  return {
    show() { if (!visible) { visible = true; load(); } },
    hide() { visible = false; },
  };
}
