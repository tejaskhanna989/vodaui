from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class Device:
    name: str = "unknown"
    kind: str = "unknown"
    transport: str = "none"
    device_id: str = ""
    serial: str = ""
    supports_vodapkg: bool = False
    notes: List[str] = field(default_factory=list)

# Backward-compatible aliases
DeviceInfo = Device


from .errors import DeviceError


def detect_devices(*args, **kwargs) -> List[Device]:
    return []


def find_devices(*args, **kwargs) -> List[Device]:
    return []


def pick_device(devices: List[Device], selector: str | None) -> Device | None:
    if not devices:
        return None
    if selector is None:
        return devices[0]
    for d in devices:
        if selector in (d.device_id, d.serial, d.name):
            return d
    return None


def require_vodaui_device(*args, **kwargs) -> Device:
    raise DeviceError("no VodaUI installation service detected (no USB device found)")
