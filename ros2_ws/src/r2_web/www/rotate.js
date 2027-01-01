// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// On a phone the console is used lying down: held upright, a cover asks to turn it. The header stays above
// the cover, so STOP always works. A PC with a narrow window, or a tablet, never sees it (a finger, and narrow).
//   onUpright(fn)   fn() when the phone is turned upright: let go what was held under the fingers
export const UPRIGHT = '(orientation: portrait) and (pointer: coarse) and (max-width: 600px)';
const upright = matchMedia(UPRIGHT);

export function onUpright(fn) { upright.addEventListener('change', () => { if (upright.matches) fn(); }); }

const cover = document.createElement('div');
cover.className = 'r2rotate';
cover.setAttribute('role', 'alert');
cover.innerHTML = '<div><div class="turn"><i class="fa-solid fa-mobile-screen-button"></i></div>'
  + '<h3>Turn the phone</h3><p>R2\'s console is used with the phone on its side.</p>'
  + '<p class="muted">Nothing happens? Switch off the phone\'s rotation lock.</p></div>';
const show = () => { cover.hidden = !upright.matches; document.documentElement.classList.toggle('upright', upright.matches); };
show();
upright.addEventListener('change', show);
document.body.append(cover);
