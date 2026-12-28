#!/bin/bash
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# Runs on the Pi while Lichtblick is connected (live.ps1 / live.sh send it over ssh): a second foxglove_bridge,
# inside the Pi only, that shows the navigation's topics and accepts nothing (no publishing, services or
# parameters). It ends when the ssh connection does. Nothing is installed and the console's bridge is not touched.
PORT=${1:-8765}
# ROS's settings (domain, RMW, paths) from the console's bridge that is already running
pid=$(pgrep -u "$(id -u)" -f 'lib/foxglove_bridge/foxglove_bridge' | head -1)
[ -n "$pid" ] || pid=$(pgrep -u "$(id -u)" -f 'lib/r2_nav/navigator' | head -1)
[ -n "$pid" ] || { echo "R2's software is not running on this Pi (systemctl status r2d2)"; exit 1; }
while IFS= read -r -d '' v; do
  case $v in ROS_*|RMW_*|CYCLONEDDS_*|AMENT_PREFIX_PATH=*|LD_LIBRARY_PATH=*|PATH=*|PYTHONPATH=*) export "$v" ;; esac
done < "/proc/$pid/environ"
bin=$(ls -d ${ROS_DISTRO:+/opt/ros/$ROS_DISTRO}/lib/foxglove_bridge/foxglove_bridge 2>/dev/null)
[ -x "$bin" ] || { echo "foxglove_bridge is not installed on this Pi"; exit 1; }
echo "R2 live, read only, on port $PORT. Close this window (or Ctrl+C) to end."
exec nice -n 10 "$bin" --ros-args -r __node:=lichtblick_live --log-level warn \
  -p port:="$PORT" -p address:=127.0.0.1 -p include_hidden:=false -p sysinfo:=false \
  -p capabilities:='["connectionGraph"]' \
  -p topic_whitelist:='["^/(tf|tf_static|scan|odom|foot/cmd_vel|foot/loop|imu/data|imu/tilt|range/.*|nav/state|nav/plan|follow/state|come/state|wander/state|r2/mode|r2/auto_mode)$"]' \
  -p client_topic_whitelist:='["(?!)"]' -p service_whitelist:='["(?!)"]' -p param_whitelist:='["(?!)"]'
