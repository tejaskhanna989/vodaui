# Sony Cyber-shot DSC-T90 — Next Steps & Final Summary

**Investigation date:** 2026-12-29  
**Mode:** READ-ONLY. Throughout this investigation: **no firmware flashing, no writes to camera storage, no formatting/repartitioning, no undocumented firmware-update commands, no bootloader unlock, no mode switching by the investigator** (the PTP→Mass Storage reconnect at 13:44 was performed by the user). All original camera data remains intact.

---

## 1. Final summary of findings

| Question | Answer | Confidence |
|---|---|---|
| **Confirmed existing OS** | **Sony embedded Linux 2.6.22.19-alp** (ARM) co-resident with a **µITRON AV RTOS** and **SA DSP "sabin"** firmware; BusyBox 1.4.2-era userland. Not Android, not RTOS-only. | **Verified** (Sony OSS page explicitly lists DSC-T90 + GPL kernel/BusyBox sources), **High** (runtime split) |
| **Firmware version** | **Unknown on this unit.** USB `bcdDevice 1.00` (PTP) / `4.00` (MSC) are gadget release numbers, not firmware build. Sony GPL kernel source is dated **2009-02-23** (2.6.22.19-alp). | **Unknown** (version), **Verified** (source generation) |
| **Exact processor / architecture** | **Sony CXD4115 BIONZ SoC**, **2× ARM11 MPCore (ARMv6K, 32-bit ARM, no NEON)**, **132 MHz** in Sony's `.config` (156 MHz option in Kconfig). Shared x86-like address map from `platform.h`; 122 MiB RAM declared to Linux with ~96.35 MiB reserved → ~25.65 MiB Linux-usable. | **High** |
| **Hardware inventory** | Super HAD CCD 1/2.3" 12.4M total/12.1M effective interlace; Carl Zeiss Vario-Tessar 4× f=6.18–24.7 mm F3.5–4.6 optical IS; BIONZ + 14-bit DXP/SRC; 3.0" 16:9 230,400-dot Clear Photo LCD Plus **touch panel**; ~11 MB internal memory + Memory Stick Duo/PRO Duo/PRO-HG Duo; JPEG + MP4 1280×720@30fps; Hi-Speed USB 2.0 on multi-terminal (AV/USB/DC IN); mic + speaker; NP-BD1 3.6 V / AC 4.2 V, ~1.2 W; 93.6×57.2×15.0 mm, ~151 g; ~1.4 s startup. USB: MUSBMHDRC OTG gadget, `054c:0343` PTP / `054c:0340` MSC, serial `D47A602295A7`. **Unknown:** discrete IC IDs (DRAM/NAND MCP, PMIC, LCD/touch/audio codec, CCD part), NAND size/layout, GPIO map, GPU (none identified). | **Verified** (Sony spec + live USB), **High** (SoC/gadget), **Unknown** (discrete ICs) |
| **Bootloader findings** | Proprietary NAND bootloader (Sony `EXBL`/`INFO` header convention on CXD4108–CXD4115 generation) loads `vmlinux` + ~5.0 MiB `initrd.img` into SDRAM at `PHYS_OFFSET=0x10600000`, passes `MACH_TYPE_CXD4115` + BootRAM workarea (`0xfff00000`), `console=ttyAM0,115200n8` (silent), `root=/dev/ram0 init=/linuxrc`. **No unlocked/fastboot/recovery/senser/updater/JTAG/UART interface observed over USB.** Exact T90 NAND partition offsets and signature policy unknown. | **High** (kernel-side entry/map), **Medium** (`EXBL` on T90), **Verified** (no debug USB) |
| **Android feasibility** | **Not feasible** (practically infeasible): ARMv6K/no NEON, 2.6.22 kernel without Binder/Ashmem, ~25 MiB Linux RAM, no GPU/framebuffer/touch driver or Android HAL, locked bootloader, 11 MB internal storage. Later Sony Android cameras use much newer Cortex-A5 CXD90014/CXD90027GF SoCs. | **High** |
| **Linux feasibility** | **Linux already runs.** Custom headless Linux (same 2.6.22.19-alp base, initrd + BusyBox shell + serial console) is **plausible on donor hardware** after NAND dump + boot/UART access. Working LCD/touch/audio/camera Linux needs closed Sony modules/µITRON/DSP RE (**Low**). Mainline 5.x/6.x Linux (**Very low**). | **High** |
| **Biggest technical blockers** | (1) No USB bootloader/debug/recovery interface; (2) unknown NAND layout + signature policy; (3) ARMv6K/2.6.22/~25 MiB Linux RAM unsuitable for Android; (4) closed display/touch/audio/PMIC/ISP drivers tied to µITRON + SA DSP; (5) no UART/JTAG located; (6) no firmware dump or public T90 updater. | **High** |
| **Recommended first development milestone** | **Read-only evidence acquisition on a donor unit:** obtain a complete verified NAND dump + DSC-T90 Level-2 service manual/teardown chip IDs, then locate `ttyAM0` UART and boot a custom initrd **on the donor without writing the working camera's NAND** — i.e. first milestone = *"read-only firmware dump + offline `EXBL`/`vmlinux`/`initrd.img` extraction + donor serial console bring-up"*. | **Recommended** |

---

## 2. Immediate safe next steps (no modifications to the camera)

1. **Capture read-only PTP `GetDeviceInfo`** (only if the user chooses to put the camera back in PTP mode):
   - Avoid `gvfs-gphoto2-volume-monitor` contention (it previously caused `gphoto2 --summary` error `-53`).
   - Read-only `gphoto2 --summary --debug` (or direct PTP `GetDeviceInfo`, opcode `0x1001`, no write/config opcodes) → obtain `FirmwareVersion`, vendor extension, and `OperationsSupported`.
   - Expected benefit: may resolve the **exact installed firmware version** with zero risk.
2. **Collect public documentation without touching the device:**
   - Download the **SONY DSC-T90 LEVEL-2 VER-1.1** service manual (63 pages, 5.3 MB, `elektrotanya.com/sony_dsc-t90_level-2_ver-1.1.pdf/download.html`) or equivalent archive → block diagram, IC identities, test points, service-mode notes.
   - Inspect frames of the published DSC-T90 teardown videos (`youtube.com/watch?v=yJh1UMqXCok`, `LfijyjHfn8c`) for silkscreened chip markings (DRAM/NAND MCP, PMIC, LCD/touch, audio codec).
   - Re-check Sony support downloads pages via a browser for any published DSC-T90 firmware updater (direct `curl` got HTTP 403).
3. **Preserve all session evidence** (`evidence/` folder) and keep the working unit in its current state; do not attempt driver loading, MSC LUN writes, or undocumented service commands to "probe" it.

## 3. Medium-term path (donor hardware only)

| Step | Action | Read-only / risk note |
|---|---|---|
| 1 | Acquire a **donor** DSC-T90 (working unit stays untouched) | Never flash the primary camera |
| 2 | Full **read-only NAND dump** (external programmer/test-point service) with 2× read + SHA-256 verification | Dump only; no erase/program |
| 3 | Offline analysis: `fwtool.py` `bootloader.py` (`EXBL`/`INFO`), `fdat.py`, `binwalk`; extract `vmlinux`, `initrd.img`, rootfs, µITRON/DSP blobs, calibration data | Offline, zero device risk |
| 4 | Check bootloader signature/checksum policy and identify UART/JTAG pads from schematics/PCB | Donor only |
| 5 | Build Sony 2.6.22.19-alp with preserved `.config` using a legacy ARMv6K cross-toolchain; verify image format against dump | Offline |
| 6 | **First development milestone:** boot custom initrd via donor boot path (no NAND write), get `ttyAM0` shell, dump `/proc/cpuinfo`, `/proc/meminfo`, USB gadget state | Donor only; no writes to internal NAND |
| 7 | Evaluate incremental driver work (framebuffer/touch/power) only if steps 1–6 succeed and closed modules can be loaded/reimplemented | Long-term research project |

## 4. Explicitly out of scope / forbidden on the working unit

- Flashing or modifying firmware, NAND partitions, or bootloader.
- Running Sony updater/senser commands or undocumented PTP/MSC vendor opcodes (`0x7a` ExtCmd, `0x9280`/`0x9281` DiExtCmd, etc.) on the physical unit.
- Formatting, repartitioning, or writing to the Mass Storage LUN or Memory Stick.
- Writing kernel modules/drivers to the camera or forcing `usb-storage` bind to probe writes.

---

## 5. Report index

| File | Contents |
|---|---|
| `HARDWARE_REPORT.md` | USB-described hardware, SoC/CPU/RAM/flash, verified vs. estimated/unknown component inventory |
| `EXISTING_OS_REPORT.md` | Confirmed Linux 2.6.22.19-alp + µITRON + SA DSP, userspace, filesystems, version status |
| `FIRMWARE_ANALYSIS.md` | Sony GPL kernel config/customizations, FDAT/DAT/EXBL format context, USB evidence |
| `BOOT_ARCHITECTURE.md` | Reconstructed boot chain, address/memory map, capture/UI/USB/power pipelines, safe boot path |
| `ANDROID_FEASIBILITY.md` | Android infeasibility with ISA/kernel/RAM/GPU/bootloader reasoning |
| `LINUX_FEASIBILITY.md` | Tiered Linux feasibility (headless vendor kernel → full drivers → mainline) |
| `UNKNOWN_BLOCKERS.md` | Ranked technical blockers, complete unresolved-question inventory |
| `NEXT_STEPS.md` | This summary + safe read-only next actions + donor-only development roadmap |

**Evidence files:** `evidence/usb_mass_storage.txt` (live `lsusb -v` + sysfs), `evidence/kernel_log.txt` (live `journalctl -k` USB timeline), `evidence/sony_gpl_dsc_w290_kernel_config` (Sony's shipped `.config` for the DSC-T90 group).

**Key sources:** `https://oss.sony.net/Products/Linux/DI/category01.html`, `https://oss.sony.net/Products/Linux/DI/DSC-W290.html`, `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz`, `https://www.sony.jp/cyber-shot/products/DSC-T90/spec.html`, `https://openmemories.readthedocs.io/hardware.html`, `https://github.com/ma1co/fwtool.py`, `https://github.com/ma1co/Sony-PMCA-RE`, `https://raw.githubusercontent.com/resname/sony-dsc-h3-movie-zoom/main/docs/findings.md` (sibling reference only).
