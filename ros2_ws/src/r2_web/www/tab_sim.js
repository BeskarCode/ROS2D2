// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup -> Advanced -> Simulator: the simulated room (only while ROS2D2 runs the simulator): load a room,
// add a chair leg, a box, a person or a low box and drag them about, take one out, reset the room, the
// simulated controller (a touch of the foot stick, PS + L2), and each sensor unplugged by hand. A click
// on the floor sends R2 there. (It was the Navigation page's simulator tools, navpage.js, 2026-12-20.)
import { publish } from './rosbridge.js';
import { createNavMap } from './navmap.js';
import { P, frameState, loadFiles, onNav, start, stop } from './navdata.js';
import { createReadings } from './navreadings.js';
import { confirmDialog } from './dialog.js';
import { CONFIRM } from './confirms.js';
import { toast } from './savekey.js';
import { formatCm } from './units.js';

const ROOM_LABELS = { default: 'Test room', living: 'Living room', corridor: 'Narrow corridor', rooms: 'Several rooms', event: 'Event with people', step: 'A step down (10 cm)' };
const worldCmd = (cmd) => publish('/sim/world_cmd', 'std_msgs/msg/String', { data: JSON.stringify(cmd) });

export function createSimTab() {
  const box = document.getElementById('adv-sim');
  const $s = (id) => box.querySelector(`#${id}`);
  let shown = false, selected = null, moveTimer = 0;
  const readings = createReadings($s('sim-readings'), { onSwitch: (name, on) => worldCmd({ op: 'sensor', name, on }) });

  function select(id) { selected = id; $s('sim-del').disabled = $s('sim-shirt').disabled = id == null; }
  const map = createNavMap($s('sim-map'), {
    onGoal: (x, y) => {
      publish('/nav/goal', 'geometry_msgs/msg/PoseStamped', { header: { frame_id: 'odom' }, pose: { position: { x, y, z: 0 }, orientation: { x: 0, y: 0, z: 0, w: 1 } } });
      toast(`Goal x ${formatCm(x)}, y ${formatCm(y)}`, 'ok');
    },
    onSelect: select,
    onRemove: (id) => worldCmd({ op: 'remove', id }),
    onMove: (id, x, y, done) => {
      const now = performance.now();
      if (done || now - moveTimer > 100) { moveTimer = now; worldCmd({ op: 'move', id, x, y }); }
    },
  });
  function showRooms() {
    const sel = $s('sim-room'), names = (P.world && P.world.rooms) || [];
    if (sel.options.length !== names.length) sel.innerHTML = names.map((n) => `<option value="${n}">${ROOM_LABELS[n] || n}</option>`).join('');
    if (P.world && P.world.name && document.activeElement !== sel) sel.value = P.world.name;
  }
  function running() {
    const on = !!P.world;
    $s('sim-off').hidden = on;
    $s('sim-on').hidden = !on;
  }
  $s('sim-room').onchange = () => { worldCmd({ op: 'room', name: $s('sim-room').value }); P.trail = []; };
  $s('sim-reset').onclick = async () => { if (await confirmDialog(CONFIRM.resetRoom)) { worldCmd({ op: 'reset' }); P.trail = []; } };
  $s('sim-stick').onclick = () => worldCmd({ op: 'press', what: 'stick' });
  $s('sim-press').onclick = () => worldCmd({ op: 'press', what: 'button' });
  $s('sim-del').onclick = () => { if (selected != null) worldCmd({ op: 'remove', id: selected }); };
  const add = (kind, x, y) => worldCmd({ op: 'add', kind, x, y });
  $s('sim-post').onclick = () => add('post', 0, -1.3);
  $s('sim-box').onclick = () => add('box', -1.5, 1.2);
  $s('sim-person').onclick = () => worldCmd({ op: 'add', kind: 'post', x: 0, y: -1.3, r: 0.15, height: 1.7, marker: true });
  $s('sim-low').onclick = () => add('low', 0.6, -1.4);
  $s('sim-shirt').onclick = () => {
    const o = P.world && P.world.obstacles.find((q) => q.id === selected);
    if (o) worldCmd({ op: 'marker', id: o.id, on: !o.marker });
  };
  $s('sim-cancel').onclick = () => publish('/nav/cancel', 'std_msgs/msg/Empty', {});
  addEventListener('keydown', (e) => {
    if (!shown || (e.key !== 'Delete' && e.key !== 'Backspace') || selected == null || e.target.closest('input, select, textarea')) return;
    worldCmd({ op: 'remove', id: selected });
  });
  for (const id of ['sim-rays', 'sim-trail']) $s(id).addEventListener('change', () => map.redraw());
  select(null);

  onNav((kind) => {
    if (!shown) return;
    if (kind === 'world') {
      showRooms(); running(); readings.switches();
      if (selected != null && !P.world.obstacles.some((o) => o.id === selected)) select(null);
      if (P.world.error) toast(`room: ${P.world.error}`, 'warn');
    }
    if (kind === 'files' || kind === 'sensors' || (kind === 'world' && !box.querySelector('.rd .sw'))) readings.build();
    if (kind === 'state') readings.update();
  });
  (function frame() {
    if (shown && !document.hidden) map.draw(frameState({ showRays: $s('sim-rays').checked, showTrail: $s('sim-trail').checked, selected }));
    requestAnimationFrame(frame);
  })();

  return {
    show() { if (shown) return; shown = true; running(); start(); loadFiles(); },
    hide() { if (!shown) return; shown = false; stop(); },
  };
}
