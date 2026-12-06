// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Host test of the carrier board's connector map and the display's button logic:
//   g++ -std=c++17 -Wall -I. test/test_board.cpp -o /tmp/b && /tmp/b
#include <cstdio>
#include <cstring>
#include <initializer_list>

#include "Board.h"

static int failures = 0;

static void check(bool ok, const char* what) {
  if (!ok) {
    printf("FAIL: %s\n", what);
    failures++;
  }
}

int main() {
  check(connectorOf({'V', 2, 0}) == 0, "XSHUT GP2 = VL1");
  check(connectorOf({'V', 5, 0}) == 3, "XSHUT GP5 = VL4");
  check(connectorOf({'S', 10, 11}) == 4, "TRIG GP10 = US1");
  check(connectorOf({'S', 14, 15}) == 6, "TRIG GP14 = US3");
  check(connectorOf({'S', 20, 21}) == 8, "TRIG GP20 = US5");
  check(connectorOf({'V', 6, 0}) == -1, "GP6 is no connector");
  check(connectorOf({'S', 11, 12}) == -1, "TRIG GP11 is no connector");
  check(connectorOf({'S', 10, 13}) == -1, "US1 with the wrong ECHO is no connector");

  // The Pico's own LED: blinking (500 ms on, 500 off) until the Pi is there, then steady on
  check(picoLedOn(false, 0) && picoLedOn(false, 499), "no Pi: on the first half second");
  check(!picoLedOn(false, 500) && !picoLedOn(false, 999), "no Pi: off the second half");
  check(picoLedOn(false, 1000), "no Pi: on again");
  for (uint32_t t : {0u, 250u, 500u, 750u, 999u, 123456u}) check(picoLedOn(true, t), "with the Pi: always on");

  Ui ui;
  check(ui.screen == Screen::Off, "starts off");
  uiPress(ui, 1000);
  check(ui.screen == Screen::Splash, "first press: the logo");
  uiPress(ui, 1020);
  check(ui.screen == Screen::Splash, "a bounce 20 ms later counts as nothing");
  uiPress(ui, 2000);
  check(ui.screen == Screen::All, "second press: every sensor at once");
  uiPress(ui, 3000);
  check(ui.screen == Screen::Sensor && ui.shown == 0, "third press: the first connector");
  uiPress(ui, 4000);
  check(ui.shown == 1, "next press: the next connector");
  for (int i = 0; i < 7; i++) uiPress(ui, 5000 + i * 1000);
  check(ui.screen == Screen::Sensor && ui.shown == 8, "up to US5");
  uiPress(ui, 12000);
  check(ui.screen == Screen::Imu && strcmp(screenName(ui), "IMU") == 0, "after US5, the IMU page");
  uiPress(ui, 12500);
  check(ui.screen == Screen::All, "after the IMU, every sensor again");
  uiPress(ui, 13000);
  check(ui.screen == Screen::Sensor && ui.shown == 0, "and then VL1 again");
  uiTick(ui, 13000 + AWAKE_MS - 1);
  check(ui.screen == Screen::Sensor, "still on just before 30 s");
  uiTick(ui, 13000 + AWAKE_MS + 1);
  check(ui.screen == Screen::Off, "off 30 s after the last press");
  uiPress(ui, 50000);
  check(ui.screen == Screen::Splash, "wakes to the logo");
  uiPress(ui, 51000);
  check(ui.screen == Screen::All, "then every sensor");
  // The button line itself (high = released): a press bouncing on release is one step
  Ui b;
  uiButton(b, false, 1000);                       // press
  check(b.screen == Screen::Splash, "a clean press wakes it");
  uiButton(b, true, 1200);                        // release...
  uiButton(b, false, 1201);                       // ...bouncing
  uiButton(b, true, 1202);
  check(b.screen == Screen::Splash, "release bounce is not a second press");
  uiButton(b, false, 2000);                       // next real press
  uiButton(b, true, 2005);                        // bouncing on the way down
  uiButton(b, false, 2010);
  check(b.screen == Screen::All, "press bounce is not a second press either");
  uiButton(b, true, 2300);
  uiButton(b, false, 2400);
  check(b.screen == Screen::Sensor && b.shown == 0, "the next clean press moves on");

  // Held for 3 s: off, whatever it showed, until the next press
  Ui h;
  uiPress(h, 1000);
  uiPress(h, 2000);
  check(h.screen == Screen::All, "on every sensor before the hold");
  uiButton(h, false, 5000);                       // press (moves on) and hold...
  uiButton(h, true, 5003);                        // ...bouncing at first
  uiButton(h, false, 5006);
  uiTick(h, 5006 + HOLD_MS - 10);
  check(h.screen == Screen::Sensor, "held just under 3 s: still on");
  uiTick(h, 5000 + HOLD_MS);
  check(h.screen == Screen::Off, "held 3 s: off");
  uiButton(h, true, 9000);                        // let go
  uiTick(h, 9100);
  check(h.screen == Screen::Off, "letting go leaves it off");
  uiButton(h, false, 10000);
  check(h.screen == Screen::Splash, "the next press wakes it");
  uiButton(h, true, 10200);                       // a short press...
  uiTick(h, 10000 + HOLD_MS + 1);
  check(h.screen == Screen::Splash, "...released long ago is no hold");

  Ui splash;
  uiPress(splash, 100);
  uiTick(splash, 100 + AWAKE_MS + 1);
  check(splash.screen == Screen::Off, "the logo also goes off after 30 s");

  // Status LEDs: one GPIO each, next to its connector (hardware parts.py LED_PIN)
  const uint8_t ledPins[N_CONN] = {28, 27, 22, 9, 0, 1, 6, 7, 8};
  for (int c = 0; c < N_CONN; c++) check(CONN_LED[c] == ledPins[c], "LED pin of each connector");
  int reservedLeds = 0;
  for (uint8_t p : CONN_LED)
    for (uint8_t r : RESERVED) reservedLeds += p == r;
  check(reservedLeds == N_CONN, "every LED pin is reserved (never offered for a sensor)");
  // Patterns: on = measuring, blinking = not responding, off = not configured;
  // waiting for the Pi = a short flash every 2 s; the connector on the display blinks inverted
  check(ledOn(false, State::Ok, false, 100, LedMode::Auto, true, false) && !ledOn(false, State::Ok, false, 500, LedMode::Auto, true, false), "waiting: short flash");
  check(!ledOn(false, State::Ok, false, 2100 + 300, LedMode::Auto, true, false), "waiting: flash every 2 s");
  check(ledOn(true, State::Ok, false, 500, LedMode::Auto, true, false) && ledOn(true, State::Ok, false, 1500, LedMode::Auto, true, false), "measuring: steady on");
  check(!ledOn(true, State::NotConfigured, false, 500, LedMode::Auto, true, false) && !ledOn(true, State::NotConfigured, false, 1500, LedMode::Auto, true, false),
        "no sensor there: off");
  check(ledOn(true, State::NotResponding, false, 500, LedMode::Auto, true, false) != ledOn(true, State::NotResponding, false, 900, LedMode::Auto, true, false),
        "not responding: blinking");
  check(!ledOn(true, State::Ok, true, 50, LedMode::Auto, true, false) && ledOn(true, State::Ok, true, 500, LedMode::Auto, true, false), "on the display: a dark blip");
  check(ledOn(true, State::NotConfigured, true, 50, LedMode::Auto, true, false) && !ledOn(true, State::NotConfigured, true, 500, LedMode::Auto, true, false),
        "on the display, nothing configured: a light blip");

  // The all-sensors screen: one bar per sensor, taller the nearer the obstacle
  check(barSegments(-1, 1200, 12) == 0, "nothing in range: flat");
  check(barSegments(1200, 1200, 12) == 0, "at the top of the scale: flat");
  check(barSegments(5000, 3000, 12) == 0, "beyond it: flat");
  check(barSegments(0, 1200, 12) == 12, "touching: full");
  check(barSegments(1199, 1200, 12) == 1, "just inside the scale: one segment");
  check(barSegments(600, 1200, 12) == 6, "halfway: half the segments");
  check(barSegments(1500, 3000, 12) == 6, "halfway on the sonar scale too");

  check(!checkConnectionText(500) && checkConnectionText(2500) && !checkConnectionText(4500),
         "not responding / check connection, 2 s each");


  // LED modes (UI led=...), with the display on or off, and identify (ID)
  check(!ledOn(true, State::Ok, false, 500, LedMode::Auto, false, false), "auto: off with the display off");
  check(ledOn(true, State::Ok, false, 500, LedMode::On, false, false), "on: lit with the display off");
  check(!ledOn(true, State::Ok, false, 500, LedMode::Off, true, false), "off: dark even with the display on");
  check(!ledOn(true, State::Ok, false, 500, LedMode::Errors, true, false), "errors: a sensor measuring stays dark");
  check(!ledOn(true, State::NotConfigured, false, 500, LedMode::Errors, true, false), "errors: an empty connector stays dark");
  check(ledOn(true, State::NotResponding, false, 500, LedMode::Errors, false, false) !=
        ledOn(true, State::NotResponding, false, 900, LedMode::Errors, false, false), "errors: one not responding blinks");
  check(ledOn(true, State::Ok, false, 500, LedMode::Connected, false, false) &&
        ledOn(true, State::Ok, false, 1500, LedMode::Connected, false, false), "connected: one measuring is steady on, display off");
  check(!ledOn(true, State::NotResponding, false, 500, LedMode::Connected, true, false) &&
        !ledOn(true, State::NotResponding, false, 900, LedMode::Connected, true, false), "connected: one not responding stays dark");
  check(!ledOn(true, State::NotConfigured, false, 500, LedMode::Connected, true, false), "connected: an empty connector stays dark");
  check(ledOn(true, State::Ok, false, 50, LedMode::Off, false, true) != ledOn(true, State::Ok, false, 150, LedMode::Off, false, true),
        "identify blinks at 5 Hz whatever the mode");

  // the "all sensors" screen: one not responding blinks its LED with the x on the display (400 ms),
  // whatever the LED mode but off; measuring and empty connectors keep what their mode says
  for (LedMode m : {LedMode::Auto, LedMode::On, LedMode::Errors, LedMode::Connected}) {
    check(ledOn(true, State::NotResponding, false, 500, m, true, false, true) &&
          !ledOn(true, State::NotResponding, false, 900, m, true, false, true), "all screen: not responding blinks as the x");
  }
  check(!ledOn(true, State::NotResponding, false, 500, LedMode::Off, true, false, true), "all screen: mode off stays dark");
  for (LedMode m : {LedMode::Auto, LedMode::On, LedMode::Errors, LedMode::Connected}) {
    check(ledOn(true, State::Ok, false, 500, m, true, false, true) && ledOn(true, State::Ok, false, 900, m, true, false, true),
          "all screen: measuring is steady on, whatever the mode");
  }
  check(!ledOn(true, State::Ok, false, 500, LedMode::Off, true, false, true), "all screen: mode off, measuring stays dark");
  check(!ledOn(true, State::NotConfigured, false, 500, LedMode::Connected, true, false, true), "all screen: empty stays dark");

  // display timeout (UI t=...): 10 s, and 0 = never
  Ui t10;
  t10.awake_ms = 10000;
  uiPress(t10, 1000);
  uiButton(t10, true, 1100);
  uiTick(t10, 1000 + 10001);
  check(t10.screen == Screen::Off, "t=10: off after 10 s");
  Ui never;
  never.awake_ms = 0;
  uiPress(never, 1000);
  uiButton(never, true, 1100);
  uiTick(never, 1000 + 3600000);
  check(never.screen == Screen::Splash, "t=0: never off by itself");
  uiButton(never, false, 3700000);
  uiTick(never, 3700000 + HOLD_MS);
  check(never.screen == Screen::Off, "t=0: a 3 s hold still turns it off");


  // what the display shows, as the DS line says it
  Ui d;
  check(strcmp(screenName(d), "off") == 0, "DS off");
  uiPress(d, 1000);
  check(strcmp(screenName(d), "logo") == 0, "DS logo");
  uiPress(d, 2000);
  check(strcmp(screenName(d), "all") == 0, "DS all");
  uiPress(d, 3000);
  uiPress(d, 4000);
  check(strcmp(screenName(d), "VL2") == 0, "DS VL2");

  if (failures) return 1;
  printf("all passed\n");
  return 0;
}
