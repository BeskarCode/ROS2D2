// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Live's Lichtblick button: opens the Lichtblick app of this computer already connected to R2, read only
// (the Pi's side is r2_web/lichtblick.py). A page cannot know whether an app took a link, so when this window
// keeps the focus the help opens: how to install it, Windows' links and the address to type by hand.
//   initLichtblick({ group, open, help })
import { getJson } from './api.js';
import { helpDialog } from './dialog.js';

export const LINKS_FILE = 'lichtblick-links.cmd';
const WAIT_MS = 2500;

export const liveAddress = (host) => `ws://${host}/lichtblick`;
export const appLink = (host) => `lichtblick://open?ds=foxglove-websocket&ds.url=${encodeURIComponent(liveAddress(host))}`;

export function helpHtml() {
  return `<p>The button opens the Lichtblick app of this computer, already connected to R2. It only looks: R2 cannot be driven from it.</p>
<ol>
<li>Install <a href="https://github.com/lichtblick-suite/lichtblick/releases" target="_blank" rel="noopener">Lichtblick</a> (free, no account).</li>
<li><b>Windows</b>: Lichtblick does not take its links until you run this file, once: <a href="${LINKS_FILE}" download>${LINKS_FILE}</a>.</li>
<li>Press the button again and let the browser open Lichtblick.</li>
<li>Choose the "R2 runs" layout (<a href="https://github.com/BeskarCode/ROS2D2/tree/main/tools/lichtblick" target="_blank" rel="noopener">how to import it</a>).</li>
</ol>
<p>Or by hand, in Lichtblick: <b>Open connection</b> → <b>Foxglove WebSocket</b>, with this address:</p>
<input readonly aria-label="R2's address for Lichtblick">`;
}

function showHelp() {
  const body = document.createElement('div');
  body.innerHTML = helpHtml();
  const address = body.querySelector('input');
  address.value = liveAddress(location.host);
  address.addEventListener('focus', () => address.select());
  helpDialog({ title: 'R2 live in Lichtblick', body });
}

export async function initLichtblick({ group, open, help }) {
  help.addEventListener('click', showHelp);
  open.addEventListener('click', () => {
    let left = false;
    const gone = () => { left = true; };
    window.addEventListener('blur', gone, { once: true });
    location.href = appLink(location.host);
    setTimeout(() => {
      window.removeEventListener('blur', gone);
      if (!left && document.hasFocus()) showHelp();
    }, WAIT_MS);
  });
  const { ok, data } = await getJson('/api/lichtblick');
  group.hidden = !(ok && data.available);       // this Pi has no foxglove_bridge
}
