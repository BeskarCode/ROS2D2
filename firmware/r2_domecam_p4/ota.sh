#!/bin/bash
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# Send a new firmware to the dome camera over the WiFi (POST :80/ota, see main/ota.h) and wait
# until it is back with it. The camera is on the droid's WiFi, so from a PC it goes through the Pi.
#
#   PI=<your-user>@<pi-address> firmware/r2_domecam_p4/ota.sh            through the Pi
#   CAM=10.42.0.61 firmware/r2_domecam_p4/ota.sh build/r2_domecam_p4.bin  straight, on the droid's WiFi
#
# CAM is the camera's address (default r2-domecam1.local); KEY the Pi's ssh key.
# The first time, the OTA partition table has to go in by USB (README: Updates over the WiFi).
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
BIN=${1:-$HERE/build/r2_domecam_p4.bin}
CAM=${CAM:-r2-domecam1.local}
PI=${PI:-}
KEY=${KEY:-$HOME/.ssh/r2pi_ed25519}
[[ -f $BIN ]] || { echo "no firmware at $BIN (build it first)" >&2; exit 1; }

run() {   # a command on the Pi, or here when there is no Pi
  if [[ -n $PI ]]; then ssh -i "$KEY" "$PI" "$1"; else bash -c "$1"; fi
}

SEND=$BIN
if [[ -n $PI ]]; then
  SEND=/tmp/r2_domecam_p4.bin
  scp -q -i "$KEY" "$BIN" "$PI:$SEND"
fi
before=$(run "curl -s -m 5 http://$CAM/status" || true)
old_app=$(grep -o '"app":"[^"]*"' <<< "$before" || true)
echo "ota: sending $(wc -c < "$BIN") bytes to $CAM (now: $(grep -o '"built":"[^"]*"' <<< "$before" || echo '?'))"
run "curl -sS -m 180 --fail-with-body -H 'Content-Type: application/octet-stream' --data-binary @$SEND http://$CAM/ota"

echo "ota: waiting for it to come back"
for _ in $(seq 1 45); do
  sleep 2
  now=$(run "curl -s -m 3 http://$CAM/status" || true)
  # the other partition, confirmed (the old firmware answers for 1 s before it restarts)
  app=$(grep -o '"app":"[^"]*"' <<< "$now" || true)
  if [[ -n $app && $app != "$old_app" ]] && grep -q '"app_pending":0' <<< "$now"; then
    echo "ota: done, $(grep -o '"app":"[^"]*"' <<< "$now"), $(grep -o '"built":"[^"]*"' <<< "$now")"
    exit 0
  fi
done
echo "ota: no confirmed answer in 90 s; if the new one did not get onto the WiFi it goes back to the old one by itself" >&2
exit 1
