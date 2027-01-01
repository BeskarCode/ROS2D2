// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Modes: which controller combination starts each mode, and the colour the follow mode
// follows, picked by clicking on the camera picture. Saves modes.yaml through /api/modes; the web
// server then publishes /r2/modes/reload and the Mega bridge sends the new combos to the Mega.
//
// While this tab is on screen the page publishes /marker/preview true (color_marker then sends
// /marker/mask/compressed: the picture with the matches painted magenta). A click publishes
// /marker/pick and the answer comes back on /marker/pick_result.
import { $ } from './dom.js';
import { getJson, postJson } from './api.js';
import { toast } from './savekey.js';
import { publish, subscribe } from './rosbridge.js';
import { showStream, stopStream, streamUrl } from './mjpeg.js';
import { comeLabel } from './wanderview.js';
import { formatCm, formatCmPerS } from './units.js';
import { COMBOS, COME_LIMITS, GESTURE_LIMITS, MODES, MODE_ICONS as ICONS, MODE_LABELS, comboChoices, comboLabel, hsvToRgb, pickToColor, toYaml } from './modesform.js';
import { MD_ACTIONS } from './shortcuts.js';
import { PADAWAN_COMBOS, isPadawan } from './padawan.js';
import { GESTURE_ICON } from './livelogic.js';
import { ACTION_KINDS, GESTURES, GESTURE_LABELS, actionOf, actionText, gestureComboChoices, gestureView } from './gestureview.js';

const FOLLOW_SLIDERS = [
  // key, label, icon, min, max, step, how it reads
  ['hue_tol', 'hue margin', 'fa-palette', 2, 40, 1, (v) => `±${v}`],
  ['light_tol', 'light margin', 'fa-sun', 10, 120, 1, (v) => `±${v}`],
  ['distance', 'distance', 'fa-ruler-horizontal', 0.8, 4, 0.1, formatCm],
  ['max_speed', 'max speed', 'fa-gauge-high', 0.05, 0.4, 0.05, formatCmPerS],
  ['search_s', 'search time', 'fa-magnifying-glass', 0, 20, 1, (v) => `${v} s`],
];
const COME_SLIDERS = [
  // key, label, icon, step, how it reads (min and max are COME_LIMITS')
  ['stare_s', 'stare time', 'fa-eye', 0.5, (v) => `${v.toFixed(1)} s`],
  ['cooldown_s', 'wait to be called again', 'fa-hourglass-half', 1, (v) => `${v} s`],
  ['max_call_m', 'farthest he answers', 'fa-arrows-left-right', 0.5, formatCm],
  ['distance', 'stops in front of you', 'fa-ruler-horizontal', 0.1, formatCm],
  ['max_speed', 'max speed', 'fa-gauge-high', 0.05, formatCmPerS],
  ['search_s', 'search time', 'fa-magnifying-glass', 1, (v) => `${v} s`],
  ['still_frac', 'how still the stare must be', 'fa-crosshairs', 0.01, (v) => `${Math.round(v * 100)} % of the picture`],
];
const GESTURE_SLIDERS = [
  // key, label, icon, step, how it reads (min and max are GESTURE_LIMITS')
  ['hold_s', 'hold the gesture', 'fa-stopwatch', 0.1, (v) => `${v.toFixed(1)} s`],
  ['cooldown_s', 'wait after an action', 'fa-hourglass-half', 0.5, (v) => `${v.toFixed(1)} s`],
];
const MASK_STALE_MS = 2500;     // no painted picture for this long: show the plain camera instead

export function createModesTab({ status, onDirty = () => {} }) {
  let loaded = { file: '', saved: false, yaml: '', modes: {}, error: null, combos: COMBOS };
  let cfg = null;
  let pads = null;              // /mega/pads: which firmware the Mega runs (its combinations)
  let changed = false;
  let locked = false;           // modes.yaml is broken: fix it in the File tab first
  let visible = false;
  let cameras = [];             // camera names in cameras.yaml
  let active = '';              // /r2/mode
  let lastPick = null;          // {x, y} of the last click, to pick again when a margin moves
  let pickTimer = null;
  let maskAt = 0;
  let ticker = null;
  let errorCb = () => {};
  let subscribed = false;

  // ---------- load ----------
  async function load() {
    const api = (await getJson('api/modes')).data;
    if (!api) return;               // the Pi does not answer (restarting): the next load tries again
    loaded = api;
    locked = !!api.error;
    cfg = locked ? null : api.modes;
    changed = false; onDirty(false);
    lastPick = null;
    cameras = Object.keys((await getJson('api/cameras?detect=0')).data?.cameras || {});
    $('m-locked').hidden = !locked;
    if (visible) $('save').disabled = locked;
    render();
    if (locked) errorCb();
    else if (visible) status(api.saved ? 'Loaded the saved modes.' : 'Using the package default. Save to keep your own.', api.saved ? '' : 'warn');
  }

  // ---------- render ----------
  function render() {
    renderList();
    renderFollow();
    renderCome();
    renderGestures();
  }

  // One mode open at a time (its drawing and note), the rest one line each (name and combination), so
  // the list fits with no scroll; the open one is kept in this browser.
  let openMode = (() => { try { return localStorage.getItem('r2web.modeopen'); } catch { return null; } })() || 'forward';
  function renderList() {
    const box = $('mlist');
    box.textContent = '';
    for (const m of MODES) {
      const row = document.createElement('div');
      row.className = 'mrow' + (active === m ? ' active' : '') + (openMode === m ? ' open' : '');
      row.innerHTML = `<div class="mname"><i class="fa-solid ${ICONS[m]}"></i><b></b><code></code>
          <span class="badge ok mon" ${active === m ? '' : 'hidden'}><i class="fa-solid fa-circle-play"></i>on now</span></div>
        <select aria-label="controller combination"></select>
        <div class="mwarn" hidden><i class="fa-solid fa-triangle-exclamation"></i><span></span></div>
        <img class="mdiag" src="img/modes/${m}.svg" alt="" loading="lazy">`;
      row.querySelector('b').textContent = MODE_LABELS[m];
      row.querySelector('code').textContent = m;
      const name = row.querySelector('.mname');
      name.title = 'Show what this mode does';
      name.addEventListener('click', () => {
        openMode = m;
        try { localStorage.setItem('r2web.modeopen', m); } catch { /* private window */ }
        renderList();
      });
      if (m === 'goto') {
        const note = document.createElement('div');
        note.className = 'mnote';
        note.textContent = "Simulator only: to try the sensors' layout before building it (on the droid, without wheel encoders, it drifts)";
        row.append(note);
      }
      const sel = row.querySelector('select');
      const combo = cfg ? cfg[m].combo : null;
      sel.add(new Option('— no combo —', ''));
      // only the combos ShadowMD Lite leaves free: a mode steps on none of its actions
      for (const c of comboChoices(cfg || {}, m, isPadawan(pads) ? PADAWAN_COMBOS : loaded.combos || COMBOS, isPadawan(pads) ? {} : MD_ACTIONS)) {
        const o = new Option(c.taken_by ? `${c.label}  (${MODE_LABELS[c.taken_by]})`
          : c.shadow ? `${c.label}  (Shadow: ${c.shadow})` : c.label, c.name);
        o.disabled = !!c.taken_by;
        o.dataset.takenBy = c.taken_by || '';
        sel.add(o);
      }
      if (combo && ![...sel.options].some((o) => o.value === combo)) sel.add(new Option(`${comboLabel(combo)}  (not on this Mega)`, combo));
      sel.value = combo || '';
      sel.disabled = locked;
      row.querySelector('.mwarn').hidden = !MD_ACTIONS[combo];
      row.querySelector('.mwarn span').textContent = MD_ACTIONS[combo]
        ? `This combo is Shadow's "${MD_ACTIONS[combo]}": pick a free one` : '';
      sel.addEventListener('change', () => {
        cfg[m].combo = sel.value || null;
        touched();
        renderList();
      });
      box.append(row);
    }
  }

  function renderFollow() {
    const f = cfg ? cfg.follow : null;
    const camSel = $('m-camera');
    camSel.textContent = '';
    const names = [...new Set([...(f ? [f.camera] : []), ...cameras])];
    for (const n of names) camSel.add(new Option(n, n));
    if (f) camSel.value = f.camera;
    camSel.disabled = locked;
    $('m-camname').textContent = f ? f.camera : '';
    const box = $('m-sliders');
    box.textContent = '';
    for (const [key, label, icon, min, max, step, fmt] of FOLLOW_SLIDERS) {
      if (key === 'distance') {
        const h = document.createElement('h4');
        h.innerHTML = '<i class="fa-solid fa-person-walking"></i>Following';
        box.append(h);
      }
      const row = document.createElement('div');
      row.className = 'row';
      row.innerHTML = `<label for="m-f-${key}"><i class="fa-solid ${icon}"></i>${label}</label>
        <div class="slider"><input type="range" id="m-f-${key}" min="${min}" max="${max}" step="${step}" data-k="${key}"><b></b></div>`;
      const input = row.querySelector('input');
      const out = row.querySelector('b');
      const v = f ? f[key] : min;
      input.value = v;
      input.disabled = locked;
      out.textContent = fmt(Number(v));
      input.addEventListener('input', () => {
        const n = Number(input.value);
        cfg.follow[key] = n;
        out.textContent = fmt(n);
        touched();
        if (key === 'hue_tol' || key === 'light_tol') pickAgain();
      });
      box.append(row);
    }
    showColor(null);
  }

  // Come here's card: its camera and numbers (the same kind of sliders as Follow's)
  function renderCome() {
    const c = cfg ? cfg.come : null;
    const camSel = $('m-come-camera');
    camSel.textContent = '';
    for (const n of new Set([...(c ? [c.camera] : []), ...cameras])) camSel.add(new Option(n, n));
    if (c) camSel.value = c.camera;
    camSel.disabled = locked;
    const box = $('m-come-sliders');
    box.textContent = '';
    for (const [key, label, icon, step, fmt] of COME_SLIDERS) {
      const [min, max] = COME_LIMITS[key];
      const row = document.createElement('div');
      row.className = 'row';
      row.innerHTML = `<label for="m-c-${key}"><i class="fa-solid ${icon}"></i>${label}</label>
        <div class="slider"><input type="range" id="m-c-${key}" min="${min}" max="${max}" step="${step}" data-k="${key}"><b></b></div>`;
      const input = row.querySelector('input');
      const out = row.querySelector('b');
      input.value = c ? c[key] : min;
      input.disabled = locked;
      out.textContent = fmt(Number(input.value));
      input.addEventListener('input', () => {
        const n = Number(input.value);
        cfg.come[key] = n;
        out.textContent = fmt(n);
        touched();
      });
      box.append(row);
    }
  }

  // Gestures' card: its camera, numbers, the recognised sound and the gesture -> action table
  function renderGestures() {
    const g = cfg ? cfg.gestures : null;
    const camSel = $('m-g-camera');
    camSel.textContent = '';
    for (const n of new Set([...(g ? [g.camera] : []), ...cameras])) camSel.add(new Option(n, n));
    if (g) camSel.value = g.camera;
    camSel.disabled = locked;
    const snd = $('m-g-sound');
    snd.value = g ? g.sound_recognized || '' : '';
    snd.disabled = locked;
    const box = $('m-g-sliders');
    box.textContent = '';
    for (const [key, label, icon, step, fmt] of GESTURE_SLIDERS) {
      const [min, max] = GESTURE_LIMITS[key];
      const row = document.createElement('div');
      row.className = 'row';
      row.innerHTML = `<label for="m-gs-${key}"><i class="fa-solid ${icon}"></i>${label}</label>
        <div class="slider"><input type="range" id="m-gs-${key}" min="${min}" max="${max}" step="${step}"><b></b></div>`;
      const input = row.querySelector('input');
      const out = row.querySelector('b');
      input.value = g ? g[key] : min;
      input.disabled = locked;
      out.textContent = fmt(Number(input.value));
      input.addEventListener('input', () => {
        cfg.gestures[key] = Number(input.value);
        out.textContent = fmt(Number(input.value));
        touched();
      });
      box.append(row);
    }
    const table = $('m-g-map');
    table.textContent = '';
    const combos = gestureComboChoices(cfg || {});
    for (const gesture of GESTURES) {
      const a = actionOf(g && g.map ? g.map[gesture] : undefined);
      const row = document.createElement('div');
      row.className = 'row gmap';
      row.innerHTML = `<label for="m-gm-${gesture}"><code></code></label><span class="gact"><select id="m-gm-${gesture}" aria-label="action"></select>
        <select aria-label="controller combination" hidden></select><input type="text" placeholder="S1:$12" aria-label="MarcDuino command" hidden></span>`;
      const lab = row.querySelector('label');            // its icon and short name; the full description on hover
      const [icon] = GESTURE_ICON[gesture] || ['fa-hand'];
      lab.innerHTML = `<i class="fa-solid ${icon}"></i><code></code>`;
      lab.querySelector('code').textContent = gesture;
      lab.title = GESTURE_LABELS[gesture];
      const [kindSel, comboSel] = row.querySelectorAll('select');
      const md = row.querySelector('input');
      for (const [k, label] of Object.entries(ACTION_KINDS)) kindSel.add(new Option(label, k));
      for (const c of combos) comboSel.add(new Option(`${c.label} · ${c.what}`, c.name));
      if (a.kind === 'combo' && !combos.some((c) => c.name === a.arg)) {
        comboSel.add(new Option(`${a.arg} (taken by a mode: pick another)`, a.arg));   // shown, so it is not lost silently
      }
      kindSel.value = a.kind;
      comboSel.value = a.kind === 'combo' ? a.arg : (combos[0] ? combos[0].name : '');
      md.value = a.kind === 'md' ? a.arg : '';
      const sync = () => {
        comboSel.hidden = kindSel.value !== 'combo';
        md.hidden = kindSel.value !== 'md';
      };
      const apply = () => {
        sync();
        const arg = kindSel.value === 'combo' ? comboSel.value : md.value;
        const text = actionText({ kind: kindSel.value, arg });
        cfg.gestures.map = { ...(cfg.gestures.map || {}) };
        if (text === 'none') delete cfg.gestures.map[gesture];
        else cfg.gestures.map[gesture] = text;
        touched();
      };
      for (const el of [kindSel, comboSel, md]) {
        el.disabled = locked;
        el.addEventListener(el === md ? 'input' : 'change', apply);
      }
      sync();
      table.append(row);
    }
  }

  // The colour panel: from a fresh pick (result) or the saved colour
  function showColor(result) {
    const f = cfg ? cfg.follow : null;
    const sw = $('m-swatch');
    const match = $('m-match');
    const warn = $('m-warning');
    if (result) {
      const [r, g, b] = result.rgb;
      sw.style.background = `rgb(${r}, ${g}, ${b})`;
      sw.classList.remove('empty');
      $('m-rgb').textContent = `RGB ${r}, ${g}, ${b} · HSV ${result.h}, ${result.s}, ${result.v}`;
      const pct = Math.round(result.match * 100);
      match.hidden = false;
      match.className = 'mmatch ' + (result.match > 0 ? 'ok' : 'bad');
      match.innerHTML = result.match > 0
        ? `<i class="fa-solid fa-eye"></i>I can see it: ${pct} % of the picture`
        : '<i class="fa-solid fa-eye-slash"></i>I cannot see it in the picture';
      warn.hidden = !result.warning;
      warn.innerHTML = result.warning ? '<i class="fa-solid fa-triangle-exclamation"></i>' : '';
      warn.append(result.warning || '');
      return;
    }
    match.hidden = true;
    warn.hidden = true;
    if (f && f.color) {
      const [r, g, b] = hsvToRgb(f.color);
      sw.style.background = `rgb(${r}, ${g}, ${b})`;
      sw.classList.remove('empty');
      $('m-rgb').textContent = `Saved colour · HSV ${f.color.h}, ${f.color.s}, ${f.color.v}`;
    } else {
      sw.style.background = '';
      sw.classList.add('empty');
      $('m-rgb').textContent = 'No colour yet: click on it in the picture.';
    }
  }

  // ---------- the camera picture and the pick ----------
  function onMask(msg) {
    if (!visible) return;
    const img = $('m-pic');
    if (img.dataset.stream) stopStream(img);
    maskAt = Date.now();
    img.src = `data:image/jpeg;base64,${msg.data}`;
    $('m-picmsg').textContent = '';
    $('m-picnote').textContent = 'What the follow mode sees: the matches of the saved colour are painted magenta.';
  }

  // No painted picture (no colour saved yet, or the colour finder is not running): the plain camera
  function tick() {
    if (!visible) return;
    publish('/marker/preview', 'std_msgs/msg/Bool', { data: true });   // again, in case a node restarted
    if ($('m-comestate') && Date.now() - comeAt > 1500) $('m-comestate').hidden = true;
    if ($('m-g-state') && Date.now() - gestAt > 1500) $('m-g-state').hidden = true;
    const img = $('m-pic');
    const cam = cfg ? cfg.follow.camera : null;
    if (!cam || Date.now() - maskAt < MASK_STALE_MS || img.dataset.stream) return;
    showStream(img, streamUrl(`/cameras/${cam}/image_raw`));
    if (!img.naturalWidth) $('m-picmsg').textContent = 'waiting for the picture…';
    $('m-picnote').textContent = cfg.follow.color
      ? 'The plain camera picture (the colour finder is not answering).'
      : 'The plain camera picture: once a colour is saved, its matches are painted magenta here.';
  }

  function onClick(e) {
    if (locked || !cfg) return;
    const r = e.currentTarget.getBoundingClientRect();
    lastPick = { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height };
    const cross = $('m-cross');
    cross.hidden = false;
    cross.style.left = `${lastPick.x * 100}%`;
    cross.style.top = `${lastPick.y * 100}%`;
    sendPick();
  }

  function sendPick() {
    if (!lastPick) return;
    publish('/marker/pick', 'std_msgs/msg/String', { data: JSON.stringify({
      x: lastPick.x, y: lastPick.y, hue_tol: cfg.follow.hue_tol, light_tol: cfg.follow.light_tol }) });
  }

  // A margin moved: pick the same spot again (at most ~4 times a second)
  function pickAgain() {
    clearTimeout(pickTimer);
    pickTimer = setTimeout(sendPick, 250);
  }

  function onPickResult(msg) {
    if (!visible || !cfg || locked) return;
    let r;
    try { r = JSON.parse(msg.data); } catch { return; }   // a frame that is not JSON is not ours
    cfg = pickToColor(r, cfg);
    showColor(r);
    touched();
  }

  function onMode(msg) {
    active = msg.data || '';
    document.querySelectorAll('#mlist .mrow').forEach((row, i) => {
      row.classList.toggle('active', MODES[i] === active);
      row.querySelector('.mon').hidden = MODES[i] !== active;
    });
  }

  // /come/state: what Come here is doing, only while it publishes (5 Hz)
  let comeAt = 0;
  function onCome(msg) {
    let st;
    try { st = JSON.parse(msg.data); } catch { return; }   // a frame that is not JSON is not ours
    comeAt = Date.now();
    const el = $('m-comestate');
    el.hidden = false;
    el.className = 'mmatch ' + (st.state === 'lost' ? 'bad' : 'ok');
    el.textContent = comeLabel(st);
  }

  // /gestures/state: what Gestures sees, only while the mode is on (5 Hz)
  let gestAt = 0;
  function onGestures(msg) {
    let st;
    try { st = JSON.parse(msg.data); } catch { return; }   // a frame that is not JSON is not ours
    const v = gestureView(st);
    if (!v) return;
    gestAt = Date.now();
    const el = $('m-g-state');
    el.hidden = false;
    el.className = 'mmatch ' + (v.cls === 'bad' ? 'bad' : 'ok');
    el.textContent = v.text;
  }

  function touched() {
    changed = true; onDirty(true);
    status('Changed: Save to keep it (the Mega gets the new combos at once).', 'warn');
  }

  // ---------- save ----------
  async function save(text) {
    const body = text ?? (cfg ? toYaml(cfg) : null);
    if (body === null) { status('modes.yaml has a mistake: fix it in the File tab.', 'bad'); return false; }
    const saved = await postJson('api/modes', { yaml: body });
    if (!saved.ok) { status(saved.error, 'bad'); toast(saved.error, 'bad', 5000); return false; }
    const res = saved.data;
    loaded = { ...loaded, yaml: body, file: res.file, saved: true, error: null };
    changed = false; onDirty(false);
    maskAt = 0;          // the colour finder re-reads the file: its painted picture follows
    status(`Saved in ${res.file}. The Mega has the new combos.`, 'ok');
    return true;
  }

  // ---------- Remote and phone (remote.yaml): saved as soon as it changes ----------
  let remote = null;
  async function loadRemote() {
    const got = (await getJson('api/remote')).data;
    if (!got || !got.remote) return;   // the Pi does not answer: the next load tries again
    remote = got.remote;
    $('rm-limit').value = remote.stick_limit_pct;
    $('rm-limitv').textContent = `${remote.stick_limit_pct} %`;
    $('rm-guest').checked = remote.guest;
    const url = `${location.protocol}//${location.host}/phone.html`;
    $('rm-link').href = url;
    $('rm-link').textContent = url;
  }
  async function saveRemote(next) {
    const favs = next.favorites.map((f) => `  - {combo: ${f.combo}, name: ${JSON.stringify(f.name)}}`).join('\n');
    const yaml = `# ROS2D2 Remote window and phone view (saved from the web console).\n` +
      `stick_limit_pct: ${next.stick_limit_pct}\nguest: ${next.guest}\nfavorites:${favs ? `\n${favs}` : ' []'}\n`;
    const saved = await postJson('api/remote', { yaml });
    if (!saved.ok) { toast(saved.error, 'bad', 5000); loadRemote(); return; }
    remote = next;
    toast(`Saved: the virtual Navs' sticks go up to ${next.stick_limit_pct} %${next.guest ? ', the phone shows only the actions' : ''}`, 'ok', 2500);
  }
  $('rm-limit').addEventListener('input', (e) => { $('rm-limitv').textContent = `${e.target.value} %`; });
  $('rm-limit').addEventListener('change', (e) => { if (remote) saveRemote({ ...remote, stick_limit_pct: Number(e.target.value) }); });
  $('rm-guest').addEventListener('change', (e) => { if (remote) saveRemote({ ...remote, guest: e.target.checked }); });

  function show() {
    visible = true;
    loadRemote();
    $('save').disabled = locked;
    if (!subscribed) {
      subscribed = true;
      subscribe('/marker/mask/compressed', 'sensor_msgs/msg/CompressedImage', onMask, 200);
      subscribe('/marker/pick_result', 'std_msgs/msg/String', onPickResult);
      subscribe('/r2/mode', 'std_msgs/msg/String', onMode);
      subscribe('/mega/pads', 'std_msgs/msg/String', (m) => {
        let now;
        try { now = JSON.parse(m.data); } catch { return; }
        const other = isPadawan(now) !== isPadawan(pads);
        pads = now;
        if (other && cfg) renderList();
      });
      subscribe('/come/state', 'std_msgs/msg/String', onCome, 200);
      subscribe('/gestures/state', 'std_msgs/msg/String', onGestures, 200);
    }
    clearInterval(ticker);
    ticker = setInterval(tick, 1000);
    tick();
  }

  function hide() {
    if (!visible) return;
    visible = false;
    $('save').disabled = false;
    clearInterval(ticker);
    publish('/marker/preview', 'std_msgs/msg/Bool', { data: false });
    stopStream($('m-pic'));
    $('m-pic').removeAttribute('src');
    maskAt = 0;
  }

  $('m-pic').addEventListener('click', onClick);
  $('m-pic').addEventListener('load', () => { $('m-picmsg').textContent = ''; });
  $('m-camera').addEventListener('change', (e) => {
    cfg.follow.camera = e.target.value;
    $('m-camname').textContent = e.target.value;
    lastPick = null;
    $('m-cross').hidden = true;
    stopStream($('m-pic'));
    touched();
    status('Changed the camera: Save first, then click on the colour in its picture.', 'warn');
  });
  $('m-come-camera').addEventListener('change', (e) => {
    cfg.come.camera = e.target.value;
    touched();
  });
  $('m-g-camera').addEventListener('change', (e) => {
    cfg.gestures.camera = e.target.value;
    touched();
  });
  $('m-g-sound').addEventListener('input', (e) => {
    cfg.gestures.sound_recognized = e.target.value.trim();
    touched();
  });
  // Leaving the page with the tab open: the camera need not keep sending for the preview
  window.addEventListener('pagehide', () => { if (visible) publish('/marker/preview', 'std_msgs/msg/Bool', { data: false }); });

  return {
    load,
    save,
    show,
    hide,
    fileText: () => (changed && cfg ? toYaml(cfg) : loaded.yaml),
    fileName: () => loaded.file + (loaded.saved ? '' : ' (the package default: saving creates ~/.config/ros2d2/modes.yaml)'),
    onError(cb) { errorCb = cb; },
  };
}
