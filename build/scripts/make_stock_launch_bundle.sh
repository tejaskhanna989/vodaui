#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="${1:-$ROOT/artifacts/arm-stock-runtime}"
OUT="${2:-$ROOT/artifacts/stock-launch-bundle}"
mkdir -p "$OUT"
for b in vodaui-serviced vodaui-ipc vodaui-shell-smoke vodaui-inputd vodaui-launcher vodaui-probe vodaui-shell; do
  if [ -f "$SRC/$b" ]; then cp "$SRC/$b" "$OUT/"; chmod +x "$OUT/$b"; fi
done
cat > "$OUT/launch-vodaui.sh" << 'SH'
#!/bin/sh
set -eu
BASE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
SOCK="${VODAUI_SOCKET:-/tmp/vodaui.sock}"
DATA="${VODAUI_DATA_DIR:-/tmp/vodaui-data}"
MODE="${1:-gui}"

case "$MODE" in
  --probe)
    [ -x "$BASE/vodaui-probe" ] || { echo "MISSING:vodaui-probe" >&2; exit 2; }
    exec "$BASE/vodaui-probe" --base "$BASE" --socket "$SOCK" --data-dir "$DATA"
    ;;
  --check)
    exec "$BASE/vodaui-launcher" --base "$BASE" --socket "$SOCK" --data-dir "$DATA" --check
    ;;
  --core-only)
    exec "$BASE/vodaui-launcher" --base "$BASE" --socket "$SOCK" --data-dir "$DATA" --smoke
    ;;
  gui)
    [ -x "$BASE/vodaui-shell" ] || {
      echo "MISSING:vodaui-shell (graphical ARM binary not packaged)" >&2
      exit 3
    }
    [ -x "$BASE/vodaui-launcher" ] || { echo "MISSING:vodaui-launcher" >&2; exit 2; }
    "$BASE/vodaui-launcher" --base "$BASE" --socket "$SOCK" --data-dir "$DATA" --smoke
    exec "$BASE/vodaui-shell" --socket "$SOCK"
    ;;
  *)
    echo "usage: $0 [--probe|--check|--core-only]" >&2
    exit 64
    ;;
esac
SH
chmod +x "$OUT/launch-vodaui.sh"
python3 - <<'PY' "$OUT"
import hashlib, json, os, sys
out=sys.argv[1]
files=[]
for name in sorted(os.listdir(out)):
    p=os.path.join(out,name)
    if os.path.isfile(p):
        with open(p,'rb') as f: digest=hashlib.sha256(f.read()).hexdigest()
        files.append({'name':name,'size':os.path.getsize(p),'sha256':digest})
manifest={
  'name':'vodaui-stock-launch-bundle',
  'target':'sony-dsc-t90-stock-linux-armv6k',
  'status':'not-deployed-not-camera-verified',
  'requires':['verified-stock-launch-hook','verified-writable-executable-runtime-path','verified-display-backend','explicit-user-authorization'],
  'files':files
}
with open(os.path.join(out,'manifest.json'),'w') as f: json.dump(manifest,f,indent=2); f.write('\n')
print('ok')
PY
echo "stock launch bundle: $OUT"
