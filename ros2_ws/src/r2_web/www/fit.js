// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// A panel whose content is a little taller than the room left shows it smaller instead of scrolling; never
// under LEAST, where the text is too small to read: then it scrolls as before. Only in the layout whose page
// never scrolls (setup.html: 1000 x 600 px or more).
//   fitPanel(panel, parts)   parts(): the elements to make smaller (its children by default)
//   nextZoom (pure)
const LEAST = 0.7;
const WIDE = '(min-width: 1000px) and (min-height: 600px)';

/** The zoom after trying `zoom`: the content's height and the room's, both measured with it. */
export const nextZoom = (zoom, content, room, least = LEAST) => (room <= 0 || content <= room + 1 ? zoom : Math.max(least, Math.floor(zoom * (room / content) * 200) / 200));

export function fitPanel(panel, parts = () => [...panel.children]) {
  const wide = matchMedia(WIDE);
  let asked = false, done = '';
  const seen = new ResizeObserver(() => ask());
  function fit() {
    asked = false;
    if (!panel.offsetParent) return;
    const all = parts();
    for (const e of all) { e.style.zoom = ''; seen.observe(e); }
    if (!wide.matches) return;
    let zoom = 1;
    for (let i = 0; i < 4; i++) {           // the text flows again with each zoom: a few tries
      const next = nextZoom(zoom, panel.scrollHeight, panel.clientHeight);
      if (next === zoom) break;
      zoom = next;
      for (const e of all) e.style.zoom = zoom;
    }
    done = sizes();
  }
  const sizes = () => [panel, ...parts()].map((e) => `${e.offsetWidth}x${e.offsetHeight}`).join();
  function ask() {
    if (asked) return;
    asked = true;
    requestAnimationFrame(() => { if (sizes() === done) asked = false; else fit(); });   // its own change is not news
  }
  seen.observe(panel);
  new MutationObserver(ask).observe(panel, { childList: true, subtree: true });
  wide.addEventListener('change', () => { done = ''; ask(); });
  ask();
}
