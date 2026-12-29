#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/qemu"
mkdir -p "$OUT"
KERNEL="${1:-$ROOT/artifacts/kernel-qemu/zImage-qemu-arm}"
DTB="${2:-$ROOT/artifacts/kernel-qemu/vexpress-v2p-ca9.dtb}"
INITRD="${3:-$ROOT/artifacts/rootfs/vodaui-rootfs-armhf.cpio.gz}"
LOG="$OUT/qemu-boot.log"

timeout 60s qemu-system-arm \
  -M vexpress-a9 \
  -m 256M \
  -kernel "$KERNEL" \
  -dtb "$DTB" \
  -initrd "$INITRD" \
  -append "console=ttyAMA0 rdinit=/sbin/init panic=1" \
  -nographic \
  -monitor none \
  -serial stdio | tee "$LOG" || true

echo "--- guest markers ---"
for m in "VodaUI boot complete" GUEST_INIT_OK GUEST_SOCKET_OK GUEST_HEALTH_OK GUEST_SETTINGS_OK GUEST_APP_LAUNCH_OK GUEST_INPUT_OK GUEST_RESTART_OK GUEST_SHELL_ACTIONS_OK GUEST_SELFTEST_DONE; do
  if grep -q "$m" "$LOG"; then echo "MARKER_OK:$m"; else echo "MARKER_MISSING:$m"; fi
done

for m in "VodaUI boot complete" GUEST_INIT_OK GUEST_HEALTH_OK GUEST_SETTINGS_OK GUEST_APP_LAUNCH_OK GUEST_INPUT_OK GUEST_RESTART_OK GUEST_SHELL_ACTIONS_OK GUEST_SELFTEST_DONE; do
  grep -q "$m" "$LOG" || { echo "BOOT_FAIL:$m" | tee "$OUT/boot-status.txt"; exit 1; }
done
echo "BOOT_OK" | tee "$OUT/boot-status.txt"
