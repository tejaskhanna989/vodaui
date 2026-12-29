import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CameraBundleValidatorTests(unittest.TestCase):
    def test_validator_passes_on_reference_manifest(self):
        p = subprocess.run([sys.executable, str(ROOT/'build/scripts/validate_camera_bundle.py')], cwd=str(ROOT), capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        report = json.loads(p.stdout)
        self.assertEqual(report['status'], 'pass')
        self.assertEqual(report['verified_layout']['zreladdr'], '0x10608000')
        self.assertIn('No RAM-load mechanism established', report['note'])

    def test_overlap_math(self):
        # import module
        import importlib.util, pathlib
        spec = importlib.util.spec_from_file_location('v', ROOT/'build/scripts/validate_camera_bundle.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertTrue(mod.overlaps(0x100, 0x10, 0x108, 0x10))
        self.assertFalse(mod.overlaps(0x100, 0x10, 0x110, 0x10))
        # initrd at stock addr must not overlap reserved
        self.assertFalse(mod.overlaps(0x1082E000, 0x004FF000, 0x11FA6000, 0x0605A000))

if __name__ == '__main__':
    unittest.main()
