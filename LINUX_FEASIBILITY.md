# Sony Cyber-shot DSC-T90 — Linux Feasibility Assessment

**Investigation date:** 2026-12-29  
**Mode:** READ-ONLY investigation; no changes made to the device.  
**Verdict:** **Linux already runs on this camera** (Sony's embedded Linux 2.6.22.19-alp on CXD4115), so "porting Linux" is really about **gaining controlled boot and driver access to build a custom Linux environment**. A headless/custom initrd Linux on the existing vendor kernel is **plausible on donor hardware** once boot and serial console are solved; a mainline/modern Linux port with working LCD, touch, camera ISP, and power management is **very difficult to infeasible** without Sony-internal documentation or extensive reverse engineering.

---

## 1. What already works (verified foundation)

| Capability | Status | Evidence |
|---|---|---|
| Linux kernel source for this exact model group | **Available** (GPL) | `https://oss.sony.net/Products/Linux/DI/DSC-W290.html` explicitly lists DSC-T90; `linux-kernel.tar.gz` = Linux 2.6.22.19-alp, `CONFIG_ARCH_CXD4115=y` |
| ARM11 MPCore architecture support in that kernel | **Present** | `arch/arm/mach-cxd4115/`, `include/asm-arm/arch-cxd4115/`, `CONFIG_CPU_V6=y`, `CONFIG_CPU_32v6K=y` |
| Serial console in kernel | **Compiled in** (`ttyAM0,115200n8`) but `CONSOLE_SILENT` and not exposed over USB | Sony `.config` |
| initrd / BusyBox userland sources | **Available** | Sony GPL src.rpm: BusyBox 1.4.2, procps 3.2.7, dosfstools, e2fsprogs; `root=/dev/ram0 init=/linuxrc` |
| USB gadget (PTP + Mass Storage) | **Present and working on this unit** | `drivers/usb/mcd` + `drivers/usb/gcore`; live `054c:0343` / `054c:0340` |
| Basic filesystems | **Present** | CRAMFS (+Sony LZ77), ext2, VFAT, RAM disk, loop |
| GPIO, input, RTC lib, PM suspend | **Present in kernel** | `cxd4115_gpio.c`, `CONFIG_INPUT_EVDEV=y`, `CONFIG_RTC_LIB=y`, `pm.c`, `sleep.S` |

---

## 2. Feasibility tiers

### Tier A — Headless Linux on the vendor 2.6.22.19-alp kernel (plausible with donor hardware)
**Goal:** Boot your own `vmlinux` + initrd with a BusyBox shell, serial console, and USB gadget, without modifying the working camera's NAND.

**What makes it plausible:**
- Kernel source and build config for the CXD4115 family are in hand; machine type `MACH_TYPE_CXD4115`, `zreladdr=0x10608000`, `params_phys=0x10600100`, `initrd_phys=0x10800000`, `PHYS_OFFSET=0x10600000` are all known.
- BootRAM handoff (`0xfff00000`) and ATAGS conventions are visible in `head.S`.
- Existing initrd path (`initrd=0x1082E000,0x004ff000`, `root=/dev/ram0 init=/linuxrc`) shows the loader already accepts a separate kernel + initrd pair — the natural injection point.

**What blocks it today:**
- **No bootloader access on the live unit** (locked/proprietary, no fastboot, no recovery PID, no USB debug mode, no located JTAG/UART).
- Unknown NAND partition layout and signature/checksum policy (`EXBL`/`INFO` style on Sony siblings, unverified on T90).
- `ttyAM0` console is silent; physical UART test points unknown.
- Linux-visible RAM in Sony's map is only ~25.65 MiB (96.35 MiB reserved for RTOS/DSP/imaging).

**Verdict:** **Medium feasibility on a donor board** *after* NAND dump + boot-path/UART discovery. Not achievable via read-only USB alone.

### Tier B — Linux with working LCD, touch, buttons, sound, and camera control (difficult)
**Why:**
- The LCD driver, touch controller, audio codec, PMIC/charger, and CCD/ISP control are **not in the GPL kernel** — they are closed Sony kernel modules / µITRON + SA DSP ("sabin") blobs.
- `CONFIG_FB` / DRM / ALSA / V4L2 are absent from the shipped `.config`; no public schematic or datasheets for the discrete chips.
- Display/audio/ISP functionality requires either loading Sony's proprietary modules (binary compatibility with 2.6.22.19-alp + `SNSC` symbol vermagic) or reverse engineering register-level drivers from a NAND dump and PCB photos.
- Camera capture is a hard real-time µITRON/DSP pipeline; replacing it means reimplementing CCD timing, 14-bit DXP/SRC, JPEG/MP4 encoding, and lens/zoom/AF servo control.

**Verdict:** **Low feasibility**; would require a full firmware RE effort (comparable to `resname/sony-dsc-h3-movie-zoom`, which needed a service-mode shell, NAND partition map, and ISP blob analysis — and that was on an older, simpler CXD4108 camera).

### Tier C — Mainline / modern Linux (5.x/6.x) on CXD4115 (infeasible in practice)
- `arch/arm/mach-cxd4115` was **never mainlined**; 2.6.22-era ARM11 platform code (Sony AHB/APB/BootRAM/Clocks/DMAC, MUSBMHDRC `usb_mcd`, `gcore`, `sonymisc`) would need complete rewrite to modern Device Tree, clk/regulator/irqchip/pinctrl frameworks.
- No upstream maintainer, no DTS, no serial/console driver upstream name, no driver for the BIONZ ISP/CCD.
- ARMv6K non-NEON CPU is now deprecated even in mainline ARM32.

**Verdict:** **Very low / infeasible** as a practical project.

---

## 3. Comparison with the older Sony DSC-H3 RE (what "success" looks like)

`resname/sony-dsc-h3-movie-zoom` (CXD4108, 2007) achieved deep Linux knowledge on a sibling Sony compact by:
- using `ma1co/Sony-PMCA-RE` `serviceshell` to get a root shell via service mode,
- mapping ~63 MB NAND `/dev/nflasha` with magic `8246` and VFAT partitions (`nflasha1` bootloader `EXBL`/`vmlinux`/`initrd.img`, `nflasha6` `/usr` Kinoma FSK app, `nflasha11` ISP blob),
- documenting Linux 2.6.11 + BusyBox 1.01 + cramfs root + `SystemInfo.xml`.

**Key difference:** That unit had an accessible service-mode shell; **no equivalent service shell or senser PID was observed on the DSC-T90** (`054c:02a9`/`0336` senser, `033a`/`03e2` updater from `Sony-PMCA-RE` did not appear). Therefore DSC-T90 starts with strictly less access than DSC-H3 did.

---

## 4. Recommended safe Linux development strategy (do not run on the working camera)

1. **Preserve the working unit untouched**; acquire a donor DSC-T90.
2. **Read-only NAND dump** via external hardware/programmer or verified nondestructive service interface; hash and store multiple copies.
3. **Offline analysis** with `fwtool.py` (`bootloader.py`, `fdat.py`) and `binwalk`: identify `EXBL`/`INFO` header, partition offsets, `vmlinux`, `initrd.img`, µITRON/DSP blobs, and signature scheme.
4. **Enable console/debug**: locate and solder a UART connection to `ttyAM0` (115200 8N1) on the donor; check whether the bootloader prints anything or accepts a boot override.
5. **Build the Sony 2.6.22.19-alp tree** on a legacy ARM cross-toolchain (ARMv6K, EABI/OABI as per Sony Makefile) with the preserved `.config`; verify it produces a bootable `vmlinux`/zImage format matching the dump.
6. **First milestone:** boot a custom initrd (`root=/dev/ram0 init=/linuxrc`) *without NAND writes*, obtain a shell over `ttyAM0`, read `/proc/cpuinfo`, `/proc/meminfo`, `/proc/mtd` (or Sony block device list), and enumerate USB gadget modes read-only.
7. **Only then** consider incremental driver work (framebuffer, touch, power) using the dumped firmware blobs — with explicit acceptance that full camera functionality may remain out of reach.

---

## 5. Feasibility rating summary

| Goal | Feasibility | Primary blockers |
|---|---|---|
| Understand/exploit existing Linux (read-only RE) | **High** (offline, with dump) | Need donor + NAND dump |
| Custom headless Linux shell / initrd on donor | **Medium** | Bootloader signature/access, silent UART, ~25 MiB Linux RAM |
| Linux with LCD/touch/audio/camera | **Low** | Closed drivers, µITRON/DSP real-time pipeline, no schematics |
| Modern mainline Linux (5.x/6.x) | **Very low** | Unmaintained CXD4115 platform, no DTS/drivers |
| Android | **Infeasible** (see `ANDROID_FEASIBILITY.md`) | ARMv6K/no NEON, 2.6.22 kernel, ~25 MiB RAM, no GPU/HAL |

---

## 6. Sources

1. Sony GPL kernel (DSC-T90 group): `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz` — `.config`, `arch/arm/mach-cxd4115/*`, `arch/arm/mach-cxd41xx/*`, `include/asm-arm/arch-cxd4115/*`, `drivers/usb/mcd/*`, `drivers/usb/gcore/*`; evidence copy `evidence/sony_gpl_dsc_w290_kernel_config`.
2. Sony OSS DSC-T90 group page: `https://oss.sony.net/Products/Linux/DI/DSC-W290.html`.
3. OpenMemories hardware docs: `https://openmemories.readthedocs.io/hardware.html`.
4. `ma1co/fwtool.py`: `https://github.com/ma1co/fwtool.py`; `ma1co/Sony-PMCA-RE`: `https://github.com/ma1co/Sony-PMCA-RE`.
5. Sibling RE: `https://raw.githubusercontent.com/resname/sony-dsc-h3-movie-zoom/main/docs/findings.md`.
6. Live evidence: `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`.
