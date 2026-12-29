# Sony Cyber-shot DSC-T90 — Hardware Report

**Investigation date:** 2026-12-29  
**Mode:** READ-ONLY. No firmware flashing, no writes to camera storage, no mode switching by the investigator, no undocumented command execution on the device.  
**Physical device:** Sony Cyber-shot DSC-T90 connected over USB (`bus 003, port 3-1.3`, serial `D47A602295A7`).  
**Confidence legend:** `Verified` = directly observed on this unit or in an official Sony source explicitly naming DSC-T90; `High` = official Sony GPL source for the DSC-T90 firmware package plus independent reverse-engineering documentation naming DSC-T90; `Medium` = strong sibling/generation inference, not confirmed on this exact unit; `Unknown` = no evidence found.

---

## 1. Executive hardware summary

| Item | Finding | Confidence |
|---|---|---|
| Main SoC / BIONZ generation | **Sony CXD4115** (BIONZ, used in DSC-T90 per OpenMemories hardware table; Sony's GPL kernel `.config` for the DSC-T90 group sets `CONFIG_ARCH_CXD4115=y`) | High |
| CPU cores / ISA | **2× ARM11 MPCore, ARMv6K (32-bit ARM)**, no NEON; kernel builds with `CONFIG_CPU_V6=y`, `CONFIG_CPU_32v6K=y`, MPCORE SCU/GIC at `0xFFF0D000` | High |
| CPU clock (kernel config) | **132 MHz** (`CONFIG_CXD4115_CPUCLK=132000000`; 156 MHz also selectable in CXD4115 Kconfig) | High (build config), not independently measured on silicon |
| On-chip DSP | **Sony SA DSP** executing "sabin" programs; shares memory with ARM cores (CXD4115 family) | Medium (family) |
| RAM | **~128 MiB class**; Sony's `.config` boots Linux with `mem=122M` at `PHYS_OFFSET=0x10600000`, reserving `0x605A000` (~96.35 MiB) at `0x11FA6000` for non-Linux use. Linux heap ≈25.6 MiB in that map. DRAM/NAND usually PoP/MCP stacked under the SoC | High for boot map; Medium for physical chip size |
| Internal non-volatile storage | Internal NAND (exact capacity/geometry unknown); **~11 MB user-accessible internal memory** per Sony spec; Memory Stick Duo / PRO Duo / PRO-HG Duo slot | Verified (user memory/media); High (NAND presence) |
| Image sensor | **Sony Super HAD CCD, 1/2.3", 12.40 MP total / 12.10 MP effective, interlace scan** | Verified (Sony official) |
| Lens | Carl Zeiss Vario-Tessar, 10 groups / 12 elements (4 aspherical, 1 prism), 4× optical zoom, f=6.18–24.7 mm (35–140 mm eq.), F3.5–4.6, optical stabilization, optical zoom available during movie recording | Verified (Sony official) |
| Image processing features | BIONZ, 14-bit DXP + SRC (Super Resolution Converter), Clear RAW NR | Verified (Sony official) |
| Display | 3.0" 16:9 TFT, **230,400 dots**, Clear Photo LCD Plus, **touch panel** | Verified (Sony official) |
| LCD/touch controller IC | Unknown (not in public GPL kernel; no schematic obtained) | Unknown |
| Video output / interfaces | Multi-terminal: AV out / USB 2.0 Hi-Speed / DC IN. No HDMI. | Verified (Sony official) |
| USB controller | On-chip Mentor Graphics **MUSBMHDRC OTG/gadget** (`drivers/usb/mcd`, base `0x78020000`, Sony driver `2.00FF10`) | High |
| GPU / hardware 3D | **None identified.** CXD4115 generation Sony compacts have no known GPU; no OpenGL ES / framebuffer acceleration driver in GPL source | High (absence in source), Unknown (discrete IC) |
| Audio | Built-in microphone and speaker, volume control; MP4 (MPEG-4) movie recording | Verified (Sony official) |
| Audio codec IC | Unknown | Unknown |
| Power | NP-BD1 InfoLithium D Li-ion battery (DC 3.6 V) / DC 4.2 V AC adapter; ~1.2 W; ~220 shots / ~110 min stills, ~80 min video (CIPA) | Verified (Sony official) |
| Power management IC | Unknown for T90. Same GPL firmware group includes DSC-HX1 with **MB95005ABGL ("Charon")** power IC; not proof for T90 | Unknown (Medium for sibling) |
| Buttons / controls | Touch panel + physical controls implied by Sony's manual (shutter, zoom, playback, power); GPIO block `CXD4115_GPIO` exists in kernel; exact button-to-GPIO map unknown | Verified (touch), Unknown (GPIO map) |
| Dimensions / mass | 93.6 × 57.2 × 15.0 mm (thinnest 13.9 mm excluding lens cover), ~151 g incl. NP-BD1 + Memory Stick Duo, ~128 g body only | Verified (Sony official) |
| Startup time | ~1.4 s power-on; ~0.012 s release lag; ~1.8 s shot-to-shot | Verified (Sony official) |

---

## 2. Directly observed USB hardware (this physical unit)

Two USB configurations were observed on the same port `3-1.3`, same serial `D47A602295A7`. The switch at 13:44 was performed by the user (PTP → Mass Storage); the investigator did not switch modes.

### 2.1 PTP mode (observed 13:42:05–13:43:21)

Captured earlier in this session with `lsusb`, `lsusb -v`, and `/sys/bus/usb/devices/3-1.3`:

- `Bus 003 Device 007: ID 054c:0343 Sony Corp. DSC-T90`
- `bcdUSB 2.00`, negotiated **High Speed 480 Mbps**, `bMaxPacketSize0 64`
- `idVendor 0x054c`, `idProduct 0x0343`, `bcdDevice 1.00`
- Strings: `iManufacturer=Sony`, `iProduct=DSC-T90`, `iSerial=D47A602295A7`
- Interface: Class 6 (Imaging), SubClass 1 (Still Image Capture), Protocol 1 (PTP), 3 endpoints:
  - Bulk OUT `0x01`, Bulk IN `0x82`, max packet 512 B
  - Interrupt IN `0x83`, max packet 32 B, `bInterval 7`
- `bmAttributes 0xc0` (self-powered), `MaxPower 2mA`
- `gphoto2 --auto-detect` → `Sony DSC-W130 (PTP mode) usb:003,007` (libgphoto2 maps `0x054c:0x0343` to a shared Sony compact PTP PID; this is a driver table alias, **not** a model identification error by the camera).
- `gphoto2 --summary` → `-53 Could not claim the USB device` because `gvfs-gphoto2-volume-monitor` already held the interface. `mtp-detect` → `No raw devices found.` (PTP, not MTP).

**Important:** `bcdDevice 1.00` (PTP) and `4.00` (Mass Storage) are USB device release numbers reported by the USB gadget, **not** the camera firmware version.

### 2.2 Mass Storage mode (observed from 13:44:18; current state at 13:56)

Evidence file: `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`.

```
$ lsusb -v -d 054c:0340
Bus 003 Device 010: ID 054c:0340 Sony Corp. DSC-T90
Negotiated speed: High Speed (480Mbps)
  bcdUSB               2.00
  idVendor           0x054c Sony Corp.
  idProduct          0x0340 DSC-T90
  bcdDevice            4.00
  iManufacturer           1 Sony
  iProduct                2 DSC-T90
  iSerial                 3 D47A602295A7
  bNumConfigurations      1
  bNumInterfaces          1
  bmAttributes         0xc0  (Self Powered)
  MaxPower                2mA
    bInterfaceClass         8 Mass Storage
    bInterfaceSubClass      5 SFF-8070i
    bInterfaceProtocol     80
    bNumEndpoints           2
    EP 0x81 IN  Bulk, 512 bytes
    EP 0x02 OUT Bulk, 512 bytes
```

`sysfs` read: `idVendor=054c`, `idProduct=0340`, `bcdDevice=0400`, `manufacturer=Sony`, `product=DSC-T90`, `serial=D47A602295A7`.

No kernel driver bound (`/sys/bus/usb/devices/3-1.3/3-1.3:1.0/driver` absent), no `/dev/sdX` created for the camera; host has no `usb-storage` module available and no root privileges, so the presented LUN was **not** accessed. This is consistent with read-only compliance.

### 2.3 Kernel USB timeline (`journalctl -k`)

```
Dec 29 13:42:05 ... usb 3-1.3: new high-speed USB device number 7 using ehci-pci
Dec 29 13:42:05 ... New USB device found, idVendor=054c, idProduct=0343, bcdDevice= 1.00
Dec 29 13:42:05 ... Product: DSC-T90 / Manufacturer: Sony / SerialNumber: D47A602295A7
Dec 29 13:43:21 ... usb 3-1.3: USB disconnect, device number 7
Dec 29 13:44:18 ... new high-speed USB device number 8 using ehci-pci
Dec 29 13:44:18 ... New USB device found, idVendor=054c, idProduct=0340, bcdDevice= 4.00
Dec 29 13:45:42 ... disconnect device 8; reconnect device 9 (0340)
Dec 29 13:45:45 ... disconnect device 9; reconnect device 10 (0340, current)
```

No serial/ttyACM/ttyUSB device, no CDC/UART interface, no vendor-specific recovery interface, and no debug descriptor were enumerated in either mode.

---

## 3. Processor / SoC evidence chain

1. **Sony OSS source distribution (primary):** `https://oss.sony.net/Products/Linux/DI/DSC-W290.html` states `Model/Module : DSC-W290, DSC-T900, DSC-T90, DSC-W270, DSC-W275, DSC-H20, DSC-HX1` and provides `linux-kernel.tar.gz`.
2. **Sony GPL kernel tarball** (`https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz`, 27,838,828 bytes, timestamp 2009-02-23). The bundled `.config` (copy in `evidence/sony_gpl_dsc_w290_kernel_config`) contains:
   ```
   VERSION = 2, PATCHLEVEL = 6, SUBLEVEL = 22, EXTRAVERSION = .19
   EXTRAVERSION := $(EXTRAVERSION)-alp
   CONFIG_ARCH_CXD4115=y
   # CONFIG_ARCH_CXD4120 is not set
   CONFIG_ARCH_CXD4115BASED=y
   CONFIG_CXD4115_CPUCLK_132MHZ=y
   CONFIG_CXD4115_CPUCLK=132000000
   CONFIG_CXD4115_PHYS_OFFSET=0x10600000
   CONFIG_CPU_32=y
   CONFIG_CPU_V6=y
   CONFIG_CPU_32v6K=y
   CONFIG_MPCORE_GIC_INIT (arch/arm/mach-cxd4115/Kconfig: "Boot CPUID (0-3)")
   ```
   `include/asm-arm/arch-cxd4115/platform.h` defines `CXD4115_MPCORE_BASE 0xfff00000+0xd0000` (SCU/GIC/local timer), consistent with ARM11 MPCore.
3. **OpenMemories hardware documentation** (`https://openmemories.readthedocs.io/hardware.html`): table row `CXD4115 | 2x ARM11 MPCore | Ortus / Elvis? | Feb. 2009 | DSC-T90, DSC-HX5, NEX-3, SLT-A33, …`. It also states the BIONZ SoC runs Linux and an AV µITRON RTOS on its ARM cores, and contains an on-chip SA DSP running "sabin" programs.
4. **Corroboration:** `fwtool.py` (`devices.yml`) lists CXD4115 as an `FDAT` architecture shared by DSC-HX5V, DSC-TX5/TX7, NEX-3/5, SLT-A33/A55; CXD4115 codec capability is 720p/30fps — matching DSC-T90's 1280×720/30fps spec. DSC-T90 itself has **no** entry in `fwtool.py/devices.yml` (no known public firmware updater).

**Conclusion:** The exact processor is the **Sony CXD4115 BIONZ SoC with 2× ARM11 MPCore (ARMv6K)**. Confidence: **High**. Clock speed 132 MHz is from Sony's shipped kernel config for this model group (High confidence for config, Medium for on-device silicon verification).

---

## 4. Memory and storage analysis

### 4.1 RAM

Literal boot command line from Sony's `.config` for the DSC-T90 group:

```
CONFIG_CMDLINE="console=ttyAM0,115200n8 ip=on mem=122M memmap=0x605A000@0x11FA6000 initrd=0x1082E000,0x004ff000 root=/dev/ram0 init=/linuxrc rw"
```

- `mem=122M` from `PHYS_OFFSET=0x10600000` reaches `0x18000000` (122 MiB), matching `memory.h` comment `DDR0(MAX128MB): 0x10000000-0x17ffffff`.
- `memmap=0x605A000@0x11FA6000` reserves 96.35 MiB (`0x11FA6000..0x18000000`) — consistent with a separate memory region for the AV RTOS / DSP / reserved buffers; Linux-visible non-reserved region is ~25.65 MiB (`0x10600000..0x11FA6000`), with a ~5.0 MiB initrd at `0x1082E000`.
- Physical DRAM is likely a PoP/MCP stacked package (OpenMemories notes DRAM and NAND are typically combined in an MCP stacked on the BIONZ SoC), so no discrete DRAM chip ID can be asserted without a teardown.

**Report as:** ~122 MiB declared to Linux / 128 MiB-class DRAM (High confidence in kernel boot map; Medium confidence in total physical DRAM). Usable Linux heap in this specific map ≈25.6 MiB.

### 4.2 Flash / user storage

- Sony official spec: internal memory **~11 MB**, plus Memory Stick Duo / PRO Duo / PRO-HG Duo.
- CXD4115 generation Sony cameras use internal NAND flash with multiple partitions (bootloader/kernel/initrd/updater/rootfs/config/calibration). **The DSC-T90 partition table, NAND size, and filesystem layout are unknown** (no flash dump, no service manual schematic obtained).
- Sibling reference only (do **not** apply to T90): DSC-H3 (CXD4108, 2007) had ~63 MB internal NAND `/dev/nflasha` with `8246` partition-table magic, vfat partitions for bootloader/rootfs/app and raw partitions for ISP firmware (`resname/sony-dsc-h3-movie-zoom/docs/findings.md`). This demonstrates the general design pattern but is unconfirmed on T90.

---

## 5. Subsystem inventory

| Subsystem | Verified facts | Source-level / sibling clues | Unknowns |
|---|---|---|---|
| Sensor & ISP | Super HAD CCD 1/2.3", 12.4M total / 12.1M effective, interlace; BIONZ; 14-bit DXP/SRC | CXD4115 integrates image processing/ISP functions; no separate front-end DFE listed for DSC-T90 in OpenMemories' DFE table (DFEs listed start at CXD9974 for NEX-3/SLT-A33) | Exact CCD part number (e.g., ICX…), board schematic |
| Lens / mechanical | Carl Zeiss Vario-Tessar 4×, optical IS, zoom during movie, ~1.4 s startup | GPIO driver `cxd4115-gpio` | Motor driver ICs, zoom/iris AF drive GPIOs |
| Display | 3.0" 16:9 TFT, 230,400 dots, Clear Photo LCD Plus, touch panel | GPL kernel has `CONFIG_INPUT=y`, `CONFIG_INPUT_EVDEV=y`; no LCD/touch driver in GPL tarball (closed module) | LCD driver IC, touch controller IC, bus (SPI/I2C/parallel), exact pixel resolution |
| Buttons | Touch panel; physical shutter/zoom/power/playback controls | `CXD4115_GPIO` / `cxd4115_gpio.c` | GPIO assignments, key matrix |
| USB | Hi-Speed USB 2.0 on multi-terminal (AV/USB/DC IN); PTP `054c:0343` and MSC `054c:0340` | `drivers/usb/mcd` MUSBMHDRC OTG/gadget driver `2.00FF10` at `0x78020000`; `drivers/usb/gcore` (USB event/OTG/gadget core); `CONFIG_USB_MCD_PORT_DESCRIPTOR="1:2,5,0.0,0.0,0x0:0:0.0:"` | VBUS switching / mode-select mechanism (USB cable/PC or menu) |
| Audio | Built-in mic + speaker, volume control, MP4 video | No audio codec driver in GPL tarball | Audio codec IC, I2S/SIO channel map |
| Power / battery | NP-BD1 InfoLithium D (DC 3.6 V), AC DC 4.2 V, ~1.2 W, CIPA 220 shots/110 min | `CONFIG_PM=y`, `CXD4115_DDR0_DPD`, `cxd4115_suspend/resume`; `CXD4115_SUSPEND_WORKAREA=0x4000` in BootRAM | PMIC part number (sibling HX1: MB95005ABGL "Charon"), charging IC, power rails |
| RTC | Clock/calendar feature in camera | `CONFIG_RTC_LIB=y`; power IC typically manages RTC in Sony cameras | RTC implementation |
| Wireless / GPU | No Wi-Fi, Bluetooth, HDMI, or GPU documented | — | None expected |

---

## 6. What is NOT verified and needs physical/teardown work

- Discrete chip IDs: DRAM/NAND MCP, PMIC, LCD driver, touch controller, audio codec, motor drivers, CCD part number.
- Board schematics, test points, JTAG/SWD pads, UART header availability (`ttyAM0` exists in kernel config but is not exposed on USB, and no external UART was observed).
- Exact internal NAND capacity, partition table, and bootloader signature/verification policy.
- Exact physical RAM size (inferred from `.config` boot map only).

**Safe way to improve this inventory without modifying the camera:** high-resolution teardown photos of a *donor* DSC-T90 (or published teardown video `youtube.com/watch?v=yJh1UMqXCok` / `LfijyjHfn8c`), and the public **SONY DSC-T90 LEVEL-2 VER-1.1** service manual (63 pages, 5.3 MB, listed on elektrotanya.com; not retrieved in this read-only pass due to a bot challenge).

---

## 7. Sources

1. Sony Japan official DSC-T90 specifications: `https://www.sony.jp/cyber-shot/products/DSC-T90/spec.html` (archived local copy `evidence/sources/sony_jp_spec.html`).
2. Sony OSS Source Code Distribution Service, camera index: `https://oss.sony.net/Products/Linux/DI/category01.html`; DSC-T90 group page: `https://oss.sony.net/Products/Linux/DI/DSC-W290.html`; kernel tarball: `https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz`.
3. OpenMemories hardware documentation: `https://openmemories.readthedocs.io/hardware.html`.
4. `ma1co/fwtool.py` `devices.yml`: `https://raw.githubusercontent.com/ma1co/fwtool.py/master/devices.yml`.
5. `ma1co/Sony-PMCA-RE` USB constants: `https://raw.githubusercontent.com/ma1co/Sony-PMCA-RE/master/pmca/usb/sony.py`.
6. `resname/sony-dsc-h3-movie-zoom/docs/findings.md` (sibling CXD4108 platform reference only): `https://raw.githubusercontent.com/resname/sony-dsc-h3-movie-zoom/main/docs/findings.md`.
7. Live USB/kernel logs on this host: `evidence/usb_mass_storage.txt`, `evidence/kernel_log.txt`.
