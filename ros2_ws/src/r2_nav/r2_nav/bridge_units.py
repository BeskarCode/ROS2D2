# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The Mega bridge's units: how many foot units one m/s and one rad/s are. foot_calibrate sets them
on the bridge (drive_units_per_mps, turn_units_per_radps); the navigator, Follow, Come here and the
dead reckoning read them from there, so their speed limits match what the feet really do."""
from dataclasses import dataclass


@dataclass
class BridgeUnits:
    drive_per_mps: float = 50.0
    turn_per_radps: float = 30.0


def watch_bridge_units(node, units, every_s=10.0):
    """Every every_s, read the bridge's calibration into units (in place); only values above 0 count,
    and with no bridge (or no answer) units keep what they had."""
    try:
        from rclpy.parameter_client import AsyncParameterClient
    except ImportError:
        return
    client = AsyncParameterClient(node, "mega_bridge")

    def read():
        if not client.services_are_ready():
            return
        fut = client.get_parameters(["drive_units_per_mps", "turn_units_per_radps"])

        def done(f):
            try:
                vals = [p.double_value for p in f.result().values]
            except Exception:                         # noqa: BLE001 - the bridge went away: keep ours
                return
            if len(vals) == 2 and all(v > 0 for v in vals):
                units.drive_per_mps, units.turn_per_radps = vals
        fut.add_done_callback(done)

    node.create_timer(every_s, read)
