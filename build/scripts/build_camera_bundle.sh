#!/usr/bin/env bash
set -euo pipefail
# Assemble DSC-T90 camera-target bundle metadata + rootfs copy.
# DOES NOT create a bootable/flashing image and DOES NOT touch any camera.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/artifacts/camera-dsc-t90"
ROOTFS="$ROOT/artifacts/rootfs/vodaui-rootfs-armhf.cpio.gz"
MANIFEST="$ROOT/kernel/camera/dsc-t90/boot-manifest.toml"
mkdir -p "$OUT"

cp "$MANIFEST" "$OUT/boot-manifest.toml"
if [ -f "$ROOTFS" ]; then
  cp "$ROOTFS" "$OUT/vodaui-rootfs-armhf.cpio.gz"
fi

cat > "$OUT/README.txt" <<'TXT'
VodaUI DSC-T90 camera-target bundle (NON-BOOTABLE / NO-FLASH)
- Contains source-derived boot manifest and generic ARM VodaUI rootfs copy.
- NOT a DSC-T90 compatible boot image.
- NOT for flashing/writing to camera. Physical camera must remain untouched.
- Real boot requires verified bootloader format/signature/partition map and explicit authorization.
TXT

cat > "$OUT/build-info.json" <<JSON
{
  "target": "sony-dsc-t90",
  "status": "reference-only-not-bootable",
  "generic_qemu_compatible": false,
  "contains_bootable_camera_image": false,
  "contains_flash_payload": false,
  "rootfs_included": $( [ -f "$OUT/vodaui-rootfs-armhf.cpio.gz" ] && echo true || echo false ),
  "source_manifest": "kernel/camera/dsc-t90/boot-manifest.toml"
}
JSON

(cd "$OUT" && sha256sum * > SHA256SUMS || true)
python3 "$ROOT/build/scripts/validate_camera_bundle.py" --manifest kernel/camera/dsc-t90/boot-manifest.toml ${ROOTFS:+--initrd "$ROOTFS"} || true
echo "camera bundle written to $OUT"
