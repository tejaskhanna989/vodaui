import json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CameraBootManifestTests(unittest.TestCase):
    def test_manifest_has_verified_source_params(self):
        t = (ROOT/'kernel/camera/dsc-t90/boot-manifest.toml').read_text()
        for s in ['sony-dsc-t90','CXD4115','0x10600000','0x10608000','0x10600100','initrd=0x1082E000,0x004ff000','memmap=0x605A000@0x11FA6000','no_flash = true','physical_boot_authorized = false']:
            self.assertIn(s, t)

    def test_build_script_marks_non_bootable(self):
        s = (ROOT/'build/scripts/build_camera_bundle.sh').read_text()
        self.assertIn('NON-BOOTABLE', s)
        self.assertIn('NOT a DSC-T90 compatible boot image', s)
        self.assertIn('contains_flash_payload', s)

    def test_docs_state_safety(self):
        d = (ROOT/'docs/DSC_T90_HARDWARE_BOOT_INTEGRATION.md').read_text()
        self.assertIn('No physical camera writes/flashing', d)
        self.assertIn('No generic ARM QEMU artifact is DSC-T90 compatible', d)

if __name__ == '__main__':
    unittest.main()
