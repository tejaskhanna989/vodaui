# Stock Firmware Application Launch Path (DSC-T90) — Evidence-Backed

**Scope:** run VodaUI as a separate application inside original Sony stock firmware. No firmware/bootloader/kernel replacement, NAND/partition writes, camera USB access, or on-device execution.
**Status:** NO VERIFIED STOCK LAUNCH PATH. The current runtime is a candidate payload, not a deployable camera application.

## Verified evidence

| ID | Evidence | Source | Confidence |
|---|---|---|---|
| E1 | DSC-W290/T900/T90 family shares Sony GPL kernel package | `evidence/sources/oss_w290.html`; `evidence/sony_gpl/dsc_w290_linux_kernel.tar.gz` | High |
| E2 | Linux 2.6.22.19-alp, ARMv6K/CXD4115, initrd and `root=/dev/ram0 init=/linuxrc rw` | `evidence/sony_gpl_dsc_w290_kernel_config` | High for source config |
| E3 | ELF and AEABI enabled; VFP and OABI compatibility disabled | Sony GPL kernel config | High for config |
| E4 | Kernel config enables TMPFS, CRAMFS and VFAT/MSDOS | Sony GPL kernel config | High for config; does not prove runtime mounts |
| E5 | Sony GPL listing includes BusyBox 1.4.2-era source package | Sony OSS listing | High for package listing only |
| E6 | Observed USB modes expose MSC/PTP, not a documented process-execution interface | `docs/STOCK_FIRMWARE_ACCESS.md` | High for recorded observations |
| E7 | Static ARMv6K service/launcher/probe builds in GitHub Actions | `build/scripts/build_arm_static_runtime.sh`, `stock-runtime.yml` | Build evidence only; not camera execution |
| E8 | No actual T90-family rootfs/initramfs or stock app-launch graph recovered | `docs/DSC_T90_ROOTFS_STARTUP_EVIDENCE.md` | High for current inventory |

## Current launch strategy

The only acceptable target is a separate VodaUI user-space process launched by an existing, legitimate stock application/service mechanism. The known `init=/linuxrc` setting is not itself a VodaUI hook.

Still unverified:
- Actual `/linuxrc`, startup scripts, process/service graph and Sony application framework.
- A documented process-launch extension point.
- A writable, executable staging path and legitimate delivery channel.
- Stock display/input interfaces and process coexistence behavior.
- Linux 2.6.22 syscall compatibility of the built binaries.

## Current runtime status

- Static ARMv6K candidates: `vodaui-serviced`, `vodaui-ipc`, `vodaui-shell-smoke`, `vodaui-inputd`, `vodaui-launcher`, `vodaui-probe`.
- The graphical shell exists as an SDL2 host build, but a camera-target graphical binary and stock display backend are not yet in the ARM bundle.
- Bundle wrapper supports explicit `--probe`, `--check`, and `--core-only` modes. Default GUI mode fails closed unless a graphical binary is actually packaged; it does not claim that the service daemon alone is the VodaUI interface.
- All host/CI results are not camera execution proof.

## Updater and rootfs finding

The official Sony DSC-T90 and DSC-W290 download pages checked for this project do not list a public firmware updater. The local research inventory contains Sony GPL kernel sources and the Adjust Station installer, but no T90/W290 firmware updater image or actual rootfs/initramfs. The Adjust Station archive is not a recovered firmware/rootfs image.

**Do not continue searching for a public updater as the default next step.** A firmware package should only be inspected if a verifiable, legally sourced copy becomes available through an already-known source. No new downloads are assumed or requested.

## Exact remaining blocker

A read-only, authorized donor rootfs/initramfs image (or equivalent already-available exact-family filesystem evidence) containing `/linuxrc`, startup scripts and the Sony app/service graph. Without that evidence, no real launch hook or safe delivery path can be named.

## Safety boundary

No camera USB commands, service-mode experiments, storage/media access, firmware/NAND/partition writes, flashing, bootloader changes, or on-device execution. No memory-card autorun experiments.
