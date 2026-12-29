import subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class StockRuntimeTests(unittest.TestCase):
    def test_launcher_builds_host(self):
        out = Path('/tmp/vodaui-launcher-test')
        subprocess.check_call(['gcc','-O2','-Wall','-Wextra','-std=c11','-o',str(out),str(ROOT/'system/vodaui_launcher.c')])
        self.assertTrue(out.exists())

    def test_docs_and_scripts_exist(self):
        self.assertTrue((ROOT/'docs/STOCK_FIRMWARE_APP_COMPATIBILITY.md').exists())
        self.assertTrue((ROOT/'build/scripts/build_arm_static_runtime.sh').exists())
        self.assertTrue((ROOT/'.github/workflows/stock-runtime.yml').exists())
        t = (ROOT/'docs/STOCK_FIRMWARE_APP_COMPATIBILITY.md').read_text()
        self.assertIn('No install/execution on physical camera', t)
        self.assertIn('Static linking', t)

if __name__ == '__main__':
    unittest.main()
