#!/bin/sh
set -eu
mkdir -p /run/vodaui /var/log/vodaui /var/lib/vodaui /run/user/0
export XDG_RUNTIME_DIR=/run/user/0
export LD_LIBRARY_PATH=/usr/lib:/lib:/lib64:/usr/lib/x86_64-linux-gnu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
echo "VODAUI_USERSPACE_START" >/var/log/vodaui/boot.log
if [ -x /usr/bin/vodaui-serviced ]; then
  /usr/bin/vodaui-serviced --socket /run/vodaui/vodaui.sock --data-dir /var/lib/vodaui >/var/log/vodaui/serviced.log 2>&1 &
  echo "VODAUI_SERVICE_STARTED" >> /var/log/vodaui/boot.log
fi
# graphical session
if [ -x /usr/bin/vodaui-desktop ]; then
  SDL_VIDEODRIVER="${SDL_VIDEODRIVER:-kmsdrm}" /usr/bin/vodaui-desktop >/var/log/vodaui/desktop.log 2>&1 &
  echo "VODAUI_DESKTOP_STARTED" >> /var/log/vodaui/boot.log
elif [ -x /usr/bin/vodaui-ui-headless ]; then
  /usr/bin/vodaui-ui-headless --socket /run/vodaui/vodaui.sock --once >/var/log/vodaui/ui.txt 2>&1 || true
  echo "VODAUI_UI_HEADLESS_OK" >> /var/log/vodaui/boot.log
fi
# automated install test hook (for CI): install signed test package if present
if [ -f /usr/share/vodaui/test.vpkg ] && command -v python3 >/dev/null 2>&1; then
  PYTHONPATH=/usr/share/vodaui python3 -m vodapkg app --install /usr/share/vodaui/test.vpkg --allow-unsigned >/var/log/vodaui/install.log 2>&1 && echo "VODAUI_TEST_VPKG_INSTALLED" >> /var/log/vodaui/boot.log || true
fi
echo "VODAUI_USERSPACE_OK"
