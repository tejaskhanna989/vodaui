import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class StockLaunchBundleTests(unittest.TestCase):
    def build(self, td, binaries):
        src = Path(td)/'src'; out = Path(td)/'out'; src.mkdir()
        for name, body in binaries.items():
            p = src/name
            p.write_text(body)
        result = subprocess.run(['bash', str(ROOT/'build/scripts/make_stock_launch_bundle.sh'), str(src), str(out)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        return out

    def test_bundle_builder_creates_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            out = self.build(td, {'vodaui-serviced':'x','vodaui-ipc':'x','vodaui-launcher':'x','vodaui-probe':'x'})
            m = json.loads((out/'manifest.json').read_text())
            self.assertEqual(m['target'], 'sony-dsc-t90-stock-linux-armv6k')
            self.assertEqual(m['status'], 'not-deployed-not-camera-verified')
            names = [f['name'] for f in m['files']]
            self.assertIn('launch-vodaui.sh', names)
            self.assertIn('vodaui-probe', names)
            self.assertIn('verified-display-backend', m['requires'])

    def test_default_mode_fails_closed_without_graphical_binary(self):
        with tempfile.TemporaryDirectory() as td:
            out = self.build(td, {'vodaui-serviced':'x','vodaui-launcher':'x'})
            p = subprocess.run([str(out/'launch-vodaui.sh')], capture_output=True, text=True)
            self.assertEqual(p.returncode, 3)
            self.assertIn('MISSING:vodaui-shell', p.stderr)

    def test_probe_mode_executes_probe(self):
        with tempfile.TemporaryDirectory() as td:
            out = self.build(td, {'vodaui-probe':'#!/bin/sh\necho VODAUI_PROBE_OK\n'})
            p = subprocess.run([str(out/'launch-vodaui.sh'),'--probe'], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout+p.stderr)
            self.assertIn('VODAUI_PROBE_OK', p.stdout)

    def test_elf_checker_skips_missing_dir(self):
        p = subprocess.run([sys.executable, str(ROOT/'build/scripts/check_static_elf_arm.py'), '/tmp/nope-vodaui'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn('skipped', p.stdout)

if __name__ == '__main__':
    unittest.main()
