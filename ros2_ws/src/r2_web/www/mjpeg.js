// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// An MJPEG picture from web_video_server in an <img>. Asked for before the camera publishes
// (just after a restart), the server closes it and the <img> stays empty for good: so ask
// again every few seconds until the first picture arrives.
//
// A page nobody looks at (another browser tab in front, a locked phone) closes its streams after
// HIDDEN_MS and opens them again when it shows: an <img> keeps downloading off screen, and while a
// stream is open the camera node reads and decodes the camera's video, the face finder draws its
// boxes and compresses it again, and web_video_server sends it (~25 % of a Pi 4 core, 2026-12-07).
// The same for a stream in a hidden panel (Setup draws the camera cards at load, whichever tab is
// open: the camera was read for nobody on every Setup tab, 14-20 % of a core, 2026-12-24): it
// opens when its panel shows; the page calls syncStreams() after showing or hiding panels.
const HIDDEN_MS = 5000;
const streams = new Set();     // the <img>s showing a stream (or paused with one to come back to)
let paused = false;
let hideTimer = null;

/** web_video_server's address for a topic: compressed (the camera's own JPEG, no raw transfer nor
 *  a second encoding) unless asked otherwise. */
export function streamUrl(topic, { host = location.hostname, port = 8081, compressed = true } = {}) {
  return `http://${host}:${port}/stream?topic=${topic}` + (compressed ? '&type=ros_compressed' : '') +
    '&qos_profile=sensor_data';
}

/** Inside a hidden panel (an ancestor with the hidden attribute): nobody sees it. */
const offScreen = (img) => Boolean(img.closest && img.closest('[hidden]'));

export function showStream(img, url, everyMs = 3000) {
  img.dataset.stream = url;
  streams.add(img);
  if (paused || offScreen(img)) return;   // it opens when the page or its panel shows
  if (img.isConnected === false) {        // built off the page (setup.js render): decide once it is in
    setTimeout(() => { if (img.dataset.stream === url && img.isConnected) showStream(img, url, everyMs); }, 0);
    return;
  }
  img.src = url;
  let tries = 0;
  const check = () => {
    if (paused || offScreen(img) || !img.isConnected || img.dataset.stream !== url || img.naturalWidth > 0) return;
    img.src = `${url}&retry=${++tries}`;
    setTimeout(check, everyMs);
  };
  setTimeout(check, everyMs);
}

// Close the MJPEG connection (and stop asking again)
export function stopStream(img) {
  delete img.dataset.stream;
  streams.delete(img);
  img.src = '';
}

/** After panels were shown or hidden: open the streams that are now on screen, close the others
 *  (they keep their address, to open again). */
export function syncStreams() {
  if (paused) return;
  for (const img of [...streams]) {
    if (!img.dataset.stream) { streams.delete(img); continue; }
    if (offScreen(img)) img.src = '';
    else if (!img.src || !img.src.startsWith(img.dataset.stream)) showStream(img, img.dataset.stream);
  }
}

function pauseAll() {
  paused = true;
  for (const img of streams) img.src = '';
}

function resumeAll() {
  clearTimeout(hideTimer);
  if (!paused) return;
  paused = false;
  for (const img of [...streams]) {
    if (!img.isConnected || !img.dataset.stream) { streams.delete(img); continue; }
    showStream(img, img.dataset.stream);
  }
}

if (typeof document !== 'undefined') {
  document.addEventListener('visibilitychange', () => {
    clearTimeout(hideTimer);
    if (document.hidden) hideTimer = setTimeout(pauseAll, HIDDEN_MS); else resumeAll();
  });
}
