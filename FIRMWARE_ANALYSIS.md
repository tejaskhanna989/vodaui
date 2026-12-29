# Sony Cyber-shot DSC-T90 — Firmware Analysis

**Investigation date:** 2026-12-29  
**Mode:** READ-ONLY. No firmware update execution, no flash dumping via undocumented commands, no writes to the camera.  
**Scope:** Official Sony GPL source for the DSC-T90 firmware group, public reverse-engineering tools for Sony CXD4115-generation firmware formats, and directly observed USB descriptor evidence.

---

## 1. Firmware identification status

| Question | Answer | Confidence |
|---|---|---|
| Official Sony GPL source package covering DSC-T90? | **Yes** — `https://oss.sony.net/Products/Linux/DI/DSC-W290.html` lists `DSC-W290, DSC-T900, DSC-T90, DSC-W270, DSC-W275, DSC-H20, DSC-HX1` | **Verified** |
| Kernel in that source | **Linux 2.6.22.19-alp** (`VERSION=2 PATCHLEVEL=6 SUBLEVEL=22 EXTRAVERSION=.19`, `EXTRAVERSION := $(EXTRAVERSION)-alp`), ARM, `CONFIG_ARCH_CXD4115=y`, `CONFIG_CXD4115_CPUCLK=132000000` | **Verified** (source), **High** (on-unit match) |
| Source build date | Files in tarball dated **2009-02-23**; DSC-T90 announced March 2009 | **Verified** |
| Userspace GPL packages in the group | BusyBox **1.4.2**, procps 3.2.7, dosfstools 2.11, e2fsprogs 1.40.4, diffutils 2.8.1, hostname 2.13, lrzsz 0.12.20, netbase 4.21 (Sony `sony-target-srel-*`/`sony-target-dev-*` src.rpm) | **Verified** |
| **Installed firmware version string on this physical unit** | **UNKNOWN** — not exposed by USB descriptors; PTP `GetDeviceInfo` blocked by host GVfs; no firmware dump obtained | **Unknown** |
| Public Sony firmware update package for DSC-T90 | Not found / not confirmed (Sony support downloads pages returned HTTP 403); DSC-T90 absent from `ma1co/fwtool.py` `devices.yml` | **Unknown** (likely none or undocumented) |
| Firmware image format on this exact unit | Not directly observed; **CXD4115-family format** documented by `fwtool.py`: `.DAT` → AES-decrypted `.FDAT` → `firmware.tar` + `updater.img` | **Medium** (family inference) |

**Do not confuse `bcdDevice` with firmware version:** PTP mode reports `bcdDevice 1.00` (`054c:0343`), Mass Storage mode `bcdDevice 4.00` (`054c:0340`). These are USB gadget descriptor release numbers, not the camera's OS/firmware build version.

---

## 2. Sony GPL kernel source — concrete findings

Tarball: `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz` (27,838,828 bytes; base64 MD5 `PJwWNMH58ecOHz+9F25nHA==`; 137 MB extracted to `evidence/sony_gpl/dsc_w290_kernel/linux`). Copy of `.config` preserved at `evidence/sony_gpl_dsc_w290_kernel_config`.

### 2.1 Kernel customizations

- **Sony/SNSC patches** (`CONFIG_SNSC=y`): `SNSC_SCHED_FIX_YIELD_FOR_RT_TASKS`, `SNSC_SAFE_SUSPEND`, `SNSC_DEFERRED_RESUME`, `SNSC_FS_FAT_FIX_UTF8`, `SNSC_FS_VFAT_POSIX_ATTR`, `SNSC_CRAMFS_LZ77`, `SNSC_DEV_LOOP_MODIFY_GFP_FLAGS`, `SNSC_MODULE_VERMAGIC_LENGTH=6`, `CONFIG_SNSC_SKIP_VERIFY_EXPORT_SYMBOLS=y`.
- **KMC / PARTNER-Jet Linux support patch** directory (`KMC/Kconfig`, "PARTNER Debugging", Ver2.0 08.04.14), with `CONFIG_DEBINFO_NONE=y` in the shipped config — Sony's internal debug instrumentation disabled in production.
- **Sony CXD4115 architecture** (`arch/arm/mach-cxd4115/`, `arch/arm/mach-cxd41xx/`):
  - `core.c`, `cxd4115.c`, `cxd4115_gpio.c`, `clock.c`, `gic.c`, `platsmp.c`, `hotplug.c`, `pm.c`, `sleep.S`, `target_init.c`
  - `include/asm-arm/arch-cxd4115/`: `platform.h`, `regs-clk.h`, `regs-emc.h`, `regs-dmc.h`, `regs-gpio.h`, `regs-misc.h`, `regs-prc.h`, `regs-sio.h`, `bootram.h`, `memory.h`
  - `arch/arm/mach-cxd41xx/sonymisc.c`: `sonymisc` char/block driver, major 240, version `01.01.007` ("Change from Proprietary to GPL", "module_init() is called target_init.c")
  - `arch/arm/mach-cxd4115/target_init.c`: `late_initcall(target_init)` ordering Sony USB and GPIO init
- **USB gadget stack** (`drivers/usb/mcd` + `drivers/usb/gcore`, MUSBMHDRC OTG/gadget driver `2.00FF10`):
  - `CONFIG_USB_MCD_CD=y`, `CONFIG_USB_MCD_REL=2`, `CONFIG_USB_MCD_FORCE_HOST=y`, `CONFIG_USB_EVENT=y`, `CONFIG_USB_OTG_CORE=y`, `CONFIG_USB_GADGET_CORE=y`
  - `CONFIG_USB_MCD_PORT_DESCRIPTOR="1:2,5,0.0,0.0,0x0:0:0.0:"`
  - `usb_gcore_desc.c` supports runtime descriptor table selection (`us_id_vendor`, `us_id_product`, `us_bcd_device`, string overwrite, `overwrite_iserial`) — consistent with **one USB gadget switching dynamically between PTP `054c:0343` and Mass Storage `054c:0340`** while keeping the same serial string `D47A602295A7` (observed in this session).
- **Filesystems**: `CONFIG_CRAMFS=y` (+ `CONFIG_CRAMFS_PAGE_CACHE=y`, `CONFIG_SNSC_CRAMFS_LZ77=y`), `CONFIG_EXT2_FS=y`, `CONFIG_VFAT_FS=y`, `CONFIG_BLK_DEV_INITRD=y`, `CONFIG_BLK_DEV_RAM=y`, `CONFIG_BLK_DEV_LOOP=y`; **no MTD/NAND driver enabled in `.config`** (`# CONFIG_MTD is not set`; NAND flash is handled by proprietary block drivers outside the GPL kernel, as in sibling Sony cameras where `/dev/nflasha` came from a closed module).
- **Mainline subsystems explicitly disabled** in Sony's `.config`: `# CONFIG_USB is not set` (replaced by Sony `USB_MCD_CD` + `gcore`), `# CONFIG_FB is not set`, `# CONFIG_I2C is not set`, `# CONFIG_SPI is not set`, `# CONFIG_MMC is not set`, `# CONFIG_WATCHDOG is not set` — i.e. display, touch, audio, storage, and NAND drivers are closed out-of-tree modules or µITRON/DSP firmware.
- **Debug/serial**: `CONFIG_SERIAL_AMBA2=y`, `CONFIG_SERIAL_AMBA2_CONSOLE=y`, `CONFIG_SERIAL_AMBA2_CONSOLE_SILENT=y`, `CONFIG_CMDLINE` contains `console=ttyAM0,115200n8`. Serial console is compiled in but **silent** in production and **not exposed on USB**; physical UART pads on the PCB are unknown.
- **No Android pieces**: no Binder, Ashmem, Android PMEM, `CONFIG_ANDROID`, or Android-specific drivers.

### 2.2 Boot command line (literal from Sony `.config`)

```
CONFIG_CMDLINE="console=ttyAM0,115200n8 ip=on mem=122M memmap=0x605A000@0x11FA6000 initrd=0x1082E000,0x004ff000 root=/dev/ram0 init=/linuxrc rw"
```

Decoded: 122 MiB of RAM at `PHYS_OFFSET=0x10600000` (`0x10600000..0x18000000`), a ~96.35 MiB reserved region `0x11FA6000..0x18000000` for non-Linux/RTOS/DSP/imaging use, a ~5.0 MiB initrd at `0x1082E000`, `root=/dev/ram0` with BusyBox `/linuxrc` (initrd), writable mount, and a silent 115200 8N1 AMBA UART console.

---

## 3. Publicly documented Sony CXD4115 firmware package formats (family context, not T90-dumped)

From `ma1co/fwtool.py` (`fwtool/sony/fdat.py`, `dat.py`, `msfirm.py`, `bootloader.py`, `devices.yml`):

1. **`.DAT` (Sony updater container)** → decrypts to **`.FDAT`**.
2. **`.FDAT`** header: magic `UDTRFIRM`, version `0100`, checksum, `modeType` (`U` user, `O` verskip, `M` minor, `P` prod), `luwFlag`, `versionMinor`/`versionMajor`, `model` (32-bit model code), `region`, `firmwareOffset`/`firmwareSize`, `numFileSystems` (up to 28 filesystem descriptors). Decrypted payloads:
   - `firmware.tar` — kernel/initrd/RTOS/system components
   - `updater.img` — updater filesystem/ramdisk
3. **Architecture-specific AES/crypter** selected by `devices.yml` `arch`. `CXD4115` (FDAT) models listed include DSC-HX5V (`0x10210105`), DSC-TX7 (`0x10210102`), DSC-TX5 (`0x10210107`), DSC-WX5 (`0x10210124`), NEX-3 (`0x10300206`), NEX-5 (`0x10300205`), SLT-A33/A55. **DSC-T90 is not listed** → no public decryption key/model code for T90, and no public updater support.
4. **Older CXD4108 2007–2008 compacts** used `.Msfirm` (e.g., DSC-T100, DSC-G3, DSC-W90) with `key: ms`; CXD4115 moved to `.FDAT`/`.DAT`.
5. **`bootloader.py`** parses Sony bootloader partitions with header magic `EXBL` or `INFO`, `pageSize`, `pageSizeAlt`, and per-file entries (`page`, `nPage`, `checksum`, `version`, `loadaddr`, `name`), e.g., `vmlinux`, `initrd.img`. This matches the `EXBL` partition observed in the 2007 DSC-H3 RE, indicating long-lived Sony bootloader conventions across CXD4108→CXD4115, **but T90's own bootloader header is unverified**.

### Sibling reference only — DSC-H3 (CXD4108, 2007)
`resname/sony-dsc-h3-movie-zoom/docs/findings.md` documents ~63 MB NAND `/dev/nflasha` with partition-table magic `8246`, VFAT partitions (`nflasha1` bootloader `vmlinux`/`initrd.img`/`EXBL`, `nflasha6` `/usr` with Kinoma FSK `dsc.xsb` + XML + `.so`, `nflasha11` ISP blob), cramfs root, Linux 2.6.11, BusyBox 1.01. **Use as architectural analogue only — not a T90 firmware map.**

---

## 4. Directly observed USB behavior relevant to firmware

Evidence: `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`.

- Kernel timeline (`journalctl -k`, since `dmesg` is permission-denied):
  ```
  13:42:05 usb 3-1.3: new high-speed USB device number 7 using ehci-pci
            New USB device found, idVendor=054c, idProduct=0343, bcdDevice= 1.00
            Product: DSC-T90 / Manufacturer: Sony / SerialNumber: D47A602295A7
  13:43:21 usb 3-1.3: USB disconnect, device number 7
  13:44:18 usb 3-1.3: new high-speed USB device number 8 using ehci-pci
            New USB device found, idVendor=054c, idProduct=0340, bcdDevice= 4.00
  ```
  The 13:44 PTP→MSC disconnect/reconnect was **initiated by the user**, not the investigator.
- PTP (`054c:0343`): Imaging 6/1/1, bulk `0x01` OUT / `0x82` IN (512 B), interrupt `0x83` IN (32 B, `bInterval 7`), `bcdDevice 1.00`. `gphoto2 --auto-detect` → `Sony DSC-W130 (PTP mode) usb:003,007` (shared PID alias in libgphoto2). `gphoto2 --summary` → `-53 Could not claim the USB device` (`gvfs-gphoto2-volume-monitor` PID 1086). `mtp-detect` → `No raw devices found.`
- Mass Storage (`054c:0340`): Mass Storage 8/5/80 SFF-8070i, bulk `0x81` IN / `0x02` OUT (512 B), `bcdDevice 4.00`, driver `[none]`, no `/dev/sdX` (host has no `usb-storage` module and no root privileges). The exposed LUN was **not accessed**.
- No `senser` (`054c:02a9` / `054c:0336`) or `updater` (`054c:033a` / `054c:03e2`) PID (from `ma1co/Sony-PMCA-RE/pmca/usb/sony.py`) was enumerated; no vendor-specific opcodes or debug interface.

---

## 5. What would be needed for a true firmware image analysis

1. **Read-only capture of a Sony firmware updater `.DAT`/`.FDAT` for DSC-T90** (if one was ever published) or a complete **NAND dump via external hardware** (donor board / service-mode nondestructive read), preserving the original bytes.
2. Model code, region code, and AES key/crypter for DSC-T90 in `fwtool.py` (currently absent) — or identification of the updater's decryption path.
3. `updater.img` + `firmware.tar` extraction to get `vmlinux`, `initrd.img`, rootfs, µITRON/DSP blobs, and partition table.
4. **Read-only PTP `GetDeviceInfo`** (when the camera is back in PTP mode and GVfs monitor is temporarily out of the way) to obtain `FirmwareVersion`, `Manufacturer`, `Model`, and `OperationsSupported` — no write/config opcodes.

Under the present read-only, unprivileged USB-only access, **no DSC-T90 firmware binary was obtained or modified**, so checksums, partition offsets, signature checks, and exact version string remain unresolved.

---

## 6. Sources

1. Sony OSS: `https://oss.sony.net/Products/Linux/DI/category01.html`, `https://oss.sony.net/Products/Linux/DI/DSC-W290.html`, `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz`.
2. `ma1co/fwtool.py`: `https://github.com/ma1co/fwtool.py` (`fwtool/sony/fdat.py`, `fwtool/sony/bootloader.py`, `fwtool/sony/msfirm.py`, `devices.yml`, `fwtool.py`).
3. `ma1co/Sony-PMCA-RE`: `https://github.com/ma1co/Sony-PMCA-RE` (`pmca/usb/sony.py`).
4. OpenMemories hardware docs: `https://openmemories.readthedocs.io/hardware.html`.
5. Sibling RE: `https://raw.githubusercontent.com/resname/sony-dsc-h3-movie-zoom/main/docs/findings.md`.
6. Live USB/kernel evidence: `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`, `evidence/sony_gpl_dsc_w290_kernel_config`.
