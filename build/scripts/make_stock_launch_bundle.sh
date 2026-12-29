#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="${1:-$ROOT/artifacts/arm-stock-runtime}"
OUT="${2:-$ROOT/artifacts/stock-launch-bundle}"
mkdir -p "$OUT"
# Copy runtime binaries if present
for b in vodaui-serviced vodaui-ipc vodaui-shell-smoke vodaui-inputd vodaui-launcher vodaui-probe; do
  if [ -f "$SRC/$b" ]; then cp "$SRC/$b" "$OUT/"; chmod +x "$OUT/$b"; fi
done
# Launcher wrapper (runs on target; no camera writes by this repo)
cat > "$OUT/launch-vodaui.sh" << 'SH'
#!/bin/sh
BASE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
SOCK="${VODAUI_SOCKET:-/tmp/vodaui.sock}"
DATA="${VODAUI_DATA_DIR:-/tmp/vodaui-data}"
mkdir -p "$DATA"
"$BASE/vodaui-serviced" --socket "$SOCK" --data-dir "$DATA" >/tmp/vodaui-serviced.log 2>&1 &
echo "VODAUI_LAUNCHED socket=$SOCK"
SH
chmod +x "$OUT/launch-vodaui.sh"
python3 - <<'PY' "$OUT"
import json, os, sys, hashlib
out=sys.argv[1]
files=[]
for name in sorted(os.listdir(out)):
    p=os.path.join(out,name)
    if os.path.isfile(p):
        h=hashlib.sha256(open(p,'rb').read()).hexdigest()
        files.append({'name':name,'size':os.path.getsize(p),'sha256':h})
manifest={
  'name':'vodaui-stock-launch-bundle',
  'target':'sony-dsc-t90-stock-linux-armv6k',
  'status':'not-deployed-not-camera-verified',
  'requires':['stock-rootfs-launch-hook','writable-runtime-path','explicit-user-authorization'],
  'files':files
}
open(os.path.join(out,'manifest.json'),'w').write(json.dumps(manifest,indent=2)+'\n')
print('ok')
PY
echo "stock launch bundle: $OUT"
