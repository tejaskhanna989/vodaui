# DSC-T90 / DSC-W290 Family Rootfs & Startup Evidence

**Date:** 2026-12-29  
**Scope:** offline/read-only evidence only. No camera writes/install/execution. No personal SD-card access. No fabrication.

## 1) Sources searched

- Repository evidence: `evidence/` (kernel tarball, saved Sony OSS page, fwtool refs, USB/kernel logs).
- Local filesystem search (non-camera): `/home/tejas` for `*dsc*w290*`, `*dsc*t90*`, `*rootfs*`, `*linuxrc*`.
- Sony OSS page saved at `evidence/sources/oss_w290.html` (DSC-W290/T900/T90/W270/W275/H20/HX1 group).

## 2) Available images/packages (provenance)

| Item | Provenance | Present locally | Contains actual rootfs? |
|---|---|---:|---:|
| `linux-kernel.tar.gz` (DSC-W290 group) | Sony OSS (`https://prodgpl.blob.core.windows.net/download/DI/DSC-W290/linux-kernel.tar.gz`) | Yes (`evidence/sony_gpl/dsc_w290_linux_kernel.tar.gz`, extracted) | No (kernel source only) |
| BusyBox 1.4.2 source RPM | Sony OSS GPL listing | No | No (source package, not camera rootfs image) |
| procps 3.2.7 source RPM | Sony OSS GPL listing | No | No |
| dosfstools 2.11 source RPM | Sony OSS GPL listing | No | No |
| e2fsprogs 1.40.4 source RPM | Sony OSS GPL listing | No | No |
| diffutils/hostname/lrzsz/netbase source RPMs | Sony OSS GPL listing | No | No |
| DSC-T90 firmware updater (`.DAT/.FDAT`/rootfs image) | Not found in repo/evidence/local search | No | Unknown/not available |
| DSC-W290/T90 NAND/rootfs dump | Not found | No | N/A |

## 3) Actual rootfs / `/linuxrc` / init scripts / app binaries recovered

**None recovered.** No matching DSC-T90/DSC-W290 family rootfs image was found in repository evidence or local non-camera storage.

Files recovered from actual camera rootfs: **none**.

## 4) Startup graph (actual)

**Cannot be reconstructed from actual camera rootfs evidence (missing).**

Generic/source-only clues (NOT proof of actual camera rootfs):
- Kernel cmdline (Sony GPL config): `root=/dev/ram0 init=/linuxrc rw ... initrd=0x1082E000,0x004ff000 ...` (verified source config).
- Sony OSS lists BusyBox 1.4.2 for the model group (verified package listing).
- Older sibling DSC-H3 (different model/CXD4108) used cramfs + `/linuxrc`/BusyBox-style boot and Kinoma FSK app framework (external report) — **not DSC-T90 proof**.

Actual graph remains unknown:
`/linuxrc` (unrecovered) → init scripts (unrecovered) → system services (unrecovered) → stock camera application (unrecovered).

## 5) Executable format / ABI / linker / libs / permissions / launch hooks

| Item | Status | Evidence |
|---|---|---|
| CPU ABI | Verified (CPU family) | ARM11 MPCore ARMv6K / CXD4115 |
| Kernel userspace interface | Verified (kernel source) | Linux 2.6.22.19-alp |
| Actual executable format on camera rootfs | Unknown | no rootfs binaries |
| Dynamic linker path/name | Unknown | no rootfs |
| libc (uClibc/glibc/musl/other) | Unknown | no rootfs |
| Shared libraries present | Unknown | no rootfs |
| Permissions/ownership model | Unknown | no rootfs |
| App-launch extension points | Unknown | no init scripts/app framework files |
| Writable temporary runtime location | Unknown (tmpfs plausible on Linux, but not proven) | no runtime evidence |

## 6) Comparison with VodaUI existing ARMv6K static runtime

- VodaUI has static ARMv6K native runtime binaries/scripts (`vodaui-serviced`, `vodaui-ipc`, `vodaui-shell-smoke`, `vodaui-inputd`, `vodaui-launcher`) designed to avoid unknown dynamic linker/libc.
- This is **compatible in direction** (ARMv6K/static) but **not verified** against actual DSC-T90 userspace because no rootfs binaries/libc/loader/launch mechanism were recovered.
- Syscall compatibility with Linux 2.6.22.19 remains unproven on-device.

## 7) Confirmed vs inferred

- **Confirmed:** model-group GPL source exists; kernel cmdline/initrd+`/linuxrc` style in config; BusyBox 1.4.2 source package listed by Sony; no rootfs image in repo/local evidence.
- **Inferred (unproven):** BusyBox `/linuxrc` boot likely present on device; tmpfs may exist.
- **Unknown:** actual init graph, app binary/framework, libs/linker, launch hooks, writable deploy path.

## 8) Smallest missing piece preventing verified stock Linux access

**A read-only copy/image of the actual DSC-T90 (or proven-compatible same-family) rootfs partition/filesystem**, including `/linuxrc`, init scripts, `/lib` (dynamic linker/libc), and stock camera application binaries. Without it, the startup/app-launch chain cannot be verified and no safe launch hook can be identified.
