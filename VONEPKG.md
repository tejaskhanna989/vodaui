# VonePKG

VonePKG is VoneUI's package format and install system.

- Format/signing/CLI: `vonepkg/` (see `docs/VONEPKG_FORMAT.md`, `docs/VONEPKG_CLI.md`).
- Device service: `vonepkg/device_service/` (see `docs/DEVICE_SERVICE.md`).
- USB/MTP findings: `docs/USB_MTP_FINDINGS.md`.

Status:
- Host packaging/validation/signing/tests: **tested**.
- Device install service logic: **tested in simulation**.
- Real device install on DSC-T90: **blocked/not performed** (stock Sony firmware, no VoneUI runtime/service, read-only safety policy).
