# DSC-T90 USB Mass Storage Inspection (Read-Only)

**Date:** 2026-12-29  
**Mode:** Read-only inspection only. No writes/deletes/renames/format/repair. No remount. No firmware/partition/bootloader/NAND changes. No undocumented USB commands. No VodaUI install/execution. No private photo content extracted.

## 1) USB device identified

- `lsusb`: `054c:0340 Sony Corp. DSC-T90`, serial `D47A602295A7`, USB 2.0 High Speed (480 Mbps), `bcdDevice 4.00`, Mass Storage class `8/5/80` (SFF-8070i), bulk endpoints `0x81 IN` / `0x02 OUT` (512B), self-powered, 2mA.
- Matches previously observed DSC-T90 MSC mode (same VID/PID/serial family).

## 2) Block device / filesystem / mount

| Field | Observed |
|---|---|
| Block device | `/dev/sdb` (removable USB disk), model `Sony DSC-T90`, serial `D47A602295A7` |
| Partition | `/dev/sdb1`, 1.9G |
| Filesystem | VFAT (`vfat`) |
| Label | none observed |
| Mount point | `/run/media/tejas/disk` (already mounted by system automount) |
| Mount options observed | `rw,nosuid,nodev,relatime,uid=1000,gid=1000,fmask=0022,dmask=0022,codepage=437,iocharset=ascii,shortname=mixed,showexec,utf8,flush,errors=remount-ro` |
| Capacity/usage | 1.9G total, 98M used, 1.8G avail (6%) |
| RO flag (lsblk) | device/partition reported `RO=0` (removable media), but no write/remount operation performed by inspection |

## 3) What the storage appears to be

**Evidence indicates user media storage (Memory Stick / camera-exposed user storage), not internal Linux rootfs.**

Reasons (observed):
- Standard Sony camera media layout present: `DCIM/`, `MP_ROOT/`, `AVF_INFO/`, `MEMSTICK.IND`, `MSTK_PRO.IND`.
- VFAT 1.9G volume with photo/video media structure.
- No Linux rootfs markers (`/bin`, `/etc`, `/linuxrc`, `/lib`, BusyBox, init scripts, kernel image, device nodes).
- No VodaUI deployment artifacts (`vodaui-*`, `.vpkg`, app manifests, launcher files).

This is an inference from observed structure; the internal NAND/rootfs was **not** exposed by this USB MSC interface.

## 4) Directory/file structure (names/metadata only)

Top-level:
- `AVF_INFO/` (dir, 2009-01-01)
- `DCIM/` (dir)
- `MP_ROOT/` (dir)
- `MEMSTICK.IND` (file, 0 bytes, 1980-01-01)
- `MSTK_PRO.IND` (file, 0 bytes, 1980-01-01)

Subdirectories:
- `DCIM/101MSDCF/` (93 media files; JPEG photos present; no contents inspected)
- `MP_ROOT/101MNV01/` (empty)
- `AVF_INFO/` contains Sony AV index/preview metadata files:
  - `AVIN0001.BNP` (6,291,456 bytes)
  - `AVIN0001.INP` (6,291,456 bytes)
  - `AVIN0001.INT` (24,576 bytes)
  - `PRV00001.BIN` (400,512 bytes)
  - `STAT0000.BIN` (20 bytes)

File-type summary (name-based): 93 jpg, 2 ind, 2 bin, 1 int, 1 inp, 1 bnp. Total 100 files.

## 5) Application/launch/firmware evidence search

Searched filenames (case-insensitive) for: `vodaui`, `vpkg`, `linuxrc`, `busybox`, `init`, `boot`, `kernel`, `zimage`, `rootfs`, `.sh`, `.elf`, `.bin`, `android`, `firmware`, `update`, `.upd`, `.dat`.

Results:
- Only `AVF_INFO/STAT0000.BIN` and `AVF_INFO/PRV00001.BIN` matched (`.bin` name pattern) — normal Sony AV metadata files, not boot/firmware/app-launch artifacts.
- **No VodaUI packages/launch metadata/configs found.**
- **No firmware update files found.**
- **No Linux rootfs/app-launch mechanism evidence found.**

## 6) What this inspection proves
- The connected DSC-T90 (serial `D47A602295A7`) exposes a USB Mass Storage device (`054c:0340`) with a 1.9G VFAT partition containing standard Sony user-media folders (`DCIM`, `MP_ROOT`, `AVF_INFO`, Memory Stick indicator files).
- The exposed volume is user/media storage content only, suitable for photos/videos; no VodaUI app, no package, no launch/config, no firmware update, no Linux rootfs evidence was present.
- Inspection was read-only (no writes/remount/format/delete/commands to device).

## 7) What remains unknown
- Internal NAND/rootfs/boot partitions are not exposed via this MSC interface; their contents/layout remain unknown.
- Whether any other USB mode/service interface exists on this exact unit beyond observed MSC/PTP (none evidenced).
- Any safe stock-firmware application launch/deployment mechanism (still unverified).
- Camera internal OS/app framework details beyond GPL/source-level evidence.
