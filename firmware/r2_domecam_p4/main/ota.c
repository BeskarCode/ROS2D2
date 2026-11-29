// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
#include "ota.h"

#include <stdio.h>
#include <stdlib.h>

#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "net.h"
#include "web.h"

static const char *TAG = "ota";
static volatile int s_busy;

static void restart_task(void *arg) {
  vTaskDelay(pdMS_TO_TICKS(1000));   // the answer goes out first
  esp_restart();
}

static esp_err_t fail(httpd_req_t *req, esp_ota_handle_t h, const char *why) {
  if (h) esp_ota_abort(h);
  s_busy = 0;
  ESP_LOGE(TAG, "%s", why);
  return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, why);
}

static esp_err_t ota_handler(httpd_req_t *req) {
  if (__atomic_exchange_n(&s_busy, 1, __ATOMIC_ACQ_REL))
    return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "an update is already going");
  const esp_partition_t *next = esp_ota_get_next_update_partition(NULL);
  if (!next) return fail(req, 0, "no partition to update (flash the OTA partition table by USB once)");
  if (req->content_len == 0 || req->content_len > next->size) return fail(req, 0, "wrong firmware size");
  ESP_LOGI(TAG, "receiving %u bytes into %s", (unsigned)req->content_len, next->label);

  esp_ota_handle_t h = 0;
  if (esp_ota_begin(next, OTA_WITH_SEQUENTIAL_WRITES, &h) != ESP_OK) return fail(req, 0, "cannot start the update");
  char *buf = malloc(4096);
  if (!buf) return fail(req, h, "no memory");
  size_t left = req->content_len;
  int timeouts = 0;
  while (left > 0) {
    int n = httpd_req_recv(req, buf, left < 4096 ? left : 4096);
    if (n == HTTPD_SOCK_ERR_TIMEOUT && ++timeouts < 3) continue;
    if (n <= 0) {
      free(buf);
      return fail(req, h, "the upload stopped");
    }
    timeouts = 0;
    if (esp_ota_write(h, buf, n) != ESP_OK) {
      free(buf);
      return fail(req, h, "not a firmware for this board");
    }
    left -= n;
  }
  free(buf);
  // esp_ota_end checks the image (header, chip, checksum) before it can be booted
  esp_err_t err = esp_ota_end(h);
  if (err != ESP_OK) {
    s_busy = 0;
    ESP_LOGE(TAG, "bad image: %s", esp_err_to_name(err));
    return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "bad firmware image");
  }
  if (esp_ota_set_boot_partition(next) != ESP_OK) {
    s_busy = 0;
    return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "cannot boot the new firmware");
  }
  ESP_LOGI(TAG, "update written to %s, restarting", next->label);
  httpd_resp_sendstr(req, "OK, restarting\n");
  xTaskCreate(restart_task, "ota_restart", 2048, NULL, 5, NULL);
  return ESP_OK;
}

static int ota_status(char *out, size_t size) {
  const esp_partition_t *run = esp_ota_get_running_partition();
  esp_ota_img_states_t st = ESP_OTA_IMG_UNDEFINED;
  esp_ota_get_state_partition(run, &st);
  return snprintf(out, size, ",\"app\":\"%s\",\"app_pending\":%d", run ? run->label : "?",
                  st == ESP_OTA_IMG_PENDING_VERIFY);
}

void ota_start(httpd_handle_t web) {
  web_register_status(ota_status);
  if (!web) return;
  const httpd_uri_t uri = {.uri = "/ota", .method = HTTP_POST, .handler = ota_handler};
  httpd_register_uri_handler(web, &uri);
}

static void confirm_task(void *arg) {
  for (int s = 0; s < OTA_CONFIRM_S; s++) {
    if (net_connected()) {
      esp_ota_mark_app_valid_cancel_rollback();
      ESP_LOGI(TAG, "new firmware confirmed");
      vTaskDelete(NULL);
    }
    vTaskDelay(pdMS_TO_TICKS(1000));
  }
  ESP_LOGE(TAG, "no WiFi in %d s with the new firmware: back to the one before", OTA_CONFIRM_S);
  esp_ota_mark_app_invalid_rollback_and_reboot();
  vTaskDelete(NULL);
}

void ota_confirm(void) {
  esp_ota_img_states_t st;
  if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) != ESP_OK ||
      st != ESP_OTA_IMG_PENDING_VERIFY)
    return;   // flashed by USB, or already confirmed
  xTaskCreate(confirm_task, "ota_confirm", 3072, NULL, 5, NULL);
}
