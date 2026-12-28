#!/bin/bash
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# Lichtblick connected to R2, live and read only (Linux, macOS). README.md: "R2 live".
#   ./live.sh pi@10.42.0.1 [port]     then, in Lichtblick: Open connection > Foxglove WebSocket > ws://localhost:8765
[ -n "$1" ] || { echo "usage: $0 user@address [port]"; exit 1; }
PORT=${2:-8765}
B64=$(base64 < "$(dirname "$0")/live_bridge.sh" | tr -d '\n')
echo "In Lichtblick: Open connection > Foxglove WebSocket > ws://localhost:$PORT"
exec ssh -tt -o ExitOnForwardFailure=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 \
  -L "127.0.0.1:$PORT:127.0.0.1:$PORT" "$1" "f=\$(mktemp) && echo $B64 | base64 -d > \$f && bash \$f $PORT; rm -f \$f"
