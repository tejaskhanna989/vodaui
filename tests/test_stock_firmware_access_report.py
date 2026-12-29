import subprocess, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class StockFirmwareAccessReportTests(unittest.TestCase):
    def test_report_exists_and_has_matrix(self):
        t = (ROOT/'docs/STOCK_FIRMWARE_ACCESS.md').read_text()
        for s in ['Access-path matrix', 'USB MSC (user storage)', 'USB PTP (picture transfer)', 'USB CDC/ACM/ethernet gadget', 'UART/serial console', 'Stock app launcher / init hook', 'Strongest supported route', 'Exact next experiment', 'No undocumented USB commands/protocol probing']:
            self.assertIn(s, t)
        self.assertIn('No actual stock-Linux userspace access is demonstrated.', t)

    def test_evidence_check_script_runs(self):
        p = subprocess.run(['bash', str(ROOT/'build/scripts/check_stock_firmware_access_evidence.sh')], cwd=str(ROOT), capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('status=', p.stdout)

if __name__ == '__main__':
    unittest.main()
