// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Live's Lichtblick button: opens the Lichtblick app of this computer already connected to R2, read only
// (the Pi's side is r2_web/lichtblick.py). A page cannot know whether an app took a link, so when this window
// keeps the focus the help opens: how to install it, Windows' links and the address to type by hand.
//   initLichtblick({ group, open, help })
// Runs' button opens the app with that run's recording, read from the Pi: openRun(id).
import { getJson } from './api.js';
import { helpDialog } from './dialog.js';

export const LINKS_FILE = 'lichtblick-links.cmd';
const WAIT_MS = 2500;

export const liveAddress = (host) => `ws://${host}/lichtblick`;
export const appLink = (host) => `lichtblick://open?ds=foxglove-websocket&ds.url=${encodeURIComponent(liveAddress(host))}`;

export const runAddress = (host, id) => `http://${host}/api/runs/${id}/${id}.mcap`;     // the app wants the .mcap at the end
export const runLink = (host, id) => `lichtblick://open?ds=remote-file&ds.url=${encodeURIComponent(runAddress(host, id))}`;

const LIVE = { title: 'R2 live in Lichtblick', does: 'already connected to R2. It only looks: R2 cannot be driven from it', source: 'Foxglove WebSocket' };
const RUN = { title: 'This run in Lichtblick', does: 'with this run, read from the Pi (nothing to download)', source: 'Remote file' };

export function helpHtml(what = LIVE) {
  return `<p>The button opens the Lichtblick app of this computer, ${what.does}.</p>
<ol>
<li>Install <a href="https://github.com/lichtblick-suite/lichtblick/releases" target="_blank" rel="noopener">Lichtblick</a> (free, no account).</li>
<li><b>Windows</b>: Lichtblick does not take its links until you run this file, once: <a href="${LINKS_FILE}" download>${LINKS_FILE}</a>.</li>
<li>Press the button again and let the browser open Lichtblick.</li>
<li>Choose the "R2 runs" layout (<a href="https://github.com/BeskarCode/ROS2D2/tree/main/tools/lichtblick" target="_blank" rel="noopener">how to import it</a>).</li>
</ol>
<p>Or by hand, in Lichtblick: <b>Open connection</b> → <b>${what.source}</b>, with this address:</p>
<input readonly aria-label="The address for Lichtblick">`;
}

function showHelp(what, url) {
  const body = document.createElement('div');
  body.innerHTML = helpHtml(what);
  const address = body.querySelector('input');
  address.value = url;
  address.addEventListener('focus', () => address.select());
  helpDialog({ title: what.title, body });
}

/** Opens the app with that link; if this window keeps the focus nothing took it: the help. */
function openApp(link, help) {
  let left = false;
  const gone = () => { left = true; };
  window.addEventListener('blur', gone, { once: true });
  location.href = link;
  setTimeout(() => {
    window.removeEventListener('blur', gone);
    if (!left && document.hasFocus()) help();
  }, WAIT_MS);
}

export const openRun = (id) => openApp(runLink(location.host, id), () => showHelp(RUN, runAddress(location.host, id)));

export async function initLichtblick({ group, open, help }) {
  const live = () => showHelp(LIVE, liveAddress(location.host));
  help.addEventListener('click', live);
  open.addEventListener('click', () => openApp(appLink(location.host), live));
  const { ok, data } = await getJson('/api/lichtblick');
  group.hidden = !(ok && data.available);       // this Pi has no foxglove_bridge
}
