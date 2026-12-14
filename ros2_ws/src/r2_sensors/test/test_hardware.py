# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_sensors.hardware import PROFILES, capabilities, detect_profile, hardware_info, sim_mode_of

# Model strings: prefix from the kernel DTS (verified), " Model B Rev 1.x" suffix from the firmware (community
# examples, not read on our boards). MemTotal values: plausible (04 section 7), not read on our boards.
PI4 = "Raspberry Pi 4 Model B Rev 1.4"
PI5 = "Raspberry Pi 5 Model B Rev 1.0"
CM4 = "Raspberry Pi Compute Module 4 Rev 1.0"      # prefix verified (bcm2711-rpi-cm4.dts), suffix not
CM5 = "Raspberry Pi Compute Module 5 Rev 1.0"      # prefix verified (bcm2712-rpi-cm5.dtsi), suffix not
KB_4GB, KB_8GB = 3884108, 7950000

def fake(tmp_path, model, mem_kb, settings=None):
    m = tmp_path / "model"; m.write_bytes(model.encode() + b"\0")
    i = tmp_path / "meminfo"; i.write_text(f"MemTotal:       {mem_kb} kB\nMemFree: 1 kB\n")
    s = tmp_path / "r2d2"                             # never the host's /etc/default/r2d2
    if settings is not None: s.write_text(settings)
    return dict(env={}, config=str(tmp_path / "none.yaml"), model_path=str(m), meminfo_path=str(i), settings_path=str(s))

def not_a_pi(tmp_path, settings=None):
    kw = fake(tmp_path, "", 16000000, settings); kw["model_path"] = str(tmp_path / "missing"); return kw

def test_pi4_any_ram(tmp_path):
    assert detect_profile(**fake(tmp_path, PI4, KB_4GB)) == "pi4"
    assert detect_profile(**fake(tmp_path, PI4, KB_8GB)) == "pi4"
    assert hardware_info(**fake(tmp_path, PI4, KB_4GB))["mem_total_kb"] == KB_4GB

def test_pi5_8gb_and_smaller_pi5(tmp_path):
    assert detect_profile(**fake(tmp_path, PI5, KB_8GB)) == "pi5_8gb"
    assert detect_profile(**fake(tmp_path, PI5, KB_4GB)) == "pi4"                  # Pi 5 4 GB: the careful choice
    assert detect_profile(**fake(tmp_path, "Raspberry Pi 500 Rev 1.0", KB_8GB)) == "pi5_8gb"

def test_compute_modules_are_never_sim(tmp_path):
    assert detect_profile(**fake(tmp_path, CM4, KB_8GB)) == "pi4"
    assert detect_profile(**fake(tmp_path, CM5, KB_8GB)) == "pi5_8gb"
    assert detect_profile(**fake(tmp_path, CM5, KB_4GB)) == "pi4"

def test_an_unknown_pi_is_pi4_even_in_sim_mode(tmp_path):
    sim = 'R2D2_ARGS="sim:=true"\n'
    assert detect_profile(**fake(tmp_path, "Raspberry Pi 3 Model B Plus Rev 1.3", 926000, sim)) == "pi4"
    assert detect_profile(**fake(tmp_path, PI5, KB_8GB, sim)) == "pi5_8gb"        # sim:=true keeps the Pi's profile

def test_a_pi5_without_meminfo_is_pi4(tmp_path):
    kw = fake(tmp_path, PI5, KB_8GB); kw["meminfo_path"] = str(tmp_path / "missing")
    assert detect_profile(**kw) == "pi4"

def test_not_a_pi_is_sim_only_in_sim_mode(tmp_path):
    assert detect_profile(**not_a_pi(tmp_path, 'R2D2_ARGS="sim:=true lidar:=off"\n')) == "sim"
    assert detect_profile(**not_a_pi(tmp_path, 'R2D2_ARGS="lidar:=off"\n')) == "pi4"    # real mode: drives real motors
    assert detect_profile(**not_a_pi(tmp_path)) == "pi4"                                 # no settings file = real
    assert detect_profile(**{**not_a_pi(tmp_path), "env": {"R2_HW_PROFILE": "sim"}}) == "sim"   # docker/Dockerfile

def test_sim_mode_of():
    assert sim_mode_of('R2D2_ARGS="sim:=TRUE"') and not sim_mode_of("") and not sim_mode_of('R2D2_ARGS="sim:=false"')
    assert not sim_mode_of('R2D2_ARGS="sim:=true"\nR2D2_ARGS=""\n')                # the last line counts

def test_override_env_then_config_and_bad_values_ignored(tmp_path):
    kw = fake(tmp_path, PI4, KB_4GB)
    (tmp_path / "hw.yaml").write_text("profile: pi5_8gb\n"); kw["config"] = str(tmp_path / "hw.yaml")
    assert detect_profile(**kw) == "pi5_8gb"
    assert detect_profile(**{**kw, "env": {"R2_HW_PROFILE": "sim"}}) == "sim"
    assert detect_profile(**{**kw, "env": {"R2_HW_PROFILE": "pi9"}}) == "pi5_8gb"

def test_pi4_only_lacks_nav2():
    c = capabilities("pi4")
    assert c["face_tracking"] and c["slam"] and c["waypoint_patrol"]
    assert c["nav2"] is False and c["camera_fps"] == 15 and c["detect_width"] == 320
    assert capabilities("pi5_8gb")["nav2"] is True and capabilities("sim")["nav2"] is True

def test_every_profile_has_every_key():
    keys = {"modes", "face_tracking", "slam", "waypoint_patrol", "nav2", "face_detect_max_cameras", "camera_fps",
            "detect_width", "obstacle_memory_cell_m", "nav_rate_hz", "web_3d_quality", "obstacle_memory_size_m",
            "slam_resolution", "slam_min_time_interval", "planner_replan_s", "planner_downsample",
            "slam_max_laser_range", "slam_map_update_interval", "slam_scan_buffer_size"}
    for p in PROFILES:
        assert keys <= set(capabilities(p))

def test_map_and_planner_settings_are_plan_03s():          # 03-modos-autonomos-navegacion.md, task A12
    want = {"pi4":     (4.0, 0.10, 2.0, 5.0, 1),          # B2 fallback: slam 0.10 m / 2 s, planner 0.10 m
            "pi5_8gb": (6.0, 0.05, 0.2, 2.0, 1),
            "sim":     (4.0, 0.05, 0.5, 5.0, 2)}
    for p, v in want.items():
        c = capabilities(p)
        assert (c["obstacle_memory_size_m"], c["slam_resolution"], c["slam_min_time_interval"],
                c["planner_replan_s"], c["planner_downsample"]) == v, p
    slam = {"pi4": (6.0, 20.0, 5),                         # B2 fallback on the Pi 4
            "pi5_8gb": (8.0, 5.0, 10),                     # B1's values, measured on the Pi 5 in B2
            "sim": (6.0, 20.0, 5)}                         # as the sim resolved before the split (B10's bench)
    for p, v in slam.items():
        c = capabilities(p)
        assert (c["slam_max_laser_range"], c["slam_map_update_interval"], c["slam_scan_buffer_size"]) == v, p
    assert capabilities("pi4")["web_3d_quality"] == "standard" and capabilities("pi5_8gb")["web_3d_quality"] == "high"


def test_our_two_boards_as_read_on_them(tmp_path):
    # read on the droid's boards on 2026-12-13 (tr -d '\0' < /proc/device-tree/model; grep MemTotal)
    assert detect_profile(**fake(tmp_path, "Raspberry Pi 4 Model B Rev 1.1", 3869460)) == "pi4"
    assert detect_profile(**fake(tmp_path, "Raspberry Pi 5 Model B Rev 1.1", 8127684)) == "pi5_8gb"
