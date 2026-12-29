# Sony Cyber-shot DSC-T90 — Existing Operating System Report

**Investigation date:** 2026-12-29  
**Mode:** READ-ONLY (no firmware flashing, no writes, no undocumented commands to the camera).  
**Headline conclusion:** The DSC-T90 runs **Sony's embedded Linux 2.6.22.19-alp on ARM (CXD4115 BIONZ SoC)** alongside a proprietary **µITRON real-time OS (RTOS)** for AV/camera real-time control and an on-chip **SA DSP** running "sabin" firmware modules. It is **not** a bare-metal-only or RTOS-only camera, and it is **not** Android.

---

## 1. Confirmed OS and evidence chain

### 1.1 Primary proof — Sony's own OSS source distribution explicitly names DSC-T90

`https://oss.sony.net/Products/Linux/DI/category01.html` (Camera category) lists:

> `DSC-W290, DSC-T900, DSC-T90, DSC-W270, DSC-W275, DSC-H20, DSC-HX1`

linked to `https://oss.sony.net/Products/Linux/DI/DSC-W290.html` ("Model/Module" group page). Under Sony's GPL compliance page, that group distributes:

| Package | Version / file | Relevance |
|---|---|---|
| Linux kernel | `linux-kernel.tar.gz` (27,838,828 bytes, 2009-02-23) | Kernel source **actually shipped for the DSC-T90 firmware group** |
| BusyBox | `sony-target-srel-busybox-1.4.2-040501di1.src.rpm` | Userspace shell/coreutils |
| procps | `sony-target-dev-procps-3.2.7-040501.src.rpm` | `/proc` utilities |
| dosfstools | `sony-target-srel-dosfstools-2.11-040501.src.rpm` | FAT/VFAT handling (Memory Stick / internal FAT partitions) |
| e2fsprogs | `sony-target-srel-e2fsprogs-1.40.4-040501.src.rpm` | ext2/ext3 filesystem utilities |
| diffutils, hostname, lrzsz, netbase | 2.8.1 / 2.13 / 0.12.20 / 4.21 | Standard embedded Linux userland |

**Confidence: Verified** (official Sony licensing statement tying DSC-T90 to Linux source).

### 1.2 Kernel version and architecture from the Sony tarball

Downloaded from `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz` (local `evidence/sony_gpl/dsc_w290_linux_kernel.tar.gz`, extracted to `evidence/sony_gpl/dsc_w290_kernel/linux`; copy of the bundled `.config` saved to `evidence/sony_gpl_dsc_w290_kernel_config`).

```make
VERSION = 2
PATCHLEVEL = 6
SUBLEVEL = 22
EXTRAVERSION = .19
```
plus `Makefile`: `EXTRAVERSION := $(EXTRAVERSION)-alp` → **Linux 2.6.22.19-alp** ("alp" = Sony's ALP Linux platform). Build timestamp of files: 2009-02-23, matching the DSC-T90 release window (March 2009).

Key `.config` values:

```
CONFIG_ARCH_CXD4115=y
CONFIG_ARCH_CXD4115BASED=y
CONFIG_CXD4115_CPUCLK_132MHZ=y
CONFIG_CXD4115_CPUCLK=132000000
CONFIG_CXD4115_PHYS_OFFSET=0x10600000
CONFIG_CPU_32=y
CONFIG_CPU_V6=y
CONFIG_CPU_32v6K=y
CONFIG_PREEMPT=y
CONFIG_SNSC=y                      # Sony/NEC Sony Linux extensions
CONFIG_CMDLINE="console=ttyAM0,115200n8 ip=on mem=122M memmap=0x605A000@0x11FA6000 initrd=0x1082E000,0x004ff000 root=/dev/ram0 init=/linuxrc rw"
CONFIG_BLK_DEV_INITRD=y
CONFIG_BLK_DEV_RAM=y
CONFIG_CRAMFS=y
CONFIG_EXT2_FS=y
CONFIG_VFAT_FS=y
CONFIG_SERIAL_AMBA2=y
CONFIG_SERIAL_AMBA2_CONSOLE=y
CONFIG_SERIAL_AMBA2_CONSOLE_SILENT=y
CONFIG_USB_MCD_CD=y
CONFIG_USB_MCD_REL=2
CONFIG_USB_EVENT=y
CONFIG_USB_OTG_CORE=y
CONFIG_USB_GADGET_CORE=y
CONFIG_INPUT=y
CONFIG_INPUT_EVDEV=y
CONFIG_RTC_LIB=y
CONFIG_PROC_FS=y
CONFIG_SYSFS=y
CONFIG_MAGIC_SYSRQ=y
CONFIG_DEBUG_KERNEL=y
CONFIG_DEBINFO_NONE=y
```

`arch/arm/mach-cxd4115/target_init.c` initializes Sony-specific static drivers (`sonymisc_init`, `gpio_init`, `usb_mcd_module_init`, `usb_event_module_init`, `usb_otgcore_module_init`, `usb_gcore_module_init`) via `late_initcall(target_init)`. `arch/arm/mach-cxd41xx/sonymisc.c` provides Sony's `sonymisc` char/block driver (major 240) for communicating between kernel and proprietary userspace/RTOS components.

**Confidence: Verified** for the shipped kernel source of the DSC-T90 firmware group; **High** that this is the exact kernel family running on the physical DSC-T90 (the group page explicitly lists DSC-T90, though individual per-model binary config differences are not published).

### 1.3 Multi-OS / multi-core architecture (Linux + µITRON + DSP)

The OpenMemories Hardware documentation (`https://openmemories.readthedocs.io/hardware.html`) states:

> "This system-on-chip (SoC) is the heart of the camera. **On its ARM cores, it runs both Linux and the AV real time operating system (µITRON RTOS).**"  
> "The SA DSP … runs 'sabin' programs … shares memory with the ARM cores."

For the CXD4115 row: `CXD4115 | 2x ARM11 MPCore | Ortus / Elvis? | Feb. 2009 | DSC-T90, DSC-HX5, NEX-3, SLT-A33, …`.

Corroboration inside Sony's kernel:
- `CONFIG_CMDLINE` reserves `0x605A000` (~96.35 MiB out of 122 MiB) starting at `0x11FA6000` via `memmap=`, leaving ~25.65 MiB for Linux — typical of a partitioned memory map shared with an RTOS/DSP and large imaging buffers.
- `CONFIG_SNSC_SCHED_FIX_YIELD_FOR_RT_TASKS=y`, `CONFIG_SNSC_KSWAPD_DEF_PRIORITY=12` — Sony real-time scheduling patches.
- `arch/arm/mach-cxd4115/platsmp.c`, `gic.c`, `hotplug.c` and `include/asm-arm/arch-cxd4115/scu.h` — ARM11 MPCore scatter-gather/SCU/GIC support; `.config` has `# CONFIG_SMP is not set`, so Linux runs on one core while another core/host or DSP handles real-time AV.
- `arch/arm/mach-cxd4115/sleep.S` resumes via Sony BootRAM (`CXD4115_BOOTRAM_BASE`), another indicator of a proprietary bootloader/RTOS co-resident design.

**Interpretation:** Camera control and the 720p AV pipeline are hard real-time tasks; Sony runs them under µITRON + DSP firmware, while Linux provides the application/filesystem/USB stack (and BusyBox userland). This is the same broad design documented in `resname/sony-dsc-h3-movie-zoom` for the older CXD4108 DSC-H3 (Linux 2.6.11 + BusyBox 1.01 + Kinoma FSK `dsc.xsb` application), but **DSC-T90's exact application framework is unknown** — do not assume Kinoma FSK on T90.

**Confidence: High** for Linux + µITRON + SA DSP on CXD4115 (independent RE documentation + kernel evidence); **Medium** for exact runtime split on this specific unit.

---

## 2. What is NOT the OS

| Misconception | Why it is wrong |
|---|---|
| "Proprietary RTOS only" | Sony's GPL compliance page for DSC-T90 ships a full Linux kernel + BusyBox/procps/dosfstools/e2fsprogs sources. |
| "Android / Linux 3.x+" | Kernel is 2.6.22.19-alp (2009); Android requires a much newer kernel + HAL/userspace stack absent here. No `android` strings or Binder/Ashmem drivers in the Sony kernel. |
| "Windows / PC driver required to run camera OS" | Sony USB drivers, `PlayMemories Home`, and `ImageMixer` are **host PC software**, not code running on the camera. |
| "`DSC-W130 (PTP mode)` means the camera is a W130" | `0x054c:0x0343` is a **shared PTP PID** across 2008–2009 Sony Cyber-shot models in `libgphoto2/camlibs/ptp2/library.c`; USB strings from this unit are `Sony` / `DSC-T90` / `D47A602295A7`. |

---

## 3. Userspace and filesystem evidence

- GPL userspace packages: **BusyBox 1.4.2**, procps 3.2.7, dosfstools 2.11, e2fsprogs 1.40.4, diffutils 2.8.1, hostname 2.13, lrzsz 0.12.20, netbase 4.21. → `init=/linuxrc` (initrd/BusyBox style), VFAT + ext2 + CRAMFS support.
- Sony kernel `.config` enables `CONFIG_CRAMFS=y`, `CONFIG_CRAMFS_PAGE_CACHE=y`, `CONFIG_SNSC_CRAMFS_LZ77=y`, `CONFIG_EXT2_FS=y`, `CONFIG_VFAT_FS=y`, `CONFIG_BLK_DEV_LOOP=y`, and FAT UTF-8 / POSIX attribute Sony patches — consistent with a read-only compressed root filesystem plus writable FAT configuration/photo partitions.
- **Exact DSC-T90 rootfs layout, init scripts, and camera application binary/name: Unknown.** No root filesystem dump, no firmware update package, and no root shell were obtained under read-only constraints.
- Sibling reference only (CXD4108 DSC-H3, 2007): cramfs root, VFAT `/usr` partition, Kinoma FSK `dsc.xsb` + XML + `.so` app modules, `/usr/dsc/app/systemData/SystemInfo.xml`, and a service-mode root shell via `ma1co/Sony-PMCA-RE`. **Do not assume** the T90 uses Kinoma or that a service shell exists on T90.

---

## 4. Runtime interfaces observed on the physical unit

Both USB configurations enumerate as standard USB classes with **no debug/UART/vendor recovery interface**:

| Mode | VID:PID, bcdDevice | Class | Host driver | Notes |
|---|---|---|---|---|
| PTP (13:42–13:43) | `054c:0343`, `1.00` | Imaging 6/1/1 (PTP) | `libgphoto2` attempted; blocked by `gvfs-gphoto2-volume-monitor` (error -53) | `gphoto2 --auto-detect`: `Sony DSC-W130 (PTP mode) usb:003,007`; `mtp-detect`: `No raw devices found.` |
| Mass Storage (13:44 onward) | `054c:0340`, `4.00` | Mass Storage 8/5/80 (SFF-8070i) | `[none]` (`usb-storage` not available; no root) | No `/dev/sdX`; LUN contents not read |

`bcdDevice` (`1.00` / `4.00`) is a USB device release number from the gadget descriptor, **not** the camera's internal firmware version. No `ttyACM*`, `ttyUSB*`, CDC, or vendor-specific interface in either mode.

---

## 5. Firmware version status

- **Exact installed firmware version / build string: UNKNOWN.** Nothing in standard USB descriptors exposes it; `gphoto2 --summary` (PTP `GetDeviceInfo`) was blocked by the host's GVfs monitor, and the camera is currently in Mass Storage mode with no block driver bound. Sony's DSC-T90 downloads page (`https://www.sony.com/electronics/support/compact-cameras-dsc-t-series/dsc-t90/downloads`) returned HTTP 403 on direct fetch, so it was not possible to confirm whether Sony ever published a T90 firmware updater.
- The **kernel source build date is 2009-02-23**, Linux **2.6.22.19-alp**, which establishes the firmware generation but not the exact installed version string.

---

## 6. Confidence summary

| Claim | Confidence |
|---|---|
| DSC-T90 firmware is Linux-based (Sony GPL source explicitly lists DSC-T90) | **Verified** |
| Kernel is Linux 2.6.22.19-alp for ARM / CXD4115 at 132 MHz with 122 MB boot map | **High** (shipped source of the T90 group; exact per-unit build not dumped) |
| µITRON RTOS + SA DSP ("sabin") coexist on CXD4115 | **High** (OpenMemories hardware docs + kernel memory map/extensions) |
| BusyBox 1.4.2-era embedded userland, initrd→linuxrc, CRAMFS/ext2/VFAT | **High** |
| Exact firmware version, rootfs layout, camera application, and debug shell | **Unknown** |

---

## 7. Sources

1. Sony OSS Source Code Distribution Service: `https://oss.sony.net/Products/Linux/DI/category01.html`, `https://oss.sony.net/Products/Linux/DI/DSC-W290.html`, `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz` (local analysis tree `evidence/sony_gpl/dsc_w290_kernel/linux`, evidence `.config` in `evidence/sony_gpl_dsc_w290_kernel_config`).
2. OpenMemories hardware documentation: `https://openmemories.readthedocs.io/hardware.html` (source: `https://github.com/ma1co/OpenMemories-Docs/blob/master/hardware.rst`).
3. `ma1co/fwtool.py`: `https://raw.githubusercontent.com/ma1co/fwtool.py/master/fwtool/sony/fdat.py`, `bootloader.py`, `devices.yml`.
4. `ma1co/Sony-PMCA-RE`: `https://raw.githubusercontent.com/ma1co/Sony-PMCA-RE/master/pmca/usb/sony.py`.
5. `libgphoto2` PTP ID table: `https://raw.githubusercontent.com/gphoto/libgphoto2/master/camlibs/ptp2/library.c`.
6. Sibling reference only: `https://raw.githubusercontent.com/resname/sony-dsc-h3-movie-zoom/main/docs/findings.md`.
7. Live USB captures on this unit: `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`.
