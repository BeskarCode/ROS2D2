# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)


def test_pi4_keeps_every_current_mode():
    from r2_nav.modes import MODES
    from r2_sensors.hardware import PROFILES, capabilities
    for p in PROFILES:
        assert tuple(capabilities(p)["modes"]) == MODES      # the literal copy in hardware.py stays in step
