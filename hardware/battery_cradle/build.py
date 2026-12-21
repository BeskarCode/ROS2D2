# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Export the battery cradle's STLs (print orientation) to stl/.

    python -I hardware/battery_cradle/build.py
"""
import os
import pathlib
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
SCAD = HERE / "battery_cradle.scad"
OPENSCAD = os.environ.get("OPENSCAD", r"C:\Program Files\OpenSCAD\openscad.com")
PRINT_PARTS = ["battery_cradle", "battery_cradle_test", "battery_cradle_drill_template"]


def build(out_dir=HERE):
    out = pathlib.Path(out_dir) / "stl"
    out.mkdir(parents=True, exist_ok=True)
    for p in PRINT_PARTS:
        f = out / f"{p}.stl"
        r = subprocess.run([OPENSCAD, "-o", str(f), "-D", f'part="{p}"', str(SCAD)], capture_output=True, text=True)
        if r.returncode or "ERROR" in r.stdout + r.stderr:
            raise RuntimeError(f"{p}: {(r.stdout + r.stderr)[-1500:]}")
        print("ok", f.name, flush=True)


if __name__ == "__main__":
    build()
