#!/bin/sh
set -eu
mkdir -p /run/vodaui /var/log/vodaui /var/lib/vodaui /run/user/0 /dev/input
export XDG_RUNTIME_DIR=/run/user/0
export LD_LIBRARY_PATH=/usr/lib:/lib:/lib64:/usr/lib/x86_64-linux-gnu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PYTHONPATH=/usr/share/vodaui:${PYTHONPATH:-}
echo "VODAUI_USERSPACE_START" >/var/log/vodaui/boot.log

# load graphics/input modules if present
modprobe virtio_gpu 2>/dev/null || true
modprobe bochs 2>/dev/null || true
modprobe virtio_input 2>/dev/null || true
modprobe evdev 2>/dev/null || true
modprobe i8042 2>/dev/null || true
modprobe atkbd 2>/dev/null || true
modprobe psmouse 2>/dev/null || true
sleep 1

if [ -x /usr/bin/vodaui-serviced ]; then
  /usr/bin/vodaui-serviced --socket /run/vodaui/vodaui.sock --data-dir /var/lib/vodaui >/var/log/vodaui/serviced.log 2>&1 &
  echo "VODAUI_SERVICE_STARTED"; echo "VODAUI_SERVICE_STARTED" >> /var/log/vodaui/boot.log
else
  echo "VODAUI_SERVICE_MISSING"; echo "VODAUI_SERVICE_MISSING" >> /var/log/vodaui/boot.log
fi

# graphical session
if [ -x /usr/bin/vodaui-desktop ]; then
  if [ -e /dev/fb0 ]; then
    /usr/bin/vodaui-desktop >/var/log/vodaui/desktop.log 2>&1 &
    echo "VODAUI_DESKTOP_STARTED"; echo "VODAUI_DESKTOP_STARTED" >> /var/log/vodaui/boot.log
  else
    echo "VODAUI_NO_FB0" >> /var/log/vodaui/boot.log
    # fallback: try anyway (desktop will wait/log)
    /usr/bin/vodaui-desktop >/var/log/vodaui/desktop.log 2>&1 &
    echo "VODAUI_DESKTOP_STARTED"; echo "VODAUI_DESKTOP_STARTED" >> /var/log/vodaui/boot.log
  fi
elif [ -x /usr/bin/vodaui-ui-headless ]; then
  /usr/bin/vodaui-ui-headless --socket /run/vodaui/vodaui.sock --once >/var/log/vodaui/ui.txt 2>&1 || true
  echo "VODAUI_UI_HEADLESS_OK"; echo "VODAUI_UI_HEADLESS_OK" >> /var/log/vodaui/boot.log
else
  echo "VODAUI_DESKTOP_MISSING"; echo "VODAUI_DESKTOP_MISSING" >> /var/log/vodaui/boot.log
fi

echo "VODAUI_USERSPACE_OK"
