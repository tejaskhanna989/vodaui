import json, os, socket, subprocess, tempfile, time, unittest
from pathlib import Path
from system.ipc_client import call

class IPCTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sock = Path(self.tmp.name)/'voneui.sock'
        self.data = Path(self.tmp.name)/'data'
        self.proc = subprocess.Popen(['python3','-m','system.service_daemon','--socket',str(self.sock),'--data-dir',str(self.data)], cwd=str(Path(__file__).resolve().parents[1]), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for _ in range(50):
            if self.sock.exists(): break
            time.sleep(0.1)
        self.assertTrue(self.sock.exists(), 'daemon did not start')

    def tearDown(self):
        self.proc.terminate()
        try: self.proc.wait(timeout=2)
        except Exception: self.proc.kill()
        for s in (self.proc.stdout, self.proc.stderr):
            try: s.close()
            except Exception: pass
        self.tmp.cleanup()

    def test_health_and_settings(self):
        r = call(self.sock, 'health')
        self.assertTrue(r['ok'])
        r = call(self.sock, 'settings.set', {'section':'appearance','key':'theme','value':'dark'})
        self.assertTrue(r['ok'])
        r = call(self.sock, 'settings.get', {'section':'appearance','key':'theme'})
        self.assertEqual(r['result'], 'dark')

    def test_buttons(self):
        r = call(self.sock, 'buttons.mapping')
        self.assertEqual(r['result']['power'], 'open_power_menu')
        r = call(self.sock, 'buttons.remap', {'button':'media_view','action':'open_camera'})
        self.assertEqual(r['result']['media_view'], 'open_camera')

    def test_notifications_power_apps(self):
        r = call(self.sock, 'notifications.push', {'app_id':'com.voneui.vonitor','title':'Hi','body':'there'})
        self.assertTrue(r['ok'])
        r = call(self.sock, 'notifications.list')
        self.assertEqual(len(r['result']), 1)
        r = call(self.sock, 'power.action', {'action':'sleep'})
        self.assertEqual(r['result']['status'], 'ok')
        r = call(self.sock, 'apps.launch', {'app_id':'com.voneui.view'})
        self.assertEqual(r['result']['name'], 'View')

if __name__ == '__main__':
    unittest.main()
