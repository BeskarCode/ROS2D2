// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Faces, a colour or hand gestures, found on the camera, sent as lines on :82/faces. /control detect=0
// nothing, 1 faces, 2 colour, 3 gestures (faces + the hands beside the biggest face and their gesture) (color_h, color_s, color_v, color_htol, color_ltol); score1/score2 thresholds; frontal_tol (% of the eye distance).
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

void detect_start(void);

#ifdef __cplusplus
}
#endif
