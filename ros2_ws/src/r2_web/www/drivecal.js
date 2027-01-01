// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Motion -> Drive calibration: guided tests the builder drives with the controller, one floor at a
// time; after each one, what was measured and "Happy with this?"; then the settings, now and new, and Apply.
// The Pi's side is /api/drive (r2_web/drive_api.py). R2 never moves by itself here.
//   driveCard({ applied, pending }) -> { root, show(on) }   applied(names): settings changed on the Pi;
//                                                           pending(): Motion has changes not saved
//   the texts (pure): valueRows, settingRows, nextTest, briefOf, liveRows, checkRows
// While a test records, what is measured and what has been seen of it come every POLL_MS and only those
// change on the screen: the drawing goes on and the buttons keep the focus.
import { getJson, postJson } from './api.js';
import { el } from './dom.js';
import { formatCm, formatCmPerS } from './units.js';
import { renderCard } from './configshell.js';
import { confirmDialog, promptDialog } from './dialog.js';
import { toast } from './savekey.js';
import { floorArt } from './driveart.js';

const POLL_MS = 400;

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

/** The settings the drive calibration sets, in the order they are shown. */
export const CALIBRATED = Object.keys(NAMES);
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
// by hand: the unit of the box and how many of it in the Pi's value (cm/s in m/s: 100)
const EDIT = { max_speed: ['cm/s', 100], accel: ['cm/s²', 100], decel: ['cm/s²', 100], max_turn_deg: ['°/s', 1], turn_accel_deg: ['°/s²', 1] };
/** [{ name, label, unit, value, min, max, usual }] of the settings to edit by hand, in the units of the page. */
export function editRows(settings) {
  return (settings || []).filter((x) => NAMES[x.name] && x.now != null).map(({ name, now, limits, usual }) => {
    const [unit, k] = EDIT[name] || ['', 1], ui = (x) => Math.round(x * k * 100) / 100;
    return { name, label: NAMES[name][0], unit, value: ui(now), min: ui(limits[0]), max: ui(limits[1]), usual: usual == null ? null : ui(usual) };
  });
}
/** What was typed -> { values (only the changed, as the Pi wants them), bad (the labels out of their limits) }. */
export function editedValues(rows, typed) {
  const values = {}, bad = [];
  for (const r of rows) {
    const text = String(typed[r.name] ?? r.value).trim().replace(',', '.'), x = text === '' ? NaN : Number(text);
    if (x === r.value) continue;
    if (!((x >= r.min && x <= r.max) || x === r.usual)) bad.push(r.label);
    else values[r.name] = Math.round(x / (EDIT[r.name]?.[1] || 1) * 10000) / 10000;
  }
  return { values, bad };
}
/** A floor in the list: its name, the tests kept, and whether its settings are the ones in use. */
export const floorText = (f, all, used) => `${f.name} (${f.tests} of ${all})${(used || []).includes(f.id) ? ' · in use' : ''}`;
/** The first test with nothing kept, or null when all are. */
export const nextTest = (tests, kept) => tests.find((t) => !kept?.[t.id])?.id ?? null;

const BRIEF = ['speed', 'back_speed', 'drive_start', 'back_start', 'rate', 'turn_start', 'radius', 'noise_v'];
/** The two figures of a test that matter most, in one line for the list. */
export const briefOf = (values) => BRIEF.filter((k) => values?.[k] != null).slice(0, 2).map((k) => `${VALUES[k][0]} ${VALUES[k][1](values[k])}`).join(' · ');
const sideOf = (x, text) => (Math.abs(x) < 0.03 ? text : `${text} ${x > 0 ? 'left' : 'right'}`);
/** [{ label, now }] of what is measured while it records; dashes until the lidar and the IMU speak. */
export function liveRows(live) {
  const v = live && live.speed != null ? live : null, show = (label, f) => ({ label, now: v ? f(v) : '–' });
  return [show('Speed', (x) => formatCmPerS(x.speed)), show('Turning', (x) => sideOf(x.rate, deg(Math.abs(x.rate)))),
    show('Turned', (x) => sideOf(x.turned_deg / 57.3, `${Math.round(Math.abs(x.turned_deg))}°`)), show('Moved', (x) => formatCm(x.moved)),
    show('Drive power', (x) => units(Math.abs(x.drive))), show('Turn power', (x) => units(Math.abs(x.turn)))];
}
const MARK = { ok: ['fa-circle-check', 'seen'], bad: ['fa-circle-xmark', 'not what was expected'], wait: ['fa-circle', 'not yet'] };
/** [{ what, state, icon, say }] of what a test expects: seen, not yet, or not that. */
export const checkRows = (checks) => (checks || []).map((c) => {
  const state = MARK[c.state] ? c.state : 'wait';
  return { what: c.what, state, icon: MARK[state][0], say: MARK[state][1] };
});

let floor = null;        // the one picked: the card is built again after an Apply
let wantEdit = false;    // opened from Saved settings to edit by hand

/** What the card shows when it opens next: a floor, or the settings in use to edit by hand. */
export function openDrive({ floor: id = null, edit = false }) {
  if (id) floor = id;
  wantEdit = edit;
}
/** The floor for repeating tests of some saved settings: the one with their name, or null (to make it). */
export const floorFor = (floors, name) => (floors || []).find((f) => f.name.toLowerCase() === name.trim().toLowerCase())?.id ?? null;
/** The name to save under: the calibration's, without its mark of edited. */
export const nameOf = (c) => String(c?.name || '').replace(/ \(edited\)$/, '');

export function driveCard({ applied, pending = () => false }) {
  const box = el('div', { class: 'drivecal' });
  const card = renderCard({ title: 'Drive calibration', icon: 'fa-gamepad', basic: [box],
    summary: 'You drive R2 as you like it to move; the automatic modes take its speed, its power and its smoothness.',
    help: 'Drive the tests with the controller, on the floor where R2 will move, with room all round. R2 does not move by itself here. '
      + 'After each one you see what was measured: keep it, or record it again. Each floor has its own set. The distances R2 keeps from people and things do not change.' });
  let editing = null;                                 // { name: text } while the settings are edited by hand
  let st = null, test = null, timer = null, busy = false, on = false, sig = '', asked = 0, last = null;
  const now = el('div', { class: 'drivelive' });      // what changes while it records

  async function load() {
    const mine = ++asked;                              // an answer overtaken by a later question is old
    let r = await getJson(`api/drive${floor ? `?floor=${encodeURIComponent(floor)}` : ''}`);
    if (!r.ok && floor) { floor = null; r = await getJson('api/drive'); }
    if (mine !== asked) return;
    if (!r.ok) { sig = ''; return box.replaceChildren(el('p', { class: 'hint warn' }, r.error)); }
    const first = r.data.recording?.floor || r.data.waiting?.floor || r.data.floors[0]?.id;
    if (!floor && first) { floor = first; return load(); }
    st = r.data;
    if (wantEdit) { editing = st.calibrated ? {} : null; wantEdit = false; }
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
  const start = (id) => { test = id; last = null; act({ do: 'start', floor, test: id }); };

  function floors() {
    const pick = el('select', { 'aria-label': 'Floor', disabled: !!st.recording, onchange: (e) => { floor = e.target.value; test = null; load(); } },
      st.floors.map((f) => el('option', { value: f.id, selected: f.id === floor }, floorText(f, st.tests.length, st.in_use))));
    const used = (st.in_use || []).includes(floor);
    return el('div', { class: 'toolbar' }, el('b', {}, 'Floor'), pick, el('span', { class: `badge ${used ? 'ok' : ''}`, role: 'status' }, used ? 'In use' : 'Not in use'), button('fa-plus', 'New floor', addFloor),
      button('fa-trash', 'Delete', async () => {
        if (await confirmDialog({ title: `Delete ${st.floor.name}?`, lines: ['Its tests are deleted. The settings in use stay as they are.'], ok: 'Delete', icon: 'fa-trash' })) act({ do: 'delete', floor }, () => { floor = null; });
      }, { disabled: !!st.recording }), calibrated());
  }
  function table(rows, old) {
    if (!rows.length) return '';
    const three = old && rows.some((r) => r.before != null);
    return el('table', { class: 'runsensors drivevals' },
      el('thead', {}, el('tr', {}, el('th', {}, ''), three ? el('th', {}, 'Kept') : null, el('th', {}, three ? 'New' : 'Measured'))),
      el('tbody', {}, rows.map((r) => el('tr', {}, el('td', {}, r.label), three ? el('td', {}, r.before ?? '–') : null, el('td', {}, r.now)))));
  }
  function checklist(checks) {
    return el('ul', { class: 'drivechecks' }, checkRows(checks).map((c) => el('li', { class: c.state }, el('i', { class: `fa-solid ${c.icon}`, role: 'img', 'aria-label': c.say }), c.what)));
  }
  function showLive() {
    const rec = st.recording;
    now.replaceChildren(el('div', { class: 'drivefigs' }, liveRows(rec.live).map((x) => el('div', {}, el('span', {}, x.label), el('b', {}, x.now)))), checklist(rec.checks),
      el('span', { class: 'badge bad' }, `Recording · ${Math.floor(rec.s)} s`));
  }
  function current() {
    const kept = st.floor.tests, w = st.waiting?.floor === floor ? st.waiting : null, rec = st.recording;
    const id = rec?.test || w?.test || test || nextTest(st.tests, kept) || st.tests[0].id;
    const t = st.tests.find((x) => x.id === id);
    const art = el('div', { class: 'driveart' });
    art.innerHTML = floorArt(id);
    const out = [el('p', { class: 'hint' }, `Test ${st.tests.indexOf(t) + 1} of ${st.tests.length}`), el('h3', {}, t.title), el('p', { class: 'ask' }, t.ask)], see = (...beside) => el('div', { class: 'drivesee' }, art, el('div', {}, beside));
    if (last && !rec && !w) out.unshift(el('p', { class: 'drivekept', role: 'status' }, el('i', { class: 'fa-solid fa-circle-check' }), `Kept: ${last}`));
    if (rec) { showLive(); out.push(see(now), el('div', { class: 'toolbar' }, button('fa-stop', 'Done', () => act({ do: 'stop' }), { class: 'primary' }),
      button('fa-xmark', 'Cancel', () => act({ do: 'discard' }))));
    } else if (w) {
      out.push(see(checklist(w.checks), table(valueRows(w.values, kept[id]?.values), kept[id])));
      if (w.ok) out.push(el('p', {}, el('b', {}, 'Happy with this?')), el('div', { class: 'toolbar' },
        button('fa-check', 'Keep', () => act({ do: 'keep' }, () => { last = `${t.title}. ${briefOf(w.values)}`; test = null; }), { class: 'primary' }), button('fa-rotate-right', 'Record again', () => start(id)),
        kept[id] ? button('fa-xmark', 'Leave the kept one', () => act({ do: 'discard' })) : null));
      else out.push(el('p', { class: 'hint warn', role: 'status' }, `Not good enough: ${w.why}`), el('div', { class: 'toolbar' }, button('fa-rotate-right', 'Record again', () => start(id), { class: 'primary' }),
        button('fa-xmark', kept[id] ? 'Leave the kept one' : 'Leave it', () => act({ do: 'discard' }))));
    } else {
      out.push(see(kept[id] ? table(valueRows(kept[id].values)) : ''));
      out.push(el('div', { class: 'toolbar' }, button('fa-circle', kept[id] ? 'Record again' : 'Record', () => start(id), { class: kept[id] ? '' : 'primary' })));
    }
    return el('div', { class: 'drivenow' }, out);
  }
  function tests() {
    const kept = st.floor.tests, locked = !!(st.recording || st.waiting), id = st.recording?.test || st.waiting?.test || test || nextTest(st.tests, kept) || st.tests[0].id;
    const done = st.tests.filter((t) => kept[t.id]).length;
    return el('div', { class: 'drivetests' }, el('b', {}, `${done} of ${st.tests.length} tests kept`), el('progress', { max: st.tests.length, value: done, 'aria-label': 'Tests kept' }), st.tests.map((t, n) => el('button', { type: 'button', class: t.id === id ? 'on' : '', disabled: locked, onclick: () => { test = t.id; last = null; draw(); } },
      el('i', { class: `fa-solid ${kept[t.id] ? 'fa-circle-check' : 'fa-circle-dot'}` }), el('span', {}, `${n + 1}. ${t.title}`, kept[t.id] ? el('small', {}, briefOf(kept[t.id].values)) : null))));
  }
  function results() {
    const rows = settingRows(st.floor.table);
    if (!rows.length) return el('p', { class: 'hint' }, 'The settings show here once a test is kept. The more tests, the more settings; the ones not measured stay as they are.');
    return el('div', { class: 'drivenew' }, el('h3', {}, `Settings from ${st.floor.name}`),
      el('table', { class: 'runsensors drivevals' }, el('thead', {}, el('tr', {}, el('th', {}, ''), el('th', {}, 'Now'), el('th', {}, 'New'))),
        el('tbody', {}, rows.map((r) => el('tr', {}, el('td', {}, r.label), el('td', {}, r.now), el('td', {}, r.same ? 'the same' : el('b', {}, r.next)))))),
      el('div', { class: 'toolbar' },
        button('fa-check', 'Apply', async () => {
          if (pending()) return toast('Motion has changes not saved: save them first', 'warn', 6000);
          if (await confirmDialog({ title: `Use the settings from ${st.floor.name}?`, ok: 'Apply', icon: 'fa-gamepad', lines: ['The automatic modes move R2 with them from now on. Undo brings the ones of now back.'], warn: 'Try them in a clear place, with the controller in hand.' }))
            act({ do: 'apply', floor }, async (d) => { await applied(st.floor.table.map((r) => r.name)); if (d.calibrated) toast('Applied', 'ok'); else toast(`Applied. ${d.missing} settings are still not measured: keep the rest of the tests and apply again, and the automatic modes will start`, 'warn', 9000); });
        }, { class: 'primary', disabled: !!st.recording || rows.every((r) => r.same) }),
        st.undo ? button('fa-rotate-left', `Undo (${st.undo})`, () => (pending() ? toast('Motion has changes not saved: save them first', 'warn', 6000) : act({ do: 'undo' }, async () => { await applied(st.settings.map((r) => r.name)); toast('The settings are as they were', 'ok'); }))) : null));
  }
  function calibrated() {
    const c = st.calibrated;
    return el('span', { class: c ? 'hint' : 'hint warn', role: 'status' }, c ? `R2 moves with the calibration: ${c.name}.`
      : 'R2 is not calibrated yet: it starts no automatic mode until all the tests are kept and applied.');
  }
  async function saveAs() {
    if (pending()) return toast('Motion has changes not saved: save them first', 'warn', 6000);
    const name = await promptDialog({ title: 'Save the settings in use', icon: 'fa-bookmark', ok: 'Save', value: nameOf(st.calibrated), lines: ['With the same name it replaces the saved ones.'] });
    if (!name) return;
    const list = await getJson('api/saved');
    if (!list.ok) return toast(list.error, 'bad', 6000);
    const same = list.data.saved.some((x) => x.name.toLowerCase() === name.toLowerCase());
    if (same && !(await confirmDialog({ title: `Replace ${name}?`, icon: 'fa-bookmark', ok: 'Replace', lines: ['There are settings with that name already.'] }))) return;
    const r = await postJson('api/saved', { do: 'save', name, replace: same });
    toast(r.ok ? `Saved: ${name}` : r.error, r.ok ? 'ok' : 'bad', 6000);
  }
  function byHand() {
    if (!st.calibrated) return '';
    if (!editing) return el('div', { class: 'toolbar' }, button('fa-bookmark', 'Save…', saveAs, { title: 'Keep the settings in use under a name (Saved settings)' }), button('fa-sliders', 'Edit by hand', () => { editing = {}; draw(); },
      { disabled: !!st.recording, title: 'For advanced users: the settings in use, one by one. At your own risk: nobody measures those values' }));
    const rows = editRows(st.settings);
    return el('div', {}, el('h3', {}, 'The settings in use, by hand'),
      el('p', { class: 'hint warn' }, 'At your own risk: nobody measured these on your droid. A wrong one can make R2 move too fast, in jerks, or stop late.'),
      el('table', { class: 'runsensors drivevals' }, el('thead', {}, el('tr', {}, el('th', {}, ''), el('th', {}, 'Value'), el('th', {}, 'From, to'))),
        el('tbody', {}, rows.map((r) => el('tr', {}, el('td', {}, r.label),
          el('td', {}, el('input', { type: 'text', inputmode: 'decimal', size: 6, 'aria-label': r.label, value: editing[r.name] ?? r.value, oninput: (e) => { editing[r.name] = e.target.value; } }), ` ${r.unit}`),
          el('td', {}, `${r.min} to ${r.max}${r.usual != null && (r.usual < r.min || r.usual > r.max) ? `, or ${r.usual}` : ''}`))))),
      el('div', { class: 'toolbar' }, button('fa-check', 'Use them', async () => {
        if (pending()) return toast('Motion has changes not saved: save them first', 'warn', 6000);
        const { values, bad } = editedValues(rows, editing), names = Object.keys(values);
        if (bad.length) return toast(`Out of its limits: ${bad.join(', ')}`, 'bad', 6000);
        if (!names.length) { editing = null; return draw(); }
        if (await confirmDialog({ title: 'Use these settings?', ok: 'Use them', icon: 'fa-sliders', lines: [...rows.filter((r) => r.name in values).map((r) => `${r.label}: ${r.value} → ${editing[r.name]} ${r.unit}`), 'Undo brings the ones of now back.'], warn: 'They are not measured: R2 may move faster, in jerks, or stop later than you expect. Try them in a clear place, away from people, with the controller in hand.' }))
          act({ do: 'edit', values }, async () => { editing = null; await applied(names); toast('In use', 'ok'); });
      }, { class: 'primary' }), button('fa-xmark', 'Cancel', () => { editing = null; draw(); })));
  }
  function draw() {
    clearInterval(timer);
    timer = null;
    if (on && st.recording) timer = setInterval(load, POLL_MS);
    const key = JSON.stringify([{ ...st, recording: st.recording && [st.recording.floor, st.recording.test] }, floor, test, last, !!editing]);
    if (key === sig) { if (st.recording) showLive(); return; }   // the same: do not take the focus away
    sig = key;
    if (!st.floors.length) return box.replaceChildren(el('p', {}, 'First, the floor R2 is on. Another one (carpet, grass, a sports hall) can have its own.'), button('fa-plus', 'New floor', addFloor, { class: 'primary' }));
    box.replaceChildren(floors(), el('div', { class: 'drivecols' }, tests(), current(), el('div', { class: 'drivenext' }, editing ? '' : results(), byHand())));
  }
  return { root: card.root, setUnsaved: card.setUnsaved, show(is) { on = is; if (is) { sig = ''; load(); } else { clearInterval(timer); timer = null; } } };
}
