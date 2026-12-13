import test from 'node:test';
import assert from 'node:assert/strict';
import { createDirty, guardUnload } from '../www/dirty.js';

function fakeWindow() {
  const handlers = {};
  return {
    addEventListener: (t, f) => { (handlers[t] ||= []).push(f); },
    removeEventListener: (t, f) => { handlers[t] = (handlers[t] || []).filter((x) => x !== f); },
    fire(t) {
      const ev = { defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } };
      for (const f of handlers[t] || []) f(ev);
      return ev;
    },
  };
}

test('dirty while any key is marked; clear() clears all', () => {
  const seen = []; const d = createDirty((v) => seen.push(v));
  d.mark('cameras'); d.mark('cameras'); d.mark('sensors'); d.clear('cameras');
  assert.equal(d.dirty(), true); d.clear(); assert.equal(d.dirty(), false);
  assert.deepEqual(seen, [true, false]);          // only on change
});
test('keys() lists what is marked', () => {
  const d = createDirty(() => {});
  d.mark('a'); d.mark('b'); d.clear('a');
  assert.deepEqual(d.keys(), ['b']);
});
test('beforeunload only stops the page when dirty', () => {
  const win = fakeWindow(); const d = createDirty(() => {}); guardUnload(d, win);
  assert.equal(win.fire('beforeunload').defaultPrevented, false);
  d.mark('x'); assert.equal(win.fire('beforeunload').defaultPrevented, true);
});
test('the function guardUnload returns removes the guard', () => {
  const win = fakeWindow(); const d = createDirty(() => {}); const off = guardUnload(d, win);
  d.mark('x'); off();
  assert.equal(win.fire('beforeunload').defaultPrevented, false);
});
