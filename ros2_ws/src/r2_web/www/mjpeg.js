// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// An MJPEG picture from web_video_server in an <img>. Asked for before the camera publishes
// (just after a restart), the server closes it and the <img> stays empty for good: so ask
// again every few seconds until the first picture arrives.
//
// A page nobody looks at (another browser tab in front, a locked phone) closes its streams after
// HIDDEN_MS and opens them again when it shows: an <img> keeps downloading off screen, and while a
// stream is open the camera node reads and decodes the camera's video, the face finder draws its
// boxes and compresses it again, and web_video_server sends it (~25 % of a Pi 4 core, 2026-12-07).
const HIDDEN_MS = 5000;
const streams = new Set();     // the <img>s showing a stream (or paused with one to come back to)
let paused = false;
let hideTimer = null;

export function showStream(img, url, everyMs = 3000) {
  img.dataset.stream = url;
  streams.add(img);
  if (paused) return;          // it opens when the page shows again
  img.src = url;
  let tries = 0;
  const check = () => {
    if (paused || !img.isConnected || img.dataset.stream !== url || img.naturalWidth > 0) return;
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
