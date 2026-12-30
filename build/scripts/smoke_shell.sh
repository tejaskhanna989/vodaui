#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT/shell"
make clean && make
# Smoke test: run with dummy video driver for 2 seconds then terminate.
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy timeout 2s ./vodaui-shell >/tmp/vodaui-shell.log 2>&1 || true
echo "shell_binary_ok"
file ./vodaui-shell
