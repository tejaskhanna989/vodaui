# Stock Firmware Application Launch Path (DSC-T90) — Evidence-Backed

**Scope:** legitimate way to launch VodaUI as an application *inside original stock firmware* (no firmware/bootloader/kernel replacement, no NAND/partition writes, no on-device execution).  
**Status:** NO VERIFIED LAUNCH PATH. Evidence-backed candidate only.

## A. Verified evidence (source-checked)

| ID | Evidence | Source (local) | Confidence |
|---|---|---|---|
| E1 | Model family DSC-W290/T900/T90/W270/W275/H20/HX1 shares Sony GPL Linux kernel package | `evidence/sources/oss_w290.html`; `evidence/sony_gpl/dsc_w290_linux_kernel.tar.gz` | High |
| E2 | Kernel: Linux 2.6.22.19-alp, ARM (`armv6k`/CXD4115 target), initrd+ramfs, `root=/dev/ram0 init=/linuxrc rw` | `evidence/sony_gpl_dsc_w290_kernel_config` (`CONFIG_CMDLINE`, `CONFIG_BLK_DEV_INITRD=y`, `CONFIG_BLK_DEV_RAM=y`) | High (source config) |
| E3 | Userspace binary format: ELF supported (`CONFIG_BINFMT_ELF=y`); no binfmt_misc/AOUT | `evidence/sony_gpl_dsc_w290_kernel_config` | High |
| E4 | Filesystems in kernel config: `TMPFS=y`, `CRAMFS=y`, `VFAT/MSDOS=y`; no MTD/JFFS2/UBIFS enabled in this config | `evidence/sony_gpl_dsc_w290_kernel_config` | High (config) |
| E5 | GPL userspace packages listed for model group: BusyBox 1.4.2, procps 3.2.7, dosfstools 2.11, e2fsprogs 1.40.4, etc. (source packages only) | `evidence/sources/oss_w290.html` | High (listing) |
| E6 | No telnetd/sshd/dropbear/ftpd/USB CDC-ACM/RNDIS/ethernet evidence in GPL kernel; serial console `ttyAM0` | `evidence/sony_gpl/dsc_w290_kernel_config`; `docs/STOCK_FIRMWARE_ACCESS.md` | Medium-High (absence in inspected source) |
| E7 | Observed camera USB exposure: MSC only (`054c:0340` SD present, `054c:0341` internal memory) exposing VFAT user storage; PTP `054c:0343` previously observed. No exec/debug interface | `docs/DSC_T90_MASS_STORAGE_INSPECTION.md`; local read-only lsusb observations | High (observed) |
| E8 | VodaUI candidate runtime exists as static ARMv6K ELF binaries (`vodaui-serviced`, `vodaui-launcher`, `vodaui-ipc`, `vodaui-shell-smoke`, `vodaui-inputd`) with CI ABI checks and launcher smoke tests | `build/scripts/build_arm_static_runtime.sh`, `build/scripts/check_static_elf_arm.py`, `tests/test_launcher_smoke.py`, CI | High (build/test) — **not camera execution proof** |
| E9 | No actual DSC-T90/W290 rootfs image/init scripts/app binaries recovered in repo/local evidence | `docs/DSC_T90_ROOTFS_STARTUP_EVIDENCE.md`, `evidence/` inventory | High |

## B. Candidate launch mechanism (NOT VERIFIED)

**Candidate (only plausible class supported by E2/E4/E5/E8):** stock boot loads initrd/ramfs and executes `/linuxrc` (BusyBox). A real hook would be a line/script invoked by `/linuxrc` or an init script that can start an external ELF binary from a writable runtime location (tmpfs/ramdisk) or from an existing mounted media path, after copying into tmpfs.

Required for this to be real (all missing):
- Actual `/linuxrc` and init script contents (to identify hook point and boot order).
- A writable, executable path on stock runtime (tmpfs is configured in kernel, but actual mount/permissions unknown).
- Stock userspace ABI details (loader/libc not needed for static ELF, but syscall/device-node compatibility unknown).
- A legitimate delivery channel that places the binary into that writable path without firmware/NAND writes (none evidenced; MSC user volume is not a proven exec hook).

**Confidence:** Low (mechanism class only). **No verified launch hook.**

## C. What is ruled out / not evidenced

| Path | Status | Confidence |
|---|---|---|
| PMCA-RE serviceshell / Senser mode for DSC-T90 | Not verified, not evidenced; no commands attempted | High |
| USB MSC/PTP as exec/shell channel | No evidence; storage/object protocols only | High |
| CDC/ACM/RNDIS/USB network shell | No source/device evidence | High |
| Telnet/SSH/dropbear on stock firmware | No source evidence | Medium-High |
| Memory-card autorun/update payload execution | No evidence in inspected media/GPL; risky | Medium |
| Firmware/bootloader/NAND modification | Forbidden / not used | N/A |

## D. Exact missing artifact (blocking)

**Missing artifact:** an actual DSC-T90 or confirmed-compatible DSC-W290/T900-family **rootfs/initramfs image** (or read-only dump) containing at minimum:
- `/linuxrc` (or actual init entry)
- startup scripts (`/etc/*`, rc scripts, service launchers)
- app binaries and framework scripts
- `/lib` (dynamic loader/libc) and BusyBox applet/config

Without this artifact, the startup/app-launch graph and any safe hook cannot be verified.

## E. Smallest legitimate way to obtain missing artifact

1. **Search local/legal archives first** (already done): no rootfs/firmware image found in repo or `/home/tejas`.
2. **Use Sony-published GPL userland source packages** (already identified for W290/T900/T90 group: BusyBox 1.4.2, procps, dosfstools, e2fsprogs, hostname, netbase, diffutils, lrzsz) to reconstruct *possible* userspace components only — useful context, **not proof of camera rootfs**.
3. **Smallest legitimate evidence source (preferred):** obtain a read-only copy of an official Sony DSC-W290/W270/T900/T90 family firmware updater package from Sony/local legal archive, then inspect it offline (unpack/strings/binwalk/cramfs/yaffs/jffs2 as applicable) to extract only initramfs/rootfs metadata/files. No camera interaction.
4. **If no firmware package available:** authorized donor-board NAND/rootfs dump (service/lab context), read-only, not from the owned camera and not involving writes to owned camera.

**Not permitted:** camera USB extraction, undocumented commands, NAND reads via unproven service mode, or modifying camera.

## F. Concrete next step (one step)

Obtain one legally sourced DSC-W290/T900/T90-family firmware updater package (exact family match) and perform offline extraction to confirm presence/absence of `/linuxrc` + init scripts; record provenance/hash in `docs/` and extend the evidence-check script with the extracted file inventory. If absent, escalate to donor read-only rootfs dump.

## G. VodaUI candidate runtime mapping (compatibility, not proof)

- **Format/ISA:** ARMv6K static ELF — matches E2/E3/E8. Confidence: Medium.
- **Smallest reversible probe (implemented):** `vodaui-probe` (static ARMv6K ELF candidate) prints deterministic markers (`VODAUI_PROBE_OK`, uid/pid/uname, `VODAUI_PROBE_DONE`) and exits 0; intended first proof payload once a verified hook exists. Confidence: High for binary/test behavior, None for camera execution.
- **Launch command (candidate):** `vodaui-launcher --base <bundle-dir> --socket /tmp/vodaui.sock --data-dir /tmp/vodaui-data --check` (no-start validation) or `--smoke` (starts serviced + IPC smoke). Confidence: High for binary interface, Low for on-device suitability.
- **Expected temp paths (candidate):** `/tmp/vodaui.sock`, `/tmp/vodaui-data` (uses tmpfs expectation from E4; not verified on stock mount layout). Confidence: Low.
- **Display/input:** no verified stock interface; VodaUI has evdev/inputd and SDL2 shell but SDL2 is not proven on stock firmware. Confidence: Low/None for stock.

## H. Safety
No camera USB commands. No service mode. No camera file access. No writes/flashing/firmware replacement/bootloader changes. No on-device execution.
