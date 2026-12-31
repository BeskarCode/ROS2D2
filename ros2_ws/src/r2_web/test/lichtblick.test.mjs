// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Live's "Open in Lichtblick": the link the app understands, the same path as the Pi's, and its help.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { LINKS_FILE, appLink, helpHtml, liveAddress, runLink } from '../www/lichtblick.js';

const read = (f) => readFileSync(new URL(f, import.meta.url), 'utf8');

test('the link opens the app already connected to the address the page came from', () => {
  const u = new URL(appLink('10.42.0.1:8080'));
  assert.equal(u.protocol, 'lichtblick:');
  assert.equal(u.searchParams.get('ds'), 'foxglove-websocket');
  assert.equal(u.searchParams.get('ds.url'), 'ws://10.42.0.1:8080/lichtblick');
  assert.ok(!appLink('a').includes('ds.url=ws://'));                 // encoded: a & or ? would cut it
});
test('the page and the Pi agree on the path', () => {
  assert.match(read('../r2_web/lichtblick.py'), /^PATH = "\/lichtblick"$/m);
  assert.ok(liveAddress('x').endsWith('/lichtblick'));
});
test("the help offers Windows' links file, and it is served", () => {
  assert.ok(helpHtml().includes(`href="${LINKS_FILE}" download`));
  assert.ok(existsSync(new URL(`../www/${LINKS_FILE}`, import.meta.url)));
  const cmd = read(`../www/${LINKS_FILE}`);
  assert.match(cmd, /HKCU\\Software\\Classes\\lichtblick/);
  assert.doesNotMatch(cmd, /HKLM|runas/i);                           // this user only, no administrator
});
test('the button is in Live, hidden until the Pi says it can', () => {
  assert.match(read('../www/index.html'), /id="lblick" hidden/);
  assert.match(read('../www/live.js'), /initLichtblick\(/);
});
test("Runs' button opens that run's recording, at an address that ends in .mcap", () => {
  const u = new URL(runLink('10.42.0.1:8080', '20261231-140719_forward'));
  assert.equal(u.searchParams.get('ds'), 'remote-file');
  assert.equal(u.searchParams.get('ds.url'), 'http://10.42.0.1:8080/api/runs/20261231-140719_forward/20261231-140719_forward.mcap');
  assert.match(read('../www/runs.js'), /openRun\(run\.id\)/);
});
