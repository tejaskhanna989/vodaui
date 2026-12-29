#!/usr/bin/env bash
set -euo pipefail
# Best-effort build attempt of Sony GPL kernel reference for DSC-W290/T90 group.
# This is NOT a bootable DSC-T90 VodaUI kernel claim.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/kernel-sony"
WORK="$ROOT/build/tmp/kernel-sony"
mkdir -p "$OUT" "$WORK"
cd "$WORK"
SONY_URL="https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz"
if [ ! -f sony-kernel.tar.gz ]; then
  curl -L -o sony-kernel.tar.gz "$SONY_URL"
fi
rm -rf linux && mkdir -p linux
tar xf sony-kernel.tar.gz -C linux --strip-components=1 || tar xf sony-kernel.tar.gz -C linux
cd linux
# Sony source expects old toolchain; attempt with modern arm cross gcc and report result.
export ARCH=arm
export CROSS_COMPILE=arm-linux-gnueabi-
if [ -f arch/arm/configs/cxd4115_defconfig ]; then
  make cxd4115_defconfig > "$OUT/defconfig.log" 2>&1 || true
elif [ -f .config ]; then
  true
fi
# Non-interactive oldconfig may fail on modern hosts; capture logs.
(yes "" | make oldconfig > "$OUT/oldconfig.log" 2>&1) || true
# Build attempt (expected to be challenging on modern host toolchains).
if make -j"$(nproc)" zImage > "$OUT/build.log" 2>&1; then
  cp arch/arm/boot/zImage "$OUT/zImage-sony-cxd4115" || true
  echo "status=success" > "$OUT/status.txt"
else
  echo "status=failed_or_blocked" > "$OUT/status.txt"
  echo "See build.log for details. Common blockers: old 2.6.22 kernel vs modern GCC/binutils/host headers." >> "$OUT/status.txt"
fi
tail -n 60 "$OUT/build.log" > "$OUT/build-tail.log" || true
