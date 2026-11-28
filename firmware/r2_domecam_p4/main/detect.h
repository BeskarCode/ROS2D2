// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Faces or a colour, found on the camera, sent as lines on :82/faces. /control detect=0 nothing,
// 1 faces, 2 colour (color_h, color_s, color_v, color_htol, color_ltol); score1/score2 thresholds; frontal_tol (% of the eye distance).
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

void detect_start(void);

#ifdef __cplusplus
}
#endif
