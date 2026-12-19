// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The console's two views: Live (index.html: watch R2, nothing to send but STOP) and Setup
// (setup.html#<tab>[/<section>]). The old addresses lead to their new place (nav.html redirects).

/** Setup's tabs, most used first. */
export const SETUP_TABS = ['sensors', 'cameras', 'motion', 'modes', 'system', 'advanced'];

// old tab names -> where they live now
const OLD = { imu: ['sensors', 'imu'], file: ['advanced', 'file'], form: ['cameras', null], sim: ['advanced', 'sim'] };

/** Setup's tab and section from its address hash ('#imu', '#advanced/file'...); anything unknown: Cameras. */
export function setupRoute(hash) {
  const [t, s] = String(hash || '').replace(/^#/, '').split('/');
  if (OLD[t]) return { tab: OLD[t][0], section: s || OLD[t][1] };
  return SETUP_TABS.includes(t) ? { tab: t, section: s || null } : { tab: 'cameras', section: null };
}

/** Where an old page sends the browser (relative), or null when the page is already the new one. */
export function legacyRedirect(pathname, hash) {
  if (!/(^|\/)nav\.html$/.test(String(pathname || ''))) return null;
  return hash === '#settings' ? 'setup.html#motion' : './';
}

// The manual's heading for a Setup tab or section (GitHub's anchors of MANUAL.md / MANUAL_es.md)
const ANCHORS = {
  sensors: 'setup--sensors', imu: 'setup--sensors--imu', cameras: 'setup--cameras-and-dome',
  dome: 'setup--cameras-and-dome', motion: 'setup--motion', modes: 'setup--modes-and-controllers',
  system: 'setup--system', advanced: 'setup--advanced', file: 'setup--advanced', sim: 'setup--advanced',
};
export function MANUAL_ANCHOR(key) { return ANCHORS[key] || 'setup'; }
