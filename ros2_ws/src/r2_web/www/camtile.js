// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The console's camera tiles: when a tile counts as OFFLINE and what the fps line says.
// A tile is alive while its camera_info arrives (camera_node sends it once a second while it
// captures), so a camera with no face detector running is not shown as unplugged.

/** How often the console takes a camera_info (ms): the camera sends one a second. */
export const INFO_THROTTLE_MS = 1000;
/** No camera_info nor picture for this long (ms): the tile says OFFLINE. */
export const TILE_OFFLINE_MS = 3000;

/** lastSeen: the newest of the last camera_info and the last faces message (ms), or null. */
export function tileOffline(lastSeen, now, limit = TILE_OFFLINE_MS) {
  return lastSeen == null || now - lastSeen > limit;
}

/** counts: faces messages per camera in the last second; 0 = that detector is idle. */
export function fpsText(counts) {
  return counts.length ? counts.map((n) => (n ? String(n) : '–')).join(' · ') + ' fps' : '– fps';
}

/** What a tile shows: the plain picture (no face detector needed) unless something uses the faces:
 *  tracking, a mode (face_watch), pixelate (never show unblurred faces) or "show faces". */
export function tileTopic(name, { trackOn = false, mode = '', pixelate = false, showFaces = false } = {}) {
  return trackOn || mode || pixelate || showFaces ? `/cameras/${name}/faces/image` : `/cameras/${name}/image_raw`;
}
