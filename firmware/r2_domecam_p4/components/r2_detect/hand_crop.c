// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
#include "hand_crop.h"

int hand_crop(int fx, int fy, int fw, int fh, int w, int h, int faces_wide, int min_side, int cap, int *x0,
              int *y0) {
  int most = w < h ? w : h;
  if (cap < most) most = cap;
  if (most < min_side) return 0;
  int side = fw * faces_wide;
  if (side < min_side) side = min_side;
  if (side > most) side = most;
  int x = fx + fw / 2 - side / 2, y = fy + fh / 2 - side / 2;
  if (x + side > w) x = w - side;
  if (y + side > h) y = h - side;
  if (x < 0) x = 0;
  if (y < 0) y = 0;
  *x0 = x;
  *y0 = y;
  return side;
}
