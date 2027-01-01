// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// A Mega with padawan360 (our fork with ROS2D2) instead of ShadowMD: one Xbox 360 controller, its own
// combinations for the modes, and what its buttons do. Pure, tested with node --test (test/padawan.test.mjs).
import { MODES, MODE_LABELS, comboLabel } from './modesform.js';

/** Bit order, as VirtualXbox.h in the firmware reads it. */
export const XBUTTONS = ['UP', 'RIGHT', 'DOWN', 'LEFT', 'L1', 'L2', 'L3', 'R1', 'R2', 'R3', 'BACK', 'START', 'XBOX', 'A', 'B', 'X', 'Y'];
/** The combinations that can start a mode: r2_nav/modes.py PADAWAN_COMBOS and the firmware's ROS_COMBO_NAMES. */
export const PADAWAN_COMBOS = ['R2_UP', 'R2_RIGHT', 'R2_DOWN', 'R2_LEFT', 'L2_UP', 'L2_RIGHT', 'L2_DOWN', 'L2_LEFT'];
export const PADAWAN_TRACKING = 'L2_R2_LEFT';

export const isPadawan = (pads) => !!pads && pads.firmware === 'padawan360';
/** The name on screen of what the Mega runs ('' while it is not known). */
export const firmwareName = (pads) => ({ shadow: 'Shadow', padawan360: 'Padawan360' })[pads && pads.mega ? pads.firmware : ''] || '';

/** What padawan360's own sketch does with each button. The sounds are the builder's: by their use there. */
export const PADAWAN_ACTIONS = {
  START: 'Drive on / off', BACK: 'Random sounds and dome turns (on / off)',
  Y: 'Random sound, set 1', A: 'Random sound, set 2', B: 'Random sound, set 3',
  L1_X: 'Leia message', L1_A: 'System failure', L2_A: 'Alarm', R1_B: 'Disco',
  R1_UP: 'Volume up', R1_DOWN: 'Volume down', L1_DOWN: 'Logics dimmer',
};

/** The buttons of a combination: all but the last go down first, and then the last with them. */
export function padawanSteps(combo) {
  const all = combo.split('_');
  return { first: all.slice(0, -1), then: all };
}

/** As shortcutList (shortcuts.js): the modes, face tracking and the sketch's actions. */
export function padawanShortcuts(modes = {}) {
  const row = (combo, kind, what) => ({ combo, label: comboLabel(combo), kind, what });
  return [
    ...MODES.filter((m) => modes[m] && PADAWAN_COMBOS.includes(modes[m].combo)).map((m) => row(modes[m].combo, 'mode', `${MODE_LABELS[m]} (on / off)`)),
    row(PADAWAN_TRACKING, 'tracking', 'Face tracking (on / off)'),
    ...Object.entries(PADAWAN_ACTIONS).map(([c, what]) => row(c, 'padawan', what)),
  ];
}
