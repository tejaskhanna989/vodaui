#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/os-x86_64"
WORK="$ROOT/build/tmp/os-x86_64"
mkdir -p "$OUT" "$WORK"

KERNEL="${KERNEL:-}"
if [ -z "$KERNEL" ]; then
  KERNEL="$(ls /boot/vmlinuz-* 2>/dev/null | sort -V | tail -n1 || true)"
fi
if [ -z "$KERNEL" ] || [ ! -f "$KERNEL" ]; then
  echo "missing kernel (set KERNEL=/path/to/vmlinuz)" >&2
  exit 2
fi
if ! cp "$KERNEL" "$OUT/vmlinuz" 2>/dev/null; then sudo cp "$KERNEL" "$OUT/vmlinuz"; sudo chown "$(id -u):$(id -g)" "$OUT/vmlinuz"; fi
echo "kernel=$KERNEL" > "$OUT/build-info.txt"

# busybox initramfs
BUSYBOX="${BUSYBOX:-}"
if [ -z "$BUSYBOX" ]; then
  for c in /usr/bin/busybox-static /bin/busybox /usr/bin/busybox busybox; do
    if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then BUSYBOX="$c"; break; fi
  done
fi
if [ -z "$BUSYBOX" ]; then echo "missing busybox" >&2; exit 2; fi

SYSROOT="$WORK/initramfs"
rm -rf "$SYSROOT"
mkdir -p "$SYSROOT"/{bin,sbin,etc,proc,sys,dev,run,tmp,usr/bin,usr/sbin,var/log/vodaui,var/lib/vodaui,etc/vodaui}
cp "$BUSYBOX" "$SYSROOT/bin/busybox"
chmod +x "$SYSROOT/bin/busybox"
for cmd in sh mount mkdir cat echo ls ps sleep uname ip ln cp mv rm grep sed awk; do ln -sf /bin/busybox "$SYSROOT/bin/$cmd"; done
for cmd in init switch_root poweroff reboot; do ln -sf /bin/busybox "$SYSROOT/sbin/$cmd"; done
cp "$ROOT/build/os/initramfs-init" "$SYSROOT/init"
chmod +x "$SYSROOT/init"
cp "$ROOT/build/os/start.sh" "$SYSROOT/etc/vodaui/start.sh"
chmod +x "$SYSROOT/etc/vodaui/start.sh"
cat > "$SYSROOT/etc/os-release" <<EOF
NAME=VodaUI
ID=vodaui
VERSION=0.1.0
ARCH=x86_64
EOF

# include vodaui python runtime
mkdir -p "$SYSROOT/usr/share/vodaui"
cp -r "$ROOT/vodapkg" "$ROOT/system" "$ROOT/apps" "$ROOT/shell" "$SYSROOT/usr/share/vodaui/"
# compile helper binaries if gcc present
if command -v gcc >/dev/null 2>&1; then
  gcc -O2 -Wall -Wextra -std=c11 -march=x86-64 -o "$SYSROOT/usr/bin/vodaui-serviced" "$ROOT/system/vodaui_serviced.c" || true
  gcc -O2 -Wall -Wextra -std=c11 -march=x86-64 -o "$SYSROOT/usr/bin/vodaui-ui-headless" "$ROOT/shell/vodaui-ui-headless.c" -I"$ROOT/shell" || true
  gcc -O2 -Wall -Wextra -std=c11 -march=x86-64 -o "$SYSROOT/usr/bin/vodaui-probe" "$ROOT/system/vodaui_probe.c" || true
  if pkg-config --exists sdl2 2>/dev/null; then
    gcc -O2 -Wall -Wextra -std=c11 -march=x86-64 $(pkg-config --cflags sdl2) -o "$SYSROOT/usr/bin/vodaui-desktop" "$ROOT/shell/vodaui-desktop.c" $(pkg-config --libs sdl2) -lm || true
    mkdir -p "$SYSROOT/usr/lib" "$SYSROOT/lib64" "$SYSROOT/lib/x86_64-linux-gnu"
    # copy SDL2 and basic runtime libs (best effort)
    for lib in $(ldd "$SYSROOT/usr/bin/vodaui-desktop" 2>/dev/null | awk '{print $3}' | grep '^/'); do
      cp -n "$lib" "$SYSROOT/usr/lib/" 2>/dev/null || true
    done
    # copy dynamic loader if needed
    LOADER=$(ldd "$SYSROOT/usr/bin/vodaui-desktop" 2>/dev/null | awk '/ld-linux/{print $1}' | grep '^/')
    if [ -n "$LOADER" ] && [ -f "$LOADER" ]; then mkdir -p "$SYSROOT$(dirname "$LOADER")"; cp -n "$LOADER" "$SYSROOT$LOADER" 2>/dev/null || true; fi
  fi
fi

( cd "$SYSROOT" && find . | cpio -H newc -o 2>/dev/null | gzip -9 > "$OUT/initramfs.cpio.gz" )

# ISO (UEFI)
ISO_DIR="$WORK/iso"
rm -rf "$ISO_DIR"
mkdir -p "$ISO_DIR/boot/grub" "$ISO_DIR/EFI/BOOT"
cp "$OUT/vmlinuz" "$ISO_DIR/boot/vmlinuz"
cp "$OUT/initramfs.cpio.gz" "$ISO_DIR/boot/initramfs.cpio.gz"
cat > "$ISO_DIR/boot/grub/grub.cfg" <<'CFG'
set timeout=0
set default=0
menuentry "VodaUI" {
  linux /boot/vmlinuz console=ttyS0 quiet
  initrd /boot/initramfs.cpio.gz
}
CFG
# build ISO if grub-mkrescue available
if command -v grub-mkrescue >/dev/null 2>&1; then
  grub-mkrescue -o "$OUT/vodaui-x86_64.iso" "$ISO_DIR" >/tmp/grub-mkrescue.log 2>&1 || { tail -n 60 /tmp/grub-mkrescue.log; exit 1; }
  echo "iso=$OUT/vodaui-x86_64.iso" >> "$OUT/build-info.txt"
else
  echo "iso=skipped_missing_grub_mkrescue" >> "$OUT/build-info.txt"
fi

# checksums
( cd "$OUT" && sha256sum * > SHA256SUMS 2>/dev/null || true )
echo "ok"
