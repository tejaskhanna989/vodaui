# Stock Firmware Application Launch Feasibility (DSC-T90)

**Commit context:** 2f3918e+ (main). **No physical camera execution/install. No firmware/NAND/bootloader/kernel changes.**

## 1) Evidence table (verified / inferred / unknown)

| Item | Status | Evidence | Notes |
|---|---|---|---|
| Stock OS is Linux 2.6.22.19-alp (CXD4115, ARMv6K) + BusyBox 1.4.2-era userspace + µITRON/SA DSP | Verified | Sony GPL package for DSC-W290/T900/T90 group; kernel .config; repo reports | Not Android, not RTOS-only. |
| Boot style uses initrd + `/linuxrc` (BusyBox) | Verified (source/config) | `CONFIG_BLK_DEV_INITRD=y`, cmdline `root=/dev/ram0 init=/linuxrc rw` | Does not reveal full rootfs layout. |
| Userspace includes BusyBox/procps/dosfstools/e2fsprogs etc (GPL packages) | Verified (GPL listing) | Sony OSS page / EXISTING_OS_REPORT.md | Binary versions/config on camera unknown. |
| CPU ISA for user binaries | Verified | ARM11 MPCore ARMv6K (`CONFIG_CPU_32v6K=y`) | ARMv6K userland target appropriate. |
| Static ARMv6K VodaUI binaries can be cross-compiled and ABI-inspected | Verified (host/CI build) | `build/scripts/build_arm_static_runtime.sh`, `.github/workflows/stock-runtime.yml` | Not proof of camera execution. |
| Actual on-camera libc/dynamic linker (`/lib/ld-*`, uClibc/glibc/etc) | Unknown | No rootfs dump | Reason for static linking. |
| Actual init scripts/startup graph on DSC-T90 | Unknown | No rootfs dump, no boot log from userspace | Kernel source has no rootfs. |
| Writable app directory / safe deploy path on stock firmware | Unknown | No filesystem map/dump | Must not write camera. |
| Stock Sony app/service registration/extension mechanism for third-party code | Unknown | No rootfs/app framework evidence for T90 | Do not assume Kinoma/PMCA app install applies. |
| Display/input/audio userspace APIs on stock firmware (`/dev/fb*`, event nodes, audio devs) | Unknown | No on-device enumeration | No SDL assumption. |
| Syscall compatibility of static glibc ARMv6 binary with Linux 2.6.22.19 | Inferred/needs test | Linux 2.6.22 is old; static glibc may use newer syscalls | Requires binary syscall audit + real kernel test; no camera test. |
| PMCA/SENSER/UPDATER USB boot/install mode for DSC-T90 | Not evidenced | No SENSER/UPDATER PIDs observed; DSC-T90 not in fwtool devices.yml | MSC/PTP only observed. |

## 2) Application-launch feasibility (current)
**Can a verified safe launch path be claimed now? No.**

Verified possible *class* of mechanism (generic embedded Linux): init/linuxrc/BusyBox script or existing service invocation can start a userspace process. But for DSC-T90 stock firmware we do **not** have verified:
- which init files exist and are writable/readable,
- where binaries can be placed without modifying firmware/NAND,
- whether stock firmware exposes any supported extension hook,
- whether process coexistence is safe.

Therefore no safe, verified stock launch mechanism is established.

## 3) Missing evidence required (to resolve safely)
1. Read-only full rootfs/partition inventory from a donor or legally obtained image (directory tree, `/etc/init*`, `/linuxrc`, `/lib`, loader, app binaries).
2. Read-only boot/runtime process list and mount map (`ps`, `mount`, `/proc`) from stock firmware via an evidenced safe channel (none currently).
3. Confirmation of writable non-firmware runtime location (tmpfs/ramdisk) and execution policy.
4. On-device syscall/ABI smoke using a harmless static binary only after explicit authorization.
5. Display/input device node inventory and permissions.

## 4) Stock userspace ABI compatibility report
- Target: ARMv6K EABI, Linux 2.6.22.19-alp kernel family.
- Build strategy: static ARMv6K binaries (`arm-linux-gnueabi-gcc -march=armv6k -marm -static`) to avoid unknown runtime loader/libc.
- Risk: static binary may still issue syscalls not supported/expected by 2.6.22 or rely on unavailable /proc/dev nodes; size larger.
- Validation available now: ELF header/ABI inspection (`file/readelf`), CI build, host IPC/launcher regression tests.
- Not available now: on-device dynamic linker compatibility, actual syscall trace on target kernel.

## 5) Graphics/interface investigation (source-level only)
- Kernel config/source indicates input subsystem (`CONFIG_INPUT`, evdev) and USB gadget stack; Sony display/camera pipeline largely proprietary/RTOS-coupled.
- No verified `/dev/fb0`/DRM/input-event mapping for DSC-T90 userspace app.
- Candidate interfaces to verify later (evidence needed): framebuffer node, input event nodes, ALSA/OSS audio nodes, v4l2 (unlikely on stock camera stack).
- **Do not assume SDL usable on stock firmware.**

## 6) Minimal next implementation milestone (safe)
1. Add automated ELF+syscall-surface inspection for ARM static runtime binaries in CI (objdump/readelf-based, no device).
2. Build a tiny "hello+syscall report" static ARMv6K probe binary (source only) for future authorized on-device test; do not run on camera.
3. Obtain/derive read-only rootfs evidence (from GPL packages / legally available images / donor dump) to map init/launcher paths before any deployment design.
4. Only after (3) gives a verified writable+safe launch hook, design a reversible deployment (RAM/tmpfs only).

## 7) Safety
No physical camera execution/install. No NAND/partition/firmware writes. No bootloader/kernel/RAM boot. No undocumented USB commands.
