# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What a sound command for the Mega looks like (S1:$12, S3:..., MD:...). On its own, without numpy,
so the simulator's fake Mega (through modes.py) does not load numpy for one regular expression
(NAV-17: ~20 MB)."""
import re

SOUND = re.compile(r"^(S1|S3|MD):[ -~]{1,20}$")
