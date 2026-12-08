// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The detector task (core 1): faces with Espressif's human_face_detect, or a colour with the same
// search as the Pi (color_detect.c), or gestures (faces, then the hands beside the biggest face with
// hand_detect + hand_gesture_recognition). One search at a time. The results go out as lines on :82/faces.
#include "detect.h"

#include <stdio.h>
#include <string.h>

#include "camera.h"
#include "color_detect.h"
#include "config.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "face_pose.h"
#include "faces_line.h"
#include "face_tiles.h"
#include "hand_crop.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "hand_detect.hpp"
#include "hand_gesture_recognition.hpp"
#include "human_face_detect.hpp"
#include "web.h"

static const char *TAG = "detect";

#define MAX_FACES 8
#define MAX_HANDS 2
#define LINE_SIZE 768   // 8 faces and 2 hands
// Gestures: faces on the picture at this width, whole and in tiles (the face detector shrinks what it
// gets to 160 x 120: on the whole picture alone a face further than ~1.2 m was never found, measured
// on the droid 2026-12-08; face_tiles.h), then the hands in a square of HAND_CROP_FACES face widths
// around the biggest face, copied at full resolution (hand_detect works at 224 x 224).
#define DETECT_GESTURE_WIDTH 1280
#define HAND_CROP_FACES 4
#define HAND_CROP_MIN 224

static volatile int s_mode = CAM_DETECT_FACES ? DETECT_FACES : DETECT_NONE;
static color_model_t s_color = {0, 0, 0, 10, 60};
// %, MSR and MNP thresholds. 30/40 measured on the droid 2026-11-21 (OV5647, home lamps): 50/50 found
// a face at 1 m in 13 % of frames, 30/40 in 100 %. Applied on the first frame, then via /control.
static volatile int s_score1 = 30, s_score2 = 40;
// % of the eye distance the nose may sit off the middle of the eyes and still count as frontal
static volatile int s_frontal_tol = 25;
static volatile bool s_scores_changed = true;
static SemaphoreHandle_t s_lock;
static char s_line[LINE_SIZE];   // the newest line, guarded by s_lock
static uint32_t s_line_seq;
static volatile float s_fps;
static int s_clients;

// ---------------------------------------------------------------- the task

static void publish(const faces_line_t *l) {
  char buf[LINE_SIZE];
  if (faces_line_format(buf, sizeof(buf), l) < 0) return;
  xSemaphoreTake(s_lock, portMAX_DELAY);
  strcpy(s_line, buf);
  s_line_seq++;
  xSemaphoreGive(s_lock);
}

// Faces on a w x h RGB888 picture, biggest first, into boxes (at most max), moved by (ox, oy):
// where that picture sits in the camera's frame. Returns how many.
static int find_faces_on(HumanFaceDetect *faces, uint8_t *data, int w, int h, int ox, int oy, face_box_t *boxes,
                         int max) {
  if (s_scores_changed) {
    s_scores_changed = false;
    faces->set_score_thr(s_score1 / 100.0f, 0);
    faces->set_score_thr(s_score2 / 100.0f, 1);
  }
  dl::image::img_t img = {.data = data, .width = (uint16_t)w, .height = (uint16_t)h,
                          .pix_type = dl::image::DL_IMAGE_PIX_TYPE_RGB888};
  std::list<dl::detect::result_t> &res = faces->run(img);
  res.sort([](const dl::detect::result_t &a, const dl::detect::result_t &b) {   // biggest first
    return (a.box[2] - a.box[0]) * (a.box[3] - a.box[1]) > (b.box[2] - b.box[0]) * (b.box[3] - b.box[1]);
  });
  int n = 0;
  for (auto &r : res) {
    if (n == max) break;
    r.limit_box(w, h);
    int frontal = r.keypoint.size() >= 10 && face_frontal(r.keypoint.data(), s_frontal_tol / 100.0f);
    boxes[n++] = {r.box[0] + ox, r.box[1] + oy, r.box[2] - r.box[0], r.box[3] - r.box[1], r.score, frontal};
  }
  return n;
}

// Faces on the whole picture, biggest first, into boxes (MAX_FACES); returns how many.
static int find_faces(HumanFaceDetect *faces, const frame_t &f, face_box_t *boxes) {
  return find_faces_on(faces, f.buf, f.width, f.height, 0, 0, boxes, MAX_FACES);
}

// Gestures: the whole picture (near faces) and its tiles (far ones: face_tiles.h), merged.
static uint8_t *s_tile;    // the biggest tile, RGB888, in PSRAM (made the first time)
static size_t s_tile_cap;  // its bytes

static int find_faces_far(HumanFaceDetect *faces, const frame_t &f, face_box_t *boxes) {
  face_box_t all[MAX_FACES * (FACE_TILES_MAX + 1)];
  int n = find_faces_on(faces, f.buf, f.width, f.height, 0, 0, all, MAX_FACES);
  face_tile_t t[FACE_TILES_MAX];
  int nt = face_tiles(f.width, f.height, t);
  size_t need = (size_t)t[0].w * t[0].h * 3;
  if (!s_tile) {
    s_tile = (uint8_t *)heap_caps_malloc(need, MALLOC_CAP_SPIRAM);
    s_tile_cap = s_tile ? need : 0;
    if (!s_tile) ESP_LOGE(TAG, "gestures: no memory for the %d x %d face tiles", t[0].w, t[0].h);
  }
  if (s_tile && need <= s_tile_cap) {
    for (int i = 0; i < nt; i++) {
      for (int row = 0; row < t[i].h; row++)
        memcpy(s_tile + (size_t)row * t[i].w * 3, f.buf + ((size_t)(t[i].y + row) * f.width + t[i].x) * 3,
               (size_t)t[i].w * 3);
      n += find_faces_on(faces, s_tile, t[i].w, t[i].h, t[i].x, t[i].y, all + n, MAX_FACES);
    }
  }
  n = face_merge(all, n);
  if (n > MAX_FACES) n = MAX_FACES;
  memcpy(boxes, all, sizeof(face_box_t) * n);
  return n;
}

// The gestures models and the crop, made the first time gestures are searched (never in faces mode).
static HandDetect *s_hands;
static HandGestureRecognizer *s_gest;
static uint8_t *s_crop;   // s_crop_cap squared, RGB888, in PSRAM
static int s_crop_cap;    // the side the crop buffer holds: the first gestures picture's shorter side

// The hands in a square around the face fb, at full resolution: the biggest MAX_HANDS, with their
// gesture. Boxes in the picture's coordinates. Returns how many.
static int find_hands(const frame_t &f, const face_box_t &fb, hand_box_t *out) {
  if (!s_hands) {
    s_hands = new HandDetect();
    s_gest = new HandGestureRecognizer();
    s_crop_cap = f.width < f.height ? f.width : f.height;   // the same after a 90/270 rotate
    s_crop = (uint8_t *)heap_caps_malloc((size_t)s_crop_cap * s_crop_cap * 3, MALLOC_CAP_SPIRAM);
    if (!s_crop) ESP_LOGE(TAG, "gestures: no memory for the %d px crop", s_crop_cap);
  }
  if (!s_crop) return 0;
  int x0, y0;   // inside the picture and the buffer, whatever the picture's size or turn
  int side = hand_crop(fb.x, fb.y, fb.w, fb.h, f.width, f.height, HAND_CROP_FACES, HAND_CROP_MIN, s_crop_cap, &x0,
                       &y0);
  if (!side) return 0;
  for (int row = 0; row < side; row++)
    memcpy(s_crop + (size_t)row * side * 3, f.buf + ((size_t)(y0 + row) * f.width + x0) * 3, (size_t)side * 3);
  dl::image::img_t cimg = {.data = s_crop, .width = (uint16_t)side, .height = (uint16_t)side,
                           .pix_type = dl::image::DL_IMAGE_PIX_TYPE_RGB888};
  std::list<dl::detect::result_t> &res = s_hands->run(cimg);
  res.sort([](const dl::detect::result_t &a, const dl::detect::result_t &b) {
    return (a.box[2] - a.box[0]) * (a.box[3] - a.box[1]) > (b.box[2] - b.box[0]) * (b.box[3] - b.box[1]);
  });
  std::list<dl::detect::result_t> top;
  for (auto &r : res) {
    if ((int)top.size() == MAX_HANDS) break;
    r.limit_box(side, side);
    top.push_back(r);
  }
  if (top.empty()) return 0;
  dl::image::img_t bgr = cimg;   // the classifier needs BGR: with RGB it says no_hand (spike 1)
  bgr.pix_type = dl::image::DL_IMAGE_PIX_TYPE_BGR888;
  std::vector<dl::cls::result_t> g = s_gest->recognize(bgr, top);
  int n = 0;
  for (auto &r : top) {
    bool known = n < (int)g.size();
    out[n] = {x0 + r.box[0], y0 + r.box[1], r.box[2] - r.box[0], r.box[3] - r.box[1], r.score,
              known ? g[n].cat_name : "no_gesture", known ? g[n].score : 0.0f};
    n++;
  }
  return n;
}

static void detect_task(void *arg) {
  HumanFaceDetect *faces = new HumanFaceDetect();
  hand_box_t hboxes[MAX_HANDS];
  frame_t f = {};
  color_blob_t prev = {false, 0, 0, 0};
  int last_mode = -1, frames = 0;
  int64_t fps_start = esp_timer_get_time(), last_warn = 0;
  for (;;) {
    int mode = s_mode;
    if (mode != last_mode) {   // a new search starts from scratch
      prev.seen = false;
      frames = 0;
      fps_start = esp_timer_get_time();
      last_mode = mode;
    }
    if (mode == DETECT_NONE || !camera_ok()) {
      s_fps = 0;
      vTaskDelay(pdMS_TO_TICKS(100));
      continue;
    }
    int width = mode == DETECT_FACES      ? DETECT_FACE_WIDTH
                : mode == DETECT_GESTURES ? DETECT_GESTURE_WIDTH
                                          : DETECT_COLOR_WIDTH;
    if (!camera_get_frame(&f, FRAME_RGB888, width, pdMS_TO_TICKS(500))) {
      // no memory or a wrong DETECT_*_WIDTH fail at once: never spin without a pause
      vTaskDelay(pdMS_TO_TICKS(50));
      continue;
    }

    faces_line_t l = {};
    face_box_t boxes[MAX_FACES];
    l.seq = f.seq;
    l.w = f.width;
    l.h = f.height;
    l.rot = camera_rotate();
    l.mode = mode;
    if (mode == DETECT_FACES || mode == DETECT_GESTURES) {
      l.n_faces = mode == DETECT_GESTURES ? find_faces_far(faces, f, boxes) : find_faces(faces, f, boxes);
      l.faces = boxes;
      l.hands = hboxes;
      // no face, no hand search: a gesture belongs to someone in front of R2
      if (mode == DETECT_GESTURES && l.n_faces > 0) l.n_hands = find_hands(f, boxes[0], hboxes);
    } else {
      color_model_t m = s_color;
      prev = color_find(f.buf, f.width, f.height, &m, &prev, 1);
      l.marker = prev;
    }
    l.lat_ms = (uint32_t)((esp_timer_get_time() - f.grabbed_us) / 1000);
    camera_release(&f);
    publish(&l);

    frames++;
    int64_t now = esp_timer_get_time();
    if (now - fps_start >= 2000000) {
      s_fps = frames * 1e6f / (now - fps_start);
      frames = 0;
      fps_start = now;
      if (mode == DETECT_FACES && s_fps < 10 && now - last_warn > 60000000) {
        last_warn = now;
        ESP_LOGW(TAG, "faces at %.1f fps (< 10) with DETECT_FACE_WIDTH %d: try a smaller width",
                 (double)s_fps, DETECT_FACE_WIDTH);
      }
    }
  }
}

// ---------------------------------------------------------------- :82/faces

// One task per client (web_serve_async): the Pi's node, plus someone measuring, plus one spare
#define MAX_FACES_CLIENTS 3

static esp_err_t faces_loop(httpd_req_t *req) {
  httpd_resp_set_type(req, "application/x-ndjson");
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  uint32_t sent = 0;
  int64_t last = esp_timer_get_time();
  char buf[LINE_SIZE + 1];
  esp_err_t err = ESP_OK;
  while (err == ESP_OK) {
    xSemaphoreTake(s_lock, portMAX_DELAY);
    bool fresh = s_line_seq != sent;
    if (fresh) {
      sent = s_line_seq;
      strcpy(buf, s_line);
    }
    xSemaphoreGive(s_lock);
    int64_t now = esp_timer_get_time();
    if (fresh) {
      strcat(buf, "\n");
      err = httpd_resp_send_chunk(req, buf, strlen(buf));
      last = now;
    } else if (now - last > 2000000) {   // keep-alive: an empty line, like the S3 camera
      err = httpd_resp_send_chunk(req, "\n", 1);
      last = now;
    } else {
      vTaskDelay(pdMS_TO_TICKS(5));
    }
  }
  return err;
}

static esp_err_t faces_handler(httpd_req_t *req) {
  return web_serve_async(req, faces_loop, "faces", 8192, &s_clients, MAX_FACES_CLIENTS);
}

// ---------------------------------------------------------------- /control and /status

static int set_detect(int v) { return v >= DETECT_NONE && v <= DETECT_GESTURES ? (s_mode = v, 0) : -1; }

static int set_score(volatile int *s, int v) {
  if (v < 1 || v > 99) return -1;
  *s = v;
  s_scores_changed = true;
  return 0;
}
static int set_score1(int v) { return set_score(&s_score1, v); }
static int set_score2(int v) { return set_score(&s_score2, v); }

static int set_frontal_tol(int v) {   // 5-50 %
  if (v < 5 || v > 50) return -1;
  s_frontal_tol = v;
  return 0;
}

static int set_color_field(uint8_t color_model_t::*field, int v) {
  if (v < 0 || v > 255) return -1;
  color_model_t m = s_color;
  m.*field = (uint8_t)v;
  if (!color_model_valid(&m)) return -1;
  s_color = m;
  return 0;
}
static int set_color_h(int v) { return set_color_field(&color_model_t::h, v); }
static int set_color_s(int v) { return set_color_field(&color_model_t::s, v); }
static int set_color_v(int v) { return set_color_field(&color_model_t::v, v); }
static int set_color_htol(int v) { return set_color_field(&color_model_t::htol, v); }
static int set_color_ltol(int v) { return set_color_field(&color_model_t::ltol, v); }

static int add_status(char *out, size_t size) {
  color_model_t m = s_color;
  return snprintf(out, size,
                  ",\"detect\":%d,\"faces_fps\":%.1f,\"faces_clients\":%d,\"score1\":%d,\"score2\":%d,\"frontal_tol\":%d,"
                  "\"color\":[%d,%d,%d,%d,%d]",
                  s_mode, (double)s_fps, s_clients, s_score1, s_score2, s_frontal_tol, m.h, m.s, m.v, m.htol, m.ltol);
}

void detect_start(void) {
  s_lock = xSemaphoreCreateMutex();
  web_register_control("detect", set_detect);
  web_register_control("score1", set_score1);
  web_register_control("score2", set_score2);
  web_register_control("frontal_tol", set_frontal_tol);
  web_register_control("color_h", set_color_h);
  web_register_control("color_s", set_color_s);
  web_register_control("color_v", set_color_v);
  web_register_control("color_htol", set_color_htol);
  web_register_control("color_ltol", set_color_ltol);
  web_register_status(add_status);

  httpd_handle_t h = web_start_port(82, 32770);
  const httpd_uri_t uri = {.uri = "/faces", .method = HTTP_GET, .handler = faces_handler, .user_ctx = NULL};
  if (h) httpd_register_uri_handler(h, &uri);
  xTaskCreatePinnedToCore(detect_task, "detect", 16384, NULL, 5, NULL, 1);
}
