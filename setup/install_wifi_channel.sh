#!/bin/bash
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# Once, on the Pi (after setup_droid_wifi.sh): R2's access point picks the quietest WiFi channel
# (1, 6, 11 or 13) by itself every time it starts, and the web console can show how busy they are and
# move it (Setup -> System -> R2's WiFi). Safe to run again.
#
#   setup/install_wifi_channel.sh          (as the user that runs ROS2D2, not root)
#
# - the iw package (to scan)
# - /usr/local/sbin/r2-wifi-channel, run by hostapd before it starts (a systemd drop-in)
# - r2-wifi-tune.service (at boot: checks the channel with the dome camera, moves it if it loses
#   packets) and r2-wifi-tune-now.service (the console's "Test the channels")
# - a sudoers rule: this user may run r2-wifi-channel survey, restart hostapd and start
#   r2-wifi-tune-now, nothing else
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ME=$(id -un)
[[ $ME != root ]] || { echo "Run it as the user that runs ROS2D2, not root" >&2; exit 1; }

echo "== iw, r2-wifi-channel and hostapd's drop-in (asks for your password if needed)"
command -v iw >/dev/null || sudo apt-get install -y iw
sudo install -o root -g root -m 0755 "$HERE/r2-wifi-channel" /usr/local/sbin/r2-wifi-channel
sudo mkdir -p /etc/systemd/system/hostapd.service.d
printf '[Service]\n# R2: pick the quietest channel (1, 6, 11, 13) before the AP comes up; a failure keeps the old one\nExecStartPre=-/usr/local/sbin/r2-wifi-channel pick\n# R2: no WiFi power saving on the AP (with it on, the dome camera lost 42 %% of its pings; off, 25 %%)\nExecStartPost=-/usr/sbin/iw dev wlan0 set power_save off\n' |
  sudo tee /etc/systemd/system/hostapd.service.d/r2-channel.conf >/dev/null
# tune: try each channel with the dome camera and keep the one that loses least. At boot only
# when the channel it starts on loses packets (--auto); from the console, on demand.
printf '[Unit]\nDescription=R2: check the WiFi channel with the camera, move it if it loses packets\nAfter=hostapd.service\nRequires=hostapd.service\n\n[Service]\nType=oneshot\nExecStart=/usr/local/sbin/r2-wifi-channel tune --auto\n\n[Install]\nWantedBy=multi-user.target\n' |
  sudo tee /etc/systemd/system/r2-wifi-tune.service >/dev/null
printf '[Unit]\nDescription=R2: try every WiFi channel with the camera and keep the best\nAfter=hostapd.service\n\n[Service]\nType=oneshot\nExecStart=/usr/local/sbin/r2-wifi-channel tune\n' |
  sudo tee /etc/systemd/system/r2-wifi-tune-now.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable r2-wifi-tune.service

RULE=$(mktemp)
echo "$ME ALL=(root) NOPASSWD: /usr/local/sbin/r2-wifi-channel survey, /usr/bin/systemctl restart hostapd, /usr/bin/systemctl start --no-block r2-wifi-tune-now.service" > "$RULE"
sudo visudo -cf "$RULE" >/dev/null
sudo install -o root -g root -m 0440 "$RULE" /etc/sudoers.d/r2-wifi-channel
rm -f "$RULE"
echo "Done. The AP picks its channel each time it starts; restart it now with: sudo systemctl restart hostapd"
