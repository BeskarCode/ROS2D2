#!/bin/bash
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# Once, on the Pi, as the user that runs ROS2D2: lets the web console restart and shut the Pi down,
# and switch ROS2D2 between the real droid and the simulation (Setup -> System -> Raspberry Pi).
# Installs /usr/local/sbin/r2-power and /usr/local/sbin/r2-mode, with a sudoers rule for just their
# arguments (r2-power: check, poweroff, reboot; r2-mode: check, sim, real).
#
#   setup/install_power.sh
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ME=$(id -un)
[[ $ME != root ]] || { echo "Run it as the user that runs ROS2D2, not root" >&2; exit 1; }

echo "== /usr/local/sbin/r2-power and its sudoers rule (asks for your password if needed)"
sudo install -o root -g root -m 0755 "$HERE/r2-power" /usr/local/sbin/r2-power
RULE=$(mktemp)
for a in check poweroff reboot; do
  echo "$ME ALL=(root) NOPASSWD: /usr/local/sbin/r2-power $a" >> "$RULE"
done
sudo visudo -cf "$RULE" >/dev/null
sudo install -o root -g root -m 0440 "$RULE" /etc/sudoers.d/r2-power
rm -f "$RULE"
echo "== /usr/local/sbin/r2-mode and its sudoers rule"
sudo install -o root -g root -m 0755 "$HERE/r2-mode" /usr/local/sbin/r2-mode
RULE=$(mktemp)
for a in check sim real; do
  echo "$ME ALL=(root) NOPASSWD: /usr/local/sbin/r2-mode $a" >> "$RULE"
done
sudo visudo -cf "$RULE" >/dev/null
sudo install -o root -g root -m 0440 "$RULE" /etc/sudoers.d/r2-mode
rm -f "$RULE"
echo "Done. Setup -> System can now restart and shut the Pi down, and switch between the droid and the simulation."
