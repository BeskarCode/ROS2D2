// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Does a face look straight at the camera? From the 5 points of Espressif's human_face_detect.
// Plain C: tested on the PC.
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

// kp = the detector's 5 points as x,y pairs, in its own order (result_t::keypoint):
//   left eye, left mouth corner, nose, right eye, right mouth corner
// Frontal (1) when the nose is at most tol x eye distance sideways from the middle of the eyes
// and sits between the eye line and the mouth line. Otherwise 0.
int face_frontal(const int kp[10], float tol);

#ifdef __cplusplus
}
#endif
