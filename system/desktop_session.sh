#!/bin/sh
set -eu
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/0}"
mkdir -p "$XDG_RUNTIME_DIR" /var/log/vodaui
if command -v weston >/dev/null 2>&1; then
  weston --backend=headless-backend.so --idle-time=0 --log=/var/log/vodaui/weston.log &
  export WAYLAND_DISPLAY=wayland-1
  sleep 2
fi
if command -v vodaui-desktop >/dev/null 2>&1; then
  vodaui-desktop >/var/log/vodaui/desktop.log 2>&1 &
fi
echo "VODAUI_DESKTOP_SESSION_STARTED"
