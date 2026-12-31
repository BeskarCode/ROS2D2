// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Motion -> Drive calibration: guided tests the builder drives with the controller, one floor at a
// time; after each one, what was measured and "Happy with this?"; then the settings, now and new, and Apply.
// The Pi's side is /api/drive (r2_web/drive_api.py). R2 never moves by itself here.
//   driveCard({ applied, pending }) -> { root, show(on) }   applied(names): settings changed on the Pi;
//                                                           pending(): Motion has changes not saved
//   the texts (pure): valueRows, settingRows, nextTest
import { getJson, postJson } from './api.js';
import { el } from './dom.js';
import { formatCm, formatCmPerS } from './units.js';
import { renderCard } from './configshell.js';
import { confirmDialog, promptDialog } from './dialog.js';
import { toast } from './savekey.js';

const deg = (r) => `${Math.round(r * 180 / Math.PI)}°/s`, units = (u) => `${Math.round(u)}`, s = (x) => `${x.toFixed(1)} s`;
const cmss = (a) => `${Math.round(a * 100)} cm/s²`;
// what of each test is worth showing: [label, format]; the rest stays in the recording
const VALUES = {
  speed: ['Speed', formatCmPerS], back_speed: ['Speed back', formatCmPerS], accel: ['Speeds up at', cmss], decel: ['Slows down at', cmss],
  drive_start: ['Power to start', units], back_start: ['Power to start back', units], drive_roll: ['Power to keep rolling', units],
  rate: ['Turns at', deg], turn_start: ['Power to start turning', units], turn_hold: ['Power to keep turning', units], turn_roll: ['Turn power', units],
  turned_deg: ['Turned', (d) => `${Math.round(d)}°`], radius: ['Radius', (m) => formatCm(m)], stuck_s: ['Pushed without turning', s],
  noise_v: ['Noise, speed', formatCmPerS], noise_w: ['Noise, turn', deg],
};
const NAMES = {
  max_speed: ['Speed', formatCmPerS], accel: ['Speeds up at', cmss], decel: ['Slows down at', cmss],
  max_turn_deg: ['Turning speed', (d) => `${Math.round(d)}°/s`], turn_accel_deg: ['Turn speeds up at', (d) => `${Math.round(d)}°/s²`],
  drive_units_per_mps: ['Drive power per 100 cm/s', units], turn_units_per_radps: ['Turn power per 57°/s', units],
  auto_start: ['A start begins at (power)', units], auto_turn_start: ['A turn begins at (power)', units],
  auto_turn_gentle: ['A turn goes gently from (power)', units], auto_creep_units: ['Holds back while turning (power)', units],
};

/** [{ label, now, before }] of a test's values; before: what was kept, null without it. */
export function valueRows(values, old = null) {
  return Object.entries(VALUES).filter(([k]) => values?.[k] != null)
    .map(([k, [label, f]]) => ({ label, now: f(values[k]), before: old && old[k] != null ? f(old[k]) : null }));
}
/** [{ label, now, next, same }] of the settings this floor would give. */
export function settingRows(table) {
  return (table || []).filter((r) => NAMES[r.name]).map((r) => {
    const [label, f] = NAMES[r.name], now = r.now == null ? '–' : f(r.now), next = f(r.new);
    return { label, now, next, same: now === next };
  });
}
/** The first test with nothing kept, or null when all are. */
export const nextTest = (tests, kept) => tests.find((t) => !kept?.[t.id])?.id ?? null;

let floor = null;        // the one picked: the card is built again after an Apply

export function driveCard({ applied, pending = () => false }) {
  const box = el('div', { class: 'drivecal' });
  const card = renderCard({ title: 'Drive calibration', icon: 'fa-gamepad', basic: [box],
    summary: 'You drive R2 as you like it to move; the automatic modes take its speed, its power and its smoothness.',
    help: 'Drive the tests with the controller, on the floor where R2 will move, with room all round. R2 does not move by itself here. '
      + 'After each one you see what was measured: keep it, or record it again. Each floor has its own set. The distances R2 keeps from people and things do not change.' });
  let st = null, test = null, timer = null, busy = false, on = false, sig = '';

  async function load() {
    let r = await getJson(`api/drive${floor ? `?floor=${encodeURIComponent(floor)}` : ''}`);
    if (!r.ok && floor) { floor = null; r = await getJson('api/drive'); }
    if (!r.ok) { sig = ''; return box.replaceChildren(el('p', { class: 'hint warn' }, r.error)); }
    const first = r.data.recording?.floor || r.data.waiting?.floor || r.data.floors[0]?.id;
    if (!floor && first) { floor = first; return load(); }
    st = r.data;
    draw();
  }
  async function act(body, then) {
    if (busy) return;
    busy = true;
    const r = await postJson('api/drive', body);
    busy = false;
    if (!r.ok) toast(r.error, 'bad', 6000);
    else if (then) await then(r.data);
    await load();
  }
  async function addFloor() {
    const name = await promptDialog({ title: 'A new floor', icon: 'fa-layer-group', ok: 'Add', lines: ['Its name: Garden, Home, Event…'] });
    if (name) act({ do: 'floor', name }, (d) => { floor = d.floor; test = null; });
  }
  const button = (icon, text, onclick, more = {}) => el('button', { type: 'button', onclick, ...more }, el('i', { class: `fa-solid ${icon}` }), text);
  const start = (id) => { test = id; act({ do: 'start', floor, test: id }); };

  function floors() {
    const pick = el('select', { 'aria-label': 'Floor', disabled: !!st.recording, onchange: (e) => { floor = e.target.value; test = null; load(); } },
      st.floors.map((f) => el('option', { value: f.id, selected: f.id === floor }, `${f.name} (${f.tests} of ${st.tests.length})`)));
    return el('div', { class: 'toolbar' }, el('b', {}, 'Floor'), pick, button('fa-plus', 'New floor', addFloor),
      button('fa-trash', 'Delete', async () => {
        if (await confirmDialog({ title: `Delete ${st.floor.name}?`, lines: ['Its tests are deleted. The settings in use stay as they are.'], ok: 'Delete', icon: 'fa-trash' })) act({ do: 'delete', floor }, () => { floor = null; });
      }, { disabled: !!st.recording }));
  }
  function table(rows, old) {
    const three = old && rows.some((r) => r.before != null);
    return el('table', { class: 'runsensors' },
      el('thead', {}, el('tr', {}, el('th', {}, ''), three ? el('th', {}, 'Kept') : null, el('th', {}, three ? 'New' : 'Measured'))),
      el('tbody', {}, rows.map((r) => el('tr', {}, el('td', {}, r.label), three ? el('td', {}, r.before ?? '–') : null, el('td', {}, r.now)))));
  }
  function current() {
    const kept = st.floor.tests, w = st.waiting?.floor === floor ? st.waiting : null, rec = st.recording;
    const id = rec?.test || w?.test || test || nextTest(st.tests, kept) || st.tests[0].id;
    const t = st.tests.find((x) => x.id === id);
    const out = [el('h3', {}, t.title), el('p', { class: 'ask' }, t.ask)];
    if (rec) out.push(el('div', { class: 'toolbar' }, button('fa-stop', 'Done', () => act({ do: 'stop' }), { class: 'primary' }),
      button('fa-xmark', 'Cancel', () => act({ do: 'discard' })), el('span', { class: 'badge bad', role: 'status' }, `Recording · ${Math.floor(rec.s)} s`)));
    else if (w) {
      out.push(table(valueRows(w.values, kept[id]?.values), kept[id]));
      if (w.ok) out.push(el('p', {}, el('b', {}, 'Happy with this?')), el('div', { class: 'toolbar' },
        button('fa-check', 'Keep', () => act({ do: 'keep' }, () => { test = null; }), { class: 'primary' }), button('fa-rotate-right', 'Record again', () => start(id)),
        kept[id] ? button('fa-xmark', 'Leave the kept one', () => act({ do: 'discard' })) : null));
      else out.push(el('p', { class: 'hint warn', role: 'status' }, `Not good enough: ${w.why}`), el('div', { class: 'toolbar' }, button('fa-rotate-right', 'Record again', () => start(id), { class: 'primary' }),
        button('fa-xmark', kept[id] ? 'Leave the kept one' : 'Leave it', () => act({ do: 'discard' }))));
    } else {
      if (kept[id]) out.push(table(valueRows(kept[id].values)));
      out.push(el('div', { class: 'toolbar' }, button('fa-circle', kept[id] ? 'Record again' : 'Record', () => start(id), { class: kept[id] ? '' : 'primary' })));
    }
    return el('div', { class: 'drivenow' }, out);
  }
  function tests() {
    const kept = st.floor.tests, locked = !!(st.recording || st.waiting), id = st.recording?.test || st.waiting?.test || test || nextTest(st.tests, kept) || st.tests[0].id;
    return el('div', { class: 'drivetests' }, st.tests.map((t) => el('button', { type: 'button', class: t.id === id ? 'on' : '', disabled: locked, onclick: () => { test = t.id; draw(); } },
      el('i', { class: `fa-solid ${kept[t.id] ? 'fa-circle-check' : 'fa-circle-dot'}` }), t.title)));
  }
  function results() {
    const rows = settingRows(st.floor.table);
    if (!rows.length) return el('p', { class: 'hint' }, 'The settings show here once a test is kept. The more tests, the more settings; the ones not measured stay as they are.');
    return el('div', {}, el('h3', {}, `Settings from ${st.floor.name}`),
      el('table', { class: 'runsensors' }, el('thead', {}, el('tr', {}, el('th', {}, ''), el('th', {}, 'Now'), el('th', {}, 'New'))),
        el('tbody', {}, rows.map((r) => el('tr', {}, el('td', {}, r.label), el('td', {}, r.now), el('td', {}, r.same ? 'the same' : el('b', {}, r.next)))))),
      el('div', { class: 'toolbar' },
        button('fa-check', 'Apply', async () => {
          if (pending()) return toast('Motion has changes not saved: save them first', 'warn', 6000);
          if (await confirmDialog({ title: `Use the settings from ${st.floor.name}?`, ok: 'Apply', icon: 'fa-gamepad', lines: ['The automatic modes move R2 with them from now on. Undo brings the ones of now back.'], warn: 'Try them in a clear place, with the controller in hand.' }))
            act({ do: 'apply', floor }, async () => { await applied(st.floor.table.map((r) => r.name)); toast('Applied', 'ok'); });
        }, { class: 'primary', disabled: !!st.recording || rows.every((r) => r.same) }),
        st.undo ? button('fa-rotate-left', `Undo (${st.undo})`, () => (pending() ? toast('Motion has changes not saved: save them first', 'warn', 6000) : act({ do: 'undo' }, async () => { await applied(st.floor.table.map((r) => r.name)); toast('The settings are as they were', 'ok'); }))) : null));
  }
  function draw() {
    clearInterval(timer);
    timer = null;
    if (on && st.recording) timer = setInterval(load, 1000);
    const now = JSON.stringify([{ ...st, recording: st.recording && [st.recording.test, Math.floor(st.recording.s)] }, floor, test]);
    if (now === sig) return;                         // the same: do not take the focus away
    sig = now;
    if (!st.floors.length) return box.replaceChildren(el('p', {}, 'First, the floor R2 is on. Another one (carpet, grass, a sports hall) can have its own.'), button('fa-plus', 'New floor', addFloor, { class: 'primary' }));
    box.replaceChildren(floors(), el('div', { class: 'drivecols' }, tests(), current()), results());
  }
  return { root: card.root, setUnsaved: card.setUnsaved, show(is) { on = is; if (is) { sig = ''; load(); } else { clearInterval(timer); timer = null; } } };
}
