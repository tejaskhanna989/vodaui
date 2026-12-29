# Sony Cyber-shot DSC-T90 — Android Feasibility Assessment

**Investigation date:** 2026-12-29  
**Mode:** READ-ONLY investigation; no changes made to the device.  
**Verdict:** **Not feasible as a practical Android port.** Android on this hardware is blocked at the CPU ISA, kernel, memory, graphics, and bootloader levels. Even a historical Android 2.x-class experiment would require donor hardware, a NAND/bootloader dump, a custom boot path, and reverse engineering of closed display/touch/power drivers — far beyond a "port" and with no realistic path to a usable UI or camera app.

---

## 1. Hardware/OS facts that govern Android feasibility

| Requirement | DSC-T90 reality | Evidence | Impact |
|---|---|---|---|
| CPU ISA | **2× ARM11 MPCore, ARMv6K, no NEON** (`CONFIG_CPU_V6=y`, `CONFIG_CPU_32v6K=y`, `# CONFIG_ARM_THUMB is not set` in `cxd4115_set_defconfig`) | Sony GPL `.config`, `arch/arm/mach-cxd4115/Kconfig`, OpenMemories `CXD4115` row | Modern Android requires ARMv7-A (with NEON) or ARMv8-A; AOSP toolchains/kernels dropped ARMv6 years ago. Only ancient Android 2.2/2.3 era ever supported ARMv6-class CPUs. |
| Kernel | **Linux 2.6.22.19-alp** with Sony `SNSC` patches; `mach-cxd4115` never mainline | Sony `linux-kernel.tar.gz` | Android needs Binder, Ashmem, Alarmtimer, wake locks, cgroups, modern USB/PM, and a kernel version supported by the chosen AOSP branch — none present. |
| RAM available to Linux | `mem=122M` declared, but **`memmap=0x605A000@0x11FA6000` reserves ~96.35 MiB** for RTOS/DSP/imaging → **~25.65 MiB** Linux-usable in Sony's boot map, including ~5 MiB initrd | `CONFIG_CMDLINE` in Sony `.config` | Below the practical minimum for even early Android (~128 MiB+ system+data+zygote), unless the µITRON/DSP memory split is completely re-engineered — which would break camera/AV functions. |
| Graphics / display | **No GPU identified**; no mainline DRM/KMS or Android `hwcomposer`/`gralloc` HAL; 3.0" 230,400-dot LCD + touch controller IC unknown; no framebuffer driver in GPL kernel | Sony tarball `drivers/` (no GPU/fb driver); official Sony spec | Android's SurfaceFlinger requires a framebuffer/DRM device with dual buffering and hardware composition; without closed Sony LCD driver + HAL there is no display path. |
| Storage | Internal NAND of unknown size (only ~11 MB user memory exposed), FAT/ext2/CRAMFS; Memory Stick Duo | Sony spec, `.config` filesystems | Android needs ext4/f2fs + `/data` + `/cache` partitions of usable size; no partition map available. |
| Camera / ISP | Super HAD CCD + CXD4115 BIONZ + SA DSP "sabin" + µITRON RTOS | Sony spec, OpenMemories | No Linux V4L2 driver, no Android Camera HAL; the existing capture pipeline is proprietary and tightly coupled to µITRON/DSP. |
| Bootloader / recovery | Proprietary Sony NAND bootloader (`EXBL`/`INFO`-style), no unlocked/fastboot interface, no observed recovery/senser USB PID; no JTAG/UART located | USB captures, `fwtool.py/bootloader.py`, `sony.py` | Cannot load an unsigned custom `boot.img`/kernel; no recovery mode to install Android. |
| Audience / upstream support | 2009 compact camera, 1.2 W, 151 g, no Wi-Fi/BT/GPS/accelerometer documented | Sony official spec | No community kernel/Android tree, no device maintainer, no upstream support. |

---

## 2. Comparison with real Sony Android cameras (to avoid false analogies)

Sony later shipped Android on BIONZ-derived SoCs, but on **much newer hardware**:
- `CXD90014` (4× ARM Cortex-A5), e.g., ILCE-7 / ILCE-6000 / DSC-RX100M3 / ILCE-QX1 (2013–2014) — ARMv7-A, modern kernel, Android apps via Sony's Smart Remote/PlayMemories Apps (`fwtool.py` `apps: '1.1'`–`'2.8'`, `devices.yml`).
- `CXD90027GF` (quad Cortex-A5) in BIONZ X (2013).

These are **not** comparable to the 2009 CXD4115 ARM11 MPCore DSC-T90. The fact that some Sony cameras run Android is not evidence that this generation can.

---

## 3. What an "Android feasibility" path would actually require

A hypothetical (not recommended) Android 2.3-era port would need **all** of the following, none of which is available today:

1. **Donor DSC-T90** + complete read-only NAND dump (bootloader, kernel, initrd, rootfs, µITRON/DSP firmware, calibration data).
2. Reverse engineered / unlocked boot path (signature bypass or loader exploit) on the donor — no fastboot, no documented unlock.
3. Port Android Binder/Ashmem/wakelocks + early Android userland onto Linux 2.6.22.19-alp (or forward-port `mach-cxd4115` to a 2.6.35/3.4 Android kernel).
4. Rework the memory split: free ≥64–128 MiB from the 96.35 MiB reserved RTOS/DSP region, while keeping µITRON/DSP functional or replacing them — effectively rewriting the camera's real-time core.
5. Reverse engineer closed LCD/touch/framebuffer, PMIC/battery/charging, and USB gadget drivers (or write new ones from sparse CXD4115 register headers).
6. Write Android HALs for display, input, audio, camera (CCD/BIONZ), storage — none exist.
7. Solve thermal/power budget (1.2 W, slim 15 mm body) and 11 MB internal storage.

**Estimate:** Multi-person-year research project on donor hardware with a high probability of failure; no path to a functional Android camera/UI. **Not a reasonable goal.**

---

## 4. Feasibility rating

| Aspect | Rating | Notes |
|---|---|---|
| Booting *any* Android userspace | **Very low / practically infeasible** | ARMv6K + 25 MB Linux RAM + 2.6.22 kernel + locked NAND bootloader |
| Android with working touchscreen UI | **Infeasible without closed Sony drivers** | No GPU/framebuffer/touch driver or HAL |
| Android with working camera/ISP | **Infeasible** | µITRON/DSP proprietary pipeline; no V4L2/Camera HAL |
| Daily-usable Android device | **Infeasible** | Power, storage, RAM, peripherals, no wireless |

**Recommendation:** Do **not** pursue Android. Set the development goal to **embedded Linux on the existing 2.6.22.19-alp base** (see `LINUX_FEASIBILITY.md`), starting with a donor unit, NAND dump, and read-only serial console bring-up.

---

## 5. Sources

1. Sony GPL kernel for DSC-T90 group: `.config`, `arch/arm/mach-cxd4115/Kconfig`, `Makefile` (`https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz`; evidence copy `evidence/sony_gpl_dsc_w290_kernel_config`).
2. Sony OSS listing naming DSC-T90: `https://oss.sony.net/Products/Linux/DI/DSC-W290.html`.
3. OpenMemories hardware docs: `https://openmemories.readthedocs.io/hardware.html` (CXD4115 = 2× ARM11 MPCore, Linux + µITRON + SA DSP).
4. Sony Japan DSC-T90 official specs: `https://www.sony.jp/cyber-shot/products/DSC-T90/spec.html`.
5. `ma1co/fwtool.py` `devices.yml`: `https://raw.githubusercontent.com/ma1co/fwtool.py/master/devices.yml` (CXD90014 Android-era cameras for contrast).
6. Live evidence: `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`.
