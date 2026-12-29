import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class StockLaunchBundleTests(unittest.TestCase):
    def test_bundle_builder_creates_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td)/'src'; out = Path(td)/'out'; src.mkdir()
            # fake binaries
            for n in ['vodaui-serviced','vodaui-ipc']:
                (src/n).write_text('x')
            p = subprocess.run(['bash', str(ROOT/'build/scripts/make_stock_launch_bundle.sh'), str(src), str(out)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout+p.stderr)
            m = json.loads((out/'manifest.json').read_text())
            self.assertEqual(m['target'], 'sony-dsc-t90-stock-linux-armv6k')
            self.assertEqual(m['status'], 'not-deployed-not-camera-verified')
            names = [f['name'] for f in m['files']]
            self.assertIn('launch-vodaui.sh', names)
            self.assertIn('vodaui-serviced', names)

    def test_elf_checker_skips_missing_dir(self):
        p = subprocess.run([sys.executable, str(ROOT/'build/scripts/check_static_elf_arm.py'), '/tmp/nope-vodaui'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn('skipped', p.stdout)

if __name__ == '__main__':
    unittest.main()
