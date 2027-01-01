// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Runs: every automatic run the Pi recorded (run_recorder, ~/r2_runs/), newest first, with a
// finder over them: a calendar of the days with runs, limits of distance and time, and the order. A run
// opens its summary: why it ended, four graphs on one time axis (speed, turn, motor units, distances)
// with one line under the mouse across all four, and the timeline of what happened. Download bag
// gives the .mcap to replay on a PC (tools/replay_run.py); Keep saves it from the automatic clean-up.
import { openRun } from './lichtblick.js';
import { foldable } from './sidefold.js';
import { $, el } from './dom.js';
import { getJson, postJson } from './api.js';
import { confirmDialog } from './dialog.js';
import { CONFIRM } from './confirms.js';
import { toast } from './savekey.js';
import { FAR_UNIT, formatCm, formatCmPerS, formatDriven } from './units.js';
import { frontFrom, lidarMount, loadText, totalRows, SERIES_COLOURS, arrowStep, decisionAt, decisionSegments, duration, endText, eventAt, eventsNear, indexAt, limitsText, sampleFrom, nearestRange, playClock, polyline,
  runRow, scale, sensorRows, FLOOR_FAR_X, WEEKDAYS, dayText, filterRuns, monthDays, runDate, sortRuns, splitAt } from './runlogic.js';
import { SENSOR_PALETTE } from './palette.js';
import { isFloor } from './sensormath.js';
import { stoppedText } from './livelogic.js';
import { makeTopView } from './runtop.js';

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
  // how many runs the Pi keeps (recorder.yaml): the older ones go by themselves after each run
  const maxRuns = el('input', { type: 'number', class: 'num', min: '1', max: '1000', step: '1', 'aria-label': 'Runs to keep' });
  const maxGb = el('input', { type: 'number', class: 'num', min: '0.1', max: '50', step: '0.5', 'aria-label': 'GB at most' });
  const saveLimits = el('button', { disabled: true, onclick: () => applyLimits() }, el('i', { class: 'fa-solid fa-floppy-disk' }), 'Save');
  const used = el('span', { class: 'muted' });
  for (const i of [maxRuns, maxGb]) i.addEventListener('input', () => { saveLimits.disabled = false; });
  const limitsRow = el('div', { class: 'runlimits', hidden: true, title: 'Older runs are deleted by themselves; the ones marked Keep never' },
    'Keep the newest', maxRuns, 'runs, at most', maxGb, 'GB', saveLimits, used);
  const totals = el('details', { class: 'runtotals', hidden: true });

  // The finder: which runs the list shows, and in what order. Everything here: /api/runs brings them all.
  let day = null, month = null;              // day: the one picked; month: its Date, the 1st (null until the runs are read)
  const limit = (label) => el('input', { type: 'number', min: '0', step: 'any', placeholder: label.startsWith('Least') ? 'min' : 'max', 'aria-label': label, oninput: () => drawFound() });
  const minM = limit('Least distance, in metres'), maxM = limit('Most distance, in metres');
  const minT = limit('Least time, in minutes'), maxT = limit('Most time, in minutes');
  const monthName = el('b', { 'aria-live': 'polite' });
  const turn = (by, icon, label) => el('button', { type: 'button', class: 'icon', 'aria-label': label, title: label,
    onclick: () => { month = new Date(month.getFullYear(), month.getMonth() + by, 1); drawMonth(); } }, el('i', { class: `fa-solid ${icon}` }));
  const before = turn(-1, 'fa-chevron-left', 'Month before'), after = turn(1, 'fa-chevron-right', 'Month after');
  const days = el('div', { class: 'rundays' });
  const finder = el('details', { class: 'runfinder', open: true, hidden: true },
    el('summary', {}, 'Find runs'),
    el('div', { class: 'runmonth' }, before, monthName, after), days,
    el('div', { class: 'runfilter' }, el('span', {}, 'Distance'), minM, '–', maxM, FAR_UNIT),
    el('div', { class: 'runfilter' }, el('span', {}, 'Time'), minT, '–', maxT, 'min'));
  const sortBy = el('select', { 'aria-label': 'Sort by', onchange: () => drawList() },
    ...[['date', 'Date'], ['distance', 'Distance'], ['time', 'Time']].map(([v, t]) => el('option', { value: v }, t)));
  const sortDown = el('select', { 'aria-label': 'Order', onchange: () => drawList() });
  const orderNames = () => {
    const was = sortDown.value || 'down';
    const [down, up] = { date: ['newest first', 'oldest first'], distance: ['longest first', 'shortest first'], time: ['longest first', 'shortest first'] }[sortBy.value];
    sortDown.replaceChildren(el('option', { value: 'down' }, down), el('option', { value: 'up' }, up));
    sortDown.value = was;
  };
  sortBy.addEventListener('change', orderNames);
  orderNames();
  const orderRow = el('div', { class: 'runfilter', hidden: true }, el('span', {}, 'Sort by'), sortBy, sortDown);
  const foundText = el('span', { class: 'muted', role: 'status' });
  const clear = el('button', { type: 'button', hidden: true, onclick: () => {
    day = null;
    for (const i of [minM, maxM, minT, maxT]) i.value = '';
    drawFound();
  } }, el('i', { class: 'fa-solid fa-xmark' }), 'Clear');
  const foundRow = el('div', { class: 'runfound', hidden: true }, foundText, clear);
  const side = el('aside', { class: 'side runside', dataset: { fold: 'runs-list', label: 'Runs' } },
    el('div', { class: 'sidehead' }, el('span', {}, 'Runs')), 
    el('div', { class: 'runpick' }, totals, limitsRow, finder), el('div', { class: 'runresults' }, orderRow, foundRow, list));
  root.replaceChildren(el('div', { class: 'runcols' }, side, detail));

  // The dividers, graphs | map and map / decision: drag them, arrows with the keyboard, a double click puts
  // them back. Kept in this browser; the variable is read by the page's grid (setup.html), which has its own default.
  // room: () => [start, end] in px of what the two sides share.
  function divider({ key, name, down, label, title, room }) {
    const at = (ev) => (down ? ev.clientY : ev.clientX);
    const bar = el('div', { class: `runsplit${down ? ' down' : ''}`, role: 'separator', tabindex: '0', 'aria-orientation': down ? 'horizontal' : 'vertical', 'aria-label': label,
      'aria-valuemin': '25', 'aria-valuemax': '80', title });
    function set(share, keep = true) {
      if (share == null) { detail.style.removeProperty(name); bar.removeAttribute('aria-valuenow'); }
      else { detail.style.setProperty(name, `${share / (100 - share)}fr`); bar.setAttribute('aria-valuenow', String(Math.round(share))); }
      if (!keep) return;
      try { if (share == null) localStorage.removeItem(key); else localStorage.setItem(key, String(share)); } catch { /* private mode */ }
    }
    try { const s = Number(localStorage.getItem(key)); if (s >= 25 && s <= 80) set(s, false); } catch { /* private mode */ }
    bar.addEventListener('pointerdown', (ev) => {
      if (ev.button) return;
      ev.preventDefault();                       // no text selected on the way
      bar.setPointerCapture(ev.pointerId);
      bar.focus({ preventScroll: true });
    });
    bar.addEventListener('pointermove', (ev) => { if (bar.hasPointerCapture(ev.pointerId)) set(splitAt(at(ev), ...room())); });
    bar.addEventListener('dblclick', () => set(null));
    bar.addEventListener('keydown', (ev) => {
      const by = down ? { ArrowUp: -1, ArrowDown: 1 }[ev.key] : arrowStep(ev);
      if (!by) return;
      ev.preventDefault();
      ev.stopPropagation();                      // the run's own arrows step its cursor
      const box = bar.getBoundingClientRect();
      const now = splitAt(down ? box.top + box.height / 2 : box.left + box.width / 2, ...room());
      set(Math.min(80, Math.max(25, now + 2 * by)));
    });
    return bar;
  }
  const box = (sel) => detail.querySelector(sel).getBoundingClientRect();
  const splitter = divider({ key: 'r2web.runs.split', name: '--graphs', down: false, label: 'Width of the graphs',
    title: 'Drag to make the graphs or the map wider · double click: as it was', room: () => [box('.rungraphs').left, box('.runview').right] });
  const mapSplitter = divider({ key: 'r2web.runs.mapsplit', name: '--map', down: true, label: 'Height of the map',
    title: 'Drag to make the map or the decision taller · double click: as it was', room: () => [box('.runview').top, box('.runview').bottom] });
  foldable(side);
  let runs = [], openId = null, visible = false, radius = null;   // radius: nav's safety_radius, null when unread
  let sensors = {};
  let floors = new Set();                                          // the sensors that look down at the floor

  // The open run's Play and arrow keys end with it: another run, a deleted one or another tab.
  let stopOpen = () => {};
  function closeDetail(...content) {
    stopOpen();
    stopOpen = () => {};
    detail.onkeydown = null;
    detail.replaceChildren(...content);
  }

  async function load() {
    const res = await getJson('api/runs');
    if (!res.ok) {
      list.replaceChildren(el('p', { class: 'bad' }, `Could not read the runs: ${res.error}`));
      return;
    }
    runs = res.data.runs || [];
    drawLimits(res.data.limits);
    drawTotals(res.data.totals);
    const nav = await getJson('api/nav');
    radius = Number.isFinite(nav.data?.nav?.safety_radius) ? nav.data.nav.safety_radius : null;
    const sens = await getJson('api/sensors');
    sensors = sens.data?.sensors || {};
    floors = new Set(Object.entries(sens.data?.sensors || {}).filter(([, s]) => isFloor(s)).map(([n]) => n));
    drawFound();
  }

  async function show() {
    await load();
    const last = sortRuns(runs.filter((r) => r.ready))[0];
    if (!visible || !last) return;
    if (byItself || !openId) { if (openId !== last.id || !detail.querySelector('.rungraphs')) await open(last.id, true); }
    else if (!detail.querySelector('.rungraphs')) await open(openId);       // asked for (Goals) before the runs were read
  }

  // What R2 has driven by itself since it is counted, also in runs that are no longer here.
  function drawTotals(t) {
    const rows = totalRows(t);
    totals.hidden = !rows.length;
    if (!rows.length) return;
    totals.replaceChildren(
      el('summary', { title: 'Everything R2 has driven by itself, also in runs already deleted. The simulator does not count.' },
        el('b', {}, 'By itself: '), `${rows[0].time} · ${rows[0].far}`),
      el('table', {}, el('thead', {}, el('tr', {}, ...['Mode', 'Runs', 'Time', 'Distance', 'Longest'].map((h) => el('th', {}, h)))),
        el('tbody', {}, ...rows.map((r) => el('tr', {}, ...[r.name, r.runs, r.time, r.far, r.longest].map((x) => el('td', {}, x)))))));
  }

  function drawLimits(l) {
    limitsRow.hidden = !l;
    if (!l) return;
    used.textContent = limitsText(l);
    if (saveLimits.disabled) { maxRuns.value = l.max_runs; maxGb.value = l.max_gb; }     // not over what is being typed
  }

  async function applyLimits() {
    const want = { max_runs: maxRuns.value === '' ? null : Number(maxRuns.value), max_gb: maxGb.value === '' ? null : Number(maxGb.value) };
    let remove = [];
    saveLimits.disabled = true;
    for (;;) {                                 // asked again if one more run came in while the question was open
      const res = await postJson('api/runs/limits', { ...want, remove });
      if (!res.ok) { saveLimits.disabled = false; return toast(res.error, 'bad', 6000); }
      if (!res.data.would_remove) {
        const gone = res.data.removed;
        toast(gone.length ? `Saved: ${gone.length} old run${gone.length === 1 ? '' : 's'} deleted` : 'Saved');
        if (gone.includes(openId)) { openId = null; closeDetail(el('p', { class: 'muted' }, 'Deleted.')); }
        return load();
      }
      remove = res.data.would_remove;           // newest first
      const day = (id) => runRow(runs.find((r) => r.id === id) || { id }).when;
      if (!await confirmDialog(CONFIRM.trimRuns(remove.length, day(remove.at(-1)), day(remove[0])))) {
        saveLimits.disabled = false;
        return undefined;
      }
    }
  }

  const typed = (input, factor = 1) => (input.value === '' ? null : Number(input.value) * factor);
  const limitsNow = () => ({ minM: typed(minM), maxM: typed(maxM), minS: typed(minT, 60), maxS: typed(maxT, 60) });
  const drawFound = () => { drawMonth(); drawList(); };

  // The month on screen: how many runs each day has (of those inside the limits), greener the more there are.
  function drawMonth() {
    const dates = runs.map(runDate).filter(Boolean).sort((a, b) => a - b);
    const today = new Date();
    if (!month) {
      if (!dates.length) return;
      month = new Date(dates.at(-1).getFullYear(), dates.at(-1).getMonth(), 1);
    }
    const index = (d) => d.getFullYear() * 12 + d.getMonth();
    before.disabled = index(month) <= index(dates[0] || today);
    after.disabled = index(month) >= Math.max(index(today), index(dates.at(-1) || today));
    const m = monthDays(filterRuns(runs, limitsNow()), month.getFullYear(), month.getMonth());
    monthName.textContent = m.title;
    const focused = days.contains(document.activeElement) ? document.activeElement.dataset.day : null;
    days.replaceChildren(
      ...WEEKDAYS.map((w) => el('span', { class: 'runweekday' }, w)),
      ...m.days.map((d, i) => el('button', { type: 'button', class: `runday${d.level ? ` l${d.level}` : ''}${d.key === day ? ' sel' : ''}`,
        dataset: { day: d.key }, disabled: !d.runs && d.key !== day, 'aria-pressed': String(d.key === day),
        'aria-label': `${dayText(d.key)}: ${d.runs} run${d.runs === 1 ? '' : 's'}`,
        style: i ? null : { gridColumnStart: String(m.lead + 1) },
        onclick: () => { day = day === d.key ? null : d.key; drawFound(); } },
      String(d.day), el('small', {}, d.runs ? String(d.runs) : ''))));
    if (focused) days.querySelector(`[data-day="${focused}"]`)?.focus();
  }

  function drawList() {
    for (const n of [finder, orderRow, foundRow]) n.hidden = !runs.length;
    if (!runs.length) {
      list.replaceChildren(el('p', { class: 'muted' },
        'No runs yet. Every automatic mode is recorded from the moment it starts until it stops.'));
      return;
    }
    const limits = limitsNow();
    const shown = sortRuns(filterRuns(runs, { day, ...limits }), sortBy.value, sortDown.value === 'down');
    foundText.textContent = `${shown.length} of ${runs.length} runs${day ? ` · ${dayText(day)}` : ''}`;
    clear.hidden = !day && Object.values(limits).every((v) => v == null);
    if (!shown.length) {
      list.replaceChildren(el('p', { class: 'muted' }, 'No run fits what you are looking for.'));
      return;
    }
    list.replaceChildren(...shown.map((run) => {
      const r = runRow(run);
      return el('button', { class: `runrow${run.id === openId ? ' sel' : ''}`, 'aria-current': run.id === openId ? 'true' : null, role: 'listitem', onclick: () => open(run.id) },
        el('span', { class: 'runwhen' }, r.when),
        el('span', { class: 'runmode' }, r.mode),
        el('span', { class: 'runmeta' }, `${r.duration} · ${r.distance} · ${r.size}`),
        el('span', { class: 'runend' }, r.ended),
        ...r.badges.map((b) => el('span', { class: `pill${b === 'kept' ? ' ok' : ''}` }, b)));
    }));
  }

  // byItself: the newest run, opened with the tab and not picked; a newer one takes its place the next time.
  let byItself = true;
  async function open(id, alone = false) {
    byItself = alone;
    openId = id;
    drawList();
    const run = runs.find((r) => r.id === id);
    if (!run || !run.ready) {
      closeDetail(el('p', { class: 'muted' }, 'This run is still being recorded or summarized.'));
      return;
    }
    const what = el('span', {}, 'Loading the run…'), bar = el('progress', { max: 1, 'aria-label': 'Loading the run' });
    closeDetail(el('div', { class: 'runload', role: 'status' }, el('p', {}, el('i', { class: 'fa-solid fa-spinner fa-spin' }), what), bar));
    const res = await getJson(`api/runs/${id}`, (n, all) => {
      const p = loadText(n, all);
      what.textContent = p.text;
      if (p.part != null) bar.value = p.part;
    });
    if (openId !== id) return;                 // another run was picked meanwhile
    if (!res.ok) {
      detail.replaceChildren(el('p', { class: 'bad' }, `Could not read this run: ${res.error}`));
      return;
    }
    what.textContent = 'Drawing the run…';
    bar.removeAttribute('value');
    await new Promise((r) => { setTimeout(r, 30); });       // long runs take a moment to draw: let it be seen first
    if (openId === id) drawDetail(run, res.data);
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
      closeDetail(el('p', { class: 'muted' }, 'Deleted.'));
      return load();
    } }, el('i', { class: 'fa-solid fa-trash' }), 'Delete');
    const bag = el('a', { class: 'btn', href: `api/runs/${run.id}/bag`, download: `${run.id}.mcap`,
      title: 'The whole recording (.mcap): replay it on a PC with tools/replay_run.py, or open it in Lichtblick (free, no account)' },
    el('i', { class: 'fa-solid fa-download' }), 'Download bag');
    const app = el('button', { type: 'button', onclick: () => openRun(run.id),
      title: 'Opens this run in the Lichtblick app of this computer (free, no account), read from the Pi' },
    el('i', { class: 'fa-solid fa-cube' }), 'Open in Lichtblick');
    return el('div', { class: 'runbtns' }, ...(run.bag === false ? [] : [app, bag]), keep, del);   // empty bag: nothing to download
  }

  function drawDetail(run, sum) {
    const h = sum.header || {}, se = sum.series || {}, events = sum.events || [];
    const ts = se.t || [];
    const ranges = se.ranges || {};
    const mount = lidarMount(h, sensors);
    const data = { ...se, _near: nearestRange(ranges, ts.length) };
    if (!h.lidar && sum.scan) data.front_m = frontFrom(ts, sum.scan, mount);     // it took the lidar as looking ahead
    const head = el('div', { class: 'runhead' },
      el('h3', {}, `${runRow(run).when} · ${h.mode || run.mode}`),
      el('p', {}, el('b', {}, 'Ended: '), endText(h.end_reason, h.last_why)),
      el('p', { class: 'muted' }, `${duration(h.duration_s)} · ${formatDriven(h.distance_m)} driven · top speed ${formatCmPerS(h.max_speed_mps)}`
        + `${h.sim ? ' · simulator' : ''}${h.version ? ` · ${h.version}` : ''}`),
      h.recorder_error ? el('p', { class: 'warn' }, `Recorder: ${h.recorder_error}`) : null,
      buttons(run));

    const cursors = [], listeners = [], tip = el('div', { class: 'runtip', hidden: true });
    const onCursor = (fn) => listeners.push(fn);
    const timeline = el('ol', { class: 'runevents' }, ...events.map((e) => el('li', { dataset: { t: e.t, kind: e.kind } },
      el('i', { class: `fa-solid ${KIND_ICON[e.kind] || 'fa-circle'}` }),
      el('span', { class: 'runt' }, `${e.t.toFixed(1)} s`), el('span', {}, e.text))));
    const span = (ts[ts.length - 1] - ts[0]) || 1;
    const xOf = (i) => ((ts[i] - ts[0]) / span) * W;
    const key = (name, colour) => el('span', { class: 'runkey' }, el('i', { class: 'runswatch', style: { background: colour } }), name);
    const graph = (label) => svg('svg', { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', class: 'rungraph', role: 'img', 'aria-label': label });
    const withCursor = (g) => {
      const cur = svg('line', { y1: 0, y2: H, class: 'runcursor', visibility: 'hidden' });
      g.append(cur);
      cursors.push(cur);
      return g;
    };

    // The decision strip: one segment per navigator state, stops in red; a click goes to its start.
    const segs = decisionSegments(ts, se.nav_state);
    const strip = el('div', { class: 'runstrip', role: 'list', 'aria-label': 'What the navigator decided, in order' },
      ...segs.map((s) => el('button', { class: `runseg${s.stop ? ' stop' : s.state === 'searching' ? ' search' : ''}`, role: 'listitem',
        style: { flexGrow: String(s.i1 - s.i0 + 1) }, title: `${s.state}${se.why?.[s.i0] ? `: ${se.why[s.i0]}` : ''}`,
        onclick: () => pin(s.i0) }, s.state)));

    const panels = PANELS.map((p) => {
      const a = data[p.asked[0]] || [], m = data[p.measured[0]] || [];
      const sc = scale([...a, ...m], H);
      const g = graph(`${p.title}: ${p.asked[1]} and ${p.measured[1]} over the run`);
      if (sc.min < 0) g.append(svg('line', { x1: 0, x2: W, y1: sc.y(0), y2: sc.y(0), class: 'runzero' }));
      for (const [vals, colour] of [[a, SERIES_COLOURS.asked], [m, SERIES_COLOURS.measured]]) {
        for (const pts of polyline(ts, vals, W, H, sc)) g.append(svg('polyline', { points: pts, stroke: colour, class: 'runline' }));
      }
      return el('figure', { class: 'runpanel' },
        el('figcaption', {}, el('b', {}, p.title),
          key(p.asked[1], SERIES_COLOURS.asked), key(p.measured[1], SERIES_COLOURS.measured),
          el('span', { class: 'muted' }, `${p.fmt(sc.min)} … ${p.fmt(sc.max)}`)),
        withCursor(g));
    });

    // One curve per distance sensor, the safety radius dashed; the legend switches each one.
    const names = Object.keys(ranges).sort();
    if (names.length) {
      const all = names.flatMap((n) => ranges[n]);
      const sc = scale(radius != null ? [...all, 0, radius] : [...all, 0], H);
      const g = graph('Each distance sensor over the run');
      if (radius != null) g.append(svg('line', { x1: 0, x2: W, y1: sc.y(radius), y2: sc.y(radius), class: 'runradius' }));
      const legend = names.map((n, k) => {
        const colour = SENSOR_PALETTE[k % SENSOR_PALETTE.length];
        const grp = svg('g', {});
        for (const pts of polyline(ts, ranges[n], W, H, sc)) grp.append(svg('polyline', { points: pts, stroke: colour, class: 'runline' }));
        g.append(grp);
        const b = el('button', { class: 'runkey runtoggle', 'aria-pressed': 'true', onclick: () => {
          const on = b.getAttribute('aria-pressed') !== 'true';
          b.setAttribute('aria-pressed', String(on));
          grp.setAttribute('visibility', on ? 'visible' : 'hidden');
        } }, el('i', { class: 'runswatch', style: { background: colour } }), n);
        return b;
      });
      panels.push(el('figure', { class: 'runpanel' },
        el('figcaption', {}, el('b', {}, 'Sensors (raw)'), ...legend,
          radius != null ? el('span', { class: 'muted' }, `dashed: safety radius ${formatCm(radius)}`) : null,
          el('span', { class: 'muted' }, `${formatCm(sc.min)} … ${formatCm(sc.max)}`)),
        withCursor(g)));
    }

    // The decision panel: what the navigator decided at the cursor and what each sensor measured.
    const decision = el('section', { class: 'rundecision', 'aria-live': 'polite' },
      el('p', { class: 'muted' }, 'Move over the graphs, or pick a decision, to see what R2 saw then.'));
    const val = (fmt, v) => (v == null ? '—' : fmt(v));
    // where to change what stopped it: the sensor's card, or the safety circle for the lidar and the memory
    const adjustLink = (name) => (name === 'lidar' || name === 'memory'
      ? el('a', { href: 'setup.html#motion' }, 'Adjust the safety circle in Setup → Motion')
      : el('a', { href: `setup.html#sensors/${name}` }, 'Adjust in Setup → Sensors'));
    // picked: the decision picked in the list; it may last less than a sample, so it is shown itself
    const drawDecision = (i, picked = null) => {
      const t = picked ? picked.t : ts[i];
      const d = picked || decisionAt(events, t);
      const why = picked ? picked.text : se.why?.[i] ?? d?.text ?? '';
      const chose = d && 'v' in d ? [d.v, d.w] : [se.v_want?.[i] ?? null, se.w_want?.[i] ?? null];
      const rows = sensorRows(d, ranges, i, radius, floors);
      const old = !d || !('raw' in d);
      decision.replaceChildren(...[
        el('h4', {}, `${t.toFixed(1)} s${picked ? '' : ` · ${se.nav_state?.[i] || '—'}`}`),
        why ? el('p', {}, why) : null,
        d?.stopped_by ? el('p', { class: 'runby' }, stoppedText(d.stopped_by), ' ', adjustLink(d.stopped_by.sensor)) : null,
        el('p', { class: 'muted' }, `Chose ${val(formatCmPerS, chose[0])}, ${deg(chose[1])} · did ${val(formatCmPerS, se.v_seen?.[i] ?? null)}, ${deg(se.w_gyro?.[i] ?? null)}`),
        rows.length ? el('table', { class: 'runsensors' },
          el('thead', {}, el('tr', {}, el('th', {}, 'Sensor'), el('th', {}, 'Raw'), el('th', {}, 'Filtered'), el('th', {}, 'Stops at'))),
          el('tbody', {}, ...rows.map((r) => el('tr', { class: `${r.limits ? 'lim' : ''}${r.inside ? ' in' : ''}`.trim() || null,
            title: r.limits ? 'This one stops R2' : r.inside ? 'Inside the safety radius' : null },
          el('td', {}, r.name), el('td', {}, val(formatCm, r.raw)), el('td', {}, val(formatCm, r.filtered)),
          el('td', {}, r.limit === 0 ? 'never' : r.band ? `< ${formatCm(r.band[0])} or > ${formatCm(r.band[1])}` : r.floor && r.limit != null ? `< ${formatCm(r.limit)} or > ${formatCm(r.limit * FLOOR_FAR_X)}` : val(formatCm, r.limit)))))) : null,
        old ? el('p', { class: 'muted' }, 'Filtered and stop distance: recorded before the decisions were kept.') : null,
      ].filter(Boolean));   // replaceChildren would write a null as "null"
    };

    // One cursor for everything: hover previews, a click pins, arrows step, play runs it.
    let pinned = null, pinnedEvent = null, cur = null, playing = null;
    // The list goes along with the cursor (only the list scrolls, never the page).
    function follow(li) {
      if (!li) return;
      const box = timeline.getBoundingClientRect(), row = li.getBoundingClientRect();
      timeline.scrollTop += row.top - box.top - (timeline.clientHeight - row.height) / 2;
    }
    function setCursor(i, picked = null) {
      if (i < 0 || i >= ts.length) return;
      cur = i;
      const x = xOf(i);
      for (const c of cursors) { c.setAttribute('x1', x); c.setAttribute('x2', x); c.setAttribute('visibility', 'visible'); }
      const near = new Set(eventsNear(events, ts[i]));
      const now = picked ? events.indexOf(picked) : eventAt(events, ts[i]);
      timeline.querySelectorAll('li').forEach((li, k) => {
        li.classList.toggle('near', near.has(events[k]));
        li.classList.toggle('now', k === now);
      });
      if (!picked) follow(timeline.children[Math.max(0, now)]);   // picked: it is under the pointer already
      drawDecision(i, picked);
      for (const fn of listeners) fn(i);
    }
    function pin(i, picked = null) { stopPlay(); pinned = i; pinnedEvent = picked; setCursor(i, picked); }

    const graphs = el('div', { class: 'rungraphs' }, ...panels, tip);
    const at = (clientX) => {
      const box = graphs.querySelector('svg').getBoundingClientRect();
      return ts[0] + Math.min(1, Math.max(0, (clientX - box.left) / box.width)) * span;
    };
    graphs.addEventListener('pointermove', (ev) => {
      if (playing) return;
      const i = indexAt(ts, at(ev.clientX));
      if (i < 0) return;
      setCursor(i);
      const rows = PANELS.map((p) => `${p.title}: ${p.fmt(data[p.asked[0]]?.[i] ?? null)} / ${p.fmt(data[p.measured[0]]?.[i] ?? null)}`);
      tip.replaceChildren(el('b', {}, `${ts[i].toFixed(1)} s${se.nav_state?.[i] ? ` · ${se.nav_state[i]}` : ''}`),
        ...rows.map((r) => el('div', {}, r)));
      tip.hidden = false;
      const gb = graphs.getBoundingClientRect();
      const left = ev.clientX - gb.left;
      tip.classList.toggle('flip', left > gb.width * 0.6);
      tip.style.setProperty('--x', `${left}px`);
    });
    graphs.addEventListener('click', (ev) => { const i = indexAt(ts, at(ev.clientX)); if (i >= 0) pin(i); });
    graphs.addEventListener('pointerleave', () => {
      tip.hidden = true;
      if (playing) return;
      if (pinned != null) return setCursor(pinned, pinnedEvent);
      for (const c of cursors) c.setAttribute('visibility', 'hidden');
      timeline.querySelectorAll('li.near, li.now').forEach((li) => li.classList.remove('near', 'now'));
    });
    timeline.addEventListener('click', (ev) => {
      const li = ev.target.closest('li');
      if (!li) return;
      const e = events[[...timeline.children].indexOf(li)];
      if (e.kind === 'nav' || e.kind === 'stop') pin(sampleFrom(ts, e.t), e);
      else pin(indexAt(ts, e.t));
    });

    const speed = el('select', { 'aria-label': 'Play speed' }, el('option', { value: '1' }, '1x'), el('option', { value: '2' }, '2x'));
    const play = el('button', { onclick: () => (playing ? stopPlay() : startPlay()) }, el('i', { class: 'fa-solid fa-play' }), 'Play');
    function startPlay() {
      if (!ts.length) return;
      const from = cur != null && cur < ts.length - 1 ? ts[cur] : ts[0];
      const clock = playClock(from, ts[ts.length - 1], Number(speed.value));
      clock.start(performance.now());
      top.playing(true);
      play.replaceChildren(el('i', { class: 'fa-solid fa-pause' }), 'Pause');
      const step = (now) => {
        if (!playing) return;
        pinned = indexAt(ts, clock.at(now));
        pinnedEvent = null;
        setCursor(pinned);
        if (clock.done(now)) return stopPlay();
        playing = requestAnimationFrame(step);
      };
      playing = requestAnimationFrame(step);
    }
    function stopPlay() {
      if (playing) { cancelAnimationFrame(playing); top.playing(false); }
      playing = null;
      play.replaceChildren(el('i', { class: 'fa-solid fa-play' }), 'Play');
    }
    speed.addEventListener('change', () => { if (playing) { stopPlay(); startPlay(); } });    // from where it is
    const tools = el('div', { class: 'runtools' }, play, speed,
      el('span', { class: 'muted' }, 'Click to pin a moment · ← → step one sample'));
    const top = makeTopView(se, sum.scan, radius, mount);
    onCursor(top.show);
    const view = el('div', { class: 'runview' }, top.el, mapSplitter, decision);
    detail.tabIndex = 0;
    detail.onkeydown = (ev) => {
      const by = arrowStep(ev);
      if (!by) return;
      ev.preventDefault();
      pin(Math.min(ts.length - 1, Math.max(0, (cur ?? -1) + by)));
    };
    stopOpen();
    stopOpen = stopPlay;
    const what = el('aside', { class: 'side right runwhat', dataset: { fold: 'runs-what', label: 'What happened' } },
      el('div', { class: 'sidehead' }, el('span', {}, 'What happened')), timeline);
    detail.replaceChildren(head, tools, view, strip, graphs, splitter, what);
    foldable(what);
    return { onCursor, view };
  }

  return {
    show() { if (!visible) { visible = true; show(); } },
    hide() { visible = false; stopOpen(); },
    open,
  };
}
