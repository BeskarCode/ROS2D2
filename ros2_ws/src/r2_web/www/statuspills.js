// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The header's status pills, the same on every page: real droid or simulation, the hardware, then ROS, Mega, Navs,
// Pico, Lidar, Camera, Mode, each as
// "Name: state" (green ok, amber so-so, red gone, grey not known yet). Pure: tested with node --test.
import { MODE_LABELS } from './modesform.js';
import { PROFILE_LABELS } from './hardware.js';

const FRESH_MS = 3000;

const pill = (key, icon, text, cls, title, href) => ({ key, icon, text, cls, title, href });

// The two PS3 Navs the Mega has (/mega/pads): real, the console's virtual one, or none
function navsPill(p) {
  const title = 'The controllers the Mega has: real PS3 Navs, or the virtual ones of the Remote window or the phone view';
  if (!p || !p.mega || p.supported === null || p.supported === undefined) return pill('navs', 'fa-gamepad', 'Navs: …', '', title);
  if (p.supported === false) return pill('navs', 'fa-gamepad', 'Navs: ?', '', `${title} (this Mega firmware does not report them)`);
  const n = ['F', 'D'].filter((k) => p[k] && p[k] !== 'none').length;
  const text = n ? `Navs: foot ${p.F} · dome ${p.D}` : 'Navs: none';
  return pill('navs', 'fa-gamepad', text, n === 2 ? 'ok' : n ? 'warn' : 'bad', title);
}

export function statusPills(s, now) {
  const fresh = (t) => t && now - t < FRESH_MS;
  const out = [];
  // first: the real droid or the simulation (s.run from api/system/mode), so no page leaves a doubt
  const runTitle = 'What ROS2D2 runs now: the real droid or the simulation (switch it in Setup → System)';
  out.push(s.run === 'sim' ? pill('run', 'fa-flask', 'SIMULATION', 'warn', runTitle, 'setup.html#system')
    : s.run === 'real' ? pill('run', 'fa-robot', 'REAL DROID', 'ok', runTitle, 'setup.html#system')
      : pill('run', 'fa-robot', 'Droid: …', '', runTitle, 'setup.html#system'));
  out.push(pill('hw', 'fa-server', PROFILE_LABELS[s.hw] ?? 'Hardware: …', PROFILE_LABELS[s.hw] ? 'ok' : '',
    'The computer ROS2D2 runs on: the Pi 4, the Pi 5 or the simulation'));
  out.push(pill('ros', 'fa-plug', `ROS: ${s.ros == null ? '…' : s.ros ? 'connected' : 'not connected'}`,
    s.ros == null ? '' : s.ros ? 'ok' : 'bad', 'The page talking to ROS on the Pi (rosbridge)'));
  out.push(pill('mega', 'fa-microchip', `Mega: ${s.mega == null ? '…' : s.mega ? 'connected' : 'not connected'}`,
    s.mega == null ? '' : s.mega ? 'ok' : 'bad', 'The Mega (ShadowMD) on the Pi\'s USB'));
  out.push(navsPill(s.pads));
  const picoOn = fresh(s.picoAt) && s.pico && s.pico.connected;
  out.push(pill('pico', 'fa-microchip', `Pico: ${s.picoAt == null ? '…' : picoOn ? (s.pico.firmware || 'connected') : 'not connected'}`,
    s.picoAt == null ? '' : picoOn ? 'ok' : 'bad',
    picoOn && s.pico.commit ? `The Pico sensor board · firmware ${s.pico.firmware} · ${s.pico.commit}` : 'The Pico sensor board', 'setup.html#system'));
  out.push(pill('lidar', 'fa-satellite-dish', `Lidar: ${s.scanAt == null ? '…' : fresh(s.scanAt) ? 'scanning' : 'no scans'}`,
    s.scanAt == null ? '' : fresh(s.scanAt) ? 'ok' : 'warn', 'The lidar\'s scans (/scan)', 'setup.html#sensors'));
  const cams = Object.values(s.cams || {});
  const live = cams.filter(fresh).length;
  let camText = 'Camera: none', camCls = '';
  if (cams.length === 1) { camText = `Camera: ${live ? 'online' : 'offline'}`; camCls = live ? 'ok' : 'bad'; }
  else if (cams.length > 1) { camText = `Cameras: ${live} of ${cams.length} online`; camCls = live === cams.length ? 'ok' : live ? 'warn' : 'bad'; }
  out.push(pill('cam', 'fa-video', camText, camCls, 'The cameras in cameras.yaml', 'setup.html#cameras'));
  let mode = 'off', modeCls = '';
  if (s.auto && s.mode) { mode = MODE_LABELS[s.mode] || s.mode; modeCls = 'ok'; }
  else if (s.track) { mode = 'face tracking'; modeCls = 'ok'; }
  out.push(pill('mode', 'fa-gamepad', `Mode: ${mode}`, modeCls, 'The automatic mode on, or face tracking (Setup → Modes)', 'setup.html#modes'));
  // only on the Console page, while its dome tracker turns a simulated dome (its Simulate box)
  if (s.simdome) out.push(pill('simdome', 'fa-flask', 'simulated dome', 'warn', 'The dome tracker turns a simulated dome (no Mega to turn the real one)'));
  return out;
}

const MANUAL = 'https://github.com/BeskarCode/ROS2D2/blob/main/MANUAL.md';
const PAGES = [
  { page: 'live', href: './', text: 'Live', icon: 'fa-eye', manual: 'live', title: 'Live: what R2 sees and does, its cameras and its warnings (only STOP sends anything)' },
  { page: 'setup', href: 'setup.html', text: 'Setup', icon: 'fa-gear', manual: 'setup', title: 'Setup: sensors, cameras and dome, motion, modes, system and advanced' },
];
const ALIASES = { console: 'live', nav: 'live' };     // the old page names

/** The header every desktop page shows (statusbar.js builds it): the ROS2D2 logo, the section links
 *  with the current one marked, the Manual at the part about this page, and the Astromech Spain logo.
 *  page: 'live' | 'setup' (the old 'console' and 'nav' are Live). */
export function headerParts(page) {
  const here = PAGES.find((p) => p.page === (ALIASES[page] || page)) || PAGES[0];
  return {
    logo: { src: 'ros2d2-logo.png', alt: 'ROS2D2', href: './' },
    astromech: { src: 'astromech-spain-logo.png', alt: 'Astromech Spain — Be happy and build droids' },
    links: [
      ...PAGES.map((p) => ({ href: p.href, text: p.text, icon: p.icon, on: p === here, title: p.title })),
      { href: `${MANUAL}#${here.manual}`, text: 'Manual', icon: 'fa-book', on: false, id: 'manual', external: true,
        title: 'The user manual on GitHub: what each part of this page does (opens a new tab)' },
    ],
  };
}

/** Seconds since the last /scan from a /web/heartbeat ({"t", "scan_age"}), or null (none yet, or an
 *  older heartbeat that was only the time). */
export function scanAgeOf(data) {
  try {
    const d = JSON.parse(data);
    return d && typeof d.scan_age === 'number' ? d.scan_age : null;
  } catch { return null; }   // not JSON: no scan age
}
