#!/bin/sh
set -eu
mkdir -p /run/vodaui /var/log/vodaui /var/lib/vodaui
echo "VODAUI_USERSPACE_START" >/var/log/vodaui/boot.log
if [ -x /usr/bin/vodaui-serviced ]; then
  /usr/bin/vodaui-serviced --socket /run/vodaui/vodaui.sock --data-dir /var/lib/vodaui >/var/log/vodaui/serviced.log 2>&1 &
  echo "VODAUI_SERVICE_STARTED" >> /var/log/vodaui/boot.log
fi
if [ -x /usr/bin/vodaui-ui-headless ]; then
  /usr/bin/vodaui-ui-headless --socket /run/vodaui/vodaui.sock --once >/var/log/vodaui/ui.txt 2>&1 || true
  if grep -q "VODAUI UI" /var/log/vodaui/ui.txt 2>/dev/null; then
    echo "VODAUI_UI_OK" >> /var/log/vodaui/boot.log
  fi
fi
echo "VODAUI_USERSPACE_OK"
