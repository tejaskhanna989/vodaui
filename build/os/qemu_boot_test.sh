#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/os-x86_64"
LOG="$OUT/qemu-boot.log"
mkdir -p "$OUT"

KERNEL="$OUT/vmlinuz"
INITRD="$OUT/initramfs.cpio.gz"
if [ ! -f "$KERNEL" ] || [ ! -f "$INITRD" ]; then
  echo "missing build artifacts" >&2; exit 2
fi

timeout 120s qemu-system-x86_64 \
  -cpu max \
  -m 1024M \
  -kernel "$KERNEL" \
  -initrd "$INITRD" \
  -append "console=ttyS0 panic=1" \
  -device virtio-gpu-pci \
  -display none \
  -serial mon:stdio -no-reboot \
  >"$LOG" 2>&1 || true

for m in VODAUI_INITRD_OK VODAUI_USERSPACE_OK VODAUI_READY; do
  if grep -q "$m" "$LOG"; then echo "FOUND:$m"; else echo "MISSING:$m"; echo "=== BOOT LOG TAIL ==="; tail -n 120 "$LOG" || true; exit 1; fi
done
for m in VODAUI_SERVICE_STARTED VODAUI_DESKTOP_STARTED; do
  if grep -q "$m" "$LOG"; then echo "FOUND:$m"; else echo "MISS:$m"; fi
done
echo "QEMU_X86_64_BOOT_OK"
