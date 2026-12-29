"""Read-only USB device detection for VodaPKG.

Uses sysfs on Linux (no writes, no driver binding, no mode changes) with an
optional lsusb fallback. Sony DSC-T90 USB IDs are taken from the physical
investigation recorded in evidence/. No VodaUI USB ID is invented: a future
VodaUI composite gadget can be configured with VODAUI_USB_ID=VID:PID.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .errors import DeviceError

SYSFS_USB = Path("/sys/bus/usb/devices")
SONY_VID = "054c"
KNOWN_SONY_CAMERA_IDS = {
    ("054c", "0340"): ("DSC-T90", "mass_storage"),
    ("054c", "0343"): ("DSC-T90", "ptp"),
}
MTP_CLASS = ("06", "01", "00")
PTP_CLASS = ("06", "01", "01")
MSC_CLASS = ("08", "05", "50")
VODAUI_SERVICE_MARKER = "VodaPKG"


@dataclass
class UsbInterface:
    name: str
    usb_class: str = ""
    subclass: str = ""
    protocol: str = ""
    driver: str = ""

    @property
    def class_triple(self) -> tuple[str, str, str]:
        return (self.usb_class, self.subclass, self.protocol)


@dataclass
class DeviceInfo:
    bus: str
    port: str
    vid: str
    pid: str
    bcd_device: str = ""
    manufacturer: str = ""
    product: str = ""
    serial: str = ""
    sysfs: str = ""
    interfaces: list[UsbInterface] = field(default_factory=list)
    kind: str = "unknown"  # vodaui | sony_original | unknown
    usb_mode: str = "unknown"  # mtp | ptp | mass_storage | vodaui | unknown
    supports_vodapkg_install: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.vid}:{self.pid}"

    def to_dict(self) -> dict:
        return {
            "bus": self.bus,
            "port": self.port,
            "id": self.key,
            "bcd_device": self.bcd_device,
            "manufacturer": self.manufacturer,
            "product": self.product,
            "serial": self.serial,
            "sysfs": self.sysfs,
            "interfaces": [
                {
                    "name": i.name,
                    "class": i.usb_class,
                    "subclass": i.subclass,
                    "protocol": i.protocol,
                    "driver": i.driver,
                }
                for i in self.interfaces
            ],
            "kind": self.kind,
            "usb_mode": self.usb_mode,
            "supports_vodapkg_install": self.supports_vodapkg_install,
            "notes": self.notes,
        }


def configured_vodaui_ids() -> set[tuple[str, str]]:
    raw = os.environ.get("VODAUI_USB_ID", "").strip()
    ids: set[tuple[str, str]] = set()
    for item in re.split(r"[,\s]+", raw):
        if not item:
            continue
        m = re.fullmatch(r"([0-9a-fA-F]{4}):([0-9a-fA-F]{4})", item)
        if not m:
            raise DeviceError(f"invalid VODAUI_USB_ID {item!r}; expected VID:PID")
        ids.add((m.group(1).lower(), m.group(2).lower()))
    return ids


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _classify(dev: DeviceInfo) -> None:
    vodaui_ids = configured_vodaui_ids()
    triples = {i.class_triple for i in dev.interfaces}
    if (dev.vid, dev.pid) in vodaui_ids or VODAUI_SERVICE_MARKER.lower() in dev.product.lower():
        dev.kind = "vodaui"
        dev.usb_mode = "vodaui"
        dev.supports_vodapkg_install = True
        dev.notes.append("VodaPKG-capable USB gadget detected")
        return
    if (dev.vid, dev.pid) in KNOWN_SONY_CAMERA_IDS:
        name, mode = KNOWN_SONY_CAMERA_IDS[(dev.vid, dev.pid)]
        dev.kind = "sony_original"
        dev.usb_mode = mode
        dev.notes.append(
            f"Original Sony {name} firmware ({mode} mode). "
            "VodaUI Linux and the VodaPKG installation service are NOT running on this device."
        )
        if MTP_CLASS in triples:
            dev.usb_mode = "mtp"
            dev.notes.append("MTP interface present (file transfer only, no install commands).")
        return
    if dev.vid == SONY_VID:
        dev.kind = "sony_original"
        if MTP_CLASS in triples:
            dev.usb_mode = "mtp"
        elif PTP_CLASS in triples:
            dev.usb_mode = "ptp"
        elif MSC_CLASS in triples or any(i.usb_class == "08" for i in dev.interfaces):
            dev.usb_mode = "mass_storage"
        dev.notes.append("Sony USB device; VodaPKG installation service not detected.")


def detect_devices(sysfs_root: Path | None = None) -> list[DeviceInfo]:
    """Enumerate USB devices read-only from sysfs."""
    root = sysfs_root if sysfs_root is not None else SYSFS_USB
    if not root.is_dir():
        return _detect_via_lsusb()
    devices: list[DeviceInfo] = []
    for dev_dir in sorted(root.iterdir()):
        if not dev_dir.name or "-" not in dev_dir.name:
            continue
        vid = _read(dev_dir / "idVendor").lower()
        pid = _read(dev_dir / "idProduct").lower()
        if not vid or not pid:
            continue
        bus, _, port = dev_dir.name.partition("-")
        interfaces: list[UsbInterface] = []
        for iface_dir in sorted(dev_dir.glob(f"{dev_dir.name}:*")):
            if not iface_dir.name.endswith(tuple(f".{n}" for n in range(10))):
                continue
            driver = Path(_read(iface_dir / "driver")).name if (iface_dir / "driver").is_symlink() else ""
            interfaces.append(
                UsbInterface(
                    name=iface_dir.name,
                    usb_class=_read(iface_dir / "bInterfaceClass"),
                    subclass=_read(iface_dir / "bInterfaceSubClass"),
                    protocol=_read(iface_dir / "bInterfaceProtocol"),
                    driver=driver,
                )
            )
        info = DeviceInfo(
            bus=bus,
            port=port,
            vid=vid,
            pid=pid,
            bcd_device=_read(dev_dir / "bcdDevice"),
            manufacturer=_read(dev_dir / "manufacturer"),
            product=_read(dev_dir / "product"),
            serial=_read(dev_dir / "serial"),
            sysfs=str(dev_dir),
            interfaces=interfaces,
        )
        _classify(info)
        devices.append(info)
    return devices


def _detect_via_lsusb() -> list[DeviceInfo]:
    if not shutil.which("lsusb"):
        return []
    try:
        output = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=10, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    devices = []
    for line in output.splitlines():
        m = re.match(
            r"Bus\s+(\d+)\s+Device\s+(\d+):\s+ID\s+([0-9a-f]{4}):([0-9a-f]{4})\s+(.*)", line
        )
        if not m:
            continue
        bus, num, vid, pid, desc = m.groups()
        info = DeviceInfo(
            bus=bus,
            port=num,
            vid=vid.lower(),
            pid=pid.lower(),
            product=desc.strip(),
            sysfs="lsusb",
        )
        _classify(info)
        devices.append(info)
    return devices


def find_devices(serial: str | None = None, *, sysfs_root: Path | None = None) -> list[DeviceInfo]:
    devices = detect_devices(sysfs_root)
    if serial:
        devices = [d for d in devices if d.serial == serial or d.sysfs.endswith(serial)]
    return devices


def require_vodaui_device(serial: str | None = None, *, sysfs_root: Path | None = None) -> DeviceInfo:
    """Select a VonePK-capable device, or fail with a clear diagnostic."""
    devices = find_devices(serial, sysfs_root=sysfs_root)
    if not devices:
        raise DeviceError(
            f"no USB device found{f' matching serial {serial}' if serial else ''}",
            hint="Check the USB cable and run `vodapkg device list`.",
        )
    for dev in devices:
        if dev.supports_vodapkg_install:
            return dev
    summary = "; ".join(
        f"{d.vid}:{d.pid} {d.product or '(unnamed)'} ({d.usb_mode})" for d in devices
    )
    raise DeviceError(
        f"no VodaUI installation service detected on connected device(s): {summary}",
        hint=(
            "MTP/PTP file transfer alone cannot run install commands. "
            "VodaPKG requires a running VodaUI Linux environment with vodaui-vpkg-service; "
            "do not flash or modify the original Sony firmware."
        ),
    )
