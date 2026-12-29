# Sony Cyber-shot DSC-T90 — Unknowns & Technical Blockers

**Investigation date:** 2026-12-29  
**Mode:** READ-ONLY. No writes, no flashes, no undocumented commands issued to the camera.  
**Purpose:** Separate **confirmed facts** from **unresolved questions** and rank the **biggest technical blockers** to Android/Linux development.

---

## 1. Biggest technical blockers (ranked)

| # | Blocker | Severity | Why it matters | Status |
|---|---|---|---|---|
| 1 | **No bootloader / recovery / debug interface on USB** | Critical | Only PTP (`054c:0343`) and Mass Storage (`054c:0340`) enumerate. No senser (`02a9`/`0336`), updater (`033a`/`03e2`), CDC/UART, or vendor-specific debug PID. No way to load a custom kernel or dump NAND through standard USB. | **Confirmed** (`evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`, `Sony-PMCA-RE/pmca/usb/sony.py`) |
| 2 | **Unknown NAND layout & bootloader signature policy** | Critical | Cannot build or place a custom `vmlinux`/`initrd.img` without partition offsets, `EXBL`/`INFO` header format on this unit, and signature/checksum verification rules. | **Unknown** (Sony convention known from `fwtool.py`, T90 unverified) |
| 3 | **CPU ISA / kernel / RAM unfriendly to Android** | Critical for Android | ARM11 MPCore **ARMv6K, no NEON**, Linux **2.6.22.19-alp**, ~**25.65 MiB** Linux-usable RAM in Sony's boot map (`mem=122M` minus `memmap=0x605A000@0x11FA6000`), no GPU/HAL/Binder/Ashmem. | **Verified** from Sony GPL `.config` |
| 4 | **Closed display/touch/audio/PMIC/ISP drivers + µITRON/DSP split** | Critical for any usable custom OS | GPL kernel has no LCD framebuffer, touch, audio codec, PMIC, or V4L2 driver; camera/AV pipeline resides in µITRON RTOS + SA DSP "sabin" blobs. | **High** (absence in GPL source + OpenMemories docs) |
| 5 | **No JTAG/SWD/UART located** | High | `ttyAM0,115200n8` console is compiled in but `CONSOLE_SILENT` and not exposed on USB; physical test points undocumented. Without console, bring-up is blind. | **Unknown** (needs donor PCB inspection/service manual) |
| 6 | **No DSC-T90 firmware dump or public update package** | High | Exact installed firmware version, rootfs layout, app framework, and NAND contents are unknown; DSC-T90 absent from `ma1co/fwtool.py` `devices.yml` (no known public decryption key/model code). | **Unknown** |
| 7 | **Read-only host constraints during this investigation** | Medium (investigation only) | Host `dmesg` denied (`journalctl -k` used instead); `/sys/kernel/debug/usb/devices` permission denied; `usb-storage` module unavailable and no root → MSC LUN not read; `gvfs-gphoto2-volume-monitor` held PTP interface (`gphoto2 --summary` error -53). | **Observed** |
| 8 | **Limited public documentation** | Medium | Sony support downloads pages returned HTTP 403; most search engines blocked/captchad (Yahoo Japan worked); FCC ID `AK8DSCT90` had no record on fccid.io; DSC-T90 Level-2 service manual (63 p., 5.3 MB) is behind a bot challenge; DSC-T90 teardown videos exist but were not frame-analyzed. | **Observed** |

---

## 2. Full unresolved-question inventory

### 2.1 Firmware / software
- Exact installed **firmware version string / build number** on this physical unit (bcdDevice `1.00`/`4.00` is USB release, not firmware).
- Whether Sony ever released a public DSC-T90 firmware updater `.DAT`/`.FDAT`, and if so its model code, region code, and crypter.
- Exact **rootfs layout**: initrd contents, `/linuxrc` script, rootfs filesystem (CRAMFS/ext2), VFAT config/photo partitions, NAND partition table.
- Exact **camera application framework** (Kinoma FSK on 2007 DSC-H3 is only a sibling analogue; do not assume for T90).
- µITRON↔Linux IPC / memory split beyond `memmap=0x605A000@0x11FA6000`; SA DSP "sabin" module list.
- Whether a **hidden service/senser mode** or root shell exists on DSC-T90 (none enumerated; do not execute undocumented commands to probe).
- Bootloader signature/verification and secure-boot policy; whether `vmlinux`/`initrd.img` can be replaced on a donor.

### 2.2 Hardware
- Discrete IC part numbers: DRAM/NAND MCP capacity and geometry, PMIC/charger, LCD driver, touch controller, audio codec, lens/zoom motor drivers, CCD part number.
- Whether DRAM is 128 MiB total (inferred from `mem=122M` and `DDR0(MAX128MB)` comment) or another density.
- Internal NAND capacity (only ~11 MB user memory is verified from Sony spec).
- PCB test points: UART (`ttyAM0`), JTAG/SWD, BootRAM/SD boot straps, service-mode trigger.
- Exact LCD panel resolution (230,400 dots = e.g. 640×360 for 16:9, but unconfirmed) and pixel bus.

### 2.3 This host / live investigation
- PTP `GetDeviceInfo` payload (FirmwareVersion, VendorExtension, OperationsSupported) — blocked by `gvfs-gphoto2-volume-monitor` at the time PTP mode was active; camera is now in Mass Storage mode with no `usb-storage` driver.
- MSC LUN contents (read-only `INQUIRY`/`READ CAPACITY`) — no `usb-storage` module and no root privileges; not accessed.

---

## 3. What we can state with confidence (to avoid re-litigating)

| Fact | Confidence | Basis |
|---|---|---|
| DSC-T90 runs embedded Linux (2.6.22.19-alp) on Sony CXD4115 | **Verified/High** | Sony OSS group page explicitly lists DSC-T90 + shipped kernel source |
| CPU = 2× ARM11 MPCore, ARMv6K, 132 MHz in shipped config | **High** | Sony `.config`, `arch/arm/mach-cxd4115/Kconfig`, OpenMemories |
| ~122 MiB declared to Linux, ~25.65 MiB non-reserved, ~96.35 MiB reserved | **High** | Literal `CONFIG_CMDLINE` |
| Sensor = Super HAD CCD 1/2.3", 12.4M/12.1M interlace; BIONZ; 14-bit DXP/SRC; 3.0" 230,400-dot touch LCD; 720p30 MP4; ~11 MB internal memory | **Verified** | Sony Japan official spec |
| µITRON RTOS + SA DSP "sabin" co-resident | **High** | OpenMemories hardware docs + kernel memory map/SNSC patches |
| USB = PTP `054c:0343` (1.00) / MSC `054c:0340` (4.00), same serial `D47A602295A7`; no debug interface | **Verified** | Live `lsusb -v`, sysfs, `journalctl -k` |

---

## 4. Recommended evidence-gathering order (READ-ONLY)

1. **PTP `GetDeviceInfo`** (if user returns camera to PTP mode and GVfs monitor can be avoided) → may reveal the exact firmware version string with zero writes.
2. **Obtain the DSC-T90 Level-2 service manual / block diagram / PCB photos** (public documentation, no device contact) → IC identities, test points, service-mode documentation.
3. **Acquire a donor DSC-T90** and perform a **read-only external NAND dump** → unlocks offline firmware analysis (`EXBL`, `vmlinux`, `initrd.img`, rootfs, µITRON/DSP blobs, partition map, signature policy).
4. **Locate UART/JTAG on the donor** via schematic + non-invasive probing → serial console for bring-up.
5. **Only then** decide whether a custom Linux (`Tier A` in `LINUX_FEASIBILITY.md`) is worth pursuing; keep the working camera untouched throughout.

---

## 5. Sources

1. `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`, `evidence/sony_gpl_dsc_w290_kernel_config` (local captures).
2. Sony OSS: `https://oss.sony.net/Products/Linux/DI/category01.html`, `https://oss.sony.net/Products/Linux/DI/DSC-W290.html`, `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz`.
3. Sony Japan spec: `https://www.sony.jp/cyber-shot/products/DSC-T90/spec.html`.
4. OpenMemories: `https://openmemories.readthedocs.io/hardware.html`.
5. `ma1co/fwtool.py` `devices.yml`, `bootloader.py`, `fdat.py`; `ma1co/Sony-PMCA-RE/pmca/usb/sony.py`.
6. Service manual listing: `https://elektrotanya.com/sony_dsc-t90_level-2_ver-1.1.pdf/download.html`; teardown videos: `https://www.youtube.com/watch?v=yJh1UMqXCok`, `https://www.youtube.com/watch?v=LfijyjHfn8c`.
