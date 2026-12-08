// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Test helper for face_tiles.c:
//   tiles_cli tiles W H            -> one "x y w h" line per tile
//   tiles_cli merge x y w h score frontal ... -> the merged boxes, biggest first, one per line
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "face_tiles.h"

int main(int argc, char **argv) {
  if (argc >= 4 && strcmp(argv[1], "tiles") == 0) {
    face_tile_t t[FACE_TILES_MAX];
    int n = face_tiles(atoi(argv[2]), atoi(argv[3]), t);
    for (int i = 0; i < n; i++) printf("%d %d %d %d\n", t[i].x, t[i].y, t[i].w, t[i].h);
    return 0;
  }
  if (argc >= 2 && strcmp(argv[1], "merge") == 0 && (argc - 2) % 6 == 0) {
    face_box_t b[64];
    int n = (argc - 2) / 6;
    for (int i = 0; i < n; i++) {
      char **a = argv + 2 + i * 6;
      b[i] = (face_box_t){atoi(a[0]), atoi(a[1]), atoi(a[2]), atoi(a[3]), (float)atof(a[4]), atoi(a[5])};
    }
    n = face_merge(b, n);
    for (int i = 0; i < n; i++) printf("%d %d %d %d %.2f %d\n", b[i].x, b[i].y, b[i].w, b[i].h, b[i].score, b[i].frontal);
    return 0;
  }
  return 2;
}
