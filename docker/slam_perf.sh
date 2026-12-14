#!/bin/bash
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# How much slam_toolbox costs on a Pi, with the real stack still running (plan 03, B2, step 2).
# It plays a recorded bag (/scan /tf /tf_static /odom) in another ROS domain with --clock and runs our
# slam.launch.py there with use_sim_time, first mapping, then localizing on the map that run saved (the
# bag plays again from the start; it saves with serialize_map, so no <name>.start.json and localization starts R2 at
# the map origin: right for a bag that starts at odom (0, 0, 0), as on the droid). For each phase it measures:
#   - slam_toolbox's CPU and memory: pidstat -u -r -h every 5 s, 24 samples (mean and p95 %CPU, max RSS)
#   - the live stack (domain 2, as r2d2.service): ros2 topic hz /scan, /nav/state and /odom, and how
#     many /nav/state messages say "sensor lost" or "no odom"
#   - map -> odom from slam_toolbox (domain 78): messages per second on /tf
#   - MemAvailable and swap used every 30 s; free -m, vcgencmd get_throttled and measure_temp at the end
# The report goes to ~/r2-perf/<date>-slam.md, with the raw pidstat samples of each phase next to it.
#
#   bash docker/slam_perf.sh ~/bags/slam_cpu                  map name slam-perf, report in ~/r2-perf/
#   bash docker/slam_perf.sh ~/bags/slam_cpu casa-perf
#   SAMPLES=2 WARMUP=5 bash docker/slam_perf.sh ~/bags/slam_cpu     a quick check of the script itself
#
# Run it on the Pi with r2_ws built (r2_nav + slam_toolbox installed) and the r2d2 service running.
# Needs pidstat (sudo apt-get install -y sysstat). The bag must last at least 150 s (3 min recommended).
# The map goes to ~/.config/ros2d2/maps/<name>.{posegraph,data}: pick a name that is not a real map.
set -u
BAG=${1:?usage: slam_perf.sh <bag> [map name]}
NAME=${2:-slam-perf}
SAMPLES=${SAMPLES:-24}       # pidstat: 24 x 5 s = 2 min
WARMUP=${WARMUP:-15}         # s after slam starts, before measuring
SLAM_DOMAIN=78
LIVE_DOMAIN=2
OUT=${OUT:-$HOME/r2-perf}
STAMP=$(date +%Y%m%d-%H%M)
REPORT=$OUT/$STAMP-slam.md
TMP=$(mktemp -d)
mkdir -p "$OUT" "$HOME/.config/ros2d2/maps"
PLAY="" LAUNCH=""            # the bag player's and the slam launch's sessions (setsid): what we stop

stop_phase() {               # the bag and slam of the running phase, and nothing else
    [ -n "$LAUNCH$PLAY" ] || return 0
    kill -INT -- ${LAUNCH:+-$LAUNCH} ${PLAY:+-$PLAY} 2>/dev/null; sleep 4
    kill -KILL -- ${LAUNCH:+-$LAUNCH} ${PLAY:+-$PLAY} 2>/dev/null
    PLAY="" LAUNCH=""
}
cleanup() {
    stop_phase
    local j; j=$(jobs -p); [ -n "$j" ] && kill $j 2>/dev/null   # pidstat, topic hz/echo, tf_rate
    rm -rf "$TMP"
}
trap cleanup EXIT
trap 'exit 130' INT TERM     # the EXIT trap cleans up

command -v pidstat >/dev/null || { echo "pidstat is missing: sudo apt-get install -y sysstat"; exit 1; }
DISTRO=${ROS_DISTRO:-$(ls /opt/ros | head -1)}
set +u                       # the ROS setup files read unset variables
# shellcheck disable=SC1090
source /opt/ros/$DISTRO/setup.bash
# shellcheck disable=SC1091
source "$HOME/r2_ws/install/setup.bash"
[ -f "$HOME/r2-venv/bin/activate" ] && source "$HOME/r2-venv/bin/activate"
set -u
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST

vc() { sudo -n vcgencmd "$@" 2>/dev/null || vcgencmd "$@" 2>/dev/null | tail -1; }   # /dev/vcio may need root

# messages per second of map -> odom on /tf, over $1 s (wall clock)
tf_rate() {
    ROS_DOMAIN_ID=$SLAM_DOMAIN timeout $(( $1 + 15 )) python3 - "$1" <<'EOF'
import sys, time, rclpy
from tf2_msgs.msg import TFMessage
rclpy.init(); n = rclpy.create_node("slam_perf_tf")
count = [0]
def on_tf(m):
    count[0] += sum(1 for t in m.transforms if t.header.frame_id == "map" and t.child_frame_id == "odom")
n.create_subscription(TFMessage, "/tf", on_tf, 100)
end = time.time() + 3
while time.time() < end:
    rclpy.spin_once(n, timeout_sec=0.1)
count[0] = 0
t0 = time.time(); end = t0 + float(sys.argv[1])
while time.time() < end:
    rclpy.spin_once(n, timeout_sec=0.1)
print(f"{count[0] / (time.time() - t0):.1f}")
EOF
}

# mean, p95 %CPU and max RSS (MB) from `LC_ALL=C pidstat -u -r -h` output (24 h time: one field,
# so a data field is one to the left of its name in the '# Time ...' header)
pid_summary() {
    awk '/^#/ { for (i = 1; i <= NF; i++) { if ($i == "%CPU") c = i - 1; if ($i == "RSS") r = i - 1 }; next }
         NF && c { print $c, $r }' "$1" | sort -n | awk '
         { cpu[NR] = $1; s += $1; if ($2 > m) m = $2 }
         END { if (!NR) { print "no samples"; exit }
               k = int(0.95 * NR + 0.999); if (k > NR) k = NR
               printf "mean %.1f %%, p95 %.1f %%, max RSS %.0f MB, %d samples\n", s / NR, cpu[k], m / 1024, NR }'
}

hz_last() { grep "average rate" "$1" | tail -1 | awk '{print $3}'; }

phase() {   # $1 = mapping | localize
    local mode=$1 d=$TMP/$1 secs=$(( SAMPLES * 5 ))
    mkdir -p "$d"
    echo "== $mode: bag + slam in domain $SLAM_DOMAIN"
    ROS_DOMAIN_ID=$SLAM_DOMAIN setsid ros2 bag play "$BAG" --clock > "$d/play.log" 2>&1 &
    PLAY=$!
    local args=(slam:=$mode use_sim_time:=true)
    [ "$mode" = localize ] && args+=(map:=$NAME)
    ROS_DOMAIN_ID=$SLAM_DOMAIN setsid ros2 launch r2_nav slam.launch.py "${args[@]}" > "$d/slam.log" 2>&1 &
    LAUNCH=$!
    local pid=""
    # only the slam_toolbox of our launch's session, never one of the live stack
    for _ in $(seq 30); do pid=$(pgrep -d, -s "$LAUNCH" -f "^[^ ]*/lib/slam_toolbox/") && break; sleep 1; done
    if [ -z "$pid" ]; then
        echo "slam_toolbox did not start: $d/slam.log"; tail -5 "$d/slam.log"; stop_phase; return 1
    fi
    sleep $WARMUP
    LC_ALL=C pidstat -u -r -h -p "$pid" 5 $SAMPLES > "$d/pidstat.txt" &
    local ps=$!
    for t in /scan /nav/state /odom; do
        ROS_DOMAIN_ID=$LIVE_DOMAIN timeout $secs ros2 topic hz "$t" > "$d/hz$(echo $t | tr / _).txt" 2>&1 &
    done
    ROS_DOMAIN_ID=$LIVE_DOMAIN timeout $secs ros2 topic echo /nav/state --field data > "$d/navstate.txt" 2>&1 &
    tf_rate $(( secs < 60 ? secs : 60 )) > "$d/tf.txt" &
    : > "$d/mem.txt"
    for _ in $(seq $(( (secs + 29) / 30 ))); do
        awk '/MemAvailable/ {a = $2} /SwapTotal/ {t = $2} /SwapFree/ {f = $2}
             END {printf "%s MemAvailable %d MB, swap used %d MB\n", strftime("%T"), a / 1024, (t - f) / 1024}' \
            /proc/meminfo >> "$d/mem.txt"
        sleep $(( secs < 30 ? secs : 30 ))
    done
    wait $ps
    if [ "$mode" = mapping ]; then
        ROS_DOMAIN_ID=$SLAM_DOMAIN timeout 30 ros2 service call /slam_toolbox/serialize_map \
            slam_toolbox/srv/SerializePoseGraph "{filename: '$HOME/.config/ros2d2/maps/$NAME'}" > "$d/serialize.txt" 2>&1
    fi
    stop_phase
    wait 2>/dev/null
    {
        echo "### $mode"
        echo "- slam_toolbox (pidstat 5 s x $SAMPLES): $(pid_summary "$d/pidstat.txt")"
        echo "- map -> odom: $(cat "$d/tf.txt") Hz"
        echo "- live stack (domain $LIVE_DOMAIN): /scan $(hz_last "$d/hz_scan.txt" || true) Hz," \
             "/nav/state $(hz_last "$d/hz_nav_state.txt") Hz, /odom $(hz_last "$d/hz_odom.txt") Hz" \
             "(empty = the topic did not publish)"
        echo "- /nav/state saying sensor lost / no odom: $(grep -ciE 'sensor lost|no odom' "$d/navstate.txt")"
        echo "- MemAvailable every 30 s:"; sed 's/^/    /' "$d/mem.txt"
        [ "$mode" = mapping ] && echo "- serialize_map: $(grep -o 'result=[0-9]*' "$d/serialize.txt")" \
            "$(ls -l "$HOME/.config/ros2d2/maps/$NAME".* 2>/dev/null | awk '{printf "%s %d kB; ", $NF, $5 / 1024}')"
        echo "- slam log: $(grep -ciE 'error|fail' "$d/slam.log") lines with error/fail"
        echo
    } >> "$REPORT"
}

{
    echo "# slam_toolbox on $(tr -d '\0' < /proc/device-tree/model 2>/dev/null || hostname), $STAMP"
    echo "MemTotal $(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo) MB, ROS $DISTRO," \
         "slam_toolbox $(ros2 pkg xml slam_toolbox 2>/dev/null | grep -o '<version>[^<]*' | cut -d'>' -f2)," \
         "r2_ws $(grep commit "$HOME/r2_ws/VERSION" 2>/dev/null), bag $BAG, map $NAME"
    echo
} > "$REPORT"
# never localize on a map left by an earlier run: mapping writes it again, or we stop
rm -f "$HOME/.config/ros2d2/maps/$NAME".posegraph "$HOME/.config/ros2d2/maps/$NAME".data
phase mapping || exit 1
if [ ! -s "$HOME/.config/ros2d2/maps/$NAME.posegraph" ]; then
    echo "mapping saved no map ($HOME/.config/ros2d2/maps/$NAME): no localize phase"; cat "$REPORT"; exit 1
fi
phase localize || exit 1
{
    echo "### at the end"
    echo '```'; free -m; echo '```'
    echo "- get_throttled: $(vc get_throttled), $(vc measure_temp)"
} >> "$REPORT"
for m in mapping localize; do cp "$TMP/$m/pidstat.txt" "$OUT/$STAMP-slam-$m-pidstat.txt" 2>/dev/null; done
cat "$REPORT"
