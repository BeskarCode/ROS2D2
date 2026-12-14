// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// When the Navigation page's map and 3D view must draw again: only when something they show changed.
// No DOM; tested with node --test.

const isEmpty = (v) => (Array.isArray(v) ? v.length === 0
  : v != null && typeof v === 'object' && Object.getPrototypeOf(v) === Object.prototype && Object.keys(v).length === 0);

/** The same thing for a drawing: the same object, or both empty ([] and [], {} and {}). */
export function sameRef(a, b) {
  return a === b || (isEmpty(a) && isEmpty(b) && Array.isArray(a) === Array.isArray(b));
}

// pose and near are made new on every frame (interpolatedPose, nearestPoint): compare their numbers
function sameValues(p, q) {
  if (p === q) return true;
  if (!p || !q) return false;
  const kp = Object.keys(p);
  return kp.length === Object.keys(q).length && kp.every((k) => p[k] === q[k]);
}
const BY_VALUE = new Set(['pose', 'near']);

/** Is frame b drawn exactly like frame a (frameState() in navpage.js)? pose and near by their numbers, every
 *  other key by identity (or both empty). The trail grows in place, but only with a new pose. */
export function sameFrame(a, b) {
  if (!a || !b) return false;
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  for (const k of keys) {
    if (BY_VALUE.has(k) ? !sameValues(a[k], b[k]) : !sameRef(a[k], b[k])) return false;
  }
  return true;
}
