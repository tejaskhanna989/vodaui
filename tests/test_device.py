import unittest
from vodapkg.device import detect_devices, pick_device

class DeviceTests(unittest.TestCase):
    def test_detect_devices_returns_list(self):
        self.assertIsInstance(detect_devices(), list)

    def test_pick_device_none(self):
        self.assertIsNone(pick_device([], None))

if __name__ == '__main__':
    unittest.main()
