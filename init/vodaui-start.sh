#!/bin/sh
# VodaUI runtime supervisor (BusyBox sh). Starts daemon, input, shell with health checks.
set -eu

RUNTIME_DIR="${VODAUI_RUNTIME_DIR:-/run/vodaui}"
DATA_DIR="${VODAUI_DATA_DIR:-/var/lib/vodaui}"
LOG_DIR="${VODAUI_LOG_DIR:-/var/log/vodaui}"
SOCK="$RUNTIME_DIR/vodaui.sock"
PID_DIR="$RUNTIME_DIR/pids"
mkdir -p "$RUNTIME_DIR" "$DATA_DIR" "$LOG_DIR" "$PID_DIR"

log() { echo "$(date '+%Y-%m-%dT%H:%M:%S' 2>/dev/null || echo now) $*" >> "$LOG_DIR/runtime.log"; }
log "vodaui-start: begin"

is_running() { pid="$1"; [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; }

start_service() {
  name="$1"; shift
  pidfile="$PID_DIR/$name.pid"
  if [ -f "$pidfile" ]; then
    oldpid="$(cat "$pidfile" 2>/dev/null || true)"
    if is_running "$oldpid"; then log "$name already running pid=$oldpid"; return 0; fi
  fi
  "$@" >> "$LOG_DIR/$name.log" 2>&1 &
  pid=$!
  echo "$pid" > "$pidfile"
  log "$name started pid=$pid"
}

wait_for_socket() {
  i=0
  while [ $i -lt 20 ]; do
    [ -S "$SOCK" ] && return 0
    sleep 1
    i=$((i+1))
  done
  return 1
}

start_daemon() {
  if command -v vodaui-serviced >/dev/null 2>&1; then
    start_service service_daemon vodaui-serviced --socket "$SOCK" --data-dir "$DATA_DIR"
  elif command -v python3 >/dev/null 2>&1; then
    ROOT_DIR="${VODAUI_PROJECT_ROOT:-/usr/share/vodaui}"
    if [ -d "$ROOT_DIR" ]; then
      start_service service_daemon sh -lc "cd '$ROOT_DIR' && PYTHONPATH='$ROOT_DIR' python3 -m system.service_daemon --socket '$SOCK' --data-dir '$DATA_DIR'"
    else
      start_service service_daemon python3 -m system.service_daemon --socket "$SOCK" --data-dir "$DATA_DIR"
    fi
  else
    log "service_daemon skipped: no vodaui-serviced and no python3"
    return 1
  fi
  if wait_for_socket; then
    log "service_daemon ready socket=$SOCK"
    return 0
  fi
  log "service_daemon failed readiness"
  return 1
}

start_input() {
  if ! command -v vodaui-inputd >/dev/null 2>&1; then
    log "inputd skipped: binary not found"; return 0; fi
  found=0
  for dev in /dev/input/event*; do
    [ -e "$dev" ] || continue
    found=1
    name="inputd_$(basename "$dev")"
    start_service "$name" vodaui-inputd "$dev" --socket "$SOCK"
  done
  if [ "$found" -eq 0 ]; then log "inputd: no /dev/input/event* devices"; fi
}

start_shell() {
  if ! command -v vodaui-shell >/dev/null 2>&1; then
    log "shell skipped: binary not found"; return 0; fi
  # headless env (QEMU/CI) may need dummy SDL driver
  if [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
    export SDL_VIDEODRIVER="${SDL_VIDEODRIVER:-dummy}"
  fi
  start_service shell vodaui-shell --socket "$SOCK"
}

cleanup() {
  log "shutdown requested"
  for f in "$PID_DIR"/*.pid; do
    [ -f "$f" ] || continue
    pid="$(cat "$f" 2>/dev/null || true)"
    if is_running "$pid"; then kill "$pid" 2>/dev/null || true; fi
  done
  log "shutdown complete"
}
trap cleanup INT TERM EXIT

start_daemon || true
start_input || true
start_shell || true

# supervise loop (optional; if --once, exit after start)
if [ "${1:-}" = "--once" ]; then
  log "vodaui-start: once mode complete"
  trap - INT TERM EXIT
  exit 0
fi

while true; do
  sleep 2
  # restart daemon if it died
  if command -v python3 >/dev/null 2>&1; then
    pidfile="$PID_DIR/service_daemon.pid"
    pid="$(cat "$pidfile" 2>/dev/null || true)"
    if ! is_running "$pid"; then
      log "service_daemon exited; restarting"
      rm -f "$SOCK"
      start_daemon || true
    fi
  fi
  # restart shell if it died (only if present)
  if command -v vodaui-shell >/dev/null 2>&1; then
    pidfile="$PID_DIR/shell.pid"
    pid="$(cat "$pidfile" 2>/dev/null || true)"
    if ! is_running "$pid"; then log "shell exited; restarting"; start_shell || true; fi
  fi
done
