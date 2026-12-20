// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Help opens in a window, not folded open in the page: every <details class="howto"> (its summary is the
// button's text, the rest is the help) becomes a small button that opens helpDialog. The help stays
// written in the page's HTML, where it is easy to keep up to date.
//   initHowto()            (once per page)
import { helpDialog } from './dialog.js';

export function initHowto(root = document) {
  for (const d of root.querySelectorAll('details.howto')) {
    const sum = d.querySelector('summary');
    const label = sum ? sum.textContent.trim() : 'How it works';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'howbtn';
    btn.title = `${label}: opens the help`;
    btn.innerHTML = '<i class="fa-solid fa-circle-info"></i><span></span>';
    btn.querySelector('span').textContent = label;
    btn.addEventListener('click', () => {
      const body = document.createElement('div');
      for (const n of d.childNodes) if (n !== sum) body.append(n.cloneNode(true));
      helpDialog({ title: label, body });
    });
    d.hidden = true;
    d.before(btn);
  }
}
