import json, os, socket, struct, subprocess, tempfile, time, unittest
from pathlib import Path
from system.ipc_client import call

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / 'input' / 'vodaui-inputd'

def make_event(type_, code, value):
    return struct.pack('llHHi', 0, 0, type_, code, value)

class InputIPCIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.check_call(['make','-C',str(ROOT/'input'),'clean','all'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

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

    def test_evdev_events_forward_to_daemon(self):
        # send playback (maps to notification push in inputd IPC mode) and power (power.action)
        events = b''.join([make_event(1,164,1), make_event(1,116,1)])
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(events); path=f.name
        try:
            p = subprocess.run([str(BIN), path, '--socket', str(self.sock)], capture_output=True, text=True, timeout=5)
            self.assertEqual(p.returncode, 0)
            actions = [json.loads(l)['action'] for l in p.stdout.splitlines() if l.strip()]
            self.assertIn('open_gallery', actions)
            self.assertIn('open_power_menu', actions)
            # daemon received at least the notification from playback action
            r = call(self.sock, 'notifications.list')
            self.assertTrue(r['ok'])
            self.assertGreaterEqual(len(r['result']), 1)
        finally:
            os.unlink(path)

if __name__ == '__main__':
    unittest.main()
