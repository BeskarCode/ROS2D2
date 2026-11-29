// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// New firmware over the WiFi: POST the build's r2_domecam_p4.bin to :80/ota and the board writes it
// to the other app partition and restarts into it. A new firmware that does not get onto the WiFi
// with its web server up within OTA_CONFIRM_S goes back to the one before (bootloader rollback).
#pragma once
#include "esp_http_server.h"

#define OTA_CONFIRM_S 60

void ota_start(httpd_handle_t web);   // registers POST /ota and its part of /status
void ota_confirm(void);               // after the WiFi and the web server are up: keep this firmware
