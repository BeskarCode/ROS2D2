// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Goals: the trophies R2 has won driving by itself, by time and by distance in one run, his records
// and his days. The Pi keeps a line for each run for ever (~/r2_runs/log.json), also when its recording goes.
//   createGoalsTab({ openRun }) -> { show, hide }     openRun(id): shows that run in Runs
import { $, el } from './dom.js';
import { getJson } from './api.js';
import { formatFar } from './units.js';
import { longTime, runRow } from './runlogic.js';
import { FAR_GOALS, KEY, TIME_GOALS, byDay, goalText, leftText, records, total, trophies, valueText } from './goallogic.js';

const DAYS = 14;         // the last days with runs that the table shows

export function createGoalsTab({ openRun }) {
  const root = $('goals');
  const when = (r) => runRow(r).when;
  // a run: a link to it while its recording is still on the Pi
  const link = (r, text) => (r.here ? el('button', { type: 'button', class: 'linkish', title: 'See this run', onclick: () => openRun(r.id) }, text) : el('span', { title: 'Its recording is not on the Pi any more' }, text));

  function shelf(title, icon, key, runs, goals) {
    const all = trophies(runs, goals, key), next = all.find((t) => !t.won);
    return el('section', { class: 'shelf' }, el('h3', {}, el('i', { class: `fa-solid ${icon}` }), title),
      el('div', { class: 'trophies' }, all.map((t) => el('div', { class: `trophy${t.won ? ' won' : ''}` },
        el('i', { class: 'fa-solid fa-trophy', 'aria-hidden': 'true' }), el('b', {}, goalText(key, t.goal)),
        t.won ? el('small', {}, link(t.won, when(t.won)), ` · ${valueText(key, t.won[key])}`)
          : t === next ? el('small', {}, el('progress', { max: 1, value: t.part, 'aria-label': `${goalText(key, t.goal)}: how far the best run got` }), leftText(key, t.left))
            : el('small', {}, 'not yet')))));
  }
  const table = (head, rows) => el('table', { class: 'runsensors' }, el('thead', {}, el('tr', {}, head.map((h) => el('th', {}, h)))),
    el('tbody', {}, rows.map((r) => el('tr', {}, r.map((c) => el('td', {}, c))))));
  const best = (r, key, date) => (r ? el('span', {}, link(r, valueText(key, r[key])), date ? ` · ${when(r)}` : '') : '–');

  async function load() {
    const res = await getJson('api/goals');
    if (!res.ok) return root.replaceChildren(el('p', { class: 'bad' }, `Could not read the goals: ${res.error}`));
    const runs = res.data.runs;
    if (!runs.length) return root.replaceChildren(el('p', { class: 'muted' }, 'No trophies yet: they come with the runs R2 makes by himself (Go forward, Patrol, Explore…).'));
    const all = total(runs), fact = (big, small) => el('div', {}, el('b', {}, big), el('small', {}, small));
    return root.replaceChildren(
      el('div', { class: 'goaltotal' }, fact(longTime(all.s), 'by himself in all'), fact(formatFar(all.m), 'driven in all'), fact(String(all.runs), all.runs === 1 ? 'run' : 'runs')),
      el('p', { class: 'hint' }, 'Each trophy is for one run by himself, with nobody touching the controller. The simulator does not count.'),
      shelf('By himself, in one go', 'fa-stopwatch', KEY.time, runs, TIME_GOALS),
      shelf('Distance in one go', 'fa-route', KEY.far, runs, FAR_GOALS),
      el('div', { class: 'goalcols' },
        el('section', {}, el('h3', {}, 'Records'), table(['Mode', 'Longest', 'Furthest'], records(runs).map((r) => [r.mode, best(r.time, KEY.time, true), best(r.far, KEY.far, true)]))),
        el('section', {}, el('h3', {}, 'Days'), table(['Day', 'Runs', 'Time', 'Distance', 'Longest', 'Furthest'], byDay(runs).slice(0, DAYS).map((d) => [
          new Date(d.day).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }), String(d.runs), longTime(d.s), formatFar(d.m), best(d.time, KEY.time), best(d.far, KEY.far)])))));
  }
  return { show() { load(); }, hide() {} };
}
