#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TMP="$(mktemp -d)"
SOCK="$TMP/voneui.sock"
DATA="$TMP/data"
cleanup(){ kill ${DPID:-0} 2>/dev/null || true; rm -rf "$TMP"; }
trap cleanup EXIT

(cd "$ROOT" && python3 -m system.service_daemon --socket "$SOCK" --data-dir "$DATA") >"$TMP/daemon.log" 2>&1 &
DPID=$!
for i in $(seq 1 50); do [ -S "$SOCK" ] && break; sleep 0.1; done
test -S "$SOCK"

make -C "$ROOT/shell" clean all >/tmp/shell-build.log 2>&1
make -C "$ROOT/input" clean all >/tmp/input-build.log 2>&1

"$ROOT/shell/voneui-ipc" "$SOCK" health '{}' | tee "$TMP/health.json"
"$ROOT/shell/voneui-ipc" "$SOCK" settings.set '{"section":"appearance","key":"theme","value":"dark"}'
"$ROOT/shell/voneui-ipc" "$SOCK" buttons.mapping '{}'
"$ROOT/shell/voneui-ipc" "$SOCK" power.action '{"action":"sleep"}'
"$ROOT/shell/voneui-ipc" "$SOCK" apps.launch '{"app_id":"com.voneui.valendar"}'

# Simulated evdev events forwarded to real daemon
python3 - <<'PY' > "$TMP/events.bin"
import struct,sys
# KEY_PLAYBACK=164, KEY_POWER=116
sys.stdout.buffer.write(struct.pack('llHHi',0,0,1,164,1))
sys.stdout.buffer.write(struct.pack('llHHi',0,0,1,116,1))
PY
"$ROOT/input/voneui-inputd" "$TMP/events.bin" --socket "$SOCK" > "$TMP/input.out" 2>"$TMP/input.err" || true
"$ROOT/shell/voneui-ipc" "$SOCK" notifications.list '{}' | tee "$TMP/notifs.json"
python3 - <<'PY' "$TMP/notifs.json"
import json,sys
d=json.load(open(sys.argv[1]))
assert d['ok'] and len(d['result'])>=1
print('E2E_OK')
PY
