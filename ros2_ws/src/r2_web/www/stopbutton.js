// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The STOP that is always in the desktop header (statusbar.js puts it after the pills). No confirm,
// never disabled: every press stops again, and the toast says what did not answer.
import { stopMessage } from './stopall.js';

/** doc: the document. stop: runs stopAll and gives { ok, failed }. notify: toast(text, cls, ms). */
export function createStopButton(doc, { stop, notify }) {
  const b = doc.createElement('button');
  b.id = 'r2stop';
  b.className = 'danger';
  b.type = 'button';
  b.title = 'Let the virtual Navs go, cancel the go-to goal and switch the automatic mode and face tracking off';
  b.setAttribute('aria-label', 'STOP: let the virtual Navs go, cancel the goal and switch the mode and face tracking off');
  const i = doc.createElement('i');
  i.className = 'fa-solid fa-hand';
  b.append(i, doc.createTextNode('STOP'));
  b.addEventListener('click', async () => {
    const r = await stop();
    const m = stopMessage(r);
    notify(m.text, m.cls, r.ok ? 2500 : 8000);
  });
  return b;
}
