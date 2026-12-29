#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/rootfs"
WORK="$ROOT/build/tmp/rootfs"
ARCH="${ARCH:-armhf}"
BUSYBOX_VERSION="${BUSYBOX_VERSION:-1.36.1}"

mkdir -p "$OUT" "$WORK"
cd "$WORK"

if [ ! -d "busybox-$BUSYBOX_VERSION" ]; then
  curl -L -o busybox.tar.bz2 "https://busybox.net/downloads/busybox-$BUSYBOX_VERSION.tar.bz2"
  tar xf busybox.tar.bz2
fi

cd "busybox-$BUSYBOX_VERSION"
make defconfig >/dev/null
sed -i 's/^# CONFIG_STATIC is not set/CONFIG_STATIC=y/' .config
# Avoid tc module build issues with newer host headers
sed -i 's/^CONFIG_TC=y/# CONFIG_TC is not set/' .config
sed -i 's/^CONFIG_FEATURE_TC_INGRESS=y/# CONFIG_FEATURE_TC_INGRESS is not set/' .config
if [ "$ARCH" = "armhf" ]; then
  export CROSS_COMPILE=arm-linux-gnueabihf-
  make -j"$(nproc)" ARCH=arm CROSS_COMPILE="$CROSS_COMPILE" > /tmp/busybox-build.log 2>&1 || { tail -n 120 /tmp/busybox-build.log; exit 1; }
else
  make -j"$(nproc)" > /tmp/busybox-build.log 2>&1 || { tail -n 120 /tmp/busybox-build.log; exit 1; }
fi
make CONFIG_PREFIX="$WORK/sysroot" install >/tmp/busybox-install.log 2>&1 || { tail -n 120 /tmp/busybox-install.log; exit 1; }

SYSROOT="$WORK/sysroot"
mkdir -p "$SYSROOT"/{proc,sys,dev,run,tmp,var/log/vodaui,etc/init.d,etc/vodaui,usr/share/vodaui/applications,home/user}
cat > "$SYSROOT/etc/inittab" << 'EOF'
::sysinit:/etc/init.d/rcS
::askfirst:-/bin/sh
::ctrlaltdel:/sbin/reboot
::shutdown:/bin/umount -a -r
EOF
cat > "$SYSROOT/etc/init.d/rcS" << 'EOF'
#!/bin/sh
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev 2>/dev/null || mount -t tmpfs devtmpfs /dev
mount -t tmpfs tmpfs /run
mkdir -p /dev/pts /var/log/vodaui /var/lib/vodaui /run/vodaui
mount -t devpts devpts /dev/pts 2>/dev/null || true
echo "VodaUI rootfs booted" > /var/log/vodaui/boot.log
echo "init=ok" >> /var/log/vodaui/boot.log
if [ -x /etc/vodaui/vodaui-start.sh ]; then
  /etc/vodaui/vodaui-start.sh --once || echo "runtime_start=failed" >> /var/log/vodaui/boot.log
fi
echo "GUEST_INIT_OK"
echo "VodaUI boot complete"
if [ -x /usr/bin/vodaui-guest-selftest ]; then
  /usr/bin/vodaui-guest-selftest 2>&1 | tee -a /var/log/vodaui/guest-selftest.log || echo "GUEST_SELFTEST_FAILED"
fi
EOF
mkdir -p "$SYSROOT/etc/vodaui"
cp "$ROOT/init/vodaui-start.sh" "$SYSROOT/etc/vodaui/vodaui-start.sh"
chmod +x "$SYSROOT/etc/vodaui/vodaui-start.sh"
# Package VodaUI Python service source (daemon requires python3 on target)
mkdir -p "$SYSROOT/usr/share/vodaui"
cp -r "$ROOT/system" "$ROOT/apps" "$SYSROOT/usr/share/vodaui/"
# Build and package native ARM C runtime binaries (no Python required in guest)
if [ "$ARCH" = "armhf" ]; then
  CC_BIN="${CROSS_COMPILE:-arm-linux-gnueabihf-}gcc"
  if command -v "$CC_BIN" >/dev/null 2>&1; then
    "$CC_BIN" -O2 -Wall -Wextra -std=c11 -o "$SYSROOT/usr/bin/vodaui-serviced" "$ROOT/system/vodaui_serviced.c"
    "$CC_BIN" -O2 -Wall -Wextra -std=c11 -o "$SYSROOT/usr/bin/vodaui-ipc" "$ROOT/shell/vodaui_ipc_cli.c" -I"$ROOT/shell"
    "$CC_BIN" -O2 -Wall -Wextra -std=c11 -o "$SYSROOT/usr/bin/vodaui-inputd" "$ROOT/input/vodaui_inputd.c"
    "$CC_BIN" -O2 -Wall -Wextra -std=c11 -o "$SYSROOT/usr/bin/vodaui-shell-smoke" "$ROOT/shell/vodaui_shell_smoke.c" -I"$ROOT/shell"
    chmod +x "$SYSROOT/usr/bin/vodaui-serviced" "$SYSROOT/usr/bin/vodaui-ipc" "$SYSROOT/usr/bin/vodaui-inputd" "$SYSROOT/usr/bin/vodaui-shell-smoke"
    echo "arm_runtime_binaries=built"
  else
    echo "arm_runtime_binaries=skipped (missing $CC_BIN)"
  fi
fi
# Prebuilt simulated evdev event for 32-bit ARM (struct input_event: 4+4+2+2+4 = 16 bytes)
# EV_KEY=1, KEY_PLAYBACK=164, value=1
python3 - <<'PY2' > "$SYSROOT/usr/share/vodaui/evdev_playback.bin"
import struct, sys
sys.stdout.buffer.write(struct.pack("<IIHHi", 0, 0, 1, 164, 1))
PY2
cp "$ROOT/init/vodaui-guest-selftest.sh" "$SYSROOT/usr/bin/vodaui-guest-selftest"
chmod +x "$SYSROOT/usr/bin/vodaui-guest-selftest"
chmod +x "$SYSROOT/etc/init.d/rcS"
cat > "$SYSROOT/etc/vodaui/os-release" << EOF
NAME=VodaUI
VERSION=0.1.0-alpha
ID=vodaui
TARGET=sony-dsc-t90
EOF
( cd "$SYSROOT" && find . | cpio -H newc -o 2>/dev/null | gzip -9 > "$OUT/vodaui-rootfs-$ARCH.cpio.gz" )
cp /tmp/busybox-build.log "$OUT/busybox-build.log" || true
echo "$OUT/vodaui-rootfs-$ARCH.cpio.gz"
