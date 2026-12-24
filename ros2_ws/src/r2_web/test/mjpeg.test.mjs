// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';

// what mjpeg.js touches when it loads
globalThis.document ??= { addEventListener() {}, visibilityState: 'visible' };
globalThis.location ??= { hostname: 'r2pi' };

test('streams are compressed by default', async () => {
  const { streamUrl } = await import('../www/mjpeg.js');
  assert.equal(streamUrl('/cameras/cam1/image_raw', { host: 'r2' }),
    'http://r2:8081/stream?topic=/cameras/cam1/image_raw&type=ros_compressed&qos_profile=sensor_data');
  assert.equal(streamUrl('/x', { host: 'h', port: 9000, compressed: false }),
    'http://h:9000/stream?topic=/x&qos_profile=sensor_data');
});

// an <img> in a panel that can be hidden (setup.js shows one tab and hides the others)
function fakeImg(panel) {
  // as in a browser: off the page, closest() only sees the <img>'s own detached tree
  const img = { dataset: {}, src: '', naturalWidth: 1, isConnected: true };
  img.closest = (sel) => (sel === '[hidden]' && img.isConnected && panel.hidden ? panel : null);
  return img;
}

test('a stream in a hidden panel stays closed until the panel shows', async () => {
  const { showStream, syncStreams } = await import('../www/mjpeg.js');
  const panel = { hidden: true };
  const img = fakeImg(panel);
  showStream(img, 'http://r2:8081/stream?topic=/cameras/cam1/faces/image', 10);
  assert.equal(img.src, '');                    // the camera is not read for a tab nobody sees
  panel.hidden = false;
  syncStreams();
  assert.equal(img.src, 'http://r2:8081/stream?topic=/cameras/cam1/faces/image');
});

test('hiding the panel closes its stream, showing it again opens it', async () => {
  const { showStream, syncStreams } = await import('../www/mjpeg.js');
  const panel = { hidden: false };
  const img = fakeImg(panel);
  showStream(img, 'http://r2:8081/stream?topic=/x', 10);
  assert.equal(img.src, 'http://r2:8081/stream?topic=/x');
  panel.hidden = true;
  syncStreams();
  assert.equal(img.src, '');
  assert.equal(img.dataset.stream, 'http://r2:8081/stream?topic=/x');   // kept, to open it again
  panel.hidden = false;
  syncStreams();
  assert.equal(img.src, 'http://r2:8081/stream?topic=/x');
});

test('setup.js syncs the streams when it changes tab', async () => {
  const { readFileSync } = await import('node:fs');
  const t = readFileSync(new URL('../www/setup.js', import.meta.url), 'utf8');
  const body = t.slice(t.indexOf('function showTab('), t.indexOf('\n}\n', t.indexOf('function showTab(')));
  assert.ok(body.includes('syncStreams()'), 'showTab must call syncStreams() after hiding/showing the panels');
});

test('a card built off the page and then put in a hidden panel does not open its stream', async () => {
  // setup.js render(): showStream on the new card's <img>, then the card goes into #cams
  const { showStream } = await import('../www/mjpeg.js');
  const panel = { hidden: true };
  const img = fakeImg(panel);
  img.isConnected = false;
  showStream(img, 'http://r2:8081/stream?topic=/cameras/cam1/faces/image', 10);
  img.isConnected = true;                         // appended, into the hidden Cameras tab
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(img.src, '');
});
