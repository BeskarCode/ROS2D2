// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Test helper: crop_cli fx fy fw fh W H cap -> "side x0 y0" (hand_crop, HAND_CROP_FACES 4, min 224)
#include <stdio.h>
#include <stdlib.h>
#include "hand_crop.h"

int main(int argc, char **argv) {
  if (argc != 8) return 2;
  int v[7];
  for (int i = 0; i < 7; i++) v[i] = atoi(argv[i + 1]);
  int x0 = -1, y0 = -1;
  int side = hand_crop(v[0], v[1], v[2], v[3], v[4], v[5], 4, 224, v[6], &x0, &y0);
  printf("%d %d %d\n", side, x0, y0);
  return 0;
}
