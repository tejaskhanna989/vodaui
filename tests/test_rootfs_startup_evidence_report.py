import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class RootfsStartupEvidenceReportTests(unittest.TestCase):
    def test_report_states_no_rootfs_recovered(self):
        t = (ROOT/'docs/DSC_T90_ROOTFS_STARTUP_EVIDENCE.md').read_text()
        for s in ['No matching DSC-T90/DSC-W290 family rootfs image was found', 'None recovered', 'Cannot be reconstructed', 'Smallest missing piece', 'NOT proof of actual camera rootfs']:
            self.assertIn(s, t)

    def test_report_has_provenance_table(self):
        t = (ROOT/'docs/DSC_T90_ROOTFS_STARTUP_EVIDENCE.md').read_text()
        self.assertIn('linux-kernel.tar.gz', t)
        self.assertIn('BusyBox 1.4.2 source RPM', t)
        self.assertIn('actual rootfs?', t)

if __name__ == '__main__':
    unittest.main()
