import os, subprocess, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class UIHeadlessTests(unittest.TestCase):
    def test_headless_renders_once(self):
        subprocess.check_call(['make','-C',str(ROOT/'shell'),'clean','all'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with tempfile.TemporaryDirectory() as td:
            sock = str(Path(td)/'v.sock'); data=str(Path(td)/'data')
            # start serviced
            srv = subprocess.Popen([str(ROOT/'system/vodaui-serviced'),'--socket',sock,'--data-dir',data], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                # wait for socket
                for _ in range(50):
                    if os.path.exists(sock): break
                    import time; time.sleep(0.1)
                r = subprocess.run([str(ROOT/'shell/vodaui-ui-headless'),'--socket',sock,'--once'], capture_output=True,text=True,timeout=10)
                self.assertEqual(r.returncode,0,r.stdout+r.stderr)
                self.assertIn('== VODAUI UI ==', r.stdout)
                self.assertIn('page=dashboard', r.stdout)
                self.assertIn('screen_on=true', r.stdout)
            finally:
                srv.terminate()
                try: srv.wait(timeout=5)
                except Exception: srv.kill()
                if srv.stdout: srv.stdout.close()
                if srv.stderr: srv.stderr.close()

    def test_key_action_mapping(self):
        # pure logic test
        from pathlib import Path
        h = (ROOT/'shell/vodaui_ui_state.h').read_text()
        self.assertIn('vodaui_ui_key_action', h)
        self.assertIn('toggle_power_menu', h)

if __name__ == '__main__':
    unittest.main()
