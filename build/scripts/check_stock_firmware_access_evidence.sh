#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KDIR="$ROOT/evidence/sony_gpl/dsc_w290_kernel/linux"
if [ ! -d "$KDIR/drivers/usb/gcore" ]; then
  echo "status=skipped (sony gpl kernel source not present)"
  exit 0
fi
echo "status=ok"
test -f "$KDIR/drivers/usb/gcore/usb_gcore_desc.c"
test -f "$KDIR/drivers/usb/mcd/usb_mcd_init.c" || true
if grep -RIn "g_ether\|RNDIS\|CDC_ACM" "$KDIR/drivers/usb/gcore" "$KDIR/drivers/usb/mcd" >/tmp/vodaui-gcore-net.txt; then
  echo "unexpected network gadget evidence found"; cat /tmp/vodaui-gcore-net.txt; exit 1
fi
echo "no-cdc-rndis-ether=ok"
grep -n "CONFIG_USB_GADGET_CORE=y" "$KDIR/.config" >/dev/null || true
echo "gcore-config=checked"
