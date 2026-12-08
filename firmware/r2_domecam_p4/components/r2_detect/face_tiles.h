// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Gestures: faces further away. The face detector shrinks whatever it gets to 160 x 120, so on the
// whole picture a face at 2 m is ~10 px there and is not found. The gestures search also looks in
// FACE_TILES_MAX overlapping tiles (each FACE_TILE_PCT % of the picture) and merges what every pass
// found. Plain C: tested on the PC (test/test_face_tiles.py).
#pragma once

#include "faces_line.h"

#ifdef __cplusplus
extern "C" {
#endif

#define FACE_TILES_MAX 4
#define FACE_TILE_PCT 60

typedef struct {
  int x, y, w, h;
} face_tile_t;

// The tiles of a w x h picture (2 x 2, each FACE_TILE_PCT % of a side, even sizes, inside the
// picture, overlapping in the middle). Returns how many.
int face_tiles(int w, int h, face_tile_t *out);

// The same face found by several passes is kept once (the best score); a box mostly inside a kept
// one (a face cut by a tile's edge) is dropped. Sorted biggest first, in place; returns how many.
int face_merge(face_box_t *boxes, int n);

#ifdef __cplusplus
}
#endif
