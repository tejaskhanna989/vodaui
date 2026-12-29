# DSC-T90 USB Mass Storage Inspection (Read-Only)

Date: 2026-12-29 (local session)
Mode: **READ-ONLY observation only**. No writes/deletes/renames/format/repair/mount-rw/install/execute/firmware changes.

## 1) USB device identification
- Connected USB device (observed): `Bus 003 Device 020: ID 054c:0340 Sony Corp. DSC-T90`
- sysfs: `/sys/bus/usb/devices/3-1.3`
  - `idVendor=054c`, `idProduct=0340`
  - `product=DSC-T90`
  - `manufacturer=Sony` (kernel log)
  - `serial=D47A602295A7`
  - `bcdDevice=0400` (4.00)
- USB interface: Mass Storage class (MSC), bulk endpoints present (`ep_81` IN, `ep_02` OUT) via `3-1.3:1.0`.
- Kernel log (read-only): `new high-speed USB device ... idVendor=054c, idProduct=0340, Product: DSC-T90, SerialNumber: D47A602295A7`.

## 2) Filesystem / mount point / block device
- **No block device exposed on this host for the DSC-T90.** `lsblk` showed only internal SSD (`sda`) and DVD (`sr0`).
- **No mount point** for DSC-T90.
- **No usb-storage driver/module loaded or available** on this host (`usb-storage` driver not present in `/sys/bus/usb/drivers`, `modinfo usb-storage` not found).
- Therefore filesystem type, capacity, directory structure, and file metadata of the camera-exposed storage **could not be inspected** on this host.

## 3) What the exposed storage is (determination)
- **Cannot be determined from this host.** 
- Prior evidence in this repo notes DSC-T90 exposes USB Mass Storage mode (`054c:0340`) and a separate PTP mode (`054c:0343`); MSC mode typically exposes user-accessible storage (internal memory / Memory Stick), but this is **not confirmed by content inspection in this session**.
- No assumption made that it is internal system storage or Linux rootfs.

## 4) Directory/file inspection
- Not performed: no block device/filesystem mounted.
- No files read, copied, extracted, or modified.

## 5) Application/launch/firmware-update evidence
- Not observable in this session (no filesystem access).
- No evidence found for VodaUI deployment/launch, app packages, or internal rootfs from this inspection.

## 6) Safety compliance
- Read-only only. No mount, no remount-rw, no writes/deletes/renames/format/repair. No undocumented USB commands. No firmware/partition/bootloader/NAND changes. No execution/install on camera.

## What this inspection proves
- A Sony DSC-T90 (`054c:0340`, serial `D47A602295A7`, bcdDevice 4.00) is connected in USB Mass Storage mode.
- The MSC interface enumerated on USB (bulk endpoints 0x81/0x02).
- On this host, no usb-storage driver/module is available, so no block device was created and no filesystem could be inspected.

## What remains unknown
- Whether the exposed MSC volume is Memory Stick, internal user memory, or anything else.
- Filesystem type, capacity, partitioning, directory structure, and file names/metadata.
- Whether any app package/launch metadata/config/update file exists on that volume.
- Whether the exposed storage contains any internal Linux rootfs or application-launch mechanism (very unlikely for MSC user storage, but **not inspected/proven**).
- Any deployable/writable path for VodaUI on stock firmware.

## Next safe step (if authorized, host-side only)
- Repeat inspection on a host with read-only `usb-storage` support available, mount the device read-only (`ro`), and list only top-level structure/metadata (no user photo extraction). Still no camera writes.
