# Shortest Verified Path to VodaUI on DSC-T90 Stock Firmware

**Goal:** run VodaUI as an application inside original Sony DSC-T90 stock firmware (no firmware/bootloader/kernel replacement, no NAND/partition writes).

## Verified launch architecture (current, evidence-based)
1. **Target (verified):** Sony DSC-T90 / W290 family, CXD4115 ARM11 MPCore ARMv6K, stock Linux 2.6.22.19-alp + BusyBox 1.4.2-era userspace, initrd `init=/linuxrc` (source/config evidence).
2. **Runtime (implemented, testable):** static ARMv6K native components — `vodaui-serviced` (Unix JSON IPC), `vodaui-ipc`, `vodaui-shell-smoke`, `vodaui-inputd`, `vodaui-launcher` — built by `build/scripts/build_arm_static_runtime.sh`; ELF ABI checked by `build/scripts/check_static_elf_arm.py`; bundled by `build/scripts/make_stock_launch_bundle.sh`.
3. **Communication (host/QEMU proven):** shell-action smoke ↔ native serviced over Unix socket; evdev input mapped to daemon actions. (No camera execution.)
4. **Deploy/launch (not verified):** requires a real stock launch hook + writable runtime path on camera. No hook evidenced.

## All remaining blockers
- No actual DSC-T90 rootfs image (`/linuxrc`, init scripts, app binaries, `/lib` linker/libc) recovered.
- No verified stock app-launch/extension hook or writable deployment path.
- No verified on-device display/input/audio device nodes/APIs for stock userspace.
- No verified syscall compatibility of static binaries on camera kernel/userspace.
- No safe demonstrated channel to place/start a binary on stock firmware.

## Implemented (independently testable, no camera)
- Static ARMv6K runtime build + ABI inspection + stock launch bundle builder + manifest.
- CI workflow for cross-build/inspection (`.github/workflows/stock-runtime.yml`).
- Host/QEMU runtime tests (IPC/evdev/shell-action smoke/native serviced).
- Evidence reports: stock access matrix, rootfs/startup evidence, compatibility/feasibility.

## One concrete next milestone (toward seeing VodaUI on T90 screen)
**Milestone: obtain/read-only-extract the actual DSC-T90/W290-family rootfs (or equivalent NAND partition image) and identify a real `/linuxrc`/init hook + writable tmpfs path.**
Deliverable: a verified startup graph and a single reversible launch command/path (no camera writes) proven by rootfs evidence. Only after that: authorized on-device harmless probe (not firmware modification).
