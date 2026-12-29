# VodaUI Architecture

VodaUI is a Linux-based camera OS foundation for Sony DSC-T90 (CXD4115 / ARM11 MPCore ARMv6K), designed around constrained embedded hardware. It is **not Android** and not a desktop Linux reskin.

## Layers
- **Kernel/base Linux**: Sony GPL 2.6.22.19-alp reference (DSC-W290/T90 group) + VodaUI config fragments/patches (`kernel/`).
- **Boot**: stock-bootloader-compatible reference only (`boot/`, `BOOT_ARCHITECTURE.md`); no flashing/writes.
- **Init/services**: staged init (`init/init.toml`) for udev/input/display/settings/shell services.
- **System services** (`system/`): settings, themes, notifications, power, app lifecycle, package bridge.
- **Input** (`input/`): centralized physical-button mapping with capability-aware availability.
- **Graphics/shell** (`graphics/`, `shell/`): compact mobile UI model (lock/home/drawer/notifications/Vontrol/recent/power/app).
- **Apps** (`apps/`): 12 built-in VodaUI apps with real local-data backends and hardware capability gates.
- **VodaPKG** (`vodapkg/`): package format/signing/install service, integrated as OS package infrastructure.

## Hardware honesty
Camera/display/touch/audio/battery/USB runtime support is marked confirmed/unknown/blocked per evidence. No feature is marked working on device without hardware evidence.
