# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""A pretend ShadowMD Mega for the test bench, on the other end of a socat pty pair.

    ros2 run r2_sim fake_mega /tmp/mega-side /tmp/mega_rx.log /tmp/mega-ctl

It speaks the autonomous-mode and face-tracking protocol like the firmware (ENABLE_ROS2D2):
  ROS:AUTO:? / ROS:AUTO:0 answer AUTO ON / AUTO OFF <reason>
  ROS:TRACK:? / ROS:TRACK:0 answer TRACK ON / TRACK OFF <reason>
  ROS:FOOT: while the mode is off -> "ERR FOOT AUTO OFF", at most once a second
  ROS:BIND:CLEAR / RESET / <COMBO>,<mode|none> -> BIND CLEAR / BIND RESET / BIND OK <COMBO> <mode>,
    or ERR BIND FULL (8 bindings) / ERR unknown combo / ERR unknown mode. Default: FOOT_PS_L2 -> goto.
  The mode that is on shows in the state line: AUTO ON <mode>.
Every received line goes to the log with a timestamp; past LOG_MAX it starts again and keeps the
previous one as <log>.1, so it never grows without end.

The controllers are pretend too: write one word per line to the control FIFO
  button           PS + L2 on the foot Nav: presses whatever FOOT_PS_L2 is bound to
  mode <name>      the web page's mode buttons (simulator only): like a combo bound to that mode
  combo <COMBO>    presses that combination: off -> on with its mode, the mode that is on -> off
                   (reason button), another mode -> switches; an unbound combo does nothing
  stick            the foot stick moved (autonomous mode off)
  controller       the foot Nav was lost (autonomous mode off)
  dome_button      PS + L2 on the dome Nav (face tracking on <-> off)
  dome_stick       the dome stick moved (face tracking stays on: it only pauses)
  dome_controller  the dome Nav was lost (face tracking off)
  reset            the Mega restarted (both off, "AUTO OFF boot" and "TRACK OFF boot")
  glitch           the stick, with the AUTO line glued to a MarcDuino echo
  silent           off, and the AUTO line is lost
  padawan, shadow  the Mega restarted with the other firmware: padawan360 has one Xbox controller
                   (ROS:PAD:X, "PAD X:virtual") and its own combinations (R2_UP...)
"""

import os
import select
import sys
import time

import serial

from r2_nav.modes import combos_of

MODES = ("goto", "forward", "patrol", "follow", "free", "come", "gestures", "explore")   # the firmware's RosMode order
MAX_BINDINGS = 8
DEFAULT_BINDINGS = {"FOOT_PS_L2": "goto"}

LOG_MAX = 5 * 1024 * 1024       # bytes of log before it starts a new one (the old one stays as <log>.1)


class CappedLog:
    """A line-buffered append log that rolls over to <path>.1 past max_bytes (NAV-12: it grew
    without end, run after run)."""

    def __init__(self, path, max_bytes=LOG_MAX):
        self.path, self.max = path, max_bytes
        self.f = open(path, "a", buffering=1)

    def write(self, text):
        self.f.write(text)
        if self.f.tell() > self.max:
            self.f.close()
            os.replace(self.path, self.path + ".1")
            self.f = open(self.path, "a", buffering=1)


ser = log = None
auto_on = False
reason = "boot"
mode = ""
bindings = dict(DEFAULT_BINDINGS)
firmware = "shadow"
pads = {"F": 0.0, "D": 0.0, "X": 0.0}    # when each virtual controller last spoke
pads_said = None
xbox = 0                                # the Xbox controller's buttons
XBOX = ("UP", "RIGHT", "DOWN", "LEFT", "L1", "L2", "L3", "R1", "R2", "R3", "BACK", "START", "XBOX", "A", "B", "X", "Y")
track_on = False
track_reason = "boot"
last_err = 0.0


def say(text):
    ser.write((text + "\n").encode("ascii"))


def state():
    say(f"AUTO ON {mode}" if auto_on else f"AUTO OFF {reason}")


def reset_bindings():
    global bindings
    bindings = dict(DEFAULT_BINDINGS) if firmware == "shadow" else {}


def on_bind(arg):
    """ROS:BIND:<arg>, like the firmware."""
    global bindings
    if arg == "CLEAR":
        bindings = {}
        say("BIND CLEAR")
    elif arg == "RESET":
        reset_bindings()
        say("BIND RESET")
    else:
        combo, _, new_mode = arg.partition(",")
        if combo not in combos_of(firmware):
            say("ERR unknown combo")
        elif new_mode != "none" and new_mode not in MODES:
            say("ERR unknown mode")
        elif new_mode == "none":
            bindings.pop(combo, None)
            say(f"BIND OK {combo} none")
        elif combo not in bindings and len(bindings) >= MAX_BINDINGS:
            say("ERR BIND FULL")
        else:
            bindings[combo] = new_mode
            say(f"BIND OK {combo} {new_mode}")


def press(combo, target=None):
    """A controller combination: off -> on with its mode, same mode -> off, other mode -> switch."""
    global auto_on, mode
    target = target or bindings.get(combo)
    if target is None:
        return
    if auto_on and mode == target:
        turn_off("button")
    else:
        auto_on, mode = True, target
        state()


def track_state():
    say("TRACK ON" if track_on else f"TRACK OFF {track_reason}")


def pad_state(ask=False):
    """"PAD F:virtual D:none" or "PAD X:virtual": when it changes, and when asked."""
    global pads_said
    now = time.monotonic()
    who = {p: "virtual" if t and now - t < 2.0 else "none" for p, t in pads.items()}
    text = f"PAD X:{who['X']}" if firmware == "padawan360" else f"PAD F:{who['F']} D:{who['D']}"
    if ask or text != pads_said:
        pads_said = text
        say(text)


def on_pad(arg):
    global xbox, track_on
    if arg == "?":
        pad_state(ask=True)
        return
    kind, _, rest = arg.partition(",")
    if kind not in (("X",) if firmware == "padawan360" else ("F", "D")):
        say("ERR PAD form")
        return
    pads[kind] = time.monotonic()
    pad_state()
    if kind != "X":
        return
    was, xbox = xbox, int(rest.split(",")[0], 16)
    down = {b for i, b in enumerate(XBOX) if xbox >> i & 1}
    for i, b in enumerate(XBOX[:4]):                    # the d-pad click with a trigger held
        if xbox >> i & 1 and not was >> i & 1:
            if {"L2", "R2"} <= down:
                if b == "LEFT":
                    on_control("dome_button")
            elif "R2" in down or "L2" in down:
                press(("R2_" if "R2" in down else "L2_") + b)


def turn_off(why):
    global auto_on, reason, mode
    if auto_on:
        auto_on, reason, mode = False, why, ""
        state()


def track_off(why):
    global track_on, track_reason
    if track_on:
        track_on, track_reason = False, why
        track_state()


def on_line(line):
    global last_err
    log.write(f"{time.time():.3f} {line}\n")
    if line == "ROS:AUTO:?":
        state()
    elif line == "ROS:AUTO:0":
        if auto_on:
            turn_off("pi")
        else:
            state()
    elif line.startswith("ROS:BIND:"):
        on_bind(line[len("ROS:BIND:"):])
    elif line.startswith("ROS:PAD:"):
        on_pad(line[len("ROS:PAD:"):])
    elif line.startswith("ROS:AUTO:"):
        say("ERR ROS:AUTO only 0 or ?")
    elif line == "ROS:TRACK:?":
        track_state()
    elif line == "ROS:TRACK:0":
        if track_on:
            track_off("pi")
        else:
            track_state()
    elif line.startswith("ROS:TRACK:"):
        say("ERR ROS:TRACK only 0 or ?")
    elif line.startswith("ROS:FOOT:") and not auto_on:
        if time.time() - last_err >= 1.0:
            last_err = time.time()
            say("ERR FOOT AUTO OFF")


def on_control(word):
    global auto_on, reason, mode, track_on, track_reason, firmware, pads_said, xbox
    log.write(f"{time.time():.3f} # {word}\n")
    if word == "button":
        press("FOOT_PS_L2")
    elif word.startswith("combo "):
        press(word[6:].strip())
    elif word.startswith("mode "):
        if word[5:].strip() in MODES:
            press(None, word[5:].strip())
    elif word in ("stick", "controller"):
        turn_off(word)
    elif word == "dome_button":
        if track_on:
            track_off("button")
        else:
            track_on = True
            track_state()
    elif word == "dome_stick":   # only pauses the tracker on the real Mega: no state change
        pass
    elif word == "dome_controller":
        track_off("controller")
    elif word in ("reset", "padawan", "shadow"):
        firmware = {"padawan": "padawan360", "shadow": "shadow"}.get(word, firmware)
        pads.update(F=0.0, D=0.0, X=0.0)
        pads_said, xbox = None, 0
        auto_on, reason, mode = False, "boot", ""
        reset_bindings()
        track_on, track_reason = False, "boot"
        state()
        track_state()
    elif word == "glitch":       # the stick, with the AUTO line glued to a MarcDuino echo
        if auto_on:
            auto_on, reason, mode = False, "stick", ""
            ser.write(b"[MD] *ON00AUTO OFF stick\n")
    elif word == "silent":       # off, and the AUTO line is lost altogether
        auto_on, reason, mode = False, "stick", ""


def main(argv=None):
    """fake_mega <port> <log> <control FIFO>: answers on <port> like the ShadowMD Mega."""
    global ser, log
    port, log_path, ctl_path = (argv or sys.argv[1:])[:3]
    ser = serial.Serial(port, 115200, timeout=0)
    if not os.path.exists(ctl_path):
        os.mkfifo(ctl_path)
    ctl = os.open(ctl_path, os.O_RDONLY | os.O_NONBLOCK)
    log = CappedLog(log_path)
    say("AUTO OFF boot")
    say("TRACK OFF boot")
    buf = b""
    ctl_buf = b""
    while True:
        ready, _, _ = select.select([ser.fileno(), ctl], [], [], 1.0)
        pad_state()
        if ser.fileno() in ready:
            buf += ser.read(256)
            *lines, buf = buf.replace(b"\r", b"\n").split(b"\n")
            for raw in lines:
                if raw.strip():
                    on_line(raw.decode("ascii", "replace").strip())
        if ctl in ready:
            data = os.read(ctl, 256)
            if not data:                     # writer closed: reopen so the next echo works
                os.close(ctl)
                ctl = os.open(ctl_path, os.O_RDONLY | os.O_NONBLOCK)
                continue
            ctl_buf += data
            *words, ctl_buf = ctl_buf.split(b"\n")
            for w in words:
                if w.strip():
                    on_control(w.decode().strip())


if __name__ == "__main__":
    main()
