<!-- ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com) -->
# r2_domecam_p4: the dome camera on an ESP32-P4

The dome camera of ROS2D2 on a **Waveshare ESP32-P4-WIFI6** board (ESP32-P4 + ESP32-C6 for the
WiFi) with an **OV5647** camera (Raspberry Pi Camera (B) Rev 2.0: 5 MP, 6 mm lens, 60.6°
diagonal, about 50° horizontal, manual focus).

It does the vision work in the dome so the Pi does not have to: it finds the **faces**, or the
**colour** of the shirt R2 follows, and sends the Pi only where they are. Video only goes out
while someone tunes the camera from the console.

It speaks to the Pi exactly like the old ESP32-S3 camera (`firmware/r2_domecam`, now obsolete), plus the colour,
so one can replace the other.

## The board

From the Waveshare docs and schematic
(<https://docs.waveshare.com/ESP32-P4-WIFI6>,
<https://files.waveshare.com/wiki/ESP32-P4-WIFI6/ESP32-P4-WIFI6-datasheet.pdf>):

| What | Where |
|------|-------|
| WiFi | ESP32-C6-MINI-1 over SDIO: P4 GPIO18 CLK, GPIO19 CMD, GPIO14-17 D0-D3, GPIO54 C6 reset (the esp_hosted defaults) |
| Camera | 22-pin MIPI-CSI connector (Raspberry Pi 5 style), 2 lanes. SCCB (I2C) SDA GPIO7, SCL GPIO8, shared with the audio codec. No reset or power-down pin |
| Memory | 32 MB flash, 32 MB PSRAM |
| Power | USB-C (also flashing and serial console, CH343) |

The OV5647 has a 15-pin ribbon: it needs a 15-to-22-pin cable (the kit includes one).

## Settings

Copy `main/config.example.h` to `main/config.h` and fill in the WiFi password of the Pi's access
point. `config.h` is in `.gitignore`.

## Build and flash

ESP-IDF 5.5 (Waveshare recommends 5.5.4). Without installing anything, with Docker:

```
docker run --rm -v <this folder>:/project -w /project espressif/idf:v5.5.4 idf.py build
```

ESP32-P4 chips v3.x and v1.x need different builds. The default is v3.x. Check yours with
`esptool.py --chip esp32p4 chip_id` and, for a v1.x chip, build with
`idf.py -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;config/rev1.defaults" build`
(delete `sdkconfig` first when switching).

Flash with `idf.py -p COMx flash monitor`, or with esptool from the files in `build/`.

### Updates over the WiFi

The flash has two app partitions (`partitions.csv`), so once this partition table is on the
board, new firmware goes over the WiFi without opening the dome:

```
PI=<your-user>@<pi-address> ./ota.sh                        through the Pi (the camera is on the droid's WiFi)
CAM=10.42.0.61 ./ota.sh build/r2_domecam_p4.bin             straight, from a computer on the droid's WiFi
```

`ota.sh` posts `build/r2_domecam_p4.bin` to `:80/ota`. The board checks the image, writes it to the
other partition, restarts into it and waits for that firmware to get onto the WiFi: if it does not
within 60 s, or it restarts before, the bootloader goes back to the firmware before. `/status`
says which partition runs (`app`) and whether it is still on trial (`app_pending`). Anyone on the
droid's WiFi can send firmware, as anyone there can use `/control`: the WiFi password is the lock.

The first time (a board with the old single-app table), flash everything by USB once: the
bootloader (it does the going back), the partition table, `ota_data_initial.bin` and the app, for
example `idf.py -p COMx flash`.

## Camera

The OV5647 runs in its 1280x960 mode with 2x2 binning (45 fps): the only mode that uses the whole
sensor, so the picture has the full field of view (about 50° wide). The 800x640 and 1920x1080 modes
crop the middle. The P4's ISP does automatic exposure and white balance; its PPA scales, turns and
mirrors the picture for each user (console video, face finder, colour finder). `rotate` turns only
what the finders search, as on the ESP32-S3 camera: the video goes out unturned and the Pi turns
it (its camera node has the same `rotate`), so it is never turned twice.

| URL | What |
|-----|------|
| `http://r2-domecam1.local/` | page with the video and the status |
| `/status` | JSON: name, ip, rssi, board, sensor, sensor_mode, framesize, quality, vflip, hmirror, rotate, frames, stream_clients, uptime_s, heap, psram_free, app, app_pending |
| `/capture` | one JPEG |
| `:81/stream` | MJPEG video, encoded only while someone watches |
| `/control?var=X&val=N` | framesize (320, 640, 800, 1280), quality (1-100), vflip, hmirror (0/1), rotate (0, 90, 180, 270), brightness, ae_level. xclk, aec2, zoom, gainceiling (ESP32-S3 only) answer 400 |
| `POST /ota` | new firmware (the `.bin`), see Updates over the WiFi |

The lens focuses by hand: turn it while looking at `:81/stream` with a face at about 2 m.

## Faces, colour or gestures, found on the camera

A task on the second core searches every new picture for **faces** (Espressif's
`human_face_detect`, MSR+MNP model), for **a colour** (the same search as
`r2_vision/color_marker.py` on the Pi) or for **hand gestures** (faces on the picture at 1280 px,
whole and in 4 overlapping tiles: the face model shrinks what it gets to 160 x 120, and on the
whole picture alone no face further than ~1.2 m was found; the tiles make far faces bigger, at
about 4 pictures a second instead of 10 (`face_tiles.c`), then `hand_detect` + `hand_gesture_recognition` in a square of 4 face widths around the biggest
face, at full resolution), one at a time. `:82/faces` sends one JSON line per searched
picture (an empty line every 2 s keeps the connection alive):

```
{"seq":12,"lat_ms":48,"w":640,"h":480,"rot":0,"mode":"faces","faces":[[x,y,w,h,score,frontal],...]}
{"seq":13,"lat_ms":30,"w":320,"h":240,"rot":0,"mode":"color","faces":[],"marker":[cx,cy,area]}
{"seq":14,"lat_ms":90,"w":1280,"h":960,"rot":0,"mode":"gestures","faces":[...],"hands":[[x,y,w,h,score,"like",gscore],...]}
```

In gestures mode no face means no hand search (a gesture belongs to someone in front of R2); at
most 2 hands, gestures as in HaGRID: one two three four five like dislike ok call no_gesture.

Boxes in pixels of the searched picture (turned `rot` degrees clockwise), biggest first. `frontal` is
1 when the face looks straight at the camera, 0 when not: the nose is within `frontal_tol` of the eye
distance from the middle of the eyes and between the eye line and the mouth line (from the detector's 5
points; the Pi reads it as a `frontal` hypothesis, `frontal_unknown` from a camera that does not send it). `marker`
is the centre and area of the colour blob as fractions of the picture, or `null` when not seen.
`lat_ms` is how old the picture is.

| `/control?var=` | Values |
|-----------------|--------|
| `detect` | 0 nothing, 1 faces, 2 colour, 3 gestures (faces at 1280 px, whole and in tiles, + the hands beside the biggest face, `"hands"` in the line) |
| `score1`, `score2` | face detector thresholds, 1-99 % (default 30 and 40, measured on the droid; 50/50 missed most faces) |
| `frontal_tol` | how far the nose may be off-centre to count as frontal, 5-50 % of the eye distance (default 25) |
| `color_h` | hue 0-179 (OpenCV scale) |
| `color_s`, `color_v` | 0-255 |
| `color_htol` | hue tolerance 2-40 |
| `color_ltol` | saturation/brightness tolerance 10-120 |

`/status` adds `detect`, `faces_fps`, `faces_clients`, `score1`, `score2`, `frontal_tol` and `color`
(`[h,s,v,htol,ltol]`). The serial port warns once a minute if faces drop under 10 per second:
then lower `DETECT_FACE_WIDTH` in `config.h`.

## Tests without the board

The colour search and the `:82/faces` lines are plain C (`components/r2_detect`), built on the PC
and compared with the Pi's Python code: `python -m pytest firmware/r2_domecam_p4/test` (needs
`gcc`, or `pip install ziglang`).
