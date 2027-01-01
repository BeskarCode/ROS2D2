# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Export the rack box: STLs in print orientation and the 4-colour main face as 3MF.

    python -I hardware/ros2_box_rack_v5/build.py

Shared export tools live in build_core.py.
"""
import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_ros2", HERE / "build_core.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
base.SCAD = HERE / "rack_box.scad"

LOGO_PARTS = ["logo_navy", "logo_blue", "logo_grey"]
LOGO_LED_PARTS = ["logo_navy_led", "logo_blue_led", "logo_grey_led"]
PRINT_PARTS = ["wall", *LOGO_PARTS, "wall_monocolor", "push_rod", "base", "shell", "shell_fan", "fan_grille", "frame_pi4", "frame_pi5",
               "wall_led", *LOGO_LED_PARTS, "wall_led_monocolor", "led_lenses"]
# the LED face, cone version: a 45 deg cone under each lens recess (prints face down without supports)
CONE_PARTS = ["wall_led_cone", "wall_led_cone_monocolor", "led_lenses_cone"]
PRINT_PARTS += CONE_PARTS
# lenses printed with the LED face, in one AMS print
PRINT_PARTS += ["led_lenses_inlaid"]
# the LED face without AMS: deep pockets, the fillings printed apart (stl/no_ams/; same lenses as leds/)
NOAMS_DIR = "no_ams"
NOAMS_PARTS = ["wall_led_no_ams", "inlay_navy", "inlay_blue", "inlay_grey"]
PRINT_PARTS += NOAMS_PARTS
# the removable ears (4 + 1 spare) and the blanks for the unused sites (4)
PRINT_PARTS += ["ear", "ear_blank"]
# the HDMI jack's optional pieces on the back: FPC kit holder or blank cover
PRINT_PARTS += ["hdmi_holder", "hdmi_cover"]
# the cradle screwed to the droid (the box drops in standing), its corner test piece and the drill template
PRINT_PARTS += ["cradle", "cradle_test", "cradle_drill_template", "tray_raised", "tray_raised_drill_template",
                "tray_flat", "tray_flat_drill_template"]
# the battery meter's window alone, to try the meter in before printing the whole face
PRINT_PARTS += ["meter_test"]
# blanks for the unused connectors (stl/blanks/): one per connector, and all ten on one plate
BLANK_NAMES = ["US1", "US2", "US3", "US4", "US5", "VL1", "VL2", "VL3", "VL4", "EXP"]
BLANKS_DIR = "blanks"
BLANK_PARTS = [f"blank_{n}" for n in BLANK_NAMES] + ["blanks_all"]
# the LED version's parts live in their own folder, stl/leds/
LED_DIR = "leds"
LED_PARTS = {"wall_led", *LOGO_LED_PARTS, "wall_led_monocolor", "led_lenses", "led_lenses_inlaid", *CONE_PARTS}


def stl_path(out_dir, part):
    out_dir = pathlib.Path(out_dir) / "stl"
    if part in NOAMS_PARTS:
        return out_dir / NOAMS_DIR / f"{part}.stl"
    if part in BLANK_PARTS:
        return out_dir / BLANKS_DIR / f"{part}.stl"
    return (out_dir / LED_DIR if part in LED_PARTS else out_dir) / f"{part}.stl"


def face_path(out_dir, name):
    out_dir = pathlib.Path(out_dir) / "stl"
    return (out_dir / LED_DIR if name.startswith("wall_led") else out_dir) / name


# the multicolour main faces: today's, and the LED face (same colour bodies, other STLs)
FACES = {"wall_multicolor": ("wall", *LOGO_PARTS), "wall_led_multicolor": ("wall_led", *LOGO_LED_PARTS),
         "wall_led_cone_multicolor": ("wall_led_cone", *LOGO_LED_PARTS)}
write_3mf = base.write_3mf
# the LED face with its lenses, one AMS print with 4 filaments: white, navy (the dots' frame too), blue, translucent
INLAID_FACE = "wall_led_lenses_multicolor"
INLAID_PARTS = {"wall": ("wall_led", 1), "logo_navy": ("logo_navy_led", 2), "logo_grey_frame": ("logo_grey_led", 2),
                "logo_blue": ("logo_blue_led", 3), "led_lenses_translucent": ("led_lenses_inlaid", 4)}


def write_inlaid_face(out_dir=HERE):
    parts = {k: stl_path(out_dir, p) for k, (p, _) in INLAID_PARTS.items()}
    written = []
    for name, bambu in ((f"{INLAID_FACE}.3mf", False), (f"{INLAID_FACE}_bambu.3mf", True)):
        f = face_path(out_dir, name)
        write_3mf(parts, f, bambu=bambu, filaments=[n for _, n in INLAID_PARTS.values()])
        written.append(f)
        print("ok", name, flush=True)
    return written


def build(out_dir=HERE):
    out_dir = pathlib.Path(out_dir)
    (out_dir / "stl" / LED_DIR).mkdir(parents=True, exist_ok=True)
    (out_dir / "stl" / NOAMS_DIR).mkdir(parents=True, exist_ok=True)
    written = []
    for p in PRINT_PARTS:
        f = stl_path(out_dir, p)
        base.openscad(f, p)
        written.append(f)
        print("ok", f.name, flush=True)
    written += build_blanks(out_dir)
    written += write_faces(out_dir)
    written += write_inlaid_face(out_dir)
    return written


def build_blanks(out_dir=HERE):
    """stl/blanks/: blank_US1.stl ... blank_EXP.stl and blanks_all.stl, outer face on the bed."""
    out_dir = pathlib.Path(out_dir)
    (out_dir / "stl" / BLANKS_DIR).mkdir(parents=True, exist_ok=True)
    written = []
    for i, n in enumerate(BLANK_NAMES):
        f = stl_path(out_dir, f"blank_{n}")
        base.openscad(f, "blank", ("-D", f"bi={i}"))
        written.append(f)
        print("ok", f.name, flush=True)
    f = stl_path(out_dir, "blanks_all")
    base.openscad(f, "blanks_all")
    written.append(f)
    print("ok", f.name, flush=True)
    return written


def write_faces(out_dir=HERE, faces=FACES):
    """The multicolour 3MFs from STLs already in stl/; bodies named as today's (pared, logo_navy, ...)."""
    out_dir = pathlib.Path(out_dir)
    written = []
    for stem, parts in faces.items():
        face = {key: stl_path(out_dir, p) for key, p in zip(("wall", *LOGO_PARTS), parts)}
        for name, bambu in ((f"{stem}.3mf", False), (f"{stem}_bambu.3mf", True)):
            f = face_path(out_dir, name)
            write_3mf(face, f, bambu=bambu)
            written.append(f)
            print("ok", name, flush=True)
    return written


if __name__ == "__main__":
    build(*sys.argv[1:2])
