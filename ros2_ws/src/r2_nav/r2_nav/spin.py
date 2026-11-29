# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Spin a node with the cheapest executor this ROS has: r2_sensors.spin (it lives there because
r2_nav depends on r2_sensors, not the other way round)."""
from r2_sensors.spin import make_executor, run, spin

__all__ = ["make_executor", "run", "spin"]
