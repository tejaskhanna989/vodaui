import json, subprocess, tempfile, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / 'shell' / 'vodaui-ipc'

class CIPCIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.check_call(['make','-C',str(ROOT/'shell'),'clean','all'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sock = Path(self.tmp.name)/'vodaui.sock'
        self.data = Path(self.tmp.name)/'data'
        self.proc = subprocess.Popen(['python3','-m','system.service_daemon','--socket',str(self.sock),'--data-dir',str(self.data)], cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for _ in range(50):
            if self.sock.exists(): break
            time.sleep(0.1)
        self.assertTrue(self.sock.exists())

    def tearDown(self):
        self.proc.terminate()
        try: self.proc.wait(timeout=2)
        except Exception: self.proc.kill()
        for s in (self.proc.stdout, self.proc.stderr):
            try: s.close()
            except Exception: pass
        self.tmp.cleanup()

    def call(self, method, params='{}'):
        p = subprocess.run([str(BIN), str(self.sock), method, params], capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads(p.stdout.strip())

    def test_c_client_settings_and_buttons(self):
        r = self.call('health')
        self.assertTrue(r['ok'])
        r = self.call('settings.set', '{"section":"appearance","key":"theme","value":"dark"}')
        self.assertTrue(r['ok'])
        r = self.call('settings.get', '{"section":"appearance","key":"theme"}')
        self.assertEqual(r['result'], 'dark')
        r = self.call('buttons.mapping')
        self.assertEqual(r['result']['power'], 'open_power_menu')
        r = self.call('power.action', '{"action":"sleep"}')
        self.assertEqual(r['result']['status'], 'ok')
        r = self.call('apps.launch', '{"app_id":"com.vodaui.vext"}')
        self.assertEqual(r['result']['name'], 'Vext')

if __name__ == '__main__':
    unittest.main()
