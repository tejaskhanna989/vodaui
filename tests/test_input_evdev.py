import os, struct, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / 'input' / 'vodaui-inputd'

def make_event(type_, code, value):
    # struct input_event on 64-bit linux: timeval(8+8) + type(2)+code(2)+value(4)
    return struct.pack('llHHi', 0, 0, type_, code, value)

class EvdevTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.check_call(['make','-C',str(ROOT/'input'),'clean','all'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def test_maps_buttons(self):
        # EV_KEY=1, press value=1
        events = b''.join([
            make_event(1, 116, 1),  # KEY_POWER
            make_event(1, 212, 1),  # KEY_CAMERA
            make_event(1, 115, 1),  # KEY_VOLUMEUP? no, zoom in is 418
        ])
        # use correct codes: KEY_POWER=116, KEY_CAMERA=212, KEY_ZOOMIN=418, KEY_ZOOMOUT=419, KEY_PLAYBACK=164
        events = b''.join([
            make_event(1, 116, 1),
            make_event(1, 212, 1),
            make_event(1, 418, 1),
            make_event(1, 419, 1),
            make_event(1, 164, 1),
        ])
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(events)
            path = f.name
        try:
            p = subprocess.run([str(BIN), path], capture_output=True, text=True, timeout=5)
            lines = [l for l in p.stdout.splitlines() if l.strip()]
            self.assertEqual(len(lines), 5)
            actions = [__import__('json').loads(l)['action'] for l in lines]
            self.assertEqual(actions, ['open_power_menu','toggle_screen','volume_up','volume_down','open_gallery'])
        finally:
            os.unlink(path)

if __name__ == '__main__':
    unittest.main()
