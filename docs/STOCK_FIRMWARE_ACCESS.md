# Stock Firmware Access Path Investigation (DSC-T90)

**Goal:** find a real, supported way to access the running stock Linux userspace so VodaUI can eventually launch as an application inside stock firmware.  
**Status:** evidence review only. No camera install/execution. No firmware/kernel/bootloader/NAND/partition writes. No undocumented USB commands.

## 1) Evidence inspected

- Local Sony GPL kernel source: `evidence/sony_gpl/dsc_w290_kernel/linux` (2.6.22.19-alp, CXD4115).
- Kernel config: `evidence/sony_gpl_dsc_w290_kernel_config`.
- USB gadget framework source: `drivers/usb/gcore/*`, `drivers/usb/mcd/*`.
- Existing repo reports: `HARDWARE_REPORT.md`, `BOOT_ARCHITECTURE.md`, `EXISTING_OS_REPORT.md`, `USB_MTP_FINDINGS.md`, `STOCK_FIRMWARE_APP_COMPATIBILITY.md`, `STOCK_APP_LAUNCH_FEASIBILITY.md`, `DSC_T90_MASS_STORAGE_INSPECTION.md`.

## 2) Source/config findings (verified from source)

| Finding | Evidence | Verified? |
|---|---|---|
| Kernel is Linux 2.6.22.19-alp for DSC-W290/T900/T90 group, ARMv6K CXD4115 | Sony GPL `.config` / kernel tree | Yes (source) |
| USB gadget uses Sony custom MCD + gcore framework (`CONFIG_USB_MCD_CD=y`, `CONFIG_USB_GADGET_CORE=y`) | `.config`, `drivers/usb/mcd`, `drivers/usb/gcore` | Yes (source) |
| gcore descriptors are table-driven (product/class/endpoints selected by descriptor tables/runtime config) | `usb_gcore_desc.c` | Yes (source) |
| No Linux CDC/ACM/RNDIS/USB-ethernet gadget evidence in gcore/mcd | grep of gcore/mcd | Yes (source absence) |
| No telnetd/sshd/dropbear/ftpd service evidence in kernel source tree | grep (false positives only: scsi_sense_hdr names) | Yes (source absence) |
| Serial console configured as `ttyAM0` (AMBA UART), silent console | kernel config / reports | Yes (source/config) |
| Init uses initrd `root=/dev/ram0 init=/linuxrc rw` (BusyBox 1.4.2-era userspace) | kernel config / Sony GPL package list | Yes (source) |
| No stock rootfs image/init scripts present in repo | repo evidence inventory | Yes (repo) |

## 3) Actual device observations (read-only, no unique IDs)

| Observation | Verified? |
|---|---|
| USB MSC mode `054c:0340` (SFF-8070i bulk-only, 512B EPs 0x81/0x02) exposed 1.9G VFAT user-media storage (SD card present) | Yes (device observed) |
| USB MSC mode `054c:0341` (same interface/EP layout) exposed small ~11.5M RO VFAT internal memory when SD card absent | Yes (device observed) |
| USB PTP mode `054c:0343` (Imaging 6/1/1, bulk+interrupt) observed previously in project evidence | Yes (prior observed evidence) |
| No MTP, no CDC/serial, no vendor-specific/debug interface observed in MSC/PTP modes | Yes (observed absence) |
| Exposed MSC volume contained only user-media structure; no rootfs/app-launch/VodaUI artifacts | Yes (read-only inspection) |

## 4) Access-path matrix

| Access method | Evidence | Verified on device? | Risk | Can provide Linux userspace access? |
|---|---|---:|---|---|
| USB MSC (user storage) | gcore/MCD source; observed 0340/0341; read-only inspection | Yes | Low (read-only) / High if misused for writes | No. Exposes user-media VFAT only, not rootfs/process surface. |
| USB PTP (picture transfer) | observed 0343; Sony PTP/gcore framework | Yes (interface observed) | Low for normal PTP ops; High if undocumented commands sent | No known shell/app-launch path. Standard PTP manages objects; no evidenced exec channel. |
| USB MTP | common on later devices, not observed | No | N/A | No evidence on this camera. |
| USB CDC/ACM/ethernet gadget | not found in gcore/mcd source; not observed | No | N/A | No evidence. Would need unsupported firmware change. |
| USB vendor/debug/SENSER/UPDATER | PMCA-RE mentions other Sony PIDs; not observed on DSC-T90; not in fwtool devices | No | High (could affect firmware) | No evidence for DSC-T90. |
| UART/serial console (`ttyAM0`) | kernel config/source | No physical exposure observed | High (hardware teardown) | Possible only with hardware access to board test points (unknown). Not USB/software path. |
| Network shell (telnet/ssh) | no source evidence | No | N/A | No evidence. |
| Stock app launcher / init hook | `/linuxrc` init style known; actual scripts/rootfs unknown | No | Medium if filesystem writable | Unknown. Needs rootfs/init-script evidence. |
| Memory-card autorun/update payload | no evidence of autorun mechanism in inspected user storage; no update files | No | High (could trigger firmware behavior) | No evidence. Must not attempt. |

## 5) Strongest supported route (current)

**Single strongest supported route (for investigation, not access):** obtain a **read-only rootfs/init-script inventory** (donor image or legally obtained filesystem evidence) to identify whether stock `/linuxrc`/init scripts or Sony app framework provide a safe, reversible process-launch hook on tmpfs/ramdisk.

Why this is strongest:
- It uses existing verified fact (`init=/linuxrc`, BusyBox userspace) without touching the camera.
- It can prove/disprove app-launch feasibility before any on-device attempt.
- It avoids undocumented USB protocol probing.

**Not a demonstrated access path:** This is an evidence-acquisition route. No actual stock-Linux userspace access is demonstrated.

## 6) Missing evidence

1. Stock rootfs contents: `/linuxrc`, init scripts, `/etc`, app binaries, `/lib`/linker, BusyBox applets/config.
2. Any Sony camera app launcher mechanism (service names, script hooks, config files) for DSC-T90.
3. Writable runtime location on stock system (tmpfs/ramdisk paths) and permissions.
4. Whether stock USB/PTP stack has any documented extension for file placement/execution (none evidenced).
5. Confirmed on-device process/mount view via an already-supported channel (none known).

## 7) Exact next experiment (to verify, safe)

**Next experiment (no camera writes/execution):** reconstruct/inspect stock userspace from Sony GPL userland packages (BusyBox 1.4.2, procps, dosfstools, e2fsprogs, etc.) and any legally available DSC-W290/T90-group firmware image metadata already in evidence; produce a static report mapping likely init flow (`/linuxrc` -> scripts/services) and identify any candidate launch hook. If no firmware image/rootfs is available, the blocker is "missing rootfs dump" and the only safe physical evidence step would be donor-board NAND dump by authorized service method (not on owned camera; no writes).

No camera-side experiment is authorized.

## 8) Safety

No firmware/NAND/partition/bootloader/kernel writes. No installation/execution on camera. No undocumented USB commands/protocol probing. No personal-media access/copy. No unique device identifiers.
