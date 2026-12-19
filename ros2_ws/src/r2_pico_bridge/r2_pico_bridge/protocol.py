# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Text protocol of the Pico that reads the distance sensors (firmware/r2_pico_sensors).

USB serial, one ASCII line each.

Pi -> Pico:
  HELLO                       answers PICO r2_pico_sensors <fw> proto 2 commit <git commit>
                              (proto 1 firmware: no commit)
  CFG V:<xshut> S:<trig>:<echo> ...
                              the sensors, in order (a sensor's index is its place);
                              answers CFG OK <n> or CFG ERR <why>
  BOOT                        restart into the USB loader (to flash it)
  TM 1 / TM 0                 telemetry on / off (answers TM OK; off after a restart)
  UI t=<s> b=<0-3> led=<auto|on|off|err|conn>
                              the carrier board's display timeout, brightness and LED mode
                              (sent after every CFG and when pico_board.yaml changes)
  DISP on [all|VL1..US5|IMU] / DISP off    the display on or off now (IMU: fw 0.4.0)
  ID <VL1..US5>               that connector's LED blinks fast for 5 s
  MIR 1 / MIR 0               the board mirror on / off (proto 3; off on its own 5 s after the
                              last MIR 1, so the bridge renews it every 2 s)
  PRESS short / PRESS long    the DISPLAY button pressed / held 3 s, from the console (proto 3)
  IMU <pitch> <roll> <heading> <rate> <tilt> <flags>
                              the IMU page's numbers (fw 0.4.0), 5 times a second only while it
                              says DS IMU: tenths of a degree and of degrees a second; flags bit 0
                              connected, bit 1 levelled; answers only IMU ERR <why>
                              UI, DISP, ID, MIR and PRESS answer <word> OK or <word> ERR <why>; a firmware
                              before 0.2.0 answers ERR unknown

Pico -> Pi:
  HB <ms> <states>            every second; states '-' = no CFG yet, else one letter per
                              sensor: O answers, N not answering
  R <i>:<mm> <i>:<mm> ...     every 50 ms, new readings; mm -1 = answers, nothing in range
  T c0=% c1=% bus=% disp=% wait=<ms> temp=<tenths °C> up=<s> [mem=%] rps=<n>,<n>,...
                              with TM 1, every second: each core's load, the I2C bus held (and
                              by the display), the longest a VL53L0X waited for it, the chip's
                              temperature, seconds up, % of the heap in use (firmware after
                              2026-12-19; older ones leave it out), readings per second of each sensor
  DS <off|logo|all|VL1..US5|IMU>  what the display shows, when it changes (and after HELLO)
  LED <10 digits 0/1>         with MIR 1: each connector LED's level, VL1..US5, then the Pico's
                              own green LED (an early 0.3.0 sends only the 9)
  FB <base64> / FB off        with MIR 1: the display's picture (8 SSD1306 pages, 1024 bytes)
  BTN short|long              with MIR 1: the real button was pressed / held until it went off
  ERR <text>                  a line it did not understand
"""

import base64
import binascii
import math
import re

from r2_sensors.config import PICO_PINS

PROTO = 3
FB_BYTES = 1024
_HB = re.compile(r"^HB (\d+)(?: (-|[ON]*))?$")    # no states: CFG with no sensors
_R_ITEM = re.compile(r"^(\d+):(-?\d+)$")
_HELLO = re.compile(r"^PICO r2_pico_sensors (\S+) proto (\d+)(?: commit (\S+))?$")
_DS = re.compile(r"^DS (off|logo|all|VL[1-4]|US[1-5]|IMU)$")
_ACK = re.compile(r"^(UI|DISP|ID|MIR|PRESS) (OK|ERR)(?: (.+))?$")
_LED = re.compile(r"^LED ([01]{9,10})$")      # 10th: the Pico's own LED (0.3.0 builds after it)
_BTN = re.compile(r"^BTN (short|long)$")
_TM = re.compile(r"^T c0=(\d+) c1=(\d+) bus=(\d+) disp=(\d+) wait=(\d+) temp=(-?\d+) up=(\d+)(?: mem=(\d+))? rps=((?:\d+(?:,\d+)*)?)$")


def cfg_line(sensors):
    """("CFG V:2 S:10:11\\n", [names in the same order]) for the Pico's sensors, in file order."""
    items, names = [], []
    for name, s in sensors.items():
        if s.get("type") not in PICO_PINS:
            continue
        pins = [str(s["pico"][k]) for k in PICO_PINS[s["type"]]]
        items.append(("V:" if s["type"] == "vl53l0x" else "S:") + ":".join(pins))
        names.append(name)
    return "CFG" + "".join(" " + i for i in items) + "\n", names


def _fb(text):
    """("fb", 1024 bytes) or ("fb", None) for "off"; None if it is not a whole picture."""
    if text == "off":
        return ("fb", None)
    try:
        data = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError):
        return None
    return ("fb", data) if len(data) == FB_BYTES else None


def _tenths(v, lo, hi):
    return max(lo, min(hi, int(round(v * 10))))


def imu_line(q, rate_z, connected, levelled):
    """The IMU page's line for the Pico from an /imu/data orientation (x, y, z, w), its turn rate
    about z (rad/s) and the IMU's status. Angles as the IMU node makes them (yaw, then pitch, then
    roll); heading 0..359.9, pitch positive = front down, as the console shows them."""
    x, y, z, w = q
    yaw = math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x)))))
    roll = math.degrees(math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))
    heading = _tenths(yaw % 360.0, 0, 3600) % 3600       # 359.96 rounds to 360.0: that is 0
    c = math.cos(math.radians(pitch)) * math.cos(math.radians(roll))
    tilt = math.degrees(math.acos(max(-1.0, min(1.0, c))))
    flags = (1 if connected else 0) | (2 if levelled else 0)
    return (f"IMU {_tenths(pitch, -900, 900)} {_tenths(roll, -900, 900)} {heading} "
            f"{_tenths(math.degrees(rate_z), -32000, 32000)} {_tenths(tilt, 0, 1800)} {flags}\n")


def parse(line):
    """One line from the Pico as a tuple, or None if it is not one of the protocol's."""
    m = _HB.match(line)
    if m:
        return ("hb", int(m.group(1)), None if m.group(2) == "-" else m.group(2) or "")
    if line.startswith("R "):
        out = []
        for item in line[2:].split():
            m = _R_ITEM.match(item)
            if not m:
                return None
            out.append((int(m.group(1)), int(m.group(2))))
        return ("r", out) if out else None
    m = _HELLO.match(line)
    if m:
        return ("hello", m.group(1), int(m.group(2)), m.group(3))
    if line == "TM OK":
        return ("tm_ok",)
    m = _DS.match(line)
    if m:
        return ("ds", m.group(1))
    m = _LED.match(line)
    if m:
        return ("led", m.group(1))
    if line.startswith("FB "):
        return _fb(line[3:])
    m = _BTN.match(line)
    if m:
        return ("btn", m.group(1))
    m = _ACK.match(line)
    if m:
        return ("ack", m.group(1), m.group(2) == "OK", m.group(3))
    m = _TM.match(line)
    if m:
        g = m.groups()
        return ("tm", {"c0": int(g[0]), "c1": int(g[1]), "bus": int(g[2]), "disp": int(g[3]),
                       "wait_ms": int(g[4]), "temp_c": int(g[5]) / 10, "up_s": int(g[6]),
                       "mem": int(g[7]) if g[7] is not None else None,
                       "rps": [int(x) for x in g[8].split(",")] if g[8] else []})
    m = re.match(r"^CFG OK (\d+)$", line)
    if m:
        return ("cfg_ok", int(m.group(1)))
    if line.startswith("CFG ERR "):
        return ("cfg_err", line[8:])
    if line.startswith("ERR "):
        return ("err", line[4:])
    return None


MAX_LINE = 8192          # bytes without a newline before they are thrown away (noise, not a line)


def split_lines(buf, data):
    """(complete lines, what is left) after `data` arrives on top of `buf` (bytes). Carriage returns
    are dropped; more than MAX_LINE bytes with no newline is noise and is thrown away."""
    *lines, buf = (buf + data).replace(b"\r", b"").split(b"\n")
    if len(buf) > MAX_LINE:
        buf = b""
    return lines, buf
