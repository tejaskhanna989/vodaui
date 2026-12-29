import os, subprocess, tempfile, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class LauncherSmokeTests(unittest.TestCase):
    def test_launcher_check_and_smoke(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            # build host binaries
            subprocess.check_call(['make','-C',str(ROOT/'system'),'clean','all'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.check_call(['make','-C',str(ROOT/'shell'),'clean','all'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.check_call(['gcc','-O2','-Wall','-Wextra','-std=c11','-o',str(td/'vodaui-launcher'),str(ROOT/'system/vodaui_launcher.c')])
            for n in ['vodaui-serviced','vodaui-ipc','vodaui-shell-smoke']:
                src = ROOT/'system'/n if n=='vodaui-serviced' else ROOT/'shell'/n
                (td/n).write_bytes(src.read_bytes())
                os.chmod(td/n,0o755)
            sock = td/'v.sock'
            data = td/'data'
            # check mode
            r = subprocess.run([str(td/'vodaui-launcher'),'--base',str(td),'--socket',str(sock),'--data-dir',str(data),'--check'], capture_output=True, text=True, timeout=20)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            self.assertIn('VODAUI_LAUNCHER_CHECK_OK', r.stdout)
            # smoke mode (starts serviced and runs smoke)
            r = subprocess.run([str(td/'vodaui-launcher'),'--base',str(td),'--socket',str(sock),'--data-dir',str(data),'--smoke'], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            self.assertIn('SOCKET_READY', r.stdout)
            self.assertIn('SMOKE_OK', r.stdout)
            # cleanup background serviced
            for line in r.stdout.splitlines():
                if line.startswith('PID='):
                    try: os.kill(int(line.split('=',1)[1].strip()), 15)
                    except Exception: pass

if __name__ == '__main__':
    unittest.main()
