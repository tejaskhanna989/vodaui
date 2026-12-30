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
for cmd in sh mount mkdir cat echo ls ps sleep uname ip ln cp mv rm grep sed awk dmesg find head tail tee tr wc; do ln -sf /bin/busybox "$SYSROOT/bin/$cmd"; done
for cmd in init switch_root poweroff reboot modprobe insmod lsmod; do ln -sf /bin/busybox "$SYSROOT/sbin/$cmd"; done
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

# include kernel modules needed for QEMU graphics/input (best effort)
KVER=$(basename "$(dirname "$KERNEL")" 2>/dev/null || true)
MODDIR="/usr/lib/modules/$KVER"
if [ -d "$MODDIR/kernel" ]; then
  mkdir -p "$SYSROOT/lib/modules/$KVER"
  # copy modules.dep/bin for modprobe if present
  for f in modules.dep modules.dep.bin modules.alias modules.alias.bin modules.builtin modules.builtin.bin modules.softdep modules.order; do
    [ -f "$MODDIR/$f" ] && cp "$MODDIR/$f" "$SYSROOT/lib/modules/$KVER/" || true
  done
  copy_mod(){
    local name="$1"
    local path
    path=$(grep -m1 "/${name}\.ko" "$MODDIR/modules.dep" 2>/dev/null | awk -F: '{print $1}')
    [ -z "$path" ] && path=$(find "$MODDIR/kernel" -name "${name}.ko*" 2>/dev/null | head -n1 | sed "s|$MODDIR/||")
    [ -z "$path" ] && return 0
    mkdir -p "$SYSROOT/lib/modules/$KVER/$(dirname "$path")"
    cp -n "$MODDIR/$path" "$SYSROOT/lib/modules/$KVER/$path" 2>/dev/null || true
    # copy deps
    for dep in $(grep -m1 "^${path}:" "$MODDIR/modules.dep" 2>/dev/null | cut -d: -f2-); do
      [ -z "$dep" ] && continue
      mkdir -p "$SYSROOT/lib/modules/$KVER/$(dirname "$dep")"
      cp -n "$MODDIR/$dep" "$SYSROOT/lib/modules/$KVER/$dep" 2>/dev/null || true
    done
  }
  for m in virtio-gpu virtio_pci virtio_mmio virtio_ring virtio virtio_input bochs drm drm_kms_helper drm_shmem_helper virtio_dma_buf fb_sys_fops syscopyarea sysfillrect sysimgblt ttm drm_ttm_helper; do
    copy_mod "$m" || true
  done
  # decompress zstd modules if busybox can't handle them
  if command -v zstd >/dev/null 2>&1; then
    find "$SYSROOT/lib/modules/$KVER" -name '*.ko.zst' -exec zstd -d --rm -f {} \; 2>/dev/null || true
  fi
fi
# compile helper binaries if gcc present
if command -v gcc >/dev/null 2>&1; then
  gcc -O2 -Wall -Wextra -std=c11 -march=x86-64 -o "$SYSROOT/usr/bin/vodaui-serviced" "$ROOT/system/vodaui_serviced.c" || true
  gcc -O2 -Wall -Wextra -std=c11 -march=x86-64 -o "$SYSROOT/usr/bin/vodaui-ui-headless" "$ROOT/shell/vodaui-ui-headless.c" -I"$ROOT/shell" || true
  gcc -O2 -Wall -Wextra -std=c11 -march=x86-64 -o "$SYSROOT/usr/bin/vodaui-probe" "$ROOT/system/vodaui_probe.c" || true
  gcc -O2 -Wall -Wextra -std=c11 -march=x86-64 -I"$ROOT/shell" -o "$SYSROOT/usr/bin/vodaui-desktop" "$ROOT/shell/vodaui-desktop.c" || true
fi

# bundle python3 for vodapkg (best effort, slow/heavy)
PYBIN="$(command -v python3 || true)"
if [ "${BUNDLE_PYTHON:-0}" = "1" ] && [ -n "$PYBIN" ]; then
  mkdir -p "$SYSROOT/usr/bin" "$SYSROOT/usr/lib" "$SYSROOT/usr/lib64"
  cp -n "$PYBIN" "$SYSROOT/usr/bin/python3" 2>/dev/null || true
  # copy stdlib
  PYVER=$("$PYBIN" -c 'import sys; print(f"python{sys.version_info.major}.{sys.version_info.minor}")')
  for p in "/usr/lib/$PYVER" "/usr/lib64/$PYVER" "/usr/local/lib/$PYVER"; do
    if [ -d "$p" ]; then mkdir -p "$SYSROOT/usr/lib/$PYVER"; cp -a "$p/." "$SYSROOT/usr/lib/$PYVER/" 2>/dev/null || true; break; fi
  done
  # copy shared libs for python and desktop
  for bin in "$SYSROOT/usr/bin/python3" "$SYSROOT/usr/bin/vodaui-desktop" "$SYSROOT/usr/bin/vodaui-serviced"; do
    [ -x "$bin" ] || continue
    for lib in $(ldd "$bin" 2>/dev/null | awk '{print $3}' | grep '^/'); do
      cp -n "$lib" "$SYSROOT/usr/lib/" 2>/dev/null || true
    done
    LOADER=$(ldd "$bin" 2>/dev/null | awk '/ld-linux/{print $1}' | grep '^/')
    if [ -n "$LOADER" ] && [ -f "$LOADER" ]; then mkdir -p "$SYSROOT$(dirname "$LOADER")"; cp -n "$LOADER" "$SYSROOT$LOADER" 2>/dev/null || true; fi
  done
  # site packages (cryptography/Pillow) best effort
  SITE=$("$PYBIN" -c 'import site,sys; print(next((p for p in site.getsitepackages()+[getattr(site,"getusersitepackages",lambda:"")()] if p and "site-packages" in p and __import__("os").path.isdir(p)), ""))' 2>/dev/null || true)
  if [ -n "$SITE" ] && [ -d "$SITE" ]; then
    mkdir -p "$SYSROOT$SITE"
    for pkg in cryptography PIL pillow cffi pycparser _cffi_backend*.so; do
      cp -a "$SITE"/$pkg "$SYSROOT$SITE/" 2>/dev/null || true
    done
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
  grub-mkrescue -o "$OUT/vodaui-x86_64.iso" "$ISO_DIR" >/tmp/grub-mkrescue.log 2>&1 || { tail -n 60 /tmp/grub-mkrescue.log; echo "iso=failed" >> "$OUT/build-info.txt"; }
  [ -f "$OUT/vodaui-x86_64.iso" ] && echo "iso=$OUT/vodaui-x86_64.iso" >> "$OUT/build-info.txt"
else
  echo "iso=skipped_missing_grub_mkrescue" >> "$OUT/build-info.txt"
fi

# checksums
( cd "$OUT" && sha256sum * > SHA256SUMS 2>/dev/null || true )
echo "ok"
