# Driver Status (DSC-T90)

| Area | Status | Notes |
|---|---|---|
| USB Mass Storage (observed mode) | Confirmed on stock firmware | Evidence: `evidence/usb_mass_storage.txt` |
| MTP/PTP runtime on stock | Partial/observed PTP; MTP tools present on host | No install/control channel |
| Display/LCD | Unknown/blocker | Needs CXD4115 display driver/panel timing evidence |
| Touch/buttons | Unknown/blocker | Linux input event paths not verified on device |
| Camera sensor/pipeline | Blocked | Proprietary BIONZ/sensor pipeline components likely required |
| Audio/mic | Unknown/blocker | Driver path not verified |
| Battery telemetry | Unknown/blocker | Requires target power driver integration |
| Wi-Fi/Bluetooth | Unknown | No confirmed accessible hardware evidence in current investigation |
| Storage/flash | Unknown/blocker | No safe partition map; stock firmware only |

No driver is marked working on device without evidence.
