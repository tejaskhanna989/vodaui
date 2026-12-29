#!/usr/bin/env bash
set -euo pipefail
# Builds a generic ARM kernel for QEMU virt emulation (NOT Sony DSC-T90 hardware).
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/kernel-qemu"
WORK="$ROOT/build/tmp/kernel-qemu"
KVER="${KVER:-6.6.36}"
mkdir -p "$OUT" "$WORK"
cd "$WORK"
if [ ! -d "linux-$KVER" ]; then
  curl -L -o linux.tar.xz "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-$KVER.tar.xz"
  tar xf linux.tar.xz
fi
cd "linux-$KVER"
make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- vexpress_defconfig >/tmp/qemu-kernel-defconfig.log 2>&1
# ensure virt-friendly options
./scripts/config --enable CONFIG_DEVTMPFS --enable CONFIG_DEVTMPFS_MOUNT --enable CONFIG_TMPFS --enable CONFIG_BLK_DEV_INITRD --enable CONFIG_ARM_AMBA --enable CONFIG_SERIAL_AMBA_PL011 --enable CONFIG_SERIAL_AMBA_PL011_CONSOLE
make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- olddefconfig >/tmp/qemu-kernel-olddefconfig.log 2>&1
make -j"$(nproc)" ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- zImage dtbs >/tmp/qemu-kernel-build.log 2>&1
cp arch/arm/boot/zImage "$OUT/zImage-qemu-arm"
DTB=$(find arch/arm/boot/dts -name 'vexpress-v2p-ca9.dtb' | head -n1 || true)
if [ -n "$DTB" ]; then cp "$DTB" "$OUT/"; fi
file "$OUT/zImage-qemu-arm" | tee "$OUT/build-info.txt" || echo "zImage built" | tee "$OUT/build-info.txt"
echo "Built generic QEMU ARM kernel (not DSC-T90)." >> "$OUT/build-info.txt"
