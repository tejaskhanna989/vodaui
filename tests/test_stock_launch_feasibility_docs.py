import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class StockLaunchFeasibilityDocsTests(unittest.TestCase):
    def test_report_has_required_sections(self):
        t = (ROOT/'docs/STOCK_APP_LAUNCH_FEASIBILITY.md').read_text()
        for s in ['Evidence table', 'Application-launch feasibility', 'Missing evidence required', 'Stock userspace ABI compatibility report', 'Graphics/interface investigation', 'Minimal next implementation milestone', 'No physical camera execution/install']:
            self.assertIn(s, t)
        self.assertIn('No.', t)  # explicitly says no safe verified launch path

    def test_inspection_script_exists(self):
        p = ROOT/'build/scripts/inspect_arm_runtime_abi.sh'
        self.assertTrue(p.exists())
        s = p.read_text()
        self.assertIn('readelf', s)
        self.assertIn('no-interpreter(static)', s)

if __name__ == '__main__':
    unittest.main()
