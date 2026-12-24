// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// One bar per sensor: what it reads now, where it stops R2 (red mark), the raw reading, "LOST" in red when
// it went silent, "not current" when the telemetry is late. Live shows it as it is; the simulator adds
// an on/off switch per sensor (onSwitch). (It was navpage.js's Telemetry card, 2026-12-20.)
import { formatCm } from './units.js';
import { SENSOR_COLOURS as COL, STATE_COLOURS } from './palette.js';
import { P, scanCurrent, stateCurrent } from './navdata.js';
import { floorProblem, isFloor } from './sensormath.js';

export function createReadings(box, { onSwitch = null } = {}) {
  function build() {
    box.innerHTML = Object.entries(P.sensors).map(([n, s]) => {
      const tag = P.simSensors ? (P.simSensors.includes(n) ? '<i class="sim">sim</i>' : '<i class="real">real</i>') : '';
      const sw = onSwitch && P.world ? `<button class="sw" data-sw="${n}"></button>` : '<span></span>';
      return `<div class="rd" data-n="${n}"><span class="n">${n}${tag}</span><span class="track">` +
             `<span class="fill" style="background:${COL[s.type]}"></span><span class="raw"></span><span class="stop"></span></span><b>–</b>${sw}</div>`;
    }).join('');
    box.querySelectorAll('.sw').forEach((b) => { b.onclick = () => onSwitch(b.dataset.sw, b.classList.contains('off')); });
    switches();
  }
  function switches() {
    const off = new Set((P.world && P.world.off) || []);
    box.querySelectorAll('.sw').forEach((b) => {
      const on = !off.has(b.dataset.sw);
      b.classList.toggle('off', !on);
      b.innerHTML = on ? '<i class="fa-solid fa-power-off"></i>on' : '<i class="fa-solid fa-power-off"></i>off';
      b.title = on ? 'Simulate this sensor unplugged (only in the simulator)' : 'Plug it back in (simulator)';
    });
  }
  function update() {
    const st = P.state, current = stateCurrent(), filtered = current ? st.filtered || {} : {}, raw = current ? st.raw || {} : {};
    const stops = st.stops || {}, sources = st.sources || {}, lost = st.lost || [];
    for (const el of box.querySelectorAll('.rd')) {
      const n = el.dataset.n, s = P.sensors[n];
      if (!s) continue;
      const lidar = s.type === 'rplidar_c1';
      const d = lidar ? (scanCurrent() ? P.lidarNearest : undefined) : filtered[n];
      const old = lidar ? !scanCurrent() && P.scanStamp != null : !current;
      const max = Math.min(s.range_max, 3);
      const frac = (v) => (v == null || !Number.isFinite(v) ? 0 : 1 - Math.min(v, max) / max);
      const reporting = lidar ? d !== undefined : n in filtered;
      const ignored = (st.ignored || []).includes(n) || s.enabled === false;
      el.style.opacity = ignored ? 0.45 : '';
      const gone = lost.includes(n), age = sources[n];
      const b = el.querySelector('b');
      b.textContent = s.enabled === false ? 'ignored' : old ? 'not current' : (ignored ? 'ignored · ' : '') + (gone ? `LOST · ${age == null ? '?' : age.toFixed(1)} s`
        : !reporting ? 'not responding' : isFloor(s) ? (floorProblem(s, d) || 'floor ok')
        : d == null || !Number.isFinite(d) ? 'clear' : formatCm(d));
      b.style.color = gone || old ? 'var(--red)' : '';
      el.classList.toggle('old', old);
      b.title = age == null ? 'never heard' : `last reading ${age.toFixed(2)} s ago`;
      const stop = stops[n] || 0, fill = el.querySelector('.fill');
      fill.style.width = `${Math.round(frac(d) * 100)}%`;
      fill.style.background = stop && d != null && d < stop ? STATE_COLOURS.bad : stop && d != null && d < stop * 2 ? STATE_COLOURS.warn : COL[s.type];
      const mk = el.querySelector('.stop');
      mk.style.display = stop ? '' : 'none';
      mk.style.left = `${frac(stop) * 100}%`;
      const rw = el.querySelector('.raw'), r0 = raw[n];
      rw.style.display = lidar || r0 == null || isFloor(s) ? 'none' : '';
      if (r0 != null) rw.style.left = `${frac(r0) * 100}%`;
    }
  }
  return { build, switches, update };
}
