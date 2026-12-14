// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup → Cameras: the rehearsal of Come here's call (/come/preview, r2_nav come_core.StarePreview,
// the very same stare logic, driving nothing): is the stare being seen, and how far along.
import { formatCm } from './units.js';
const WHY = {
  'no face': 'no face',
  'not frontal': 'the face is not looking straight at the camera',
  'too far': 'too far for a call (how far: Setup → Modes)',
  'look away': 'called; look away before calling again',
  'no frontal data': 'this camera does not say whether a face looks straight at it',
  'no dome angle': 'no dome angle (the dome tracker is not running)',
};

/** {text, cls, pct} for the line under the come camera's picture, or null. */
export function stareView(s) {
  if (!s || !s.state) return null;
  const at = s.face_m != null ? ` · face at ${formatCm(s.face_m)}` : '';
  if (s.state === 'called') return { text: `Come here: CALLED${at}`, cls: 'ok', pct: 100 };
  if (s.state === 'staring') {
    const pct = Math.min(100, Math.round((s.stare / s.need) * 100));
    return { text: `Come here: staring ${s.stare.toFixed(1)} / ${s.need} s${at}`, cls: 'warn', pct };
  }
  const why = WHY[s.state] || s.state;
  return { text: `Come here: ${why}${s.state === 'look away' || s.state.startsWith('no ') ? '' : at}`, cls: '', pct: 0 };
}
