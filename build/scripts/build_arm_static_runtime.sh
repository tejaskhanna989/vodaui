#!/usr/bin/env bash
set -euo pipefail
# Build static ARMv6K VodaUI native runtime candidates for stock-firmware app execution.
# This does NOT install/execute on camera. It only builds and inspects binaries.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/arm-stock-runtime"
mkdir -p "$OUT"
CC_BIN="${CROSS_COMPILE:-arm-linux-gnueabi-}gcc"
CFLAGS="-O2 -Wall -Wextra -std=c11 -march=armv6k -marm -static -D_FILE_OFFSET_BITS=64"
LDFLAGS="-static"

if ! command -v "$CC_BIN" >/dev/null 2>&1; then
  echo "status=blocked" > "$OUT/status.txt"
  echo "missing compiler: $CC_BIN" >> "$OUT/status.txt"
  exit 0
fi

"$CC_BIN" $CFLAGS -o "$OUT/vodaui-serviced" "$ROOT/system/vodaui_serviced.c" $LDFLAGS
"$CC_BIN" $CFLAGS -I"$ROOT/shell" -o "$OUT/vodaui-ipc" "$ROOT/shell/vodaui_ipc_cli.c" $LDFLAGS
"$CC_BIN" $CFLAGS -I"$ROOT/shell" -o "$OUT/vodaui-shell-smoke" "$ROOT/shell/vodaui_shell_smoke.c" $LDFLAGS
"$CC_BIN" $CFLAGS -o "$OUT/vodaui-inputd" "$ROOT/input/vodaui_inputd.c" $LDFLAGS

# Launcher (static process launcher; no firmware modification)
"$CC_BIN" $CFLAGS -o "$OUT/vodaui-launcher" "$ROOT/system/vodaui_launcher.c" $LDFLAGS

# Probe (harmless execution/ABI marker binary)
"$CC_BIN" $CFLAGS -o "$OUT/vodaui-probe" "$ROOT/system/vodaui_probe.c" $LDFLAGS

{
  echo "status=built"
  echo "compiler=$($CC_BIN --version | head -n1)"
  echo "cflags=$CFLAGS $LDFLAGS"
} > "$OUT/status.txt"

file "$OUT"/* > "$OUT/file.txt" || true
READELF=""
for c in arm-linux-gnueabi-readelf readelf; do command -v "$c" >/dev/null 2>&1 && READELF="$c" && break; done
if [ -n "$READELF" ]; then
  for b in "$OUT"/vodaui-*; do
    echo "== $(basename "$b") ==" >> "$OUT/readelf.txt"
    $READELF -h "$b" | egrep 'Class|Data|Machine|Flags|ABI|Type|Entry' >> "$OUT/readelf.txt" || true
    echo "-- interpreter --" >> "$OUT/readelf.txt"
    $READELF -l "$b" | grep interpreter >> "$OUT/readelf.txt" || echo "no-interpreter(static)" >> "$OUT/readelf.txt"
  done
fi
size "$OUT"/vodaui-* > "$OUT/size.txt" 2>&1 || true
(cd "$OUT" && sha256sum * > SHA256SUMS || true)
echo "built arm stock runtime in $OUT"
