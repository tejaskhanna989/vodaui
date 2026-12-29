#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/qemu"
mkdir -p "$OUT"
KERNEL="${1:-$ROOT/artifacts/kernel-qemu/zImage-qemu-arm}"
DTB="${2:-$ROOT/artifacts/kernel-qemu/vexpress-v2p-ca9.dtb}"
INITRD="${3:-$ROOT/artifacts/rootfs/vodaui-rootfs-armhf.cpio.gz}"
LOG="$OUT/qemu-boot.log"

timeout 45s qemu-system-arm \
  -M vexpress-a9 \
  -m 256M \
  -kernel "$KERNEL" \
  -dtb "$DTB" \
  -initrd "$INITRD" \
  -append "console=ttyAMA0 rdinit=/sbin/init panic=1" \
  -nographic \
  -monitor none \
  -serial stdio | tee "$LOG" || true

if grep -q "VodaUI boot complete" "$LOG"; then
  echo "BOOT_OK" | tee "$OUT/boot-status.txt"
  exit 0
else
  echo "BOOT_FAIL" | tee "$OUT/boot-status.txt"
  echo "Boot marker not found" >&2
  exit 1
fi
