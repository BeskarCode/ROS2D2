// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The camera setup's sizes ("WxH@F") capped at the fps this hardware runs the cameras at
// (the hardware profile: 15 on a Pi 4, 30 on a Pi 5).

/** The fps when the Pi does not say (the Pi 4's). */
export const CAMERA_FPS = 15;

/** '640x480@30' -> '640x480@15' with cap 15; anything else is returned as it is. */
export function capFps(mode, cap = CAMERA_FPS) {
  const m = /^(\d+x\d+)@([\d.]+)$/.exec(mode);
  if (!m) return mode;
  return `${m[1]}@${Math.min(Number(m[2]), cap)}`;      // like %g: 15, 7.5
}
