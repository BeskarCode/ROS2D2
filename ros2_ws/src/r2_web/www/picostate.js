// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// What the console says about the Pico and its sensors, from /pico/state (r2_pico_bridge)
// and /range/<name>. Pure functions: tested with node --test.
//   state:   the /pico/state JSON, or null if none has arrived
//   ageMs:   how long ago that state arrived (the bridge sends it every second)
//   reading: { range (m, Infinity = nothing in range), ageMs } or null
import { OFF_COLOUR } from './palette.js';
import { formatCm } from './units.js';
const STATE_STALE_MS = 3000;     // no state for this long = no bridge running
const READING_STALE_MS = 500;    // the Pico sends readings every 50 ms

const fresh = (state, ageMs) => state && ageMs <= STATE_STALE_MS;
const metres = (r) => formatCm(r, { none: 'nothing in range' });

export function picoPill(state, ageMs) {
  if (!fresh(state, ageMs)) return { cls: 'wait', text: 'Pico: no bridge' };
  if (!state.connected) return { cls: 'bad', text: 'Pico: disconnected' };
  if (state.config_error) return { cls: 'bad', text: 'Pico: config error' };
  return { cls: 'ok', text: `Pico: connected${state.firmware ? ` · ${state.firmware}` : ''}${state.commit ? ` · ${state.commit}` : ''}` };
}

// The name the Pi knows a sensor by: the one in the saved file. The page may rename a sensor while it
// is edited (its name follows where it points), but the Pico's state and /range/<name> keep the saved
// name until Save; a new sensor has only its own.
export const liveName = (s) => s.savedName ?? s.name;

// A badge class that means the sensor is there and measuring (for "Connected only")
export const isConnected = (cls) => cls === 'ok' || cls === 'sim';
// A Pico sensor that is not measuring is drawn grey, a tone per type (light = ToF, dark = ultrasonic)
export { OFF_COLOUR };

export function sensorBadge(name, state, reading, ageMs, simulated) {
  if (simulated) return { cls: 'sim', text: reading ? `simulated · ${metres(reading.range)}` : 'simulated' };
  if (!fresh(state, ageMs)) return { cls: 'wait', text: 'waiting for the Pico' };
  if (!state.connected) return { cls: 'bad', text: 'Pico disconnected' };
  if (state.config_error) return { cls: 'bad', text: 'Pico config error' };
  const s = state.sensors[name];
  if (s === 'not_responding') return { cls: 'off', text: 'not responding' };
  if (s !== 'ok') return { cls: 'wait', text: 'starting…' };
  if (!reading || reading.ageMs > READING_STALE_MS) return { cls: 'wait', text: 'no reading' };
  return { cls: 'ok', text: metres(reading.range) };
}
