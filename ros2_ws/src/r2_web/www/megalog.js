// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The Mega's log, like tail -f: → what is sent, ← what it answers, repeats grouped on one line with a
// counter and the time of the last one; it follows the newest line while you are at the bottom, and
// stays where you are when you scroll up. Pause stops the list (the messages keep arriving). (It was
// the Console's Mega card, app.js, 2026-12-20.)
const MAX_LINES = 300;

function clock() {
  const d = new Date();
  return d.toLocaleTimeString('en-GB') + '.' + String(d.getMilliseconds()).padStart(3, '0').slice(0, 1);
}

/** log: the box for the lines; pause, clear: their buttons (optional). */
export function createMegaLog(log, { pause = null, clear = null } = {}) {
  let paused = false;
  function add(text, cls) {
    if (paused) return;
    const follow = log.scrollHeight - log.scrollTop - log.clientHeight < 24;
    const last = log.lastElementChild;
    if (last && last.dataset.text === text && last.dataset.cls === cls) {
      const n = Number(last.dataset.n) + 1;
      last.dataset.n = n;
      last.querySelector('.n').textContent = '×' + n;
      last.querySelector('.t').textContent = clock();
    } else {
      const div = document.createElement('div');
      div.className = cls;
      div.dataset.text = text; div.dataset.cls = cls; div.dataset.n = 1;
      div.innerHTML = '<span class="t"></span><span class="x"></span><span class="n"></span>';
      div.querySelector('.t').textContent = clock();
      div.querySelector('.x').textContent = text;
      log.append(div);
      while (log.childElementCount > MAX_LINES) log.firstElementChild.remove();
    }
    if (follow) log.scrollTop = log.scrollHeight;
  }
  if (pause) pause.addEventListener('click', () => {
    paused = !paused;
    pause.innerHTML = paused ? '<i class="fa-solid fa-play"></i>Resume' : '<i class="fa-solid fa-pause"></i>Pause';
    pause.classList.toggle('on', paused);
  });
  if (clear) clear.addEventListener('click', () => { log.textContent = ''; });
  return { add };
}
