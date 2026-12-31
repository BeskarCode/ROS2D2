// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// What the pages ask before something that cannot be undone with a click. Each one is what
// confirmDialog (dialog.js) takes. STOP never asks.
export const CONFIRM = {
  restart: {
    title: 'Save and restart ROS2D2?', icon: 'fa-power-off', ok: 'Save and restart',
    lines: ['The settings are saved and ROS2D2 restarts to use the new camera list: about 30 s without cameras, sensors or navigation.'],
    warn: 'An automatic mode must be off: the Pi will not restart while one drives.',
  },
  navDefaults: {
    title: 'Back to the defaults?', icon: 'fa-rotate-left', ok: 'Use the defaults',
    lines: ['Every navigation setting goes back to the package defaults and is applied now. Save keeps them.'],
  },
  resetRoom: {
    title: 'Reset the simulated room?', icon: 'fa-rotate-left', ok: 'Reset',
    lines: ['The objects added or moved go back to how the room started, and the trail is cleared.'],
  },
  slam: {
    title: 'Stop mapping?', icon: 'fa-map', ok: 'Stop mapping',
    lines: ['What you have not saved of this map is lost.'],
  },
  useMap: (name) => ({
    title: `Map saved as ${name}`, icon: 'fa-map', ok: 'Use this map now', cancel: 'Keep mapping',
    lines: ['Use it now: mapping ends, R2 looks for where he is on it and you say whether he is right.'],
  }),
  trimRuns: (n, oldest, newest) => ({
    title: `Delete ${n} old run${n === 1 ? '' : 's'}?`, icon: 'fa-trash', ok: `Save and delete ${n}`,
    lines: [n === 1 ? `With these limits the run of ${oldest} does not fit.` : `With these limits ${n} runs do not fit, from ${oldest} to ${newest}.`,
      'The runs marked Keep stay.'],
    warn: 'This cannot be undone: press Cancel and Keep the ones you want first.',
  }),
  deleteRun: {
    title: 'Delete this run?', icon: 'fa-trash', ok: 'Delete',
    lines: ['Its recording and its summary are removed from the Pi.'],
    warn: 'This cannot be undone: download the bag first to keep a copy.',
  },
};
