// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// node --test ros2_ws/src/r2_web/test/*.mjs
// The console's windows open under the header, so its STOP is never covered (panel.js, panellogic.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { panelBox, panelStack } from '../www/panellogic.js';

const WWW = new URL('../www/', import.meta.url);
const src = (f) => readFileSync(new URL(f, WWW), 'utf8');

test('panelBox: under the header, scrolling inside, never shorter than 200 px', () => {
  assert.deepEqual(panelBox(60, 950), { top: 68, maxHeight: 874 });
  assert.deepEqual(panelBox(355, 844), { top: 363, maxHeight: 473 });     // a phone: the header wraps to many lines
  assert.deepEqual(panelBox(700, 800), { top: 708, maxHeight: 200 });
  assert.deepEqual(panelBox(60.4, 950.6, { gap: 0 }), { top: 60, maxHeight: 891 });
});

test('panelStack: Esc closes only the window on top, then the one under it', () => {
  const s = panelStack();
  assert.equal(s.top(), null);
  s.open('settings');
  s.open('confirm');
  assert.equal(s.top(), 'confirm');
  assert.equal(s.depth(), 2);
  s.close('confirm');
  assert.equal(s.top(), 'settings');
  s.close('settings');
  assert.equal(s.top(), null);
});

test('panelStack: opening one already open brings it to the top once; closing one in the middle keeps the order', () => {
  const s = panelStack();
  s.open('pi'); s.open('pico'); s.open('pi');
  assert.equal(s.depth(), 2);
  assert.equal(s.top(), 'pi');
  s.open('cam');
  s.close('pi');
  assert.equal(s.top(), 'cam');
  s.close('cam');
  assert.equal(s.top(), 'pico');
  s.close('nothing');                       // closing one not open changes nothing
  assert.equal(s.depth(), 1);
});

test('no window goes into the top layer over the header any more: no showModal( in www/*.js', () => {
  const files = readdirSync(WWW).filter((f) => f.endsWith('.js'));      // vendor/ is a folder: not listed here
  assert.deepEqual(files.filter((f) => src(f).includes('showModal(')), []);
});

test('every window opens through openPanel', () => {
  assert.match(src('dialog.js'), /import \{ openPanel \} from '\.\/panel\.js'/);
  assert.equal(src('dialog.js').match(/= openAnswer\(d, resolve/g).length, 2);     // confirmDialog and promptDialog
  assert.match(src('system.js'), /openPanel\(\$\('dlg-cam'\)/);
  assert.match(src('system.js'), /openPanel\(\$\(b\.dataset\.dlg\)/);
  assert.match(src('system.js'), /openPanel\(\$\('dlg-pico'\)/);              // also while flashing
  assert.match(src('navpage.js'), /openPanel\(\$\('settings'\)/);
  assert.doesNotMatch(src('navpage.js'), /key === 'Escape' && \$\('settings'\)/);   // one Esc handler for all, in panel.js
});

test('panel.js places from the real header, also on resize, and shows a backdrop below the header only', () => {
  const p = src('panel.js');
  assert.match(p, /querySelector\('header'\)/);
  assert.match(p, /getBoundingClientRect\(\)\.bottom/);
  assert.match(p, /addEventListener\('resize'/);
  assert.match(p, /\.show\(\)/);
  assert.match(p, /r2panel-bg/);
});

test('the header stays on screen and above every window', () => {
  const css = src('console.css');
  const z = Object.fromEntries([...css.matchAll(/--z-(\w+):\s*(\d+)/g)].map((m) => [m[1], Number(m[2])]));
  assert.ok(z.remote < z.modal && z.modal < z.header && z.header < z.offline, JSON.stringify(z));
  const header = css.match(/^header \{[^}]*\}/m)[0];
  assert.match(header, /position: sticky/);
  assert.match(header, /top: 0/);
  assert.match(header, /background: var\(--bg\)/);
  assert.match(header, /z-index: var\(--z-header\)/);
  assert.match(css, /\.r2panel-bg \{[^}]*z-index: var\(--z-modal\)/);
  assert.match(css, /\.r2remote \{[^}]*top: calc\(var\(--header-bottom/);   // the Remote opens under the header too
  assert.match(src('setup.html'), /\.viewer\.max \{[^}]*top: calc\(var\(--header-bottom/);
});

test('busyDialog: a modal while something runs, Esc does not close it; Adjust uses it', () => {
  assert.match(src('dialog.js'), /export function busyDialog\(/);
  assert.match(src('dialog.js'), /if \(!finished\) shown = openPanel\(d, \{ onClose: keep \}\)/);   // Esc opens it again
  assert.match(src('sensors.js'), /const busy = busyDialog\(\{/);
  assert.match(src('sensors.js'), /finally \{ busy\(\); \}/);
});
