// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Motion -> Saved settings: how R2 moves, kept under a name, to go back to it when the new settings
// are worse. The Pi's side is /api/saved (r2_nav/saved_settings.py).
//   savedCard({ applied, pending }) -> { root, show(on) }   as driveCard's
//   the texts (pure): changeRows, needRestart
import { getJson, postJson } from './api.js';
import { el } from './dom.js';
import { renderCard } from './configshell.js';
import { confirmDialog, promptDialog } from './dialog.js';
import { settingRows } from './drivecal.js';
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
/** Settings the navigator only reads when it starts (the body's measures, the sounds, the map's). */
export const needRestart = (changes) => (changes || []).some(({ name }) => !FIELD.has(name) && !settingRows([{ name, now: 0, new: 0 }]).length);

export function savedCard({ applied, pending = () => false }) {
  const box = el('div', { class: 'savedcfg' });
  const card = renderCard({ title: 'Saved settings', icon: 'fa-bookmark', basic: [box],
    summary: 'Keep how R2 moves now under a name, and go back to it if the new settings are worse.',
    help: 'It keeps everything in Motion and what the drive calibration set. Loading one shows first what changes, and the settings of that moment are kept as Before the last load, so there is always a way back.' });
  let busy = false;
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
  async function loadOne(s) {
    if (unsavedFirst()) return;
    const rows = changeRows(s.changes);
    if (!(await confirmDialog({ title: `Load ${s.name}?`, icon: 'fa-bookmark', ok: 'Load',
      lines: [...rows.slice(0, 12).map((r) => `${r.label}: ${r.now} → ${r.saved}`), ...(rows.length > 12 ? [`and ${rows.length - 12} more`] : []), 'The settings of now are kept as Before the last load.'],
      warn: 'Try them in a clear place, with the controller in hand.' }))) return;
    act({ do: 'load', id: s.id }, async ({ changes }) => {
      await applied(changes.map((c) => c.name));
      if (needRestart(changes)) toast('Loaded. Restart ROS2D2 (Setup → System) to use all of it', 'warn', 9000);
      else toast('Loaded', 'ok');
    });
  }
  async function remove(s) {
    if (await confirmDialog({ title: `Delete ${s.name}?`, icon: 'fa-trash', ok: 'Delete', lines: ['The settings in use stay as they are.'] })) act({ do: 'delete', id: s.id });
  }
  function row(s) {
    const n = s.changes?.length;
    return el('tr', {}, el('td', {}, el('b', {}, s.name)), el('td', {}, s.at ? new Date(s.at * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '–'),
      el('td', {}, s.error ? el('span', { class: 'warn' }, s.error) : n ? `${n} ${n === 1 ? 'setting' : 'settings'} different` : el('span', { class: 'badge ok' }, 'In use')),
      el('td', {}, el('div', { class: 'toolbar' }, button('fa-rotate-left', 'Load', () => loadOne(s), { disabled: !n }),
        button('fa-trash', '', () => remove(s), { title: `Delete ${s.name}`, 'aria-label': `Delete ${s.name}` }))));
  }
  async function load() {
    const r = await getJson('api/saved');
    if (!r.ok) return box.replaceChildren(el('p', { class: 'hint warn' }, r.error));
    const list = r.data.saved;
    box.replaceChildren(el('div', { class: 'toolbar' }, button('fa-bookmark', 'Save as…', () => saveAs(list), { class: 'primary' })),
      list.length ? el('table', { class: 'runsensors' }, el('thead', {}, el('tr', {}, ['Name', 'Saved', 'Against now', ''].map((t) => el('th', {}, t)))), el('tbody', {}, list.map(row)))
        : el('p', { class: 'hint' }, 'Nothing saved yet. Save the ones that work before trying others.'));
  }
  return { root: card.root, setUnsaved: card.setUnsaved, show(is) { if (is) load(); } };
}
