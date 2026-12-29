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

    def test_bundle_includes_probe_when_present(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td)/'src'; out = Path(td)/'out'; src.mkdir()
            for n in ['vodaui-serviced','vodaui-probe']:
                (src/n).write_text('x')
            p = subprocess.run(['bash', str(ROOT/'build/scripts/make_stock_launch_bundle.sh'), str(src), str(out)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout+p.stderr)
            import json
            m = json.loads((out/'manifest.json').read_text())
            names = [f['name'] for f in m['files']]
            self.assertIn('vodaui-probe', names)

if __name__ == '__main__':
    unittest.main()
