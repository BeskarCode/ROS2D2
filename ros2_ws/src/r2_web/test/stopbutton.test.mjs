// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createStopButton } from '../www/stopbutton.js';

// the least of a document: elements that keep what is set on them and fire their click listeners
function fakeEl(tag) {
  const listeners = [];
  return {
    tag, className: '', id: '', type: '', textContent: '', attrs: {}, children: [],
    setAttribute(k, v) { this.attrs[k] = String(v); },
    append(...c) { this.children.push(...c); },
    addEventListener(ev, fn) { if (ev === 'click') listeners.push(fn); },
    click() { for (const fn of listeners) fn({}); },
  };
}
const fakeDoc = { createElement: fakeEl, createTextNode: (t) => ({ text: t }) };

test('a red STOP with an accessible name, no confirm, never disabled', async () => {
  let n = 0; const shown = [];
  const b = createStopButton(fakeDoc, { stop: async () => { n++; return { ok: false, failed: ['/r2/auto_mode/disable: no answer'] }; },
    notify: (...a) => shown.push(a) });
  assert.equal(b.id, 'r2stop'); assert.match(b.className, /\bdanger\b/); assert.equal(b.type, 'button');
  assert.equal(b.attrs['aria-label'], 'STOP: let the virtual Navs go, cancel the goal and switch the mode and face tracking off');
  b.click(); b.click(); await new Promise((r) => setImmediate(r));
  assert.equal(n, 2);                                  // every press stops again
  assert.equal(b.disabled, undefined);
  assert.equal(shown[0][1], 'bad'); assert.match(shown[0][0], /^STOP not confirmed/);
});
