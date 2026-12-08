// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Gestures: the square around the biggest face where the hands are searched, copied at full
// resolution. Plain C: tested on the PC (test/test_hand_crop.py).
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

// Face box (fx, fy, fw, fh) in a w x h picture -> the square's side and corner (*x0, *y0):
// faces_wide face widths, at least min_side, never more than the picture's shorter side (a row
// is never read past its end, portrait pictures too) nor than cap (the buffer it goes into).
// Returns 0 (no search) when not even min_side fits.
int hand_crop(int fx, int fy, int fw, int fh, int w, int h, int faces_wide, int min_side, int cap, int *x0,
              int *y0);

#ifdef __cplusplus
}
#endif
