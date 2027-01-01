// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Motion: how R2 drives, avoids things and patrols (nav.yaml), one card per group with the
// basics shown and the rest under "Advanced (n)", applied live to the navigator as you move a slider
// and kept with Save; and "Map and route": slam_toolbox's map (new, save, localize in, off), a goal by
// a click on the floor and the patrol route on the map. (It was the Navigation page's Settings window
// and Map panel, navpage.js, 2026-12-20.)
import { getJson, poll, postJson } from './api.js';
import { call, publish } from './rosbridge.js';
import { formatCm, fromUi, toUi, uiScale } from './units.js';
import { BASIC, FIELDS, GROUPS, changedKeys, getK, liveOrder, liveParam, setK, toNavYaml } from './navsettings.js';
import { driveCard } from './drivecal.js';
import { savedCard } from './savedcfg.js';
import { splitBasic } from './configlogic.js';
import { renderCard, renderList } from './configshell.js';
import { createNavMap } from './navmap.js';
import { P, frameState, loadFiles, locateNow, mapNavNow, mapTfNow, mapTfShown, onNav, start, stop } from './navdata.js';
import { confirmDialog, promptDialog } from './dialog.js';
import { CONFIRM } from './confirms.js';
import { toast } from './savekey.js';
import { onHardware } from './hardware.js';
import { ROUTE_MAX, goalRefusal, locateView, mapActions, mapName, onKnownMap, saveEnd, odomToMap, routeCommand, statusLine, tierLine } from './maplogic.js';

const HELP = {
  'Safety circle': 'R2 keeps everything ahead outside the safety circle and slows down as things come near it. A sensor\'s own stop distance can only stop it earlier, never later.',
  Speed: 'How fast R2 drives and turns, and how gently it speeds up and slows down (it weighs about 40 kg).',
  'Blocked (Go to a point, Patrol)': 'What R2 does when something blocks its way to a point: wait, back up, or give up.',
  'Go forward': 'Go forward drives straight on; when blocked it searches for the freest way, only where a sensor looks.',
  'Patrol and Free roam': 'Patrol and Free roam: how far from the start, how often it turns or pauses, and greeting people.',
  Explore: 'Explore maps the place on its own: how fast, how far, for how long. It needs the map on (Map and route, New map).',
  Sensors: 'How the distance sensors are filtered and how long R2 remembers something it saw.',
};
const MAP_ID = 'map', DRIVE_ID = 'drive', SAVED_ID = 'saved';

export function createMotionTab({ unsaved, log = () => {} }) {
  const root = document.getElementById('motion');
  const list = root.querySelector('.cfglist'), side = root.querySelector('.cfgside');
  let selected = 'Safety circle', shown = false, built = false;
  const cards = new Map();      // id -> { root, setUnsaved, refresh }

  // ---------- settings: applied live, Save keeps them ----------
  // the wander and explore settings are doubles on the ROS side (a pair: a double array)
  const isInt = (k) => !/^(wander|explore)\./.test(k) && Number.isInteger(P.navDefaults[k]) && FIELDS.find((f) => f.key === k)?.step >= 1;
  function paramValue(k, v) {
    if (typeof v === 'boolean') return { type: 1, bool_value: v };
    if (typeof v === 'string') return { type: 4, string_value: v };
    if (Array.isArray(v)) return { type: 8, double_array_value: v.map(Number) };
    return isInt(k) ? { type: 2, integer_value: Math.round(v) } : { type: 3, double_value: v };
  }
  // a field's key -> the parameter it sets, on the navigator and on the node of its block (wander, explore) too
  async function applyLive(key) {
    const { name, value } = liveParam(P.nav, key);
    const nodes = name.startsWith('wander.') ? ['/navigator', '/wander'] : name.startsWith('explore.') ? ['/navigator', '/explore'] : ['/navigator'];
    for (const n of nodes) {
      const r = await call(`${n}/set_parameters`, 'rcl_interfaces/srv/SetParameters', { parameters: [{ name, value: paramValue(name, value) }] });
      const res = r && r.results && r.results[0];
      if (res && !res.successful) toast(`${name}: ${res.reason}`, 'warn', 6000);
    }
  }
  function fmt(f, v) {
    if (f.bool) return v ? 'on' : 'off';
    if (f.options) return v;
    return `${Math.round(toUi(f, v) * 100) / 100} ${uiScale(f.unit).unit || ''}`.trim();
  }
  const changedHere = new Set();      // keys moved since the last save
  function field(f) {
    const row = document.createElement('div');
    row.className = 'f';
    row.dataset.k = f.key;
    const id = `nav-${f.key}`;
    const ctl = f.bool ? `<input type="checkbox" id="${id}" data-k="${f.key}">`
      : f.options ? `<select id="${id}" data-k="${f.key}">${f.options.map((o) => `<option>${o}</option>`).join('')}</select>`
      : `<input type="range" id="${id}" data-k="${f.key}" min="${toUi(f, f.min)}" max="${toUi(f, f.max)}" step="${toUi(f, f.step)}">`;
    row.innerHTML = `<label for="${id}"></label>${ctl}<b></b><small class="help"></small>`;
    row.querySelector('label').textContent = f.label;
    row.querySelector('.help').textContent = f.help || '';
    const inp = row.querySelector('[data-k]');
    const show = () => { row.querySelector('b').textContent = fmt(f, getK(P.nav, f.key)); };
    const load = () => { if (f.bool) inp.checked = !!getK(P.nav, f.key); else inp.value = f.options ? getK(P.nav, f.key) : toUi(f, getK(P.nav, f.key)); show(); };
    load();
    inp.addEventListener(f.bool || f.options ? 'change' : 'input', () => {
      setK(P.nav, f.key, f.bool ? inp.checked : f.options ? inp.value : fromUi(f, Number(inp.value)));
      changedHere.add(f.key);
      unsaved.mark('motion');
      show(); marks();
    });
    inp.addEventListener('change', () => applyLive(f.key));
    row.load = load;
    return row;
  }
  function marks() {
    const ch = changedKeys(P.nav, P.navDefaults);
    root.querySelectorAll('.f').forEach((el) => el.classList.toggle('changed', ch.includes(el.dataset.k)));
    for (const c of cards.values()) c.setUnsaved(c.keys ? c.keys.filter((k) => changedHere.has(k)).length : 0);
    for (const b of list.querySelectorAll('.cfgitem')) {
      const g = GROUPS.find(([t]) => t === b.dataset.id);
      b.classList.toggle('dirty', !!g && g[2].some((f) => changedHere.has(f.key)));
    }
  }
  async function saveNav() {
    if (!P.nav || !Object.keys(P.nav).length) return { ok: null, text: 'The nav settings have not loaded yet' };
    const r = await postJson('api/nav', { yaml: toNavYaml(P.nav) });
    if (r.ok) { unsaved.clear('motion'); changedHere.clear(); P.navSaved = true; log(`· settings saved: ${r.data.file}`); }
    marks();
    return r.ok ? { ok: true, text: `Nav settings saved in ${r.data.file}` } : { ok: false, text: r.error };
  }
  async function defaults(keys) {
    if (!(await confirmDialog(CONFIRM.navDefaults))) return;
    const order = liveOrder(P.nav, P.navDefaults).filter((k) => keys.includes(k));   // no step in between breaks the body-width checks
    for (const k of keys) { setK(P.nav, k, getK(P.navDefaults, k)); changedHere.add(k); }
    unsaved.mark('motion');
    for (const el of root.querySelectorAll('.f')) if (keys.includes(el.dataset.k)) el.load();
    marks();
    for (const k of order) await applyLive(k);          // one at a time, in that order
  }
  const saveAction = { onClick: async () => { const r = await saveNav(); toast(r.text, r.ok ? 'ok' : r.ok === null ? 'warn' : 'bad'); }, title: 'Keep the navigation settings in ~/.config/ros2d2/nav.yaml' };

  function groupCard([title, ic, fields]) {
    const { basic, advanced } = splitBasic(fields, BASIC[title] || []);
    const c = renderCard({ title, icon: ic, help: HELP[title], summary: P.navError ? `nav.yaml: ${P.navError}` : null,
      basic: basic.map(field), advanced: advanced.map(field),
      actions: { defaults: { onClick: () => defaults(fields.map((f) => f.key)), title: 'This group back to the package\'s defaults (applied now; Save to keep it)' }, save: saveAction } });
    c.keys = fields.map((f) => f.key);
    return c;
  }

  // ---------- Map and route ----------
  let mapView = null;
  const MP = { slam: null, slamPending: null, slamError: '', hw: null, clickRoute: false };
  const $m = (id) => root.querySelector(`#${id}`);
  function mapCard() {
    const tools = document.createElement('div');
    tools.className = 'maproute';
    tools.innerHTML = `
      <canvas id="mo-map" width="900" height="600" aria-label="R2 from above: click the floor to send it there"></canvas>
      <div class="maptools">
      <div class="hint" id="mo-hint">Click the floor to send R2 there: on the map while R2 is localized, otherwise in the odometry frame (on a saved map, not until R2 is placed).</div>
      <div class="toolbar">
        <span class="seg" title="What a click on the floor does"><button id="mo-click-goal" class="on" title="A click sends R2 there"><i class="fa-solid fa-location-crosshairs"></i>Goal</button><button id="mo-click-route" title="A click adds a point to the patrol route (R2 localized on the map)"><i class="fa-solid fa-route"></i>Route point</button></span>
        <button id="mo-cancel" title="Forget the goal: R2 stops heading there"><i class="fa-solid fa-xmark"></i>Cancel goal</button>
        <button id="mo-clearroute" title="Forget the patrol route"><i class="fa-solid fa-eraser"></i>Clear route</button>
        <span class="hint flush" id="mo-routeinfo"></span>
      </div>
      <div class="toolbar">
        <button id="mo-map-on" title="Start a new map: R2 maps the place as he drives round it"><i class="fa-solid fa-map"></i>New map</button>
        <button id="mo-map-save" title="Keep this map, its route and where it started under a name"><i class="fa-solid fa-floppy-disk"></i>Save map as…</button>
        <label class="chk" title="Localize R2 on a saved map (ROS2D2 restarts)"><i class="fa-solid fa-location-dot"></i><select id="mo-map-loc" aria-label="Localize in a saved map"></select></label>
        <button id="mo-map-off" title="No map: R2 navigates in odometry only (ROS2D2 restarts)"><i class="fa-solid fa-power-off"></i>Map off</button>
        <span class="hint flush" id="mo-mapslam">–</span>
      </div>
      <div id="mo-locate" hidden>
        <div class="hint" id="mo-loc-text" role="status"></div>
        <div class="toolbar">
          <button id="mo-loc-yes" class="primary" title="R2 is where the map shows him now: from here on he knows where he is"><i class="fa-solid fa-check"></i>Yes, he is here</button>
          <button id="mo-loc-no" title="He is not there"><i class="fa-solid fa-xmark"></i>No</button>
          <button id="mo-loc-find" title="Look for R2 on the whole map, standing still. It does not move him"><i class="fa-solid fa-magnifying-glass-location"></i>Find R2</button>
          <button id="mo-loc-turn" title="You turn him right round with the controller while the lidar looks: it sees more walls"><i class="fa-solid fa-rotate"></i>Turn by hand</button>
          <button id="mo-loc-place" title="Mark on the map where he is: press there and drag to where he looks"><i class="fa-solid fa-hand-pointer"></i>Place R2</button>
        </div>
      </div>
      <div class="hint" id="mo-mapstatus">map: no data</div>
      <div class="hint" id="mo-maptier"></div>
      <div class="hint warn" id="mo-maprefusal" hidden></div>
      </div>`;
    const c = renderCard({ title: 'Map and route', icon: 'fa-map', summary: 'The map, a goal by a click on the floor, and the patrol route on the map.',
      help: 'New map: R2 maps while you drive it round. Save it under a name; later, Localize in it, say yes when R2 finds where he is (or place him by hand), and a click sends it there on the map, and Route point builds the patrol route Patrol follows. New map, Localize and Map off restart ROS2D2.',
      basic: [tools] });
    return c;
  }
  function wireMap() {
    mapView = createNavMap($m('mo-map'), { onGoal: onFloor, onSelect() {}, onMove() {}, onRemove() {} });
    $m('mo-click-goal').onclick = () => setClick(false);
    $m('mo-click-route').onclick = () => setClick(true);
    $m('mo-cancel').onclick = () => { publish('/nav/cancel', 'std_msgs/msg/Empty', {}); log('· goal cancelled'); toast('Goal cancelled', 'ok'); };
    $m('mo-clearroute').onclick = () => { P.route = []; sendRoute(); log('· patrol route cleared'); };
    $m('mo-map-on').onclick = () => switchSlam('mapping');
    $m('mo-map-off').onclick = () => switchSlam('off');
    $m('mo-map-loc').onchange = () => { const name = $m('mo-map-loc').value; $m('mo-map-loc').value = ''; if (name) switchSlam('localize', name); };
    $m('mo-map-save').onclick = async () => {
      const name = await promptDialog({ title: 'Save the map as', icon: 'fa-floppy-disk', ok: 'Save', max: 32,
        value: (slamNow(mapNavNow()) || {}).map || '', fix: mapName,
        lines: ['The route and where the map started are saved with it.'] });
      if (!name) return;
      publish('/map_nav/cmd', 'std_msgs/msg/String', { data: JSON.stringify({ op: 'save', name }) });
      MP.saving = { name, n: mapNavNow()?.saved ?? 0, at: performance.now() };
      toast(`Saving the map as ${name}`, 'ok');
    };
    for (const [id, op] of [['find', 'find'], ['turn', 'turn'], ['no', 'no']]) $m(`mo-loc-${id}`).onclick = () => { setPlace(false); locate({ op }); };
    $m('mo-loc-yes').onclick = () => { const l = locateNow(); setPlace(false); if (l && l.state === 'offer') locate({ op: 'yes', id: l.id }); };
    $m('mo-loc-place').onclick = () => setPlace(!mapView.opts.onPlace);
    showRoute();
  }
  const locate = (cmd) => publish('/locate/cmd', 'std_msgs/msg/String', { data: JSON.stringify(cmd) });
  // Place R2: the next drag on the map says where he is and where he looks (odom on the canvas, map to the Pi)
  function setPlace(on) {
    mapView.opts.onPlace = !on ? null : (x, y, th) => {
      const tf = mapTfShown();
      if (th === null) return toast('Press where R2 is and drag to where he looks', 'warn');
      if (!tf) return toast('No map yet', 'warn');
      setPlace(false);
      locate({ op: 'place', pose: [...odomToMap(tf, x, y), tf.th + th] });
    };
    $m('mo-loc-place').classList.toggle('on', on);
    showMap();
  }
  // a click is in odom (the canvas); while R2 is localized the goal goes on the map (map_nav plans it)
  function sendGoal(x, y) {
    const no = goalRefusal(mapNavNow(), slamNow(mapNavNow()), locateNow());
    if (no) return toast(no, 'warn');
    const st = mapNavNow(), tf = mapTfNow(), frame = st && st.loc === 'ok' && tf ? 'map' : 'odom';
    const [gx, gy] = frame === 'map' ? odomToMap(tf, x, y) : [x, y];
    publish('/nav/goal', 'geometry_msgs/msg/PoseStamped',
      { header: { frame_id: frame }, pose: { position: { x: gx, y: gy, z: 0 }, orientation: { x: 0, y: 0, z: 0, w: 1 } } });
    toast(`Goal x ${formatCm(gx)}, y ${formatCm(gy)} (${frame})`, 'ok');
  }
  function onFloor(x, y) {
    if (!MP.clickRoute) return sendGoal(x, y);
    const tf = mapTfNow();
    const no = goalRefusal(mapNavNow(), slamNow(mapNavNow()), locateNow());
    if (no) return toast(no, 'warn');
    if (!mapActions(mapNavNow(), slamNow(mapNavNow())).canRoute || !tf) return toast('Route points need R2 localized on the map', 'warn');
    if (P.route.length >= ROUTE_MAX) return toast(`A route holds at most ${ROUTE_MAX} points`, 'warn');
    const at = odomToMap(tf, x, y);
    if (!onKnownMap(P.map, at[0], at[1])) return toast('That point is off the map: no route point there', 'warn');
    P.route = [...P.route, at];
    sendRoute();
    toast(`Point ${P.route.length} of the patrol route. To send R2 to one point, press Goal first`, 'ok');
  }
  function setClick(route) {
    MP.clickRoute = route;
    $m('mo-click-goal').classList.toggle('on', !route);
    $m('mo-click-route').classList.toggle('on', route);
  }
  // latched, like map_nav's own copy: the navigator and map_nav take it even if they start later
  function sendRoute() {
    P.routeAt = performance.now();
    publish('/nav/route', 'std_msgs/msg/String', { data: routeCommand(P.route) }, { latch: true });
    showRoute();
  }
  function showRoute() {
    const n = P.route.length, box = $m('mo-routeinfo');
    if (box) box.textContent = n ? `patrol route: ${n} point${n > 1 ? 's' : ''}` : 'no patrol route';
  }
  // what runs now: map_nav's own slam and map while it talks (api/system/slam says what was chosen)
  function slamNow(st) { return st && typeof st.slam === 'string' ? { ...(MP.slam || {}), slam: st.slam, map: st.map || '' } : MP.slam; }
  const SWITCH_MAX_MS = 60000, SAVE_MAX_MS = 15000;
  // a save just asked for: once it is done, whether to go on with that map
  async function watchSave(st) {
    const s = MP.saving, end = saveEnd(st, s);
    if (!s || (!end && performance.now() - s.at < SAVE_MAX_MS)) return;
    MP.saving = null;
    if (end !== 'saved') { toast(end ? st.why : 'The map: no answer from the Pi', 'bad', 8000); return; }
    if (await confirmDialog(CONFIRM.useMap(s.name))) switchSlam('localize', s.name, true);
  }
  function switchDone(st) {
    const p = MP.slamPending;
    if (!p) return true;
    const ran = st ? st.slam === p.slam && (p.slam !== 'localize' || st.map === p.map) : p.slam === 'off' && MP.slam && MP.slam.slam === 'off';
    if (ran || performance.now() - p.at > SWITCH_MAX_MS) MP.slamPending = null;
    return !MP.slamPending;
  }
  function showMap() {
    if (!mapView) return;
    const st = mapNavNow(), sl = slamNow(st), a = mapActions(st, sl), slam = sl && sl.slam, idle = switchDone(st), p = MP.slamPending;
    $m('mo-mapslam').textContent = !idle ? `switching to ${p.slam}${p.map ? ` ${p.map}` : ''}…` : !sl ? '–' : slam === 'localize' ? `localize in ${sl.map}` : slam;
    $m('mo-map-on').disabled = !idle || !a.canMap;
    $m('mo-map-save').disabled = !a.canSave;
    $m('mo-map-loc').disabled = !idle || !a.canLocalize;
    $m('mo-map-off').disabled = !idle || !sl || slam === 'off';
    $m('mo-click-route').disabled = !a.canRoute && !MP.clickRoute;
    $m('mo-mapstatus').textContent = st ? statusLine(st) : slam === 'off' ? 'map off: R2 navigates in odometry only' : statusLine(null);
    $m('mo-maptier').textContent = tierLine(st, MP.hw);
    const box = $m('mo-locate');
    box.hidden = slam !== 'localize';
    if (box.hidden && mapView.opts.onPlace) mapView.opts.onPlace = null;
    if (!box.hidden) {
      const v = locateView(locateNow()), putting = !!mapView.opts.onPlace;
      $m('mo-loc-text').textContent = putting ? 'Press on the map where R2 is and drag to where he looks' : v.text;
      $m('mo-loc-text').className = `hint ${putting ? 'warn' : v.tone}`;
      for (const [k, on] of Object.entries(v.buttons)) $m(`mo-loc-${k}`).hidden = !on;
    }
    const refusal = st && st.refusal;
    $m('mo-maprefusal').hidden = !refusal;
    $m('mo-maprefusal').textContent = refusal || '';
    const sel = $m('mo-map-loc'), maps = (MP.slam && MP.slam.maps) || [];
    if (sel.dataset.maps !== maps.join('\n') || !sel.options.length) {
      sel.dataset.maps = maps.join('\n');
      sel.replaceChildren(new Option(maps.length ? 'Localize in ▾' : 'Localize in ▾ (no saved map)', ''), ...maps.map((n) => new Option(n, n)));
    }
  }
  async function loadSlam() {
    if (!shown || selected !== MAP_ID) return;
    const r = await getJson('api/system/slam');
    if (r.data && typeof r.data.slam === 'string') MP.slam = r.data;
    const err = (r.data && typeof r.data.error === 'string' && r.data.error) || '';
    if (err && err !== MP.slamError) { toast(`Map switch failed: ${err}`, 'bad', 10000); MP.slamPending = null; }
    if (r.data) MP.slamError = err;
    showMap();
  }
  // only the map's nodes change, ROS2D2 goes on. A map being built is lost unless saved: asked first
  async function switchSlam(slam, map = '', saved = false) {
    const building = (slamNow(mapNavNow()) || {}).slam === 'mapping';
    if (building && !saved && !(await confirmDialog(CONFIRM.slam))) return;
    const r = await postJson('api/system/slam', { slam, map });
    if (!r.ok) { toast(r.error, 'bad'); return; }
    if (r.data.warning) toast(r.data.warning, 'warn', 8000);
    else toast(r.data.unchanged ? 'Already so' : 'Changing the map…', 'ok');
    if (!r.data.unchanged) { MP.slamPending = { slam, map, at: performance.now() }; MP.slamError = ''; }
    loadSlam();
  }
  poll(loadSlam, 5000);
  setInterval(() => { if (shown && selected === MAP_ID) showMap(); }, 1000);
  onHardware((hw) => { MP.hw = hw; showMap(); });
  onNav((kind) => { if (kind === 'mapnav') { showRoute(); showMap(); watchSave(mapNavNow()); } });
  (function frame() {
    if (shown && selected === MAP_ID && mapView && !document.hidden) mapView.draw(frameState({ showMap: true }));
    requestAnimationFrame(frame);
  })();

  // ---------- the list and the cards ----------
  const ITEMS = [...GROUPS.map(([t, ic]) => ({ id: t, icon: ic, text: t })), { id: MAP_ID, icon: 'fa-map', text: 'Map and route' },
    { id: DRIVE_ID, icon: 'fa-gamepad', text: 'Drive calibration' },
    { id: SAVED_ID, icon: 'fa-bookmark', text: 'Saved settings' }];
  // the Pi wrote nav.yaml (calibration, saved settings): read it again and give the navigator the new values, one at
  // a time, in the order that never breaks its checks between two of them
  const LIVE = new Set(FIELDS.map((f) => liveParam({}, f.key).name));
  async function driveApplied(names) {
    const was = structuredClone(P.nav);
    await loadFiles();
    const order = liveOrder(was, P.nav);
    const at = (k) => order.findIndex((x) => x === k || x.startsWith(`${k}.`));
    for (const k of names.filter((n) => LIVE.has(n)).sort((a, b) => at(a) - at(b))) if (getK(P.nav, k) !== undefined) await applyLive(k);
  }
  function select(id) {
    selected = ITEMS.some((i) => i.id === id) ? id : ITEMS[0].id;
    renderList(list, ITEMS, selected, select);
    if (!cards.has(selected)) {
      const c = selected === MAP_ID ? mapCard() : selected === DRIVE_ID ? driveCard({ applied: driveApplied, pending: () => unsaved.keys().includes('motion') })
        : selected === SAVED_ID ? savedCard({ applied: driveApplied, pending: () => unsaved.keys().includes('motion'), toDrive: () => select(DRIVE_ID) }) : groupCard(GROUPS.find(([t]) => t === selected));
      cards.set(selected, c);
      side.append(c.root);
      if (selected === MAP_ID) wireMap();
    }
    for (const [id, c] of cards) { c.root.hidden = id !== selected; c.show?.(shown && id === selected); }
    marks();
    if (selected === MAP_ID) loadSlam();
  }
  function build() {
    for (const c of cards.values()) c.root.remove();
    cards.clear();
    mapView = null;
    built = true;
    select(selected);
  }
  onNav((kind) => { if (kind === 'files' && !unsaved.keys().includes('motion')) build(); });

  return {
    show(section) {
      if (!shown) { shown = true; start(); }
      if (!built) loadFiles();
      if (section === 'map') selected = MAP_ID;
      if (section === 'drive') selected = DRIVE_ID;
      if (section === 'saved') selected = SAVED_ID;
      if (built) select(selected);
    },
    hide() { if (shown) { shown = false; stop(); cards.get(DRIVE_ID)?.show(false); } },
    save: saveNav,
  };
}
