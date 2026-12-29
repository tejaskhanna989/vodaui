"""Read-only USB detection tests with mock sysfs trees."""

import os
import tempfile
import unittest
from pathlib import Path

from vonepkg.device import detect_devices, find_devices, require_voneui_device
from vonepkg.errors import DeviceError


def make_sysfs_device(root: Path, name: str, vid: str, pid: str, product: str,
                      serial: str = "S123", interfaces: list[tuple[str, str]] | None = None):
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "idVendor").write_text(vid + "\n", encoding="utf-8")
    (d / "idProduct").write_text(pid + "\n", encoding="utf-8")
    (d / "bcdDevice").write_text("0400\n", encoding="utf-8")
    (d / "manufacturer").write_text("Sony\n", encoding="utf-8")
    (d / "product").write_text(product + "\n", encoding="utf-8")
    (d / "serial").write_text(serial + "\n", encoding="utf-8")
    for idx, (cls, proto) in enumerate(interfaces or []):
        iface = d / f"{name}:1.{idx}"
        iface.mkdir()
        (iface / "bInterfaceClass").write_text(cls + "\n", encoding="utf-8")
        (iface / "bInterfaceSubClass").write_text("05\n", encoding="utf-8")
        (iface / "bInterfaceProtocol").write_text(proto + "\n", encoding="utf-8")


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "usb"
        self.root.mkdir()
        self.prev = os.environ.pop("VONEUI_USB_ID", None)

    def tearDown(self):
        self.tmp.cleanup()
        if self.prev is not None:
            os.environ["VONEUI_USB_ID"] = self.prev

    def test_sony_msc_detection(self):
        make_sysfs_device(self.root, "3-1.3", "054c", "0340", "DSC-T90", "D47A602295A7",
                          [("08", "50")])
        devices = detect_devices(self.root)
        self.assertEqual(len(devices), 1)
        d = devices[0]
        self.assertEqual(d.kind, "sony_original")
        self.assertEqual(d.usb_mode, "mass_storage")
        self.assertEqual(d.serial, "D47A602295A7")
        self.assertFalse(d.supports_vonepkg_install)
        self.assertIn("Original Sony", " ".join(d.notes))
        with self.assertRaises(DeviceError) as ctx:
            require_voneui_device(sysfs_root=self.root)
        self.assertIn("no VoneUI installation service", str(ctx.exception))

    def test_sony_ptp_detection(self):
        make_sysfs_device(self.root, "3-1.3", "054c", "0343", "DSC-T90",
                          interfaces=[("06", "01")])
        d = detect_devices(self.root)[0]
        self.assertEqual(d.usb_mode, "ptp")
        self.assertFalse(d.supports_vonepkg_install)

    def test_voneui_device_detection(self):
        os.environ["VONEUI_USB_ID"] = "1234:abcd"
        make_sysfs_device(self.root, "1-2", "1234", "abcd", "VoneUI Device", "VONEUI001",
                          [("06", "00"), ("ff", "00")])
        d = require_voneui_device(sysfs_root=self.root)
        self.assertEqual(d.kind, "voneui")
        self.assertTrue(d.supports_vonepkg_install)
        self.assertEqual(len(d.interfaces), 2)

    def test_serial_filter(self):
        make_sysfs_device(self.root, "3-1.3", "054c", "0340", "DSC-T90", "AAA")
        make_sysfs_device(self.root, "3-1.4", "054c", "0340", "DSC-T90", "BBB")
        self.assertEqual(len(find_devices("BBB", sysfs_root=self.root)), 1)


if __name__ == "__main__":
    unittest.main()
