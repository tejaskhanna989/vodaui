#!/bin/sh
set -eu
SOCK="${VODAUI_SOCKET:-/run/vodaui/vodaui.sock}"
LOG="${VODAUI_LOG_DIR:-/var/log/vodaui}"
mkdir -p "$LOG"
echo "GUEST_SELFTEST_START" >> "$LOG/guest-selftest.log"
# wait for socket
i=0; while [ $i -lt 20 ]; do [ -S "$SOCK" ] && break; sleep 1; i=$((i+1)); done
[ -S "$SOCK" ] || { echo "GUEST_SOCKET_MISSING"; exit 1; }
echo "GUEST_SOCKET_OK"
# health
vodaui-ipc "$SOCK" health '{}' > "$LOG/health.json"
grep -q '"ok":true' "$LOG/health.json" && echo "GUEST_HEALTH_OK"
# settings mutation
vodaui-ipc "$SOCK" settings.set '{"section":"appearance","key":"theme","value":"dark"}' > "$LOG/set.json"
vodaui-ipc "$SOCK" settings.get '{"section":"appearance","key":"theme"}' > "$LOG/get.json"
grep -q 'dark' "$LOG/get.json" && echo "GUEST_SETTINGS_OK"
# app launch
vodaui-ipc "$SOCK" apps.launch '{"app_id":"com.vodaui.view"}' > "$LOG/launch.json"
grep -q 'View' "$LOG/launch.json" && echo "GUEST_APP_LAUNCH_OK"

# shell-action smoke (same IPC contract as C shell actions)
if command -v vodaui-shell-smoke >/dev/null 2>&1; then
  vodaui-shell-smoke --socket "$SOCK" >> "$LOG/shell-smoke.log" 2>&1 || echo "GUEST_SHELL_SMOKE_FAILED"
  cat "$LOG/shell-smoke.log" 2>/dev/null || true
  grep -q "GUEST_SHELL_SMOKE_DONE" "$LOG/shell-smoke.log" && echo "GUEST_SHELL_ACTIONS_OK"
fi

# headless UI first-screen marker (no SDL2 / no camera display claim)
if command -v vodaui-ui-headless >/dev/null 2>&1; then
  vodaui-ui-headless --socket "$SOCK" --once > "$LOG/ui-headless.txt" 2>&1 || echo "GUEST_UI_HEADLESS_FAILED"
  cat "$LOG/ui-headless.txt" 2>/dev/null || true
  grep -q "== VODAUI UI ==" "$LOG/ui-headless.txt" && echo "GUEST_UI_FIRST_SCREEN_OK"
fi
# simulated evdev input -> daemon (prebuilt 32-bit ARM input_event)
if [ -f /usr/share/vodaui/evdev_playback.bin ]; then
  vodaui-inputd /usr/share/vodaui/evdev_playback.bin --socket "$SOCK" > "$LOG/input.out" 2>"$LOG/input.err" || true
fi
vodaui-ipc "$SOCK" notifications.list '{}' > "$LOG/notifs.json"
grep -q 'Button media_view' "$LOG/notifs.json" && echo "GUEST_INPUT_OK"
# daemon restart: kill daemon, restart manually to prove recovery
PIDFILE="/run/vodaui/pids/service_daemon.pid"
if [ -f "$PIDFILE" ]; then
  oldpid=$(cat "$PIDFILE")
  kill "$oldpid" 2>/dev/null || true
  sleep 1
  rm -f "$SOCK"
  vodaui-serviced --socket "$SOCK" --data-dir "${VODAUI_DATA_DIR:-/var/lib/vodaui}" >> "$LOG/service_daemon_restart.log" 2>&1 &
  echo $! > "$PIDFILE"
  i=0; while [ $i -lt 20 ]; do [ -S "$SOCK" ] && break; sleep 1; i=$((i+1)); done
  vodaui-ipc "$SOCK" health '{}' > "$LOG/health2.json"
  grep -q '"ok":true' "$LOG/health2.json" && echo "GUEST_RESTART_OK"
fi
echo "GUEST_SELFTEST_DONE"
