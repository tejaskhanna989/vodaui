import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class StockFirmwareLaunchPathTests(unittest.TestCase):
    def test_launch_path_report_exists(self):
        t = (ROOT/'docs/STOCK_FIRMWARE_LAUNCH_PATH.md').read_text()
        for s in ['NO VERIFIED LAUNCH PATH', 'Exact missing artifact', 'Smallest legitimate way to obtain missing artifact', 'vodaui-launcher --base']:
            self.assertIn(s, t)
        self.assertNotIn('VodaUI launched on camera', t)

    def test_evidence_check_script_passes(self):
        p = subprocess.run([sys.executable, str(ROOT/'build/scripts/check_launch_path_evidence.py')], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        obj = json.loads(p.stdout)
        self.assertEqual(obj['status'], 'pass')
        self.assertTrue(obj['config_checks']['cmdline_linuxrc'])

if __name__ == '__main__':
    unittest.main()
