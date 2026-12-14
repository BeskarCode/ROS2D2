// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The pure part of panel.js (no DOM, tested with node --test): where a window sits under the header, and
// which open window is on top (the one Esc closes).

/** Where a window sits so it never covers the header (and its STOP, which wraps to more lines on a narrow
 *  screen): px below the header, and the tallest it may be (it scrolls inside). */
export function panelBox(headerBottom, innerHeight, { gap = 8, minHeight = 200 } = {}) {
  const top = Math.round(headerBottom + gap);
  return { top, maxHeight: Math.max(minHeight, Math.round(innerHeight - top - gap)) };
}

/** The open windows in the order they were opened: the last one is on top. Opening one already open
 *  brings it to the top; closing one that is not open changes nothing. */
export function panelStack() {
  const list = [];
  const close = (p) => { const i = list.indexOf(p); if (i >= 0) list.splice(i, 1); };
  return {
    open(p) { close(p); list.push(p); },
    close,
    top: () => (list.length ? list[list.length - 1] : null),
    depth: () => list.length,
    all: () => [...list],
  };
}
