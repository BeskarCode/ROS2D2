// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> System: the Pi's and the Pico's versions and, while "Telemetry" is on and the tab
// is open, how busy they are, every 1-30 s (picked next to the switch). The Pi's from GET
// api/system?telemetry=1; the dome cameras' from GET api/domecams (the Pi asks each one); the
// Pico's from /pico/state, asked for with /pico/telemetry_request every 2 s whatever the period
// (the bridge sends TM 0 once the requests stop). Temperature and load show the ranges they move in.
import { $, esc } from './dom.js';
import { getJson, postJson } from './api.js';
import { toast } from './savekey.js';
import { CONNECTORS, OPTIONS, toYaml } from './boardform.js';
import { createBoardView } from './boardview.js';
import { publish, subscribe } from './rosbridge.js';
import { confirmDialog } from './dialog.js';
import { openPanel } from './panel.js';
import { expectDown } from './offline.js';
import {
  CAM_TEMP_ZONES, RSSI_ZONES, TELEMETRY_PERIODS, camLines, flashProgress, otaProgress, wifiRows, tuneRows, tuneText, CPU_ZONES, PICO_TEMP_ZONES, PI_TEMP_ZONES, bytes, ringBands, ringFill, displayButtons, firmwareText, minMax, pct, throttleText,
  USED_RAM, uptime, versionText, zone,
} from './systemfmt.js';

const PICO_ASK_MS = 2000;   // the bridge stops the Pico's telemetry 5 s after the last ask

export function createSystemTab() {
  const boardView = createBoardView($('sys-live'));
  let visible = false;
  let timer = null;
  let telemetry = false;
  let period = 2000;
  try {
    telemetry = localStorage.getItem('r2web.telemetry') === '1';
    const p = Number(localStorage.getItem('r2web.telemetry_ms'));
    if (TELEMETRY_PERIODS.includes(p)) period = p;
  } catch { /* private window */ }
  let pico = null, picoAt = 0, camsKnown = false;
  const seen = {};               // key -> { min, max } since the tab was first opened

  // A ring gauge: the zones' colour ranges as a faint track, the value filled in its zone's colour,
  // the number in the middle; the range seen and the limits on hover.
  const SWEEP = 270, R = 38, C = 48;
  const pt = (f) => {
    const a = ((135 + f * SWEEP) * Math.PI) / 180;
    return `${(C + R * Math.cos(a)).toFixed(2)} ${(C + R * Math.sin(a)).toFixed(2)}`;
  };
  const arc = (a, b) => `M${pt(a)} A${R} ${R} 0 ${(b - a) * SWEEP > 180 ? 1 : 0} 1 ${pt(b)}`;
  function ring(key, label, text, value, zones, lo, hi, unit, sub = '', more = '') {
    seen[key] = minMax(seen[key], value);
    const z = zone(value, zones);
    const f = ringFill(value, lo, hi);
    const bands = ringBands(zones, lo, hi).map((b) => `<path class="band ${b.cls}" d="${arc(b.from, b.to)}"/>`).join('');
    const fill = f > 0.002 ? `<path class="fill ${z ? z.cls : ''}" d="${arc(0, f)}"/>` : '';
    const s = seen[key];
    const limits = zones.slice(0, -1).map(([top, , l]) => `${l} < ${top}${unit}`).join(' · ');
    const tip = `${label}${z ? `: ${z.label}` : ''}${s ? ` · seen ${Math.round(s.min)}–${Math.round(s.max)}${unit}` : ''}${limits ? ` · ${limits}` : ''}${more ? ` · ${more}` : ''}`;
    return `<div class="ring ${z ? z.cls : ''}" title="${tip}"><svg viewBox="0 0 96 96">${bands}${fill}` +
      `<text x="48" y="54" text-anchor="middle">${text}</text></svg><div class="l">${label}</div>` +
      `${sub ? `<div class="l dim">${sub}</div>` : ''}</div>`;
  }
  const USED_SD = [[85, 'ok', 'normal'], [95, 'warn', 'filling up'], [Infinity, 'bad', 'almost full']];

  // Telemetry off (or the source gone): the rings keep their last values, greyed ('.stale')

  function piInfo(api) {
    const i = api.info || {};
    const addr = (i.addresses || []).map((a) => `${a.iface} ${a.ip}`).join(' · ') || '–';
    const warn = throttleText(api.throttled);
    dl('pi-info', [
      ['name', i.host || '–'], ['up', uptime(i.up_s)], ['addresses', addr],
      ['system', [i.os, i.ros ? `ROS 2 ${i.ros}` : ''].filter(Boolean).join(' · ') || '–'],
      ['software', versionText(api.version)],
      ...(warn.length ? [['power', warn.join(' · '), 'bad']] : []),
    ]);
  }

  function showPi(api) {
    $('sys-pi-version').textContent = versionText(api.version);
    piInfo(api);
    const box = $('sys-pi');
    if (!telemetry || !api.disk) {
      if (!box.innerHTML.trim()) box.innerHTML = piRings(null);
      box.classList.add('stale');
      return;
    }
    box.classList.remove('stale');
    box.innerHTML = piRings(api);
    const warn = throttleText(api.throttled);
    $('sys-pi-warn').hidden = !warn.length;
    $('sys-pi-warn').innerHTML = warn.map((w) => `<i class="fa-solid fa-bolt"></i>${w}`).join(' · ');
  }

  // with no data (never read yet): the same four gauges, empty
  function piRings(api) {
    if (!api) {
      return ring('pi-sd', 'SD free', '–', null, USED_SD, 0, 100, '') + ring('pi-ram', 'RAM free', '–', null, USED_RAM, 0, 100, '') +
        ring('pi-cpu', 'CPU', '–', null, CPU_ZONES, 0, 100, '') + ring('pi-temp', 'temperature', '–', null, PI_TEMP_ZONES, 30, 90, '');
    }
    const d = api.disk, m = api.mem;
    const diskFree = d.total ? d.free / d.total : 1;
    const memFree = m.total ? m.available / m.total : 1;
    const cores = api.cpu && api.cpu.length > 1 ? `cores ${api.cpu.slice(1).map((c) => Math.round(c)).join(' · ')} %` : '';
    return (
      ring('pi-sd', 'SD free', bytes(d.free), (1 - diskFree) * 100, USED_SD, 0, 100, ' % used', `of ${bytes(d.total)}`) +
      ring('pi-ram', 'RAM free', bytes(m.available), (1 - memFree) * 100, USED_RAM, 0, 100, ' % used', `of ${bytes(m.total)}`) +
      ring('pi-cpu', 'CPU', api.cpu ? pct(api.cpu[0]) : '…', api.cpu ? api.cpu[0] : null, CPU_ZONES, 0, 100, ' %', cores) +
      ring('pi-temp', 'temperature', api.temp_c == null ? '–' : `${api.temp_c.toFixed(0)} °C`, api.temp_c, PI_TEMP_ZONES, 30, 90, ' °C'));
  }

  // a details list in a modal: [[label, value, cls?]], values as text
  function dl(id, rows) {
    $(id).innerHTML = rows.map(([l, v, cls]) => `<dt>${esc(l)}</dt><dd class="${cls || ''}">${esc(v)}</dd>`).join('');
  }

  // ---------- the network dome cameras (GET api/domecams: the Pi asks each one) ----------
  const camInfo = {};      // name -> its details rows, for the modal
  let camShown = null;     // the camera whose modal is open
  const camRings = (k, s) => {
    const cpu = s && Array.isArray(s.cpu) ? s.cpu : null;
    const rssi = s && Number.isFinite(s.rssi) && s.rssi < 0 ? -s.rssi : null;
    return ring(`${k}-temp`, 'chip temperature', s && s.temp_c != null ? `${s.temp_c.toFixed(0)} °C` : '–', s ? s.temp_c : null, CAM_TEMP_ZONES, 20, 90, ' °C') +
      ring(`${k}-c0`, 'core 0 · WiFi, web', cpu ? pct(cpu[0]) : '–', cpu ? cpu[0] : null, CPU_ZONES, 0, 100, ' %') +
      ring(`${k}-c1`, 'core 1 · finder', cpu ? pct(cpu[1]) : '–', cpu ? cpu[1] : null, CPU_ZONES, 0, 100, ' %') +
      ring(`${k}-rssi`, 'WiFi signal', rssi == null ? '–' : `${s.rssi} dBm`, rssi, RSSI_ZONES, 20, 95, ' (-dBm)');
  };
  function showCams(api, live) {
    const box = $('sys-cams');
    if (!api) { box.querySelectorAll('.rings').forEach((el) => el.classList.add('stale')); return; }
    const cams = api.cameras || [];
    box.innerHTML = cams.map((c) => {
      const k = `cam-${c.name}`, s = live ? c.status : null;
      if (live && c.status) camInfo[c.name] = camLines(c.status, c.ms);
      else if (live) camInfo[c.name] = [['state', `No answer: ${c.error || '?'}`, 'bad'], ...(camInfo[c.name] || []).filter(([l]) => l !== 'state')];
      const old = s && s.temp_c === undefined ? '<p class="help">Update this camera&#39;s firmware to see its temperature, load and reboots.</p>' : '';
      const prev = box.querySelector(`.rings[data-cam="${CSS.escape(c.name)}"]`);
      const rings = s ? camRings(k, s) : prev ? prev.innerHTML : camRings(k, null);
      return `<div class="sysblock"><h3 class="sysh"><i class="fa-solid fa-video"></i>${esc(c.name)} <span class="sub">dome camera · ${esc(c.url)}</span>
        <button type="button" class="sysmore" data-cam="${esc(c.name)}" title="Its uptime, WiFi, what it is finding and its memory"><i class="fa-solid fa-sliders"></i>Details</button></h3>
        <div class="rings ${s ? '' : 'stale'}" data-cam="${esc(c.name)}">${rings}</div>${old}</div>`;
    }).join('');
    if (camShown) showCamInfo(camShown);
  }
  function showCamInfo(name) {
    $('dlg-cam-name').textContent = name;
    dl('cam-info', camInfo[name] && camInfo[name].length ? camInfo[name] : [['state', 'Turn the telemetry on to read it.']]);
  }
  $('sys-cams').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-cam]');
    if (!b) return;
    camShown = b.dataset.cam;
    showCamInfo(camShown);
    showOta();
    openPanel($('dlg-cam'), { closeOnBackdrop: true });
    loadOta();
  });
  $('dlg-cam').addEventListener('close', () => { camShown = null; });
  // every window: its button opens it under the header (its STOP stays clickable), the ×, a click outside or Esc closes it
  document.querySelectorAll('#system .sysmore[data-dlg]').forEach((b) => b.addEventListener('click', () => openPanel($(b.dataset.dlg), { closeOnBackdrop: true })));
  document.querySelectorAll('#system dialog.r2modal').forEach((d) => {
    d.querySelector('.r2modal-x').addEventListener('click', () => d.close());
  });

  // ---------- a dome camera's firmware over R2's WiFi (POST/GET api/domecam/ota) ----------
  let ota = null, otaTimer = null, otaStepState = null, otaStepAt = 0, otaUpload = null;
  const OTA_BUSY = ['starting', 'checking', 'sending', 'restarting'];
  function showOta() {
    const state = otaUpload ? 'uploading' : ota && ota.camera === camShown ? ota.state : 'idle';
    const busy = state === 'uploading' || OTA_BUSY.includes(state);
    const other = !otaUpload && ota && OTA_BUSY.includes(ota.state) && ota.camera !== camShown;
    const step = $('ota-step');
    step.hidden = !(busy || other || ['done', 'failed'].includes(state));
    step.className = `status ${state === 'failed' ? 'bad' : state === 'done' ? 'ok' : 'warn'}`;
    step.replaceChildren();      // text from the Pi and the camera goes in as text, never as HTML
    if (busy) {
      const spin = document.createElement('i');
      spin.className = 'fa-solid fa-spinner fa-spin';
      step.append(spin);
    }
    step.append(other ? `Updating ${ota.camera}…`
      : state === 'uploading' ? `Sending ${otaUpload.name} to the Pi…`
      : busy ? `${ota.step_text}…`
      : state === 'failed' ? `Failed: ${ota.error}`
      : state === 'done' ? `Updated: ${ota.camera} runs the firmware built ${ota.after.built} (${ota.after.app})` : '');
    if (state !== otaStepState) { otaStepState = state; otaStepAt = Date.now(); }
    const showBar = busy || state === 'done' || state === 'failed';
    $('ota-bar').hidden = !showBar;
    $('ota-warn').hidden = !busy;
    if (showBar) {
      const p = state === 'failed' ? 100 : otaProgress(state, (Date.now() - otaStepAt) / 1000);
      $('ota-barfill').style.width = `${p}%`;
      $('ota-barpct').textContent = state === 'failed' ? 'failed' : `${p} %`;
      $('ota-bar').classList.toggle('bad', state === 'failed');
    }
    $('ota-pick').disabled = busy || other;
    clearTimeout(otaTimer);
    if ((busy || other) && visible) otaTimer = setTimeout(loadOta, 1000);
  }
  async function loadOta() {
    const got = (await getJson('api/domecam/ota')).data;
    if (got) ota = got;               // no answer = restarting: keep what we had
    showOta();
  }
  $('ota-pick').addEventListener('click', () => { $('ota-file').value = ''; $('ota-file').click(); });
  $('ota-file').addEventListener('change', async () => {
    const file = $('ota-file').files[0], name = camShown;
    if (!file || !name) return;
    const ok = await confirmDialog({ title: `Update ${name}'s firmware?`, icon: 'fa-video', ok: 'Update firmware',
      lines: [`${file.name} · ${bytes(file.size)}`,
        "The Pi sends it to the camera over R2's WiFi; the camera checks it, restarts into it and goes back to the firmware it has now if the new one does not get onto the WiFi."],
      warn: 'Do not turn R2 off until it says it is done. The camera stops finding faces for about half a minute.' });
    if (!ok) return;
    otaUpload = file;
    showOta();
    let res;
    // the firmware goes up as raw bytes, not JSON: the one POST that does not go through api.js
    try {
      res = await (await fetch(`api/domecam/ota?camera=${encodeURIComponent(name)}`,
        { method: 'POST', body: file, headers: { 'Content-Type': 'application/octet-stream' } })).json();
    } catch { res = { error: 'the Pi does not answer' }; }   // the answer is the notice
    otaUpload = null;
    if (res.error) {
      ota = { camera: name, state: 'failed', error: res.error };
      toast(res.error, 'bad', 5000);
      showOta();
      return;
    }
    loadOta();
  });

  // ---------- R2's own WiFi: the access point's channel (GET api/wifi, POST survey / move) ----------
  function showWifi(look, what) {
    const rows = wifiRows(look);
    $('wifi-bars').innerHTML = rows.map((r) => `<div class="wifibar ${r.cls}${r.current ? ' current' : ''}">
      <b>channel ${r.ch}${r.current ? ' ●' : ''}</b><span class="track"><i style="width:${r.pct}%"></i></span>
      <span>${r.dbm <= -99 ? 'clear' : `${Math.round(r.dbm)} dBm`}</span></div>`).join('');
    const t = $('wifi-text');
    if (!look) { t.className = 'status warn'; t.textContent = what; return; }
    const best = rows.find((r) => r.best);
    t.className = `status ${best && !best.current ? 'warn' : ''}`;
    t.textContent = `On channel ${look.channel}${what ? ` · ${what}` : ''}` +
      (best && !best.current ? ` · channel ${best.ch} looks quieter on a scan: Test the channels` : '');
  }
  let tunePoll = null;
  function showTune(tune) {
    $('wifi-tune').innerHTML = tuneRows(tune).map((r) => `<div class="wifibar ${r.cls}${r.chosen ? ' current' : ''}">
      <b>channel ${r.ch}${r.chosen ? ' ●' : ''}</b><span class="track"><i style="width:${r.loss == null ? 0 : Math.max(3, r.loss)}%"></i></span>
      <span>${r.trying ? 'testing…' : r.loss == null ? '' : `${Math.round(r.loss)} % lost${r.ms != null ? ` · ${Math.round(r.ms)} ms` : ''}`}</span></div>`).join('');
    $('wifi-tune-text').textContent = tuneText(tune);
    clearTimeout(tunePoll);
    if (tune && tune.running) tunePoll = setTimeout(loadWifi, 3000);
  }
  async function loadWifi() {
    const got = await getJson('api/wifi');
    const r = got.data;
    if (!r) { showWifi(null, got.error); return; }
    const by = r.pick && r.pick.by === 'measured' ? 'tested with the camera'
      : r.pick && r.pick.by === 'trying' ? 'testing' : 'picked when the access point started';
    showWifi(r.pick, r.pick ? by : (r.error || 'unknown'));
    showTune(r.tune);
  }
  $('wifi-check').addEventListener('click', async () => {
    $('wifi-text').textContent = 'Looking at the channels…';
    const got = await postJson('api/wifi/survey', {});
    if (got.data) showWifi(got.data.survey, got.error ? '' : 'just now');
    if (got.error) { showWifi(null, got.error); toast(got.error, 'bad', 5000); }
  });
  $('wifi-move').addEventListener('click', async () => {
    const ok = await confirmDialog({ title: "Test R2's WiFi channels?", icon: 'fa-wifi', ok: 'Test them',
      lines: ['R2\'s access point moves to channels 1, 6, 11 and 13 in turn, pings the dome camera on each and stays on the one that loses least. It takes about 2 minutes.'],
      warn: 'The cameras and anything else on R2\'s WiFi drop while it tests. If this page is on R2\'s WiFi, it comes back when the test ends.' });
    if (!ok) return;
    $('wifi-tune-text').textContent = 'Starting the test…';
    const r = await postJson('api/wifi/move', {});
    if (r.error) { showWifi(null, r.error); toast(r.error, 'bad', 5000); } else setTimeout(loadWifi, 2000);
  });

  // ---------- the Pi's power: Restart, Shut down ----------
  async function power(action) {
    const off = action === 'poweroff';
    const ok = await confirmDialog(off
      ? { title: 'Shut the Pi down?', icon: 'fa-power-off', ok: 'Shut down',
        lines: ['ROS2D2 stops and the Pi shuts down. To switch it on again, cut the power and give it back: it starts on its own.'],
        warn: "Cut the battery only once the Pi's green LED has stopped blinking." }
      : { title: 'Restart the Pi?', icon: 'fa-rotate-right', ok: 'Restart',
        lines: ['ROS2D2 stops and the Pi restarts; the console comes back in about a minute.'] });
    if (!ok) return;
    const note = $('sys-pi-power');
    const sent = await postJson('api/system/power', { action });
    note.hidden = false;
    note.classList.toggle('bad', !sent.ok);
    if (!sent.ok) { note.textContent = `Not done: ${sent.error}`; toast(sent.error, 'bad', 5000); return; }
    $('sys-pi-restart').disabled = $('sys-pi-off').disabled = true;
    note.textContent = off
      ? "Shutting down. Wait until the Pi's green LED stops blinking (about 20 s), then cut the power. It starts again on its own when the power comes back."
      : 'Restarting: the console comes back in about a minute.';
    expectDown(off ? 'The Pi is shutting down' : 'The Pi is restarting', note.textContent, () => {
      note.hidden = true;
      $('sys-pi-restart').disabled = $('sys-pi-off').disabled = false;
    });
  }
  // ---------- ROS2D2 on the real droid or in the simulation ----------
  // Two buttons that do the same: here and in Advanced -> Simulator. Each says what a click does, not the mode of now.
  let mode = null;
  const modeButtons = [$('sys-pi-mode'), $('sim-mode')], modeNotes = [$('sys-pi-power'), $('sim-note')];
  const modeNote = (text, bad = false) => { for (const n of modeNotes) { n.hidden = !text; n.classList.toggle('bad', bad); n.textContent = text; } };
  async function loadMode() {
    mode = (await getJson('api/system/mode')).data?.mode || null;
    for (const b of modeButtons) {
      b.querySelector('span').textContent = mode === 'sim' ? 'Switch to real droid' : mode === 'real' ? 'Switch to simulation' : 'Mode…';
      b.querySelector('i').className = `fa-solid ${mode === 'sim' ? 'fa-robot' : 'fa-flask'}`;
      b.title = mode === 'sim' ? 'ROS2D2 runs the simulation now (asks first; restarts ROS2D2)'
        : mode === 'real' ? 'ROS2D2 runs the real droid now (asks first; restarts ROS2D2)'
        : 'Switch ROS2D2 between the real droid and the simulation';
    }
  }
  async function switchMode() {
    await loadMode();
    if (!mode) return;
    const to = mode === 'sim' ? 'real' : 'sim';
    const ok = await confirmDialog(to === 'sim'
      ? { title: 'Switch to the simulation?', icon: 'fa-flask', ok: 'Simulation',
        lines: ['ROS2D2 restarts (about 30 s) with a simulated room, sensors and Mega: the feet do not move.',
          'The IMU is still the real board, to see it and level it; nothing in the simulation uses it.'] }
      : { title: 'Switch to the real droid?', icon: 'fa-robot', ok: 'Real droid',
        lines: ['ROS2D2 restarts (about 30 s) on the real droid: the lidar, the Pico sensors and the Mega.'],
        warn: 'The feet can move again: R2 on the floor with room round it, or up on a stand.' });
    if (!ok) return;
    const sent = await postJson('api/system/mode', { mode: to });
    const r = sent.data || {};
    if (!sent.ok) { modeNote(`Not done: ${sent.error}`, true); toast(sent.error, 'bad', 5000); return; }
    if (r.unchanged) { modeNote(`Already ${to === 'sim' ? 'in the simulation' : 'on the real droid'}.`); loadMode(); return; }
    for (const b of modeButtons) b.disabled = true;
    const text = `Restarting ROS2D2 ${to === 'sim' ? 'in the simulation' : 'on the real droid'}: back in about 30 s.`;
    modeNote(text);
    expectDown(to === 'sim' ? 'Switching to the simulation' : 'Switching to the real droid', text, () => {
      modeNote('');
      for (const b of modeButtons) b.disabled = false;
      loadMode();
    });
  }
  for (const b of modeButtons) b.addEventListener('click', switchMode);
  loadMode();
  $('sys-pi-restart').addEventListener('click', () => power('reboot'));
  $('sys-pi-off').addEventListener('click', () => power('poweroff'));

  // ---------- the Pico board ----------
  function showPico() {
    if (!visible) return;
    const fresh = pico && Date.now() - picoAt < 3000 && pico.connected;
    $('sys-pico-version').textContent = !fresh ? 'not connected'
      : `${pico.firmware || '?'}${pico.commit ? ` · ${pico.commit}` : ''}`;
    const box = $('sys-pico'), note = $('sys-pico-note');
    note.hidden = true;
    dl('pico-info', [
      ['state', fresh ? 'connected' : 'not connected', fresh ? '' : 'bad'],
      ['firmware', fresh ? `${pico.firmware || '?'}${pico.commit ? ` · ${pico.commit}` : ''}` : '–'],
      ...(fresh && pico.telemetry ? [['up', uptime(pico.telemetry.up_s)],
        ['readings', pico.telemetry.rps.map((n, i) => `${Object.keys(pico.sensors || {})[i] || `#${i}`} ${n}/s`).join(' · ') || 'no sensors']] : []),
    ]);
    if (!box.innerHTML.trim()) box.innerHTML = picoRings(null);
    if (!telemetry || !fresh) { box.classList.add('stale'); return; }
    if (!(pico.proto >= 2)) {
      note.hidden = false;
      note.textContent = 'Update the Pico firmware to see its telemetry.';
      box.classList.add('stale');
      return;
    }
    const tm = pico.telemetry;
    if (!tm) {
      note.hidden = false;
      note.textContent = 'Waiting for the Pico…';
      box.classList.add('stale');
      return;
    }
    box.classList.remove('stale');
    box.innerHTML = picoRings(tm);
  }
  function picoRings(tm) {
    if (!tm) {
      return ring('pico-c0', 'core 0 · measuring', '–', null, CPU_ZONES, 0, 100, '') + ring('pico-c1', 'core 1 · display', '–', null, CPU_ZONES, 0, 100, '') +
        ring('pico-bus', 'I2C bus', '–', null, CPU_ZONES, 0, 100, '') + ring('pico-temp', 'chip temperature', '–', null, PICO_TEMP_ZONES, 10, 90, '') +
        ring('pico-mem', 'memory', '–', null, USED_RAM, 0, 100, '');
    }
    return (
      ring('pico-c0', 'core 0 · measuring', pct(tm.c0), tm.c0, CPU_ZONES, 0, 100, ' %') +
      ring('pico-c1', 'core 1 · display', pct(tm.c1), tm.c1, CPU_ZONES, 0, 100, ' %') +
      ring('pico-bus', 'I2C bus', pct(tm.bus), tm.bus, CPU_ZONES, 0, 100, ' %',
        `display ${pct(tm.disp)}`, `a VL53L0X waited up to ${tm.wait_ms} ms for the bus`) +
      ring('pico-temp', 'chip temperature', `${tm.temp_c.toFixed(0)} °C`, tm.temp_c, PICO_TEMP_ZONES, 10, 90, ' °C') +
      // the heap used (fw 0.5+: mem=); an older firmware does not say: no data, never an error
      ring('pico-mem', 'memory', tm.mem == null ? '–' : pct(tm.mem), tm.mem ?? null, USED_RAM, 0, 100, ' % used',
        tm.mem == null ? 'update the firmware to see it' : ''));
  }
  subscribe('/pico/state', 'std_msgs/msg/String', (m) => {
    try { pico = JSON.parse(m.data); picoAt = Date.now(); } catch { return; }   // a frame that is not JSON is not ours: ignored
    boardView.pico(pico);
    showPico();
    boardEnabled();
  });

  // ---------- the Pico board's settings (pico_board.yaml) and actions ----------
  let board = null;
  const sel = (id, key) => {
    $(id).innerHTML = OPTIONS[key].map(([v, t]) => `<option value="${v}">${t}</option>`).join('');
  };
  sel('brd-timeout', 'display_timeout_s');
  sel('brd-bright', 'brightness');
  sel('brd-leds', 'leds');
  $('brd-screen').innerHTML = '<option value="all">every sensor</option>' +
    CONNECTORS.map((c) => `<option value="${c}">${c}</option>`).join('') +
    '<option value="IMU">IMU</option>';      // the IMU page (Pico fw 0.4.0; an older one answers DISP ERR)
  $('brd-identify').innerHTML = CONNECTORS.map((c) => `<button data-c="${c}" title="Blink ${c}'s LED on the board for 5 s, to find the connector">${c}</button>`).join('');

  function boardEnabled() {
    const live = pico && Date.now() - picoAt < 3000 && pico.connected;
    const old = live && pico.settings_supported === false;
    const why = !live ? 'The Pico is not connected.' : old ? 'Update the Pico firmware to use this.' : '';
    $('brd-why').textContent = why;
    $('brd-why').hidden = !why;
    document.querySelectorAll('#sys-board button, #sys-board select').forEach((c) => {
      c.disabled = !!why && !(c.tagName === 'SELECT' && c.id !== 'brd-screen' && !old);   // settings can be saved while it is unplugged
    });
    // the display's buttons follow what the board says it shows (DS)
    const d = displayButtons(live ? pico.display : null);
    $('brd-on').classList.toggle('lit', d.on);
    $('brd-off').classList.toggle('lit', live && !d.on);
    if (d.screen && document.activeElement !== $('brd-screen')) $('brd-screen').value = d.screen;
  }
  async function loadBoard() {
    const got = (await getJson('api/pico_board')).data;
    if (!got) return;                 // no answer = restarting: the next load tries again
    board = got;
    const s = board.settings || { display_timeout_s: 30, brightness: 2, leds: 'auto' };
    $('brd-timeout').value = s.display_timeout_s;
    $('brd-bright').value = s.brightness;
    $('brd-leds').value = s.leds;
    $('brd-file').textContent = board.error ? `${board.file}: ${board.error}` : board.file;
  }
  async function saveBoard() {
    const s = { display_timeout_s: Number($('brd-timeout').value), brightness: Number($('brd-bright').value), leds: $('brd-leds').value };
    const res = await postJson('api/pico_board', { yaml: toYaml(s) });
    const text = res.ok ? `Saved in ${res.data.file}: the Pico has it now.` : res.error;
    $('brd-file').textContent = text;
    toast(text, res.ok ? 'ok' : 'bad', res.ok ? 2500 : 5000);
  }
  ['brd-timeout', 'brd-bright', 'brd-leds'].forEach((id) => $(id).addEventListener('change', saveBoard));
  const command = (line) => publish('/pico/command', 'std_msgs/msg/String', { data: line });
  const displayOn = () => command($('brd-screen').value === 'all' ? 'DISP on' : `DISP on ${$('brd-screen').value}`);
  $('brd-on').addEventListener('click', displayOn);
  $('brd-screen').addEventListener('change', displayOn);      // picking a screen shows it at once
  $('brd-off').addEventListener('click', () => command('DISP off'));
  $('brd-identify').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) command(`ID ${b.dataset.c}`); });

  // ---------- the Pico firmware: check GitHub, build and flash it on the Pi ----------
  let fw = null, fwTimer = null, fwStepState = null, fwStepAt = 0;
  const BUSY = ['starting', 'pulling', 'compiling', 'releasing', 'flashing', 'waiting'];
  function showFirmware() {
    if (!fw) return;
    const busy = BUSY.includes(fw.state);
    const t = firmwareText(fw);
    $('fw-text').className = `status ${t.cls}`;
    $('fw-text').textContent = t.text;
    $('fw-step').hidden = !(busy || fw.state === 'done' || fw.state === 'failed');
    $('fw-step').className = `status ${fw.state === 'failed' ? 'bad' : fw.state === 'done' ? 'ok' : 'warn'}`;
    // text from the Pi and the Pico goes in as text, never as HTML; only the spinner is markup
    const step = $('fw-step');
    step.replaceChildren();
    if (busy) {
      const spin = document.createElement('i');
      spin.className = 'fa-solid fa-spinner fa-spin';
      step.append(spin);
    }
    step.append(busy ? `${fw.step_text}…` : fw.state === 'failed' ? `Failed: ${fw.error}`
      : fw.state === 'done' ? `Flashed: the Pico runs ${fw.pico_commit}` : '');
    // the bar and the warning while it runs; the bar stays full (or red) at the end
    if (fw.state !== fwStepState) { fwStepState = fw.state; fwStepAt = Date.now(); }
    const showBar = busy || fw.state === 'done' || fw.state === 'failed';
    $('fw-bar').hidden = !showBar;
    $('fw-warn').hidden = !busy;
    if (busy && !$('dlg-pico').open) openPanel($('dlg-pico'), { closeOnBackdrop: true });   // never flash with the progress out of sight
    if (showBar) {
      const p = fw.state === 'failed' ? 100 : flashProgress(fw.state, (Date.now() - fwStepAt) / 1000);
      $('fw-barfill').style.width = `${p}%`;
      $('fw-barpct').textContent = fw.state === 'failed' ? 'failed' : `${p} %`;
      $('fw-bar').classList.toggle('bad', fw.state === 'failed');
    }
    $('fw-check').disabled = busy || !fw.installed;
    $('fw-flash').disabled = busy || !fw.installed;
    $('fw-retry').hidden = !fw.can_retry;
    $('fw-log').textContent = fw.log.join('\n');
    $('fw-logbox').hidden = !fw.log.length;
    clearTimeout(fwTimer);
    if (busy && visible) fwTimer = setTimeout(loadFirmware, 1000);
  }
  async function loadFirmware() {
    const got = (await getJson('api/firmware')).data;
    if (!got) return;                 // no answer = restarting: the next load tries again
    fw = got;
    showFirmware();
  }
  async function fwPost(what) {
    const sent = await postJson(`api/firmware/${what}`, {});
    const res = sent.data || { error: sent.error };
    if (res.error) {
      const why = { busy: 'Already busy flashing.', blocked: 'Stop the automatic mode first.', 'not installed': 'Run setup/install_pico_toolchain.sh on the Pi first.' };
      $('fw-step').hidden = false;
      $('fw-step').className = 'status bad';
      $('fw-step').textContent = why[res.error] || res.error;
      toast($('fw-step').textContent, 'bad', 5000);
      return;
    }
    if (what === 'check') { fw = res; showFirmware(); } else loadFirmware();
  }
  $('fw-check').addEventListener('click', () => { $('fw-text').textContent = 'Checking GitHub…'; fwPost('check'); });
  $('fw-flash').addEventListener('click', async () => {
    const m = fw && fw.main;
    const lines = [m ? `New firmware: ${m.commit} — ${m.subject}` : 'The newest firmware on GitHub (main).',
      'The Pi downloads it, builds it (a few minutes) and copies it onto the Pico.'];
    if (fw && fw.compare === 'unpublished') lines.push('The Pico runs a build that is not on GitHub: this replaces it with main.');
    const ok = await confirmDialog({ title: 'Flash the Pico board?', lines, icon: 'fa-microchip', ok: 'Flash firmware',
      warn: "Do not unplug the Pico, the Pi or R2's power until it says it is done. The Pico's sensors stop for a few seconds." });
    if (ok) fwPost('flash');
  });
  $('fw-retry').addEventListener('click', () => fwPost('retry'));

  // ---------- polling ----------
  async function poll() {
    timer = null;
    if (!visible) return;
    const api = (await getJson(`api/system${telemetry ? '?telemetry=1' : ''}`)).data;
    if (api) {                       // no answer = restarting: keep showing the last one
      showPi(api);
      boardView.pi(api);
    }
    if (telemetry || !camsKnown) {
      const cams = (await getJson('api/domecams')).data;
      showCams(cams, telemetry);
      if (cams) camsKnown = true;
    }
    showPico();
    if (visible) timer = setTimeout(poll, telemetry ? period : 5000);
  }
  // the Pico keeps sending its telemetry only while asked at least every 5 s, whatever the period
  let picoTimer = null;
  function askPico() {
    clearTimeout(picoTimer);
    picoTimer = null;
    if (!visible || !telemetry) return;
    publish('/pico/telemetry_request', 'std_msgs/msg/Bool', { data: true });
    picoTimer = setTimeout(askPico, PICO_ASK_MS);
  }
  const restart = () => { clearTimeout(timer); timer = null; askPico(); poll(); };
  const stopPico = () => publish('/pico/telemetry_request', 'std_msgs/msg/Bool', { data: false });

  function setTelemetry(on) {
    telemetry = on;
    $('sys-telemetry').checked = on;
    try { localStorage.setItem('r2web.telemetry', on ? '1' : '0'); } catch { /* private window */ }
    if (!on) { $('sys-pi').classList.add('stale'); $('sys-pico').classList.add('stale'); $('sys-pi-warn').hidden = true; showCams(null); stopPico(); }
    restart();
  }
  $('sys-telemetry').addEventListener('change', (e) => setTelemetry(e.target.checked));
  $('sys-telemetry').checked = telemetry;
  $('sys-every').innerHTML = TELEMETRY_PERIODS.map((ms) => `<option value="${ms}">${ms / 1000} s</option>`).join('');
  $('sys-every').value = String(period);
  $('sys-every').addEventListener('change', (e) => {
    period = Number(e.target.value);
    try { localStorage.setItem('r2web.telemetry_ms', String(period)); } catch { /* private window */ }
    restart();
  });

  return {
    show() { visible = true; restart(); loadBoard(); loadWifi(); boardEnabled(); fwPost('check'); boardView.show(); },
    hide() { if (visible && telemetry) stopPico(); visible = false; clearTimeout(timer); timer = null; clearTimeout(picoTimer); picoTimer = null; boardView.hide(); },
  };
}
