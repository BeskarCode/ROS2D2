// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Motion -> Saved settings: how R2 moves, kept under a name, to go back to it when the new settings
// are worse. The Pi's side is /api/saved (r2_nav/saved_settings.py).
//   savedCard({ applied, pending, toDrive }) -> { root, show(on) }   as driveCard's; toDrive(): opens that card
//   the texts (pure): changeRows, needRestart
import { getJson, postJson } from './api.js';
import { el } from './dom.js';
import { renderCard } from './configshell.js';
import { confirmDialog, promptDialog } from './dialog.js';
import { CALIBRATED, floorFor, openDrive, settingRows } from './drivecal.js';
import { FIELDS, liveParam } from './navsettings.js';
import { toUi, uiScale } from './units.js';
import { toast } from './savekey.js';

// a setting's name on the Pi -> its field on the page (a pair has two: the first)
const FIELD = new Map([...FIELDS].reverse().map((f) => [liveParam({}, f.key).name, f]));
const plain = (v) => (v == null ? '–' : v === true ? 'on' : v === false ? 'off' : Array.isArray(v) ? v.join(' to ') || '–' : String(v));
function shown(f, v) {
  if (typeof v !== 'number' && !Array.isArray(v)) return plain(v);
  const n = (x) => Math.round(toUi(f, x) * 100) / 100;
  return `${Array.isArray(v) ? v.map(n).join(' to ') : n(v)} ${uiScale(f.unit).unit || ''}`.trim();
}
/** [{ label, now, saved }] of what loading would change. */
export function changeRows(changes) {
  return (changes || []).map(({ name, now, saved }) => {
    const f = FIELD.get(name), d = f ? null : settingRows([{ name, now, new: saved }])[0];
    if (d) return { label: d.label, now: d.now, saved: d.next };
    if (!f) return { label: name, now: plain(now), saved: plain(saved) };
    return { label: `${name.startsWith('wander.') ? 'Patrol: ' : name.startsWith('explore.') ? 'Explore: ' : ''}${f.label.replace(/, from$/, '')}`, now: shown(f, now), saved: shown(f, saved) };
  });
}
/** Two sets of settings ({ name: value }) side by side: { motors: [...], rest: [...] }, each row
 *  { label, a, b, same }. motors: the ones the drive calibration sets; rest: everything else in Motion. */
export function compareRows(a, b) {
  const row = (name) => {
    const [r] = changeRows([{ name, now: a[name], saved: b[name] }]), own = settingRows([{ name, now: a[name], new: b[name] }])[0];
    return { label: own ? own.label : r.label, a: r.now, b: r.saved, same: JSON.stringify(a[name] ?? null) === JSON.stringify(b[name] ?? null) };
  };
  const names = [...new Set([...Object.keys(a), ...Object.keys(b)])], of = (n) => CALIBRATED.includes(n);
  return { motors: CALIBRATED.filter((n) => names.includes(n)).map(row), rest: names.filter((n) => !of(n)).map(row) };
}
/** Settings the navigator only reads when it starts (the body's measures, the sounds, the map's). */
export const needRestart = (changes) => (changes || []).some(({ name }) => !FIELD.has(name) && !settingRows([{ name, now: 0, new: 0 }]).length);

/** An exported file's text -> { file } or { error }. */
export function readExport(text) {
  try {
    const file = JSON.parse(text);
    if (file && file.kind === 'ROS2D2 motion settings' && String(file.name || '').trim()) return { file };
  } catch { /* not JSON: said below */ }
  return { error: 'That file is not settings exported from ROS2D2' };
}

export function savedCard({ applied, pending = () => false, toDrive = () => {} }) {
  const box = el('div', { class: 'savedcfg' });
  const card = renderCard({ title: 'Saved settings', icon: 'fa-bookmark', basic: [box],
    summary: 'Keep how R2 moves now under a name, and go back to it if the new settings are worse.',
    help: 'It keeps everything in Motion and what the drive calibration set. Loading one shows first what changes, and the settings of that moment are kept as Before the last load, so there is always a way back.' });
  let busy = false;
  let view = null;                                   // { a, b, diff }: the ids looked at ('' = in use now)
  const unsavedFirst = () => pending() && (toast('Motion has changes not saved: save them first', 'warn', 6000), true);
  const button = (icon, text, onclick, more = {}) => el('button', { type: 'button', onclick, ...more }, el('i', { class: `fa-solid ${icon}` }), text);
  async function act(body, then) {
    if (busy) return;
    busy = true;
    const r = await postJson('api/saved', body);
    busy = false;
    if (!r.ok) toast(r.error, 'bad', 6000);
    else if (then) await then(r.data);
    await load();
  }
  async function saveAs(list) {
    if (unsavedFirst()) return;
    const name = (await promptDialog({ title: 'Save the settings of now', icon: 'fa-bookmark', ok: 'Save', lines: ['A name: Garden, good; Before calibrating…'] }) || '').trim();
    if (!name) return;
    const same = list.some((s) => s.name.toLowerCase() === name.toLowerCase());
    if (same && !(await confirmDialog({ title: `Replace ${name}?`, icon: 'fa-bookmark', ok: 'Replace', lines: ['There are settings with that name already.'] }))) return;
    act({ do: 'save', name, replace: same }, () => toast('Saved', 'ok'));
  }
  // then: what to do once they are in use (they may be already)
  async function loadOne(s, then = null) {
    if (unsavedFirst()) return;
    if (then && !s.changes.length) return then();
    const rows = changeRows(s.changes);
    if (!(await confirmDialog({ title: `Apply ${s.name}?`, icon: 'fa-bookmark', ok: 'Apply',
      lines: [...rows.slice(0, 12).map((r) => `${r.label}: ${r.now} → ${r.saved}`), ...(rows.length > 12 ? [`and ${rows.length - 12} more`] : []), 'The settings of now are kept as Before the last load.'],
      warn: 'Try them in a clear place, with the controller in hand.' }))) return;
    act({ do: 'load', id: s.id }, async ({ changes }) => {
      await applied(changes.map((c) => c.name));
      if (needRestart(changes)) toast('Applied. Restart ROS2D2 (Setup → System) to use all of it', 'warn', 9000);
      else toast('Applied', 'ok');
      if (then) await then();
    });
  }
  const edit = (s) => loadOne(s, () => { openDrive({ edit: true }); toDrive(); });
  // the tests repeated change only their settings; the rest stay as these have them
  const repeat = (s) => loadOne(s, async () => {
    const r = await getJson('api/drive');
    if (!r.ok) return toast(r.error, 'bad', 6000);
    let id = floorFor(r.data.floors, s.name);
    if (!id) {
      const made = await postJson('api/drive', { do: 'floor', name: s.name });
      if (!made.ok) return toast(made.error, 'bad', 6000);
      id = made.data.floor;
    }
    openDrive({ floor: id });
    toDrive();
    toast('Record the tests you want, Apply, and Save… with the same name', 'ok', 9000);
  });
  const exportOne = (s) => act({ do: 'export', id: s.id }, ({ file }) => {
    const a = el('a', { href: URL.createObjectURL(new Blob([`${JSON.stringify(file, null, 2)}\n`], { type: 'application/json' })), download: `ros2d2-${s.id}.json` });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  async function importFile(f, list) {
    const { file, error } = readExport(await f.text());
    if (error) return toast(error, 'bad', 6000);
    const same = list.some((s) => s.name.toLowerCase() === file.name.trim().toLowerCase());
    if (same && !(await confirmDialog({ title: `Replace ${file.name}?`, icon: 'fa-bookmark', ok: 'Replace', lines: ['There are settings with that name already.'] }))) return;
    const mine = !!file.calibrated && await confirmDialog({ title: 'Is it from this same droid?', icon: 'fa-file-import', ok: 'Yes, this droid', cancel: 'No, another one',
      lines: [`${file.name}, calibrated as ${file.calibrated.name}.`, 'Another droid has other motors and another size: with its settings, this one starts no automatic mode until it is calibrated.'] });
    act({ do: 'import', file, this_droid: mine, replace: same }, () => toast('Imported. Apply it to use it', 'ok'));
  }
  async function remove(s) {
    if (await confirmDialog({ title: `Delete ${s.name}?`, icon: 'fa-trash', ok: 'Delete', lines: ['The settings in use stay as they are.'] })) act({ do: 'delete', id: s.id });
  }
  function row(s) {
    const n = s.changes?.length;
    return el('tr', {}, el('td', {}, el('b', {}, s.name)), el('td', {}, s.at ? new Date(s.at * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '–'),
      el('td', {}, s.error ? el('span', { class: 'warn' }, s.error) : n ? `${n} ${n === 1 ? 'setting' : 'settings'} different` : el('span', { class: 'badge ok' }, 'In use')),
      el('td', {}, el('div', { class: 'toolbar' }, button('fa-check', 'Apply', () => loadOne(s), { disabled: !n }),
        button('fa-eye', 'View', () => { view = { a: s.id, b: '', diff: false }; draw(); }, { disabled: !!s.error, title: 'What it has, beside the settings in use or another one' }),
        button('fa-sliders', 'Edit by hand', () => edit(s), { disabled: !!s.error || !s.calibrated, title: 'Applies them and opens them to edit. At your own risk: nobody measures those values' }),
        button('fa-gamepad', 'Repeat tests', () => repeat(s), { disabled: !!s.error, title: 'Applies them and opens Drive calibration, to record again only the tests you want' }),
        button('fa-file-export', 'Export', () => exportOne(s), { disabled: !!s.error }),
        button('fa-trash', '', () => remove(s), { title: `Delete ${s.name}`, 'aria-label': `Delete ${s.name}` }))));
  }
  let data = null;
  async function load() {
    const r = await getJson('api/saved');
    if (!r.ok) return box.replaceChildren(el('p', { class: 'hint warn' }, r.error));
    data = r.data;
    draw();
  }
  function looked(list) {
    const good = list.filter((s) => s.values), ids = ['', ...good.map((s) => s.id)];
    if (!view || !ids.includes(view.a) || !ids.includes(view.b)) { view = null; return ''; }
    const valuesOf = (id) => (id ? good.find((s) => s.id === id).values : data.now || {});
    const pick = (side, label) => el('select', { 'aria-label': label, onchange: (e) => { view[side] = e.target.value; draw(); } },
      ids.map((id) => el('option', { value: id, selected: id === view[side] }, id ? good.find((s) => s.id === id).name : 'In use now')));
    const { motors, rest } = compareRows(valuesOf(view.a), valuesOf(view.b)), n = [...motors, ...rest].filter((r) => !r.same).length;
    const table = (title, rows) => {
      const list2 = view.diff ? rows.filter((r) => !r.same) : rows;
      return el('div', {}, el('h3', {}, title), list2.length ? el('div', { class: 'savedscroll' }, el('table', { class: 'runsensors drivevals' }, el('tbody', {}, list2.map((r) => el('tr', { class: r.same ? '' : 'differs' },
        el('td', {}, r.label), el('td', {}, r.a), el('td', {}, r.b)))))) : el('p', { class: 'hint' }, 'No differences.'));
    };
    return el('div', { class: 'savedview' }, el('div', { class: 'toolbar' }, pick('a', 'Settings on the left'), el('span', {}, 'beside'), pick('b', 'Settings on the right'),
      el('span', { class: 'badge', role: 'status' }, n ? `${n} different` : 'The same'),
      el('label', {}, el('input', { type: 'checkbox', checked: view.diff, onchange: (e) => { view.diff = e.target.checked; draw(); } }), ' Only what is different'),
      button('fa-xmark', 'Close', () => { view = null; draw(); })),
    el('div', { class: 'savedtwo' }, table('From the drive calibration', motors), table('Everything else in Motion', rest)));
  }
  function draw() {
    const list = data.saved;
    const pick = el('input', { type: 'file', accept: '.json,application/json', hidden: true, onchange: () => { if (pick.files[0]) importFile(pick.files[0], list); pick.value = ''; } });
    box.replaceChildren(el('div', { class: 'toolbar' }, button('fa-bookmark', 'Save as…', () => saveAs(list), { class: 'primary' }), button('fa-file-import', 'Import…', () => pick.click()), pick),
      list.length ? el('table', { class: 'runsensors' }, el('thead', {}, el('tr', {}, ['Name', 'Saved', 'Against now', ''].map((t) => el('th', {}, t)))), el('tbody', {}, list.map(row)))
        : el('p', { class: 'hint' }, 'Nothing saved yet. Save the ones that work before trying others.'), looked(list));
  }
  return { root: card.root, setUnsaved: card.setUnsaved, show(is) { if (is) load(); } };
}
