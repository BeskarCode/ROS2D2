// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
#include "face_pose.h"

#include <math.h>

// Order of the points (the detector's result_t::keypoint [x1, y1, x2, y2, ...]); esp-dl does not
// name them, this is the order of its MSR+MNP landmark output.
enum { LEFT_EYE = 0, LEFT_MOUTH = 1, NOSE = 2, RIGHT_EYE = 3, RIGHT_MOUTH = 4 };

#define X(p) ((float)kp[2 * (p)])
#define Y(p) ((float)kp[2 * (p) + 1])

int face_frontal(const int kp[10], float tol) {
  float eye_dx = X(RIGHT_EYE) - X(LEFT_EYE), eye_dy = Y(RIGHT_EYE) - Y(LEFT_EYE);
  float eye_dist = sqrtf(eye_dx * eye_dx + eye_dy * eye_dy);
  if (eye_dist < 1.0f) return 0;
  float mid_x = (X(LEFT_EYE) + X(RIGHT_EYE)) / 2;
  if (fabsf(X(NOSE) - mid_x) > tol * eye_dist) return 0;
  float eyes_y = (Y(LEFT_EYE) + Y(RIGHT_EYE)) / 2;
  float mouth_y = (Y(LEFT_MOUTH) + Y(RIGHT_MOUTH)) / 2;
  return Y(NOSE) > eyes_y && Y(NOSE) < mouth_y;
}
