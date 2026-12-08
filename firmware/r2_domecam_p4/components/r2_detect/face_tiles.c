// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
#include "face_tiles.h"

#include <stdlib.h>

#define SAME_FRAC 0.5f   // overlap / the smaller box above this: the same face

int face_tiles(int w, int h, face_tile_t *out) {
  int tw = (w * FACE_TILE_PCT / 100) & ~1;
  int th = (h * FACE_TILE_PCT / 100) & ~1;
  int n = 0;
  for (int j = 0; j < 2; j++)
    for (int i = 0; i < 2; i++) out[n++] = (face_tile_t){i ? w - tw : 0, j ? h - th : 0, tw, th};
  return n;
}

static int by_score(const void *a, const void *b) {
  float d = ((const face_box_t *)b)->score - ((const face_box_t *)a)->score;
  return (d > 0) - (d < 0);
}

static int by_size(const void *a, const void *b) {
  const face_box_t *p = a, *q = b;
  long d = (long)q->w * q->h - (long)p->w * p->h;
  return (d > 0) - (d < 0);
}

static int same(const face_box_t *a, const face_box_t *b) {
  int x0 = a->x > b->x ? a->x : b->x, y0 = a->y > b->y ? a->y : b->y;
  int x1 = a->x + a->w < b->x + b->w ? a->x + a->w : b->x + b->w;
  int y1 = a->y + a->h < b->y + b->h ? a->y + a->h : b->y + b->h;
  if (x1 <= x0 || y1 <= y0) return 0;
  long inter = (long)(x1 - x0) * (y1 - y0);
  long sa = (long)a->w * a->h, sb = (long)b->w * b->h;
  long smaller = sa < sb ? sa : sb;
  return smaller > 0 && inter > SAME_FRAC * smaller;
}

int face_merge(face_box_t *boxes, int n) {
  if (n <= 0) return 0;
  qsort(boxes, (size_t)n, sizeof(*boxes), by_score);
  int kept = 0;
  for (int i = 0; i < n; i++) {
    int dup = 0;
    for (int k = 0; k < kept && !dup; k++) dup = same(&boxes[i], &boxes[k]);
    if (!dup) boxes[kept++] = boxes[i];
  }
  qsort(boxes, (size_t)kept, sizeof(*boxes), by_size);
  return kept;
}
