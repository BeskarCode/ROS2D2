// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The moving drawing of each drive calibration test: R2 from above, the arrows on the floor it has to
// follow, and the stick. Pure: floorArt(id) gives the SVG as text. The styles are .floorart in setup.html.
const UP = 'M100 128V34';
// path: the way on the floor; s: seconds of one go; stick: where it is pushed (x right, y up, -1..1);
// spin: 1 left, -1 right, turning on the spot; back: R2 goes along it backwards
const ART = {
  still: { stick: [0, 0], s: 0 },
  start: { path: 'M100 118V68', s: 6, stick: [0, 0.4] },
  straight: { path: UP, s: 3, stick: [0, 0.8] },
  spin_slow_left: { spin: 1, s: 6, stick: [-0.6, 0] }, spin_slow_right: { spin: -1, s: 6, stick: [0.6, 0] },
  spin_fast_left: { spin: 1, s: 2.2, stick: [-1, 0] }, spin_fast_right: { spin: -1, s: 2.2, stick: [1, 0] },
  curve_left: { path: 'M140 128C138 84 112 48 58 36', s: 4, stick: [-0.4, 0.8] },
  curve_right: { path: 'M60 128C62 84 88 48 142 36', s: 4, stick: [0.4, 0.8] },
  tight_left: { path: 'M128 128V84A28 28 0 0 0 72 84V112', s: 5, stick: [-0.8, 0.5] },
  tight_right: { path: 'M72 128V84A28 28 0 0 1 128 84V112', s: 5, stick: [0.8, 0.5] },
  back: { path: 'M100 44V118', s: 5, stick: [0, -0.5], back: true },
};
export const hasArt = (id) => id in ART;

// R2 from above, looking to +x: the two feet, the body, the dome and its eye
const R2 = '<g class="r2"><rect x="-13" y="-22" width="26" height="8" rx="2"/><rect x="-13" y="14" width="26" height="8" rx="2"/>'
  + '<circle r="15" class="body"/><circle r="10" class="dome"/><circle cx="7" r="3" class="eye"/></g>';

export function floorArt(id) {
  const a = ART[id];
  if (!a) return '';
  const [x, y] = a.stick, repeat = `dur="${a.s}s" repeatCount="indefinite"`;
  let way = '', r2;
  if (a.spin) {
    // three quarters round, from R2's front, with the arrow at the end
    way = a.spin > 0 ? 'M100 42A38 38 0 1 0 138 80' : 'M100 42A38 38 0 1 1 62 80';
    r2 = `<g transform="translate(100 80)"><g>${R2}<animateTransform attributeName="transform" type="rotate" from="-90" to="${a.spin > 0 ? -450 : 270}" ${repeat}/></g></g>`;
  } else if (a.path) {
    way = a.path;
    r2 = `<g>${R2}<animateMotion path="${a.path}" rotate="${a.back ? 'auto-reverse' : 'auto'}" ${repeat}/></g>`;
  } else r2 = `<g transform="translate(100 80) rotate(-90)">${R2}</g>`;
  const arrows = way ? `<path d="${way}" class="lane"/><path d="${way}" class="way" marker-end="url(#floorhead)"/>` : '';
  return '<svg class="floorart" viewBox="0 0 270 160" role="img" aria-label="What R2 has to do, seen from above">'
    + '<defs><marker id="floorhead" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0L10 5L0 10z" class="head"/></marker></defs>'
    + `${arrows}${r2}`
    + `<g transform="translate(232 76)" class="stick"><circle r="26"/><line x2="${x * 17}" y2="${-y * 17}"/><circle r="10" cx="${x * 17}" cy="${-y * 17}" class="knob"/><text y="44">Stick</text></g></svg>`;
}
