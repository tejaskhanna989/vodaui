# Sony Cyber-shot DSC-T90 — Boot Architecture & Pipelines

**Investigation date:** 2026-12-29  
**Mode:** READ-ONLY. No bootloader unlock, no firmware update invocation, no flash access on the camera.  
**Key caveat:** The boot chain is reconstructed from the **official Sony GPL kernel source for the DSC-T90 firmware group**, ARM Linux 2.6.22 boot conventions, and documented Sony CXD4115/CXD4108 reverse-engineering. **No DSC-T90 NAND dump or bootloader binary was obtained**, so stage-1 details, signature policy, and partition offsets remain unverified on this unit.

---

## 1. Reconstructed boot chain

```
[Power-on / NP-BD1 or DC IN]
        │
        ▼
[ROM boot code inside CXD4115]            ← silicon-resident; not in GPL sources
        │  loads from internal NAND
        ▼
[Sony bootloader / EXBL-style partition]  ← proprietary; header convention EXBL/INFO (fwtool.py)
        │  loads kernel image + initrd.img into SDRAM
        │  passes ARM ATAGS + BootRAM workarea vector, MACH_TYPE_CXD4115
        ▼
[Linux 2.6.22.19-alp]  (arch/arm/kernel/head.S → start_kernel)
        │  CONFIG_CMDLINE: console=ttyAM0,115200n8 ip=on mem=122M
        │      memmap=0x605A000@0x11FA6000 initrd=0x1082E000,0x004ff000
        │      root=/dev/ram0 init=/linuxrc rw
        │  late_initcall(target_init) → sonymisc, gpio, usb_mcd, usb_event,
        │      usb_otgcore, usb_gcore
        ▼
[initrd / /dev/ram0 → /linuxrc (BusyBox 1.4.2 era)]
        │
        ▼
[Mount rootfs + camera application stack]
        ├── Linux userspace (BusyBox, Sony camera app; exact name/layout UNKNOWN)
        ├── µITRON RTOS for AV/real-time camera control (co-resident on ARM cores)
        └── SA DSP running "sabin" programs (ISP/AV real-time processing)
```

### Evidence for each stage

| Stage | Evidence | Confidence |
|---|---|---|
| CXD4115 ROM → NAND bootloader | Standard Sony BIONZ design; `arch/arm/kernel/head.S` comment: *"CAUTION: If BootLoader turns on MMU, BootLoader should map 0xfa000000-0xfa0fffff → 0x7a000000-0x7a0fffff"*; `sleep.S`: *"entry point from bootloader into kernel during resume"* | High (bootloader exists, NAND boot), Unknown (exact ROM code) |
| `EXBL`/`INFO` bootloader partition header | `ma1co/fwtool.py/fwtool/sony/bootloader.py` defines magic `EXBL` / `INFO`, `pageSize`, `pageSizeAlt`, file entries with `page`, `nPage`, `checksum`, `version`, `loadaddr`, `name` (`vmlinux`, `initrd.img`); observed on 2007 CXD4108 DSC-H3 | Medium (Sony convention; unverified on T90) |
| Kernel entry / machine type | `arch/arm/kernel/head.S`: `ldr r1, =MACH_TYPE_CXD4115`; `arch/arm/tools/mach-types` includes `cxd4115`; `arch/arm/mach-cxd4115/Makefile.boot`: `zreladdr = CONFIG_CXD4115_PHYS_OFFSET + 32768` = `0x10608000`, `params_phys = +256` = `0x10600100`, `initrd_phys = +8388608` = `0x10800000` | High (from shipped source) |
| BootRAM handoff | `include/asm-arm/arch-cxd4115/bootram.h`: `CXD4115_BOOTRAM_BASE = 0xfff00000` (32 KiB), `CXD4115_BOOTRAM_WORKAREA = 0x7d00` for CXD4115 (`0x9f00` for CXD4120), `CXD4115_BOOTRAM_VECTOR = 0x0010`, `CXD4115_BOOTRAM_FLAG = 0x0021`, `CXD4115_SUSPEND_WORKAREA = 0x4000` | High |
| Memory map | `CONFIG_CXD4115_PHYS_OFFSET=0x10600000`; `mem=122M` → end `0x18000000`; `memmap=0x605A000@0x11FA6000` reserves 96.35 MiB (`0x11FA6000..0x18000000`) for RTOS/DSP/imaging; Linux usable ≈25.65 MiB; `initrd=0x1082E000,0x004ff000` ≈5.0 MiB | High (kernel config) |
| Initrd → /linuxrc | `CONFIG_BLK_DEV_INITRD=y`, `CONFIG_BLK_DEV_RAM=y`, `CONFIG_CRAMFS=y`, `CONFIG_EXT2_FS=y`, `CONFIG_VFAT_FS=y`, Sony GPL BusyBox 1.4.2 | High |
| Runtime OS split | OpenMemories: CXD4115 "runs both Linux and the AV real time operating system (µITRON RTOS)" on its ARM cores; SA DSP runs "sabin" programs | High |

### Address map (from `include/asm-arm/arch-cxd4115/platform.h`)

| Region | Base | Notes |
|---|---|---|
| AHB (EMC, DMAC0, CF, PCI) | `0x78000000` | USB controller MUSBMHDRC at `0x78020000` (`drivers/usb/mcd`) |
| APB0 (timers, SIO) | `0x7a000000` | UART/SIO (`ttyAM0` console) |
| APB1 (`CXD4115_APB1_BASE`) | `0x7a400000` (`APB_BASE + 0x400000`) | Sony peripheral block |
| APB2 (`CXD4115_APB2_BASE`, PRC at `+0x03200`) | `0x7a800000` (`APB_BASE + 0x800000`) | Power/clock/reset control |
| APB3 (`CXD4115_APB3_BASE`) | `0x7ac00000` (`APB_BASE + 0xc00000`) | Sony peripheral block |
| BootRAM (32 KiB) | `0xfff00000` | Bootloader↔kernel/SMP vector workarea, suspend resume code |
| MPCore SCU / GIC / local timer | `0xfff0d000` (+`0x0000`/`0x0100`/`0x0600`/`0x1000`) | ARM11 MPCore interrupt controller |
| SDRAM physical start | `0x10600000` | 122 MiB declared to Linux, 128 MiB-class DDR |

*(All base addresses are literal `CXD4115_*_BASE` definitions from `include/asm-arm/arch-cxd4115/platform.h`.)*

---

## 2. Operational pipelines (what runs when the camera is used)

### 2.1 Capture / ISP pipeline
```
Super HAD CCD 1/2.3" (12.4M total / 12.1M effective, interlace)
  → CXD4115 BIONZ front-end/ISP (14-bit DXP + SRC)
  → SA DSP "sabin" real-time processing + µITRON AV control
  → shared SDRAM frame buffers (reserved region)
  → Linux userspace: JPEG encoding / MP4 (1280×720@30fps) → ~11 MB internal memory or Memory Stick Duo
```
**Verified:** sensor specs, BIONZ, 14-bit DXP/SRC, JPEG/MP4 720p from Sony's official spec. **High:** SA DSP/µITRON from OpenMemories. **Unknown:** exact DMA channel assignments, µITRON↔Linux IPC mechanism, buffer addresses, JPEG/MP4 encoder implementation (hardware block vs. software).

### 2.2 User interface / display pipeline
```
Touch panel + physical buttons (CXD4115_GPIO / cxd4115_gpio.c)
  → Linux input (CONFIG_INPUT=y, CONFIG_INPUT_EVDEV=y)
  → Sony camera UI application (unknown name/framework)
  → 3.0" 16:9 TFT LCD, 230,400 dots via proprietary framebuffer/LCD driver (not in GPL kernel)
```
**Unknown:** LCD controller IC, touch controller IC, framebuffer driver (`/dev/fb*` existence and format), GPIO key map, UI framework (do not assume Kinoma FSK from the older DSC-H3).

### 2.3 USB mode pipeline (directly observed)
```
USB 2.0 Hi-Speed multi-terminal (AV/USB/DC IN)
  → MUSBMHDRC OTG gadget (drivers/usb/mcd + drivers/usb/gcore)
  → Sony descriptor table selects active configuration:
       PTP: 054c:0343, bcdDevice 1.00, Imaging 6/1/1,
            bulk 0x01 OUT / 0x82 IN (512 B), intr 0x83 IN (32 B, bInterval 7)
       MSC: 054c:0340, bcdDevice 4.00, Mass Storage 8/5/80 (SFF-8070i),
            bulk 0x81 IN / 0x02 OUT (512 B)
  → runtime disconnect/reconnect on mode switch (observed at 13:43:21 / 13:44:18)
```
`usb_gcore_desc.c` explicitly supports selecting `idVendor`/`idProduct`/`bcdDevice`/string tables and overriding `iSerialNumber`, which explains how both modes expose the same serial `D47A602295A7` from one physical port. The mode switch itself was performed by the user; **no vendor-specific debug/recovery USB mode was seen**.

### 2.4 Power / suspend pipeline
- `CONFIG_PM=y`, `CONFIG_SNSC_SAFE_SUSPEND=y`, `CONFIG_SNSC_DEFERRED_RESUME=y`; `arch/arm/mach-cxd4115/pm.c`, `sleep.S` uses 32 KiB BootRAM at `0xfff00000 + 0x4000` for resume while SDRAM is off.
- Sony spec: NP-BD1 3.6 V / AC 4.2 V, ~1.2 W, ~1.4 s startup.
- **Unknown:** PMIC part number and rail sequencing (sibling DSC-HX1 uses MB95005ABGL "Charon" — not confirmed for T90).

---

## 3. Update / recovery path (observed and documented)

- **Observed:** Only two USB personalities (PTP `054c:0343`, Mass Storage `054c:0340`). Neither exposes a raw firmware-update mode, serial console, JTAG-over-USB, or vendor recovery PID. `ma1co/Sony-PMCA-RE` `pmca/usb/sony.py` lists separate Sony `SENSER` (`054c:02a9`, `054c:0336`) and `UPDATER` (`054c:033a`, `054c:03e2`) USB PIDs — **none appeared on this unit**.
- **Documented (family):** Sony `.DAT` → `.FDAT` (`UDTRFIRM`) update packages carry `firmware.tar` + `updater.img`; `updater.img` typically boots a minimal Linux environment on the camera to write NAND partitions, with `EXBL`/`INFO` bootloader headers. CXD4115 models supported by `fwtool.py` include DSC-HX5V/TX7/TX5/WX5/NEX-3/NEX-5/SLT-A33; **DSC-T90 is not in that table**, so its update path (if any) is unverified.
- **Hardware recovery:** No JTAG/SWD header or UART pads were identified non-invasively; `ttyAM0` exists in the kernel config (115200 8N1, `CONSOLE_SILENT`) but is not exposed over USB. Physical PCB inspection of a donor unit would be required to locate test points.

---

## 4. Safe development boot path (conceptual, not executed)

1. **Do not** attempt any update command, `EXBL` write, `updater.img` boot, or NAND write on the only working camera.
2. Obtain a **donor DSC-T90** and perform a **read-only NAND dump** via external adapter/test-point clinic or a nondestructive service interface (if one exists). Verify dump integrity with multiple reads and SHA-256.
3. Analyze the dump offline: `EXBL`/`INFO` header, partition table, `vmlinux`, `initrd.img`, rootfs, µITRON/DSP binaries, signature checks.
4. Only after a verified backup and a reproducible **external/unsigned boot path** (or a documented loader exploit on the donor) should any custom kernel be loaded — initially via initrd/tmpfs **without touching internal NAND**.
5. Verify UART/serial console access on the donor board before attempting kernel development, since the production `ttyAM0` console is silent and no USB debug interface exists.

---

## 5. Unresolved boot questions

- Exact NAND size, geometry, partition offsets, and filesystem types on DSC-T90.
- Whether the stage-1/bootloader verifies RSA/signature or checksums on `vmlinux`/`initrd.img`/rootfs.
- Whether a hidden Sony service/senser mode exists for DSC-T90 (not enumerated in USB modes seen; do not execute undocumented commands to find out).
- Whether any JTAG/SWD/UART pads are populated on the T90 mainboard.
- µITRON↔Linux boot order and inter-core communication/Shared memory layout.

---

## 6. Sources

1. Sony GPL kernel for DSC-T90 group: `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz` — files: `Makefile`, `.config`, `arch/arm/kernel/head.S`, `arch/arm/boot/Makefile`, `arch/arm/mach-cxd4115/{Makefile.boot,target_init.c,sleep.S,pm.c,core.c,platsmp.c}`, `arch/arm/mach-cxd41xx/sonymisc.c`, `include/asm-arm/arch-cxd4115/{platform.h,bootram.h,memory.h}`, `drivers/usb/mcd/*`, `drivers/usb/gcore/usb_gcore_desc.c`.
2. `ma1co/fwtool.py`: `https://raw.githubusercontent.com/ma1co/fwtool.py/master/fwtool/sony/bootloader.py`, `fdat.py`, `devices.yml`.
3. `ma1co/Sony-PMCA-RE`: `https://raw.githubusercontent.com/ma1co/Sony-PMCA-RE/master/pmca/usb/sony.py`.
4. OpenMemories hardware docs: `https://openmemories.readthedocs.io/hardware.html`.
5. `resname/sony-dsc-h3-movie-zoom/docs/findings.md` (sibling analogue only).
6. Live evidence: `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`, `evidence/sony_gpl_dsc_w290_kernel_config`.
