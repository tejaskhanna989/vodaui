# VodaUI — Sony Cyber-shot DSC-T90 Investigation

All investigation reports, captured evidence, and downloaded source trees live in this directory only.

## Reports

- `HARDWARE_REPORT.md` — USB-described hardware, SoC/CPU/RAM/flash, verified vs. estimated/unknown inventory
- `EXISTING_OS_REPORT.md` — Confirmed Linux 2.6.22.19-alp + µITRON + SA DSP, userspace, filesystems, version status
- `FIRMWARE_ANALYSIS.md` — Sony GPL kernel config/customizations, FDAT/DAT/EXBL format context, USB evidence
- `BOOT_ARCHITECTURE.md` — Reconstructed boot chain, address/memory map, capture/UI/USB/power pipelines
- `ANDROID_FEASIBILITY.md` — Android infeasibility assessment
- `LINUX_FEASIBILITY.md` — Tiered Linux feasibility assessment
- `UNKNOWN_BLOCKERS.md` — Ranked technical blockers and unresolved questions
- `NEXT_STEPS.md` — Final summary and safe read-only / donor-only roadmap

## Evidence

- `evidence/usb_mass_storage.txt` — live `lsusb -v` + sysfs capture (`054c:0340`, serial `D47A602295A7`)
- `evidence/kernel_log.txt` — live `journalctl -k` USB timeline (PTP → Mass Storage reconnect)
- `evidence/sony_gpl_dsc_w290_kernel_config` — Sony's shipped `.config` for the DSC-T90 GPL group
- `evidence/sony_gpl/dsc_w290_linux_kernel.tar.gz` and `evidence/sony_gpl/dsc_w290_kernel/linux` — official Sony GPL kernel tarball and extracted source
- `evidence/sources/` — cached official Sony spec / OSS pages and public RE tool references

## VodaPKG (implemented in this repo)

VodaPKG is VodaUI's application packaging/deployment/installation system. The
implementation, tests, docs and examples are in this directory:

- `vodapkg/` — host CLI, `.vpkg` format, builder, device detection, MTP transport, device-side installer service
- `bin/vodapkg` — run from source checkout
- `docs/VODAPKG_FORMAT.md`, `docs/VODAPKG_CLI.md`, `docs/DEVICE_SERVICE.md`, `docs/USB_MTP_FINDINGS.md`
- `examples/hello-native`, `examples/hello-python`, `examples/hello-web`
- `tests/` — automated unittest suite (`python3 -m unittest discover -s tests -v`)

**Constraint:** READ-ONLY investigation of the physical camera. No firmware flashing, writes, mode switching by the investigator, or undocumented commands were performed. VodaPKG installation was **not** attempted on the connected Sony DSC-T90 because it still runs original Sony firmware and no VodaUI Linux/VodaPKG service is present.
