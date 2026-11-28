// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Test helper: pose_cli tol x0 y0 ... x4 y4 -> 1 or 0 (face_frontal of the 5 points)
#include <stdio.h>
#include <stdlib.h>
#include "face_pose.h"

int main(int argc, char **argv) {
  if (argc != 12) return 2;
  int kp[10];
  for (int i = 0; i < 10; i++) kp[i] = atoi(argv[2 + i]);
  printf("%d\n", face_frontal(kp, (float)atof(argv[1])));
  return 0;
}
