// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// What the Pi is (api/system → info.hardware, from r2_sensors.hardware): the profile for the header pill,
// the gate for Nav2 and the 3D render settings. No DOM; tested with node --test.
export const HARDWARE_URL = 'api/system';
export const PROFILE_LABELS = { pi4: 'Pi 4', pi5_8gb: 'Pi 5 8 GB', sim: 'Simulation' };

/** The whole api/system answer -> { profile, caps }; anything odd is { profile: null, caps: {} }. */
export function parseHardware(body) {
  const h = body && typeof body === 'object' && body.info && typeof body.info === 'object' ? body.info.hardware : null;
  if (!h || typeof h !== 'object' || typeof h.profile !== 'string') return { profile: null, caps: {} };
  return { profile: h.profile, caps: h.capabilities && typeof h.capabilities === 'object' ? h.capabilities : {} };
}

/** Only Nav2 can be off (and says why); every other function stays on, whatever the hardware. */
export function gate(hw, feature) {
  if (feature !== 'nav2') return { enabled: true, reason: '' };
  if (hw && hw.caps && hw.caps.nav2 === false) return { enabled: false, reason: 'needs Raspberry Pi 5' };
  if (!hw || !hw.caps || hw.caps.nav2 !== true) return { enabled: false, reason: 'checking the hardware…' };
  return { enabled: true, reason: '' };
}

/** How the 3D views create their renderer. The same for every quality today (the browser pays for it,
 *  not the Pi); here so a later change is made in one place. */
export function renderSettings(quality) {
  switch (quality) {
    case 'standard': return { pixelRatioMax: 2, antialias: true };
    case 'high': return { pixelRatioMax: 2, antialias: true };
    default: return { pixelRatioMax: 2, antialias: true };
  }
}

// The profile the header read, shared with whoever needs it (the 3D views, a later panel)
let current = null;
const watchers = [];
export function setHardware(hw) { current = hw; watchers.forEach((f) => f(hw)); }
/** Calls fn(hw) now if the profile is known, and on every later change. */
export function onHardware(fn) { watchers.push(fn); if (current) fn(current); }

/** Sets a renderer's pixel ratio from the profile (now, and when it arrives). Antialias is fixed at creation. */
export function applyPixelRatio(renderer, onChange = () => {}) {
  const set = (q) => {
    const v = Math.min(devicePixelRatio, renderSettings(q).pixelRatioMax);
    if (renderer.getPixelRatio() === v) return;   // setPixelRatio always resizes the canvas, which wipes it
    renderer.setPixelRatio(v);
    if (!building) onChange();   // not while the caller is still building its view (its draw may not exist yet)
  };
  let building = true;
  set(undefined);
  onHardware((hw) => set(hw.caps.web_3d_quality));
  building = false;
}
