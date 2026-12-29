#!/bin/sh
set -eu
RUNTIME_DIR="${VONEUI_RUNTIME_DIR:-/run/voneui}"
DATA_DIR="${VONEUI_DATA_DIR:-/var/lib/voneui}"
LOG_DIR="${VONEUI_LOG_DIR:-/var/log/voneui}"
SOCK="$RUNTIME_DIR/voneui.sock"
mkdir -p "$RUNTIME_DIR" "$DATA_DIR" "$LOG_DIR"
echo "voneui-start: begin" >> "$LOG_DIR/runtime.log"
if command -v python3 >/dev/null 2>&1; then
  python3 -m system.service_daemon --socket "$SOCK" --data-dir "$DATA_DIR" >> "$LOG_DIR/service.log" 2>&1 &
  echo $! > "$RUNTIME_DIR/service.pid"
  for i in 1 2 3 4 5; do
    [ -S "$SOCK" ] && break
    sleep 1
  done
  echo "service_started=$( [ -S "$SOCK" ] && echo yes || echo no )" >> "$LOG_DIR/runtime.log"
fi
if command -v voneui-inputd >/dev/null 2>&1; then
  for dev in /dev/input/event*; do
    [ -e "$dev" ] || continue
    voneui-inputd "$dev" --socket "$SOCK" >> "$LOG_DIR/input.log" 2>&1 &
  done
fi
if command -v voneui-shell >/dev/null 2>&1; then
  voneui-shell --socket "$SOCK" >> "$LOG_DIR/shell.log" 2>&1 &
  echo $! > "$RUNTIME_DIR/shell.pid"
fi
echo "voneui-start: done" >> "$LOG_DIR/runtime.log"
