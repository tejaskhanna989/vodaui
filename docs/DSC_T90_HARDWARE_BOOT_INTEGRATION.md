# DSC-T90 Hardware Boot-Path Integration (Source/Evidence-Based)

**Status:** research + source-level integration only. **No physical camera writes/flashing/bootloader/partition changes.** No generic ARM QEMU artifact is DSC-T90 compatible.

## Verified facts (from Sony GPL source + local evidence)

| Fact | Value | Evidence |
|---|---|---|
| Target model group | DSC-W290, DSC-T900, DSC-T90, DSC-W270, DSC-W275, DSC-H20, DSC-HX1 | Sony GPL distribution page / tarball |
| Kernel base | Linux 2.6.22.19-alp | `evidence/sony_gpl_dsc_w290_kernel_config` |
| SoC | CXD4115 (`CONFIG_ARCH_CXD4115=y`, `CONFIG_ARCH_CXD4115BASED=y`) | Sony `.config`, `arch/arm/mach-cxd4115/*` |
| CPU | ARMv6K ARM11 MPCore (2-core config), `CONFIG_CPU_32v6K=y` | Sony `.config`, platform headers |
| CPU clock (config) | 132 MHz (`CONFIG_CXD4115_CPUCLK=132000000`) | Sony `.config` |
| Physical RAM offset | `0x10600000` (`CONFIG_CXD4115_PHYS_OFFSET`) | Sony `.config`, `Makefile.boot` |
| Kernel zreladdr | `PHYS_OFFSET + 0x8000 = 0x10608000` | `arch/arm/mach-cxd4115/Makefile.boot` |
| Boot params | `PHYS_OFFSET + 0x100 = 0x10600100` | `Makefile.boot` |
| Initrd phys (make boot) | `PHYS_OFFSET + 0x800000 = 0x10E00000` (build default) | `Makefile.boot` |
| Observed boot cmdline | `console=ttyAM0,115200n8 ip=on mem=122M memmap=0x605A000@0x11FA6000 initrd=0x1082E000,0x004ff000 root=/dev/ram0 init=/linuxrc rw` | Sony `.config` |
| BootRAM/SMP/GIC | BootRAM `0xfff00000` (32K), MPCore SCU/GIC `0xfff0d000` | `include/asm-arm/arch-cxd4115/platform.h`, `bootram.h` |
| USB observed (stock) | `054c:0340` MSC, `054c:0343` PTP, serial `D47A602295A7` | `docs/USB_MTP_FINDINGS.md`, evidence |
| Stock OS | Sony original Linux 2.6.22.19-alp + µITRON RTOS + SA DSP (not VodaUI) | Sony GPL + reports |

## Boot-chain findings (verified vs unknown)

### Verified
- Sony kernel source contains CXD4115 machine support (`mach-cxd4115`, `mach-cxd41xx`), GPIO/PM/timer/IRQ/platform init, USB MCD/gadget core.
- Boot image format expected by this kernel build is ARM Linux `zImage` with ATAGS params; initrd is supported (`CONFIG_BLK_DEV_INITRD=y`).
- Boot memory layout is constrained: Linux sees `mem=122M` with reserved `memmap=0x605A000@0x11FA6000` (RTOS/DSP/reserved region).

### Unknown / not verified
- Actual DSC-T90 bootloader stage(s), signature/checksum enforcement, NAND partition table/layout, safe load addresses on device.
- Whether stock bootloader can load external/custom kernel/initrd without NAND writes.
- LCD panel/touch controller/audio codec/battery/flash part numbers and working driver bindings on T90.
- Camera/sensor/BIONZ userspace/RTOS dependencies required for camera features.
- Any safe physical boot entry method (no UART/JTAG exposed via observed USB modes).

## Technically valid route candidates (no physical attempt)
1. **Stock-bootloader-compatible packaged kernel+initrd** (only if bootloader format/signature/partition constraints are fully known) — **currently blocked** (unknown).
2. **External/temporary RAM boot via verified debug/service interface** — **currently blocked** (no verified interface exposed; do not probe destructively).
3. **Generic QEMU boot** — **works for VodaUI runtime validation only**, not DSC-T90 compatible.

No candidate is authorized/executed on physical camera.

## Missing for a bootable DSC-T90 kernel (source-level)
- Confirmed DSC-T90 board/device tree-equivalent bindings (2.6.22 uses board/platform code, not DT): panel/touch/buttons/storage/power/camera specifics not evidenced.
- Modern-toolchain build compatibility for 2.6.22.19-alp (host gcc/binutils) — build currently fails/blocked.
- Verified boot image packaging matching Sony bootloader expectations (header/container/signature/partition).
- Driver support/verification for display/input/storage/camera/power on real hardware.

## VodaUI runtime integration direction
- Keep VodaUI ARM userspace/rootfs portable (BusyBox + native `vodaui-serviced`/`vodaui-ipc`/`vodaui-inputd`).
- Camera-target bundle must include: kernel artifact (when buildable), rootfs cpio/initrd, boot metadata (cmdline/phys offsets/source refs), checksum manifest; clearly labeled `dsc-t90` target.
- Generic QEMU artifacts remain under `artifacts/qemu`/`kernel-qemu`/`rootfs` names.

## Recovery requirements before any physical boot attempt
A first physical boot attempt is **not authorized** now. Before any future attempt (and only after explicit `"flash it to the Camera"` for flashing/writes, or explicit user authorization for non-write boot tests):

Required evidence:
- Full, verified backup of original firmware/NAND/boot partitions (at least two independent validated dumps with checksums).
- Confirmed bootloader behavior and image format/signature requirements.
- Confirmed non-destructive recovery path (known-good original image restore procedure tested on donor/equivalent).
- Confirmed power stability (known-good external power/battery) and no-risk transport.
- Verified serial/debug access or equivalent observable failure channel.
- Documented exact command sequence, rollback steps, and stop conditions.

Recovery strategy (conceptual):
- Preserve original firmware image and partition map offline.
- Use donor hardware for destructive experiments first.
- Never overwrite bootloader/partitions on the only device.
- Prefer RAM-only/load-only path if proven; otherwise do not proceed.

## Safety
- No firmware flashing, no partition writes/erases/formatting, no bootloader modification, no USB mode switching, no undocumented boot commands.
- All work remains source/CI/emulation only.
