/* ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
   Every colour that JavaScript needs (canvas, three.js, sensor colours). No imports, so any file can use it.
   The state colours are the same values as --green, --amber and --red in console.css. */

/** The sensor types' own colours. */
export const SENSOR_COLOURS = { rplidar_c1: '#39c5cf', vl53l0x: '#a371f7', hcsr04: '#f0b429' };

/** The colours a sensor can take in the console: one each for the 9 Pico connectors. */
export const SENSOR_PALETTE = ['#a371f7', '#f0b429', '#ff7eb6', '#58a6ff', '#fde047', '#c08457', '#2dd4bf', '#a3e635', '#f97316'];

/** The camera tiles / fan colours. */
export const CAMERA_COLOURS = ['#3b82f6', '#f0b429', '#3fb950', '#f85149', '#a371f7', '#39c5cf'];

/** ok / warn / bad (= --green, --amber, --red). */
export const STATE_COLOURS = { ok: '#3fb950', warn: '#d29922', bad: '#f85149' };

/** The colours of the lidar's points: far (they count), near (inside the safety circle), ignored. */
export const LIDAR_POINTS = { far: '#3fb950', near: '#f85149', ignored: '#6e7681' };

/** A sensor that does not answer. */
export const OFF_COLOUR = { vl53l0x: '#9aa3ad', hcsr04: '#5c6570' };

/** Canvas and 3D background (= --canvas). */
export const CANVAS = '#0b0f14';

/** The Pico board's two-colour OLED: top rows yellow, the rest blue (the hardware's own yellow). */
export const OLED_COLOURS = { top: '#ffd400', bottom: '#39c5cf' };

/** The console's surface colours, for SVG and canvas drawn from JS (= --bg, --panel, --line, --text, --muted in console.css). */
export const UI = { bg: '#0d1117', panel: '#161b22', line: '#2a313c', text: '#e6edf3', muted: '#8b949e' };

/** Pure black: behind the board's OLED canvas (= --black). */
export const BLACK = '#000';

/** The browser bar colour of the phone view (= --bg; a <meta> cannot take a CSS variable). */
export const THEME_COLOUR = UI.bg;

/** '#rrggbb' -> 0xrrggbb, for three.js. */
export const hexNumber = (c) => parseInt(String(c).replace('#', ''), 16);

/** Setup -> Runs graphs: what the navigation asked (blue) and what R2 did (orange). Checked with the
    dataviz validator on --bg (#0d1117), dark mode: CVD dE 27.5, normal 33.3, both >= 3:1. */
export const RUN_SERIES = { asked: '#338ced', measured: '#e76624' };
