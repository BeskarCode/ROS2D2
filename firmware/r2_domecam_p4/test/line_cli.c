// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Test helper: line_cli faces|faces_frontal|color|color_none|small|gestures|gestures_none
// -> one :82/faces line (or -1)
#include <stdio.h>
#include <string.h>
#include "faces_line.h"

int main(int argc, char **argv) {
  if (argc != 2) return 2;
  face_box_t faces[2] = {{10, 20, 30, 40, 0.91f, 0}, {100, 120, 50, 60, 0.5f, 0}};
  faces_line_t l = {.seq = 12, .lat_ms = 48, .w = 640, .h = 480, .rot = 90, .mode = 1, .faces = faces, .n_faces = 2};
  char out[768];
  size_t size = sizeof(out);
  if (!strcmp(argv[1], "color") || !strcmp(argv[1], "color_none")) {
    l.mode = 2;
    l.n_faces = 0;
    l.marker = (color_blob_t){!strcmp(argv[1], "color"), 0.25f, 0.5f, 0.012f};
  } else if (!strcmp(argv[1], "faces_frontal")) {
    faces[0].frontal = 1;
    l.n_faces = 1;
  } else if (!strcmp(argv[1], "gestures") || !strcmp(argv[1], "gestures_none")) {
    static const hand_box_t hands[1] = {{10, 20, 30, 40, 0.80f, "like", 0.93f}};
    l.mode = 3;
    l.n_faces = 1;
    l.hands = hands;
    l.n_hands = !strcmp(argv[1], "gestures") ? 1 : 0;
  } else if (!strcmp(argv[1], "small")) {
    size = 20;
  }
  int n = faces_line_format(out, size, &l);
  if (n < 0) {
    printf("-1\n");
    return 0;
  }
  printf("%s\n", out);
  return 0;
}
