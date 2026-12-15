#!/bin/bash
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# The map, end to end in the simulator: the room with odometry that drifts (2 deg per metre), the fake Mega
# with the real bridge, the sensor poses; then docker/map_e2e.py starts slam_toolbox (mapping, then
# localizing on the map it saved) and the navigation with map_nav, and drives it. On the Pi (after colcon build):
#
#   bash ~/r2_ws/src/../map_bench.sh            (or copy it anywhere)
#
# or in the ros2d2-dev container like the other benches. Needs slam_toolbox. Uses ROS_DOMAIN_ID 77 so it
# does not disturb a running r2d2 service; writes the map e2e in ~/.config/ros2d2/maps (removed first).
#
#   TIER=light (default): map_nav's A* (map: {tier: light} in the bench's own nav.yaml, $OUT/nav.yaml)
#   TIER=nav2: Nav2 plans and follows (sim or Pi 5 profile, Nav2 installed), plus the step
#              "nav2 cannot bypass safety". The user's ~/.config/ros2d2/nav.yaml is read, never written.
# Ends with ALL PASS, or FAIL <step> and exit 1.
set -o pipefail
DISTRO_SETUP=$(ls /opt/ros/*/setup.bash | head -1)
source "$DISTRO_SETUP"
WS=${WS:-$HOME/r2_ws}
source "$WS/install/setup.bash"
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID_BENCH:-77}
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT=${OUT:-/tmp/map_bench}
mkdir -p "$OUT"
DRIFT=${DRIFT:-2.0}
export TIER=${TIER:-light}

# each launch in its own process group, so the whole group (launch + its nodes) can be stopped;
# SIGTERM, because background jobs of a non-interactive shell ignore SIGINT
setsid ros2 launch r2_sim sim.launch.py odom_drift_deg_per_m:="$DRIFT" > "$OUT/sim.log" 2>&1 &
SIM=$!
setsid ros2 launch r2_sensors sensors.launch.py lidar:=off > "$OUT/sensors.log" 2>&1 &
SENS=$!
E2E=
cleanup() {
  [ -n "$E2E" ] && kill -TERM "$E2E" 2>/dev/null && sleep 12      # map_e2e.py stops its slam and nav itself
  for g in $SIM $SENS; do kill -TERM -- -"$g" 2>/dev/null; done
  sleep 3
  for g in $SIM $SENS; do kill -KILL -- -"$g" 2>/dev/null; done
  wait 2>/dev/null
}
trap cleanup EXIT
sleep 6

python3 "$HERE/map_e2e.py" > >(tee "$OUT/e2e.log") 2>&1 &
E2E=$!
wait $E2E
RESULT=$?
E2E=
echo "== rates"
timeout 6 ros2 topic hz /scan 2>&1 | grep -m1 average | sed 's/^/\/scan /'
uptime
exit $RESULT
