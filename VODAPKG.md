# VodaPKG

VodaPKG is VodaUI's package format and install system.

- Format/signing/CLI: `vodapkg/` (see `docs/VODAPKG_FORMAT.md`, `docs/VODAPKG_CLI.md`).
- Device service: `vodapkg/device_service/` (see `docs/DEVICE_SERVICE.md`).
- USB/MTP findings: `docs/USB_MTP_FINDINGS.md`.

Status:
- Host packaging/validation/signing/tests: **tested**.
- Device install service logic: **tested in simulation**.
- Real device install on DSC-T90: **blocked/not performed** (stock Sony firmware, no VodaUI runtime/service, read-only safety policy).
