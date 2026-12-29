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
mkdir -p "$SYSROOT"/{proc,sys,dev,run,tmp,var/log/voneui,etc/init.d,etc/voneui,usr/share/voneui/applications,home/user}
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
mkdir -p /dev/pts /var/log/voneui /var/lib/voneui /run/voneui
mount -t devpts devpts /dev/pts 2>/dev/null || true
echo "VoneUI rootfs booted" > /var/log/voneui/boot.log
echo "init=ok" >> /var/log/voneui/boot.log
if [ -x /etc/voneui/voneui-start.sh ]; then
  /etc/voneui/voneui-start.sh --once || echo "runtime_start=failed" >> /var/log/voneui/boot.log
fi
echo "VoneUI boot complete"
EOF
mkdir -p "$SYSROOT/etc/voneui"
cp "$ROOT/init/voneui-start.sh" "$SYSROOT/etc/voneui/voneui-start.sh"
chmod +x "$SYSROOT/etc/voneui/voneui-start.sh"
# Package VoneUI Python service source (daemon requires python3 on target)
mkdir -p "$SYSROOT/usr/share/voneui"
cp -r "$ROOT/system" "$ROOT/apps" "$SYSROOT/usr/share/voneui/"
# Package C binaries when available and matching target arch
# (host-built binaries are not copied into armhf rootfs)
chmod +x "$SYSROOT/etc/init.d/rcS"
cat > "$SYSROOT/etc/voneui/os-release" << EOF
NAME=VoneUI
VERSION=0.1.0-alpha
ID=voneui
TARGET=sony-dsc-t90
EOF
( cd "$SYSROOT" && find . | cpio -H newc -o 2>/dev/null | gzip -9 > "$OUT/voneui-rootfs-$ARCH.cpio.gz" )
cp /tmp/busybox-build.log "$OUT/busybox-build.log" || true
echo "$OUT/voneui-rootfs-$ARCH.cpio.gz"
