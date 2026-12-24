#!/usr/bin/env python3
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The cases the C++ IMU must match, made by the Python one (r2_imu_bno085): the Python is the
referee. Writes test/fixtures/{rvc,calib,imustate}.txt; --check only says whether they are current
(r2_imu_bno085/test/test_cpp_fixtures.py runs that).

    python3 make_fixtures.py          # after changing rvc.py, calib.py or imustate.py

Format: one case a line, fields split by one space, the first the kind of case (each file starts
with comments naming each kind's fields). Floats as Python's repr, None as None, bytes in hex,
text percent-encoded (urllib.parse.quote, nothing safe). Lists inside a field: items split by ","
and their parts by ":"."""
import math
import os
import sys
import tempfile
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "r2_imu_bno085"))

import yaml  # noqa: E402

from r2_imu_bno085 import calib, imustate, rvc  # noqa: E402

OUT = os.path.join(HERE, "fixtures")


def f(v):
    return "None" if v is None else repr(float(v))


def t(s):
    return quote(s, safe="")


def lv(level):
    return "None" if level is None else f"{f(level['roll_deg'])}:{f(level['pitch_deg'])}"


# ---- rvc -------------------------------------------------------------------------------------

def rvc_cases():
    out = ["# feed CHUNKS BAD SAMPLES: CHUNKS hex byte strings split by ',' fed one after another;",
           "#   BAD bad_frames after all; SAMPLES index:yaw:pitch:roll:ax:ay:az split by ',' ('-' for none)",
           "# quat YAW PITCH ROLL X Y Z W",
           "# tilt PITCH ROLL DEG",
           "# yawrate PREV NOW DT RADPS"]
    fb = rvc.frame_bytes
    a = fb(1, 10.5, -3.25, 2.0, 12, -40, 1000)
    b = fb(2, -179.99, 45.0, -90.0, -1000, 0, 5)
    c = fb(0xAA, 179.5, 0.0, 0.01, 0, 0, -1000)              # index 0xAA: 0xAA 0xAA 0xAA at the start
    bad = bytearray(fb(3, 1.0, 2.0, 3.0, 4, 5, 6))
    bad[-1] ^= 0xFF
    jump = fb(200, 0.0, 0.0, 0.0, 0, 0, 1000)
    seqs = [
        [a],
        [a + b + c],
        [b"\x01\x02\xaa\x00" + a],
        [bytes(bad) + a],
        [a[:1], a[1:]],
        [a[:10], a[10:] + b[:5], b[5:]],
        [b"\xaa", b"\xaa" + a[2:]],
        [b"\xaa" + c],
        [a + jump + a],
        [b"\xaa\xaa\xaa\xaa"],
    ]
    for chunks in seqs:
        p = rvc.RvcParser()
        got = []
        for ch in chunks:
            got += p.feed(bytes(ch))
        smp = ",".join(":".join([str(s.index), f(s.yaw), f(s.pitch), f(s.roll)] + [f(x) for x in s.accel]) for s in got)
        out.append(f"feed {','.join(bytes(ch).hex() for ch in chunks)} {p.bad} {smp or '-'}")
    angles = [0.0, 90.0, -90.0, 180.0, -180.0, 45.5, -12.34, 179.99, -179.99, 30.0]
    for i, y in enumerate(angles):
        p_, r_ = angles[(i + 3) % len(angles)] / 2, angles[(i + 5) % len(angles)] / 3
        out.append(f"quat {f(y)} {f(p_)} {f(r_)} " + " ".join(f(x) for x in rvc.quaternion(y, p_, r_)))
        out.append(f"tilt {f(p_)} {f(r_)} {f(rvc.tilt_deg(p_, r_))}")
    for prev, now, dt in ((179.0, -179.0, 0.01), (-179.0, 179.0, 0.01), (10.0, 20.0, 0.5), (0.0, 0.0, 0.0),
                          (5.0, 6.0, -1.0), (-90.0, 90.0, 0.1), (180.0, -180.0, 0.02), (0.5, -0.5, 0.01)):
        out.append(f"yawrate {f(prev)} {f(now)} {f(dt)} {f(rvc.yaw_rate(prev, now, dt))}")
    return out


# ---- calib -----------------------------------------------------------------------------------

def cfg_fields(cfg):
    return f"{cfg['in_use']} {t(str(cfg['port']))} {t(str(cfg['box']))} {t(str(cfg['front']))} {cfg['invert_yaw']} {lv(cfg['level'])}"


def calib_cases():
    out = ["# mount LEVEL FRONT YAW PITCH ROLL R2YAW R2PITCH R2ROLL VX VY VZ OX OY OZ (LEVEL roll:pitch or None;",
           "#   to_r2(YAW, PITCH, ROLL) and vec(VX, VY, VZ))",
           "# linacc PITCH ROLL AX AY AZ OX OY OZ",
           "# level ROLL PITCH WHY SAMPLES: the result (ROLL PITCH None when it failed), SAMPLES roll:pitch split by ','",
           "# check NAME VALUE WHY: VALUE is YAML text (as in imu.yaml), checked once loaded",
           "# load TEXT IN_USE PORT BOX FRONT INVERT_YAW LEVEL ERR: the file's TEXT ('-' = no file) -> settings and",
           "#   error; {PATH} in ERR is the file's path; an ERR with 'cannot read it (' matches up to there and from ')'",
           "# save IN_USE PORT BOX FRONT INVERT_YAW LEVEL TEXT: the file save_user writes"]
    levels = [None, {"roll_deg": 1.5, "pitch_deg": -0.75}, {"roll_deg": -5.0, "pitch_deg": 5.0},
              {"roll_deg": 178.0, "pitch_deg": -2.0}]
    angles = [(0.0, 0.0, 0.0), (90.0, 10.0, -5.0), (-170.0, -30.0, 60.0), (45.0, 89.0, 0.0), (179.9, 0.1, -179.9)]
    for level in levels:
        for front in calib.FRONT_ARROW:
            m = calib.Mount(level, front)
            for i, (y, p, r) in enumerate(angles):
                v = (0.1 * (i + 1), -9.8 + i, 0.5 * i)
                o = m.to_r2(y, p, r)
                ov = m.vec(v)
                out.append(f"mount {lv(level)} {front} {f(y)} {f(p)} {f(r)} {' '.join(f(x) for x in o)} "
                           f"{' '.join(f(x) for x in v)} {' '.join(f(x) for x in ov)}")
    for p, r, acc in ((0.0, 0.0, (0.0, 0.0, 9.80665)), (10.0, -5.0, (1.0, 2.0, 3.0)), (-90.0, 0.0, (0.0, 0.0, 0.0)),
                      (30.0, 45.0, (-1.5, 0.25, 9.0)), (179.0, -179.0, (0.0, 9.8, 0.0))):
        out.append(f"linacc {f(p)} {f(r)} {' '.join(f(x) for x in acc)} {' '.join(f(x) for x in calib.linear_accel(p, r, acc))}")
    still = [(0.5 + 0.001 * (i % 7), -1.25 + 0.002 * (i % 5)) for i in range(100)]
    series = [
        still,
        still[:49],
        [],
        still[:60] + [(3.0, -1.25)],
        [(179.8 + 0.3 * (i % 2), 0.0) for i in range(60)],
        [(0.125, 0.375)] * 60,                    # exact halves: round to even (0.12, 0.38)
        [(-0.005, 2.675)] * 60,
        [(i * 0.01, 0.0) for i in range(80)],
    ]
    for s in series:
        res, why = calib.level_from(s)
        r_, p_ = (res["roll_deg"], res["pitch_deg"]) if res else (None, None)
        out.append(f"level {f(r_)} {f(p_)} {t(why)} {','.join(f'{f(a)}:{f(b)}' for a, b in s) or '-'}")
    checks = [("in_use", "true"), ("in_use", "yes"), ("in_use", "1"), ("in_use", "'true'"), ("invert_yaw", "Off"),
              ("port", "/dev/ttyAMA3"), ("port", "''"), ("port", "'  '"), ("port", "3"), ("box", "lying"),
              ("box", "upright"), ("front", "+x"), ("front", "-y"), ("front", "+z"), ("level", "null"),
              ("level", "{roll_deg: 1.5, pitch_deg: -2}"), ("level", "{roll_deg: 1.5}"),
              ("level", "{roll_deg: true, pitch_deg: 1}"), ("level", "[1, 2]"), ("colour", "red")]
    for name, text in checks:
        out.append(f"check {name} {t(text)} {t(calib.check_setting(name, yaml.safe_load(text)))}")
    files = [None, "", "# nothing\n",
             "in_use: false\nport: /dev/ttyUSB0\nbox: lying\nfront: -x\ninvert_yaw: true\nlevel:\n  roll_deg: 1.5\n  pitch_deg: -0.25\n",
             "in_use: yes\nfront: +y\n", "front: '+x'\nbox: \"standing\"\n", "level:\n", "box: upright\nfront: +z\nin_use: maybe\n",
             "- a\n- b\n", "just text\n", "in_use: [unclosed\n", "colour: red\nport: /dev/ttyAMA0\n",
             "level: {roll_deg: 2, pitch_deg: 3}\n"]
    with tempfile.TemporaryDirectory() as d:
        for text in files:
            path = os.path.join(d, "imu.yaml")
            if os.path.exists(path):
                os.remove(path)
            if text is not None:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
            cfg, err = calib.load_user(path)
            out.append(f"load {'-' if text is None else t(text)} {cfg_fields(cfg)} {t(err.replace(path, '{PATH}'))}")
        for cfg in (dict(calib.DEFAULTS),
                    dict(calib.DEFAULTS, in_use=False, port="/dev/ttyUSB0", box="lying", front="-y", invert_yaw=True,
                         level={"roll_deg": 1.5, "pitch_deg": -0.25}),
                    dict(calib.DEFAULTS, front="+x", level={"roll_deg": 0.0, "pitch_deg": -180.0}),
                    dict(calib.DEFAULTS, port="/dev/tty AMA3", level={"roll_deg": 12.0, "pitch_deg": 0.01})):
            path = os.path.join(d, "out.yaml")
            calib.save_user(path, cfg)
            with open(path, encoding="utf-8") as fh:
                out.append(f"save {cfg_fields(cfg)} {t(fh.read())}")
    return out


# ---- imustate --------------------------------------------------------------------------------

def imustate_cases():
    out = ["# stats OPS: ops split by ' ' after the kind, each 'f:T:PITCH:ROLL:AX:AY:AZ:LX:LY:LZ' (frame and what it",
           "#   returns), 'r:T:ROLL:PITCH' (raw) or 'q:NOW:FPS:BUMP:LAST' (LAST roll/pitch split by '/' and ';')",
           "# impact THRESHOLD HOLD OPS: each 'T:AX:AY:AZ:RESULT' (RESULT None or the value)",
           "# status CONNECTED PORT FPS BAD IN_USE BOX FRONT INVERT_YAW LEVEL AGE BUMP SIMULATE ERROR TEXT",
           "# pyfloat VALUE TEXT: TEXT is how json.dumps writes VALUE",
           "# sim T INDEX IDX YAW PITCH ROLL AX AY AZ",
           "# pubevery RATE PUBLISH N"]
    st = imustate.Stats()
    ops = []
    tt = 100.0
    for i in range(130):
        tt = round(100.0 + i * 0.01, 2)
        p, r, a = 2.0 * math.sin(i / 10), -1.0 + 0.01 * i, (0.1 * (i % 3), -0.2, 9.8 + 0.05 * (i % 4))
        lin = st.frame(tt, p, r, a)
        ops.append(f"f:{f(tt)}:{f(p)}:{f(r)}:" + ":".join(f(x) for x in a) + ":" + ":".join(f(x) for x in lin))
        st.raw(tt, r, p)
        ops.append(f"r:{f(tt)}:{f(r)}:{f(p)}")
        if i % 25 == 0:
            now = tt + 0.005
            last = st.last_second(now)
            ops.append(f"q:{f(now)}:{st.fps(now)}:{f(st.bump(now))}:" + (";".join(f"{f(x)}/{f(y)}" for x, y in last) or "-"))
    for now in (tt + 0.5, tt + 1.0, tt + 2.0):
        ops.append(f"q:{f(now)}:{st.fps(now)}:{f(st.bump(now))}:" + (";".join(f"{f(x)}/{f(y)}" for x, y in st.last_second(now)) or "-"))
    out.append("stats " + " ".join(ops))
    for thr, hold, series in (
            (9.0, 1.0, [(0.0, (0.0, 0.0, 9.8)), (0.01, (0.1, 0.0, 9.8)), (0.02, (12.0, 0.0, 9.8)), (0.03, (12.0, 3.0, 9.8)),
                        (0.5, (0.0, 0.0, 9.8)), (0.9, (-11.0, 0.0, 9.8)), (1.05, (-11.0, -9.0, 9.8)), (2.5, (0.0, 0.0, 30.0))]),
            (0.0, 1.0, [(0.0, (0.0, 0.0, 9.8)), (0.01, (50.0, 0.0, 9.8))]),
            (5.0, 0.5, [(10.0, (1.0, 1.0, 9.0)), (10.0, (7.0, 1.0, 9.0)), (10.2, (7.0, 7.0, 9.0)), (10.6, (-7.0, -7.0, 9.0)),
                        (12.0, (1.0, 1.0, 9.0)), (11.0, (9.0, 9.0, 9.0))])):
        im = imustate.Impact(thr, hold)
        ops = [f"{f(tm)}:" + ":".join(f(x) for x in a) + f":{f(im.step(tm, a))}" for tm, a in series]
        out.append(f"impact {f(thr)} {f(hold)} {' '.join(ops)}")
    levels = [None, {"roll_deg": 1.5, "pitch_deg": -0.25}]
    for i, (conn, age, bump, err) in enumerate(((True, 0.004, 0.125, ""), (False, None, None, "no such port"),
                                                 (True, 12.0, 0.0001, "a \"quoted\" \\ error"), (True, 1e-05, 1234.5678, ""),
                                                 (True, 0.0, -0.0, ""), (True, 2.675, 1e16, "é ünïcode"))):
        cfg = dict(calib.DEFAULTS, level=levels[i % 2], front=("+x", "-y")[i % 2], in_use=bool(i % 3), box=("standing", "lying")[i % 2])
        txt = imustate.status(connected=conn, port="/dev/ttyAMA3", fps=97 + i, bad_frames=i * 3, cfg=cfg,
                              last_frame_age=age, bump=bump, simulate=bool(i % 2), error=err)
        out.append(f"status {conn} {t('/dev/ttyAMA3')} {97 + i} {i * 3} {cfg_fields(cfg).split(' ', 1)[0]} "
                   f"{t(cfg['box'])} {t(cfg['front'])} {cfg['invert_yaw']} {lv(cfg['level'])} {f(age)} {f(bump)} "
                   f"{bool(i % 2)} {t(err)} {t(txt)}")
    import json
    for v in (0.0, -0.0, 12.0, 0.1, 0.0001, 1e-05, 123456789012345.6, 1e16, 2.675, -3.5, 1.0e22, 0.30000000000000004, 5e-324):
        out.append(f"pyfloat {f(v)} {t(json.dumps(v))}")
    for tm, idx in ((0.0, 0), (0.37, 1), (1.0, 255), (12.5, 256), (100.01, 300), (-1.0, 7), (31.4159, 99),
                    (1000.0, 1000), (2.5, 128), (7.77, 12)):
        s = imustate.sim_sample(tm, idx)
        out.append(f"sim {f(tm)} {idx} {s.index} {f(s.yaw)} {f(s.pitch)} {f(s.roll)} {' '.join(f(x) for x in s.accel)}")
    for rate, pub in ((100.0, 50.0), (100.0, 100.0), (100.0, 200.0), (100.0, 0.0), (100.0, -5.0), (100.0, 33.0),
                      (100.0, 40.0), (50.0, 20.0)):
        out.append(f"pubevery {f(rate)} {f(pub)} {imustate.publish_every(rate, pub)}")
    return out


def main(argv):
    made = {"rvc.txt": rvc_cases(), "calib.txt": calib_cases(), "imustate.txt": imustate_cases()}
    stale = []
    os.makedirs(OUT, exist_ok=True)
    for name, lines in made.items():
        text = "\n".join(lines) + "\n"
        path = os.path.join(OUT, name)
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != text:
            stale.append(name)
            if "--check" not in argv:
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)
    if "--check" in argv:
        if stale:
            print("out of date: " + ", ".join(stale))
            return 1
        return 0
    print("written: " + (", ".join(stale) or "nothing changed"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
