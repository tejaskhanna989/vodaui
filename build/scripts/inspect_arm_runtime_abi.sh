#!/usr/bin/env bash
set -euo pipefail
DIR="${1:-artifacts/arm-stock-runtime}"
OUT="${2:-$DIR/abi-inspection.txt}"
mkdir -p "$(dirname "$OUT")"
if [ ! -d "$DIR" ]; then echo "missing dir: $DIR" | tee "$OUT"; exit 1; fi
{
  echo "VodaUI ARM runtime ABI inspection"
  echo "dir=$DIR"
  echo
  for b in "$DIR"/vodaui-*; do
    [ -f "$b" ] || continue
    echo "== $(basename "$b") =="
    file "$b" || true
    if command -v readelf >/dev/null 2>&1; then
      readelf -h "$b" | egrep 'Class|Data|Machine|Flags|Version|OS/ABI|ABI Version|Type|Entry' || true
      echo "-- interpreter --"
      readelf -l "$b" | grep interpreter || echo "no-interpreter(static)"
    fi
    echo
  done
} | tee "$OUT"
