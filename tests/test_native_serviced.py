import json, os, signal, subprocess, tempfile, time, unittest
from pathlib import Path
from system.ipc_client import call

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / 'system' / 'vodaui-serviced'

class NativeServicedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.check_call(['make','-C',str(ROOT/'system'),'clean','all'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sock = Path(self.tmp.name)/'vodaui.sock'
        self.data = Path(self.tmp.name)/'data'
        self.proc = subprocess.Popen([str(BIN), '--socket', str(self.sock), '--data-dir', str(self.data)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for _ in range(50):
            if self.sock.exists(): break
            time.sleep(0.1)
        self.assertTrue(self.sock.exists(), 'native daemon did not start')

    def tearDown(self):
        self.proc.terminate()
        try: self.proc.wait(timeout=2)
        except Exception: self.proc.kill()
        for s in (self.proc.stdout, self.proc.stderr):
            try: s.close()
            except Exception: pass
        self.tmp.cleanup()

    def test_health_settings_buttons_apps_notifications_power(self):
        r = call(self.sock, 'health')
        self.assertTrue(r['ok'])
        r = call(self.sock, 'settings.set', {'section':'appearance','key':'theme','value':'dark'})
        self.assertTrue(r['ok'])
        r = call(self.sock, 'settings.get', {'section':'appearance','key':'theme'})
        self.assertEqual(r['result'], 'dark')
        r = call(self.sock, 'buttons.mapping')
        self.assertEqual(r['result']['power'], 'open_power_menu')
        r = call(self.sock, 'buttons.remap', {'button':'media_view','action':'open_camera'})
        self.assertEqual(r['result']['media_view'], 'open_camera')
        r = call(self.sock, 'apps.launch', {'app_id':'com.vodaui.view'})
        self.assertEqual(r['result']['name'], 'View')
        r = call(self.sock, 'notifications.push', {'app_id':'com.vodaui.input','title':'Button media_view','body':'open_gallery'})
        self.assertTrue(r['ok'])
        r = call(self.sock, 'notifications.list')
        self.assertGreaterEqual(len(r['result']), 1)
        r = call(self.sock, 'power.action', {'action':'sleep'})
        self.assertEqual(r['result']['status'], 'ok')
        r = call(self.sock, 'power.state')
        self.assertFalse(r['result']['screen_on'])

if __name__ == '__main__':
    unittest.main()
