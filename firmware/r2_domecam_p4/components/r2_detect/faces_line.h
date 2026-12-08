// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// One line of :82/faces, the same format as the ESP32-S3 camera plus the mode and the colour blob:
//   {"seq":12,"lat_ms":48,"w":640,"h":480,"rot":0,"mode":"faces","faces":[[x,y,w,h,score,frontal],...]}
//   {"seq":13,"lat_ms":30,"w":320,"h":240,"rot":0,"mode":"color","faces":[],"marker":[cx,cy,area]}
//   {"seq":14,"lat_ms":90,"w":1280,"h":960,"rot":0,"mode":"gestures","faces":[...],
//    "hands":[[x,y,w,h,score,"gesture",gscore],...]}
// marker is null when the colour is not seen. Plain C: tested on the PC against the Pi's parser.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "color_detect.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
  int x, y, w, h;
  float score;
  int frontal;   // 1 looks straight at the camera, 0 not (face_frontal)
} face_box_t;

// A hand beside a face (gestures mode): its box, how sure the detector is, the gesture the
// classifier sees (HaGRID name: one two three four five like dislike ok call no_gesture) and how sure.
typedef struct {
  int x, y, w, h;
  float score;
  const char *gesture;
  float gscore;
} hand_box_t;

enum { DETECT_NONE = 0, DETECT_FACES = 1, DETECT_COLOR = 2, DETECT_GESTURES = 3 };

typedef struct {
  uint32_t seq;
  uint32_t lat_ms;    // how long ago the picture was taken
  int w, h, rot;      // the picture as searched, turned rot degrees clockwise
  int mode;           // DETECT_FACES, DETECT_COLOR or DETECT_GESTURES
  const face_box_t *faces;
  int n_faces;
  const hand_box_t *hands;   // DETECT_GESTURES only
  int n_hands;
  color_blob_t marker;
} faces_line_t;

// Writes the line without '\n'. Returns its length, or -1 if it does not fit in size.
int faces_line_format(char *out, size_t size, const faces_line_t *l);

#ifdef __cplusplus
}
#endif
