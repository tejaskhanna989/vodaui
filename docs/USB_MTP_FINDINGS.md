# USB / MTP Findings on the Connected Sony DSC-T90

Read-only inspection performed 2026-12-29 with `lsusb -v`, sysfs and
`journalctl -k`. Evidence: `evidence/usb_mass_storage.txt`,
`evidence/kernel_log.txt`, and the investigation reports in the project root.

## Observed state

| Property | Observed value |
|---|---|
| Vendor / Product | `054c:0340` Sony Corp. DSC-T90 (Mass Storage mode), serial `D47A602295A7` |
| USB | High Speed 480 Mbps, `bcdDevice 4.00`, Mass Storage class 8/5/80 (SFF-8070i), bulk `0x81` IN / `0x02` OUT (512 B) |
| Other observed mode | `054c:0343`, `bcdDevice 1.00`, Imaging 6/1/1 (PTP), bulk `0x01`/`0x82`, interrupt `0x83` |
| Kernel driver | `[none]` for MSC interface; no `/dev/sdX` for camera; host has no `usb-storage` module |
| MTP | `mtp-detect` → `No raw devices found.`; `mtp-files` → `No Devices have been found` |
| Debug interfaces | No CDC/UART, no vendor-specific recovery interface, no senser (`02a9`/`0336`) or updater (`033a`/`03e2`) PID |

**The camera is running original Sony firmware** (Linux 2.6.22.19-alp +
µITRON RTOS + SA DSP, per Sony's GPL source for the DSC-T90 group). **VoneUI
Linux and `voneui-vpkg-service` are NOT running on it.** Therefore no VonePKG
installation has been attempted or claimed on the physical camera.

## Can a separate USB interface coexist with MTP on this hardware?

Hardware evidence from Sony's GPL kernel (`evidence/sony_gpl/dsc_w290_kernel/linux`):
- `drivers/usb/mcd` implements the on-chip Mentor Graphics MUSBMHDRC OTG
  controller (`ADR_START 0x78020000`), with `CONFIG_USB_MCD_CD=y`,
  `CONFIG_USB_EVENT=y`, `CONFIG_USB_OTG_CORE=y`, `CONFIG_USB_GADGET_CORE=y`.
- `drivers/usb/gcore/usb_gcore_desc.c` selects descriptor tables at runtime
  (`us_id_vendor`, `us_id_product`, `us_bcd_device`, string overrides), which is
  how one port presents `054c:0343` (PTP) and `054c:0340` (MSC).

The MUSBMHDRC gadget is capable of composite configurations in principle, so a
future **VoneUI Linux** environment could expose MTP (file transfer) plus a
separate vendor-specific bulk/CDC interface (installation RPC). **This has not
been implemented or verified on the DSC-T90**, and the original Sony firmware
does not expose MTP or an install service at all (PTP 6/1/1 is PTP, not MTP).

Because MTP/MSC alone cannot execute installation commands, VonePKG implements
the safe **transfer-then-install** workflow: MTP transfers `.vpkg` and
`*.request` marker files; `voneui-vpkg-service` on the device performs
validation and installation and publishes `*.result` status files read back
over MTP.

## Hardware safety

No firmware flashing, partition writes, formatting, camera file deletion, USB
mode switching, or undocumented bootloader/update commands are permitted on the
physical camera. Installation requires a verified running VoneUI Linux
environment and explicit user authorization.
