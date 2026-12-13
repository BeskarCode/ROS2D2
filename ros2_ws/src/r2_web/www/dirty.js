// ROS2D2 web console: one tracker of unsaved changes, shared by Setup and Navigation.
// Each part of a page marks a key while it has changes not saved yet; the page shows the "Unsaved
// changes" chip from onChange and warns before it is closed or reloaded with changes pending.

/** onChange(dirty) runs only when the page goes from clean to dirty or back. */
export function createDirty(onChange) {
  const keys = new Set();
  const notify = (was) => { if (was !== keys.size > 0) onChange(keys.size > 0); };
  return {
    mark(key) { const was = keys.size > 0; keys.add(key); notify(was); },
    clear(key) { const was = keys.size > 0; if (key === undefined) keys.clear(); else keys.delete(key); notify(was); },
    dirty: () => keys.size > 0,
    keys: () => [...keys],
  };
}

/** Ask the browser to confirm leaving the page, only while d.dirty(). Returns the function that removes it. */
export function guardUnload(d, win = window) {
  const on = (e) => { if (d.dirty()) { e.preventDefault(); e.returnValue = ''; } };
  win.addEventListener('beforeunload', on);
  return () => win.removeEventListener('beforeunload', on);
}
