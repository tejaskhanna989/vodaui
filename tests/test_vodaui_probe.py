import os, subprocess, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class VodaUIProbeTests(unittest.TestCase):
    def test_probe_builds_and_runs_host(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'vodaui-probe'
            subprocess.check_call(['gcc','-O2','-Wall','-Wextra','-std=c11','-o',str(out),str(ROOT/'system/vodaui_probe.c')])
            r = subprocess.run([str(out),'--base','/tmp/b','--socket','/tmp/s','--data-dir','/tmp/d'], capture_output=True, text=True, timeout=10)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            self.assertIn('VODAUI_PROBE_OK', r.stdout)
            self.assertIn('VODAUI_PROBE_DONE', r.stdout)
            self.assertIn('base=/tmp/b', r.stdout)
            self.assertIn('uname.sysname=Linux', r.stdout)

if __name__ == '__main__':
    unittest.main()
