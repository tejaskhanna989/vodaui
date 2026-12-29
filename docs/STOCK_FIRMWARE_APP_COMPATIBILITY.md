# Stock Firmware Application Compatibility (DSC-T90)

**Goal (requested):** run VodaUI as an application/runtime inside existing Sony DSC-T90 stock firmware (no kernel replacement, no bootloader/NAND writes).

**Status:** source-level preparation only. **No install/execution on physical camera.**

## Verified facts
- Stock OS: Sony Linux 2.6.22.19-alp + BusyBox 1.4.2-era userspace + µITRON RTOS + SA DSP (Sony GPL evidence). 
- CPU/ABI target: CXD4115 ARM11 MPCore ARMv6K (32-bit ARM).
- Camera-observed USB modes: MSC `054c:0340`, PTP `054c:0343`; no debug shell/UART/recovery interface observed.
- No stock rootfs dump, no on-device `/lib`/loader inventory, no verified app-launch mechanism for third-party binaries.

## Unknown (must be verified before physical execution)
- Actual userspace ABI on camera: libc (uClibc/glibc/other), dynamic linker path, symbol versions, kernel/userspace syscall compatibility details.
- Executable packaging/launch path used by stock Sony app framework (init scripts, service manager, `dsc` app hooks) on DSC-T90.
- Available graphics interface for custom UI (framebuffer device, proprietary display API, none exposed).
- Available input/audio/storage device nodes and permissions.
- Whether custom process can coexist without destabilizing camera RTOS/app stack.

## Safe implementation done
- Native C runtime components exist (no Python required): `vodaui-serviced` (Unix-socket JSON IPC), `vodaui-ipc`, `vodaui-shell-smoke` (action contract smoke), `vodaui-inputd`.
- `system/vodaui_launcher.c`: minimal launcher that checks/starts `vodaui-serviced` by explicit base path (no firmware modification).
- `build/scripts/build_arm_static_runtime.sh`: cross-builds **static ARMv6K** (`-march=armv6k -marm -static`) binaries and emits `file`/`readelf`/size/SHA256 inspection artifacts.
- CI workflow `.github/workflows/stock-runtime.yml` builds and inspects ARMv6 static runtime.

## Why static ARMv6K
Static linking reduces dependence on unknown on-device libc/linker. ARMv6K matches the verified CPU family. This is still **not proof** of on-camera execution.

## Not claimed
- No verified stock app launch mechanism.
- No verified graphics/input/audio device integration on stock firmware.
- No physical execution/install on DSC-T90.
- No kernel/bootloader/firmware/NAND modification.

## Evidence required before any physical execution attempt
1. Read-only inventory of stock filesystem (binaries, `/lib`, linker, init scripts) obtained without NAND modification.
2. Verified process-launch mechanism (safe, documented, reversible) with explicit user authorization.
3. Confirmed display/input interface and coexistence constraints.
4. Rollback/removal procedure (delete only deployed app files; no firmware changes).
