#!/bin/bash
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# Once, on the Pi, as the user that runs ROS2D2: lets the web console restart and shut the Pi down,
# switch ROS2D2 between the real droid and the simulation, and turn the map on or off (mapping, or
# localizing on a saved map) (Setup -> System -> Raspberry Pi), and set the Pi's clock from the
# browser (the droid's Pi has no internet and no clock with a battery).
# Installs /usr/local/sbin/r2-power, /usr/local/sbin/r2-mode and /usr/local/sbin/r2-clock, with a sudoers rule for just their
# arguments (r2-power: check, poweroff, reboot; r2-mode: check, sim, real, slam-check, slam-off,
# slam-mapping, and slam-localize with one more argument: the map name, which r2-mode itself checks).
# Run it again after an update that adds arguments: the console says so.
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
for a in check sim real slam-check slam-off slam-mapping; do
  echo "$ME ALL=(root) NOPASSWD: /usr/local/sbin/r2-mode $a" >> "$RULE"
done
# the only wildcard: sudoers lets any text through after slam-localize; r2-mode takes exactly one
# map name (lower-case letters, digits, '_' and '-', up to 32) and refuses anything else
echo "$ME ALL=(root) NOPASSWD: /usr/local/sbin/r2-mode slam-localize *" >> "$RULE"
sudo visudo -cf "$RULE" >/dev/null
sudo install -o root -g root -m 0440 "$RULE" /etc/sudoers.d/r2-mode
rm -f "$RULE"
echo "== /usr/local/sbin/r2-clock and its sudoers rule"
sudo install -o root -g root -m 0755 "$HERE/r2-clock" /usr/local/sbin/r2-clock
RULE=$(mktemp)
echo "$ME ALL=(root) NOPASSWD: /usr/local/sbin/r2-clock check" >> "$RULE"
# r2-clock takes exactly one whole number of seconds (2026 to 2099) after set and refuses anything else
echo "$ME ALL=(root) NOPASSWD: /usr/local/sbin/r2-clock set *" >> "$RULE"
sudo visudo -cf "$RULE" >/dev/null
sudo install -o root -g root -m 0440 "$RULE" /etc/sudoers.d/r2-clock
rm -f "$RULE"
echo "Done. Setup -> System can now restart and shut the Pi down, and switch between the droid and the simulation, and turn the map on; the console sets the Pi's clock when it is wrong."
