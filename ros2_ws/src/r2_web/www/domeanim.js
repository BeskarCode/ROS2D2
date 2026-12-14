// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The 3D dome eases towards the latest estimate (it arrives ~15 times a second); `moving` says whether
// it still needs drawing, so the console can stop rendering once the dome has settled (node --test).

/** One easing step, the short way round. Within `eps` degrees it snaps to the target and stops. */
export function easeDome(shown, target, k = 0.35, eps = 0.05) {
  const diff = ((target - shown + 540) % 360) - 180;
  if (Math.abs(diff) < eps) return { shown: target, moving: false };
  return { shown: shown + diff * k, moving: true };
}
