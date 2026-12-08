// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Gestures, without the page (tested with node --test, test/gestureview.test.mjs): the gestures the
// dome camera knows, the actions a gesture can do (modes.yaml gestures.map, r2_nav/modes.py
// parse_action), which combos a gesture may press, and the line under the camera picture
// (/gestures/state, r2_nav gesture_core).
import { MODES, comboLabel } from './modesform.js';
import { MD_ACTIONS } from './shortcuts.js';

// r2_nav/modes.py GESTURES (HaGRID names); no_gesture is never mapped
export const GESTURES = ['one', 'two', 'three', 'four', 'five', 'like', 'dislike', 'ok', 'call'];
export const GESTURE_LABELS = {
  one: 'one (index finger up)', two: 'two (V sign)', three: 'three fingers', four: 'four fingers',
  five: 'five (open palm)', like: 'like (thumb up)', dislike: 'dislike (thumb down)', ok: 'ok (OK sign)',
  call: 'call (thumb and little finger)',
};
export const ACTION_KINDS = { none: 'nothing', come: 'Come here', combo: 'controller combo', md: 'MarcDuino command' };

/** 'combo:DOME_UP' -> {kind: 'combo', arg: 'DOME_UP'}; missing or 'none' -> {kind: 'none', arg: ''}. */
export function actionOf(text) {
  if (!text || text === 'none') return { kind: 'none', arg: '' };
  if (text === 'come') return { kind: 'come', arg: '' };
  const i = text.indexOf(':');
  const kind = text.slice(0, i);
  return kind === 'combo' || kind === 'md' ? { kind, arg: text.slice(i + 1) } : { kind: 'none', arg: '' };
}

/** The inverse of actionOf; a combo or command with nothing in it is 'none'. */
export function actionText({ kind, arg }) {
  if (kind === 'come') return 'come';
  if ((kind === 'combo' || kind === 'md') && String(arg || '').trim()) return `${kind}:${arg}`;
  return 'none';
}

/** The combos a gesture may press: the MarcDuino shortcuts (Remote -> Shortcuts) whose combo no
 * mode has (a mode would move R2: no movement from gestures except Come here; gestures' own would
 * switch it off). [{name, label, what}] in the firmware's order. */
export function gestureComboChoices(modes = {}) {
  const taken = new Set(MODES.map((m) => modes[m] && modes[m].combo).filter(Boolean));
  return Object.keys(MD_ACTIONS).filter((c) => !taken.has(c))
    .map((name) => ({ name, label: comboLabel(name), what: MD_ACTIONS[name] }));
}

const WHY = {
  'no face': 'no face (hands only count beside a face)',
  'no hand': 'no gesture: raise your hand beside your face',
  cooldown: 'wait a moment',
  'no dome angle': 'no dome angle (the dome tracker is not running)',
};

/** {text, cls, pct} for the line under the gestures camera's picture, or null. */
export function gestureView(s) {
  if (!s || !s.state) return null;
  const t = (x) => `Gestures: ${x}`;
  if (s.why) return { text: t(`${s.gesture || 'gesture'} not done: ${s.why}`), cls: 'bad', pct: 0 };
  if (s.state === 'holding') {
    const pct = Math.min(100, Math.round((s.held / s.need) * 100));
    return { text: t(`holding ${s.gesture} ${s.held.toFixed(1)} / ${s.need.toFixed(1)} s`), cls: 'warn', pct };
  }
  if (s.state === 'fired') return { text: t(`DONE ${s.last || s.gesture}`), cls: 'ok', pct: 100 };
  if (s.state === 'lower your hand') {
    return { text: t(`${s.last ? `done ${s.last} · ` : ''}lower your hand to do it again`), cls: 'ok', pct: 100 };
  }
  if (s.state === 'come here') return { text: t('Come here is on its way (back to gestures when it arrives)'), cls: 'ok', pct: 100 };
  if (s.state === 'waiting for the camera') return { text: t('waiting for the camera to look for hands'), cls: 'warn', pct: 0 };
  if (s.state === 'not mapped') return { text: t(`${s.gesture} has no action (Setup → Modes)`), cls: '', pct: 0 };
  return { text: t(WHY[s.state] || s.state), cls: '', pct: 0 };
}
