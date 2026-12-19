# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""A pretend Pico (firmware/r2_pico_sensors) on the master side of a pty, for tests and the
bench: it answers HELLO and CFG, sends HB and R lines like the real one.

    python3 -m r2_pico_bridge.fake_pico            # makes a pty and prints its path

The sensors' answers are set from the outside: .states ('O'/'N' per sensor; missing ones
are 'N') and .readings ({index: mm}, sent in every R line for the 'O' sensors).
"""

import os
import select
import sys
import threading
import time


class FakePico:
    # proto 3: the picture it mirrors (FB) and its LEDs (LED)
    PICTURE = bytes(range(256)) * 4
    LEDS = "100010000"

    def __init__(self, fd, hb_period=1.0, r_period=0.05, proto=2):
        self.fd = fd
        self.hb_period = hb_period
        self.r_period = r_period
        self.cfg_lines = []         # every CFG received, as sent
        self.n = None               # sensors of the last good CFG; None = none yet
        self.states = ""
        self.readings = {}
        self.cfg_error = None       # set it to answer CFG ERR <this>
        self.proto = proto          # 1 = an old firmware: no commit, no TM/UI/DISP/ID
        self.lines = []             # every line received
        self.tm = False
        self.mir = False            # proto 3: mirroring (MIR 1)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()
        self._thread.join(timeout=2)
        try:
            os.close(self.fd)
        except OSError:
            pass

    def _send(self, line):
        try:
            os.write(self.fd, (line + "\n").encode())
        except OSError:
            self._stop.set()

    def _on(self, line):
        if line:
            self.lines.append(line)
        if line == "HELLO":
            self._send("PICO r2_pico_sensors 0.1.0 proto 1" if self.proto == 1
                       else "PICO r2_pico_sensors 0.2.0 proto 2 commit fake123" if self.proto == 2
                       else "PICO r2_pico_sensors 0.3.0 proto 3 commit fake123")
            if self.proto >= 2:
                self._send("DS off")
        elif self.proto >= 2 and line in ("TM 1", "TM 0"):
            self.tm = line == "TM 1"
            self._send("TM OK")
        elif self.proto >= 2 and line.split(" ")[0] in ("UI", "DISP", "ID"):
            self._send(f"{line.split(' ')[0]} OK")
            if line.startswith("DISP "):
                self._send("DS off" if line == "DISP off" else f"DS {line.split(' ')[2] if len(line.split(' ')) > 2 else 'all'}")
        elif self.proto >= 3 and line in ("MIR 1", "MIR 0"):
            self.mir = line == "MIR 1"
            self._send("MIR OK")
            if self.mir:
                self._send_mirror()
        elif self.proto >= 3 and line in ("PRESS short", "PRESS long"):
            self._send("PRESS OK")
        elif line == "CFG" or line.startswith("CFG "):
            self.cfg_lines.append(line)
            if self.cfg_error:
                self.n = None
                self._send(f"CFG ERR {self.cfg_error}")
            else:
                self.n = len(line.split()) - 1
                self._send(f"CFG OK {self.n}")
        elif line:
            self._send("ERR unknown")

    def _send_mirror(self):
        import base64
        self._send(f"LED {self.LEDS}")
        self._send("FB " + base64.b64encode(self.PICTURE).decode())

    def press_button(self, kind="short"):
        """The real button pressed (proto 3, with MIR 1): BTN short|long."""
        self._send(f"BTN {kind}")

    def _state(self, i):
        return self.states[i] if i < len(self.states) else "N"

    def _run(self):
        buf = b""
        t0 = time.monotonic()
        next_hb = next_r = t0
        while not self._stop.is_set():
            r, _, _ = select.select([self.fd], [], [], 0.01)
            if r:
                try:
                    data = os.read(self.fd, 256)
                except OSError:
                    return
                buf += data
                *lines, buf = buf.replace(b"\r", b"").split(b"\n")
                for line in lines:
                    self._on(line.decode(errors="replace").strip())
            now = time.monotonic()
            if now >= next_hb:
                next_hb = now + self.hb_period
                states = "-" if self.n is None else "".join(self._state(i) for i in range(self.n))
                self._send(f"HB {int((now - t0) * 1000)} {states}")
                if self.mir:
                    self._send(f"LED {self.LEDS}")
                if self.tm:
                    self._send(f"T c0=12 c1=40 bus=30 disp=25 wait=3 temp=310 up={int(now - t0)} mem=37 rps=20,20")
            if now >= next_r and self.n:
                next_r = now + self.r_period
                items = [f"{i}:{mm}" for i, mm in sorted(self.readings.items())
                         if i < self.n and self._state(i) == "O"]
                if items:
                    self._send("R " + " ".join(items))


def main():
    import pty
    import tty
    master, slave = pty.openpty()
    tty.setraw(slave)
    print(os.ttyname(slave), flush=True)
    pico = FakePico(master)
    pico.states = "O" * 12
    pico.readings = {i: 400 + 100 * i for i in range(12)}
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pico.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
