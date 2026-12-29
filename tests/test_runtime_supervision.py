import json, os, signal, subprocess, tempfile, time, unittest
from pathlib import Path
from system.ipc_client import call

ROOT = Path(__file__).resolve().parents[1]

class RuntimeSupervisionTests(unittest.TestCase):
    def test_start_script_once_starts_daemon(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            env=os.environ.copy()
            env.update({
                'VODAUI_RUNTIME_DIR': str(td/'run'),
                'VODAUI_DATA_DIR': str(td/'data'),
                'VODAUI_LOG_DIR': str(td/'log'),
                'VODAUI_PROJECT_ROOT': str(ROOT),
            })
            p=subprocess.run(['bash', str(ROOT/'init/vodaui-start.sh'), '--once'], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(p.returncode, 0, p.stdout+p.stderr)
            sock = td/'run'/'vodaui.sock'
            self.assertTrue(sock.exists(), (td/'log'/'runtime.log').read_text() if (td/'log'/'runtime.log').exists() else 'no log')
            r = call(sock, 'health')
            self.assertTrue(r['ok'])
            # state sync: mutate then read back
            call(sock, 'settings.set', {'section':'appearance','key':'theme','value':'dark'})
            r = call(sock, 'settings.get', {'section':'appearance','key':'theme'})
            self.assertEqual(r['result'], 'dark')
            # cleanup pid
            pidf = td/'run'/'pids'/'service_daemon.pid'
            if pidf.exists():
                pid=int(pidf.read_text().strip())
                try: os.kill(pid, signal.SIGTERM)
                except Exception: pass

    def test_daemon_restart_by_supervisor_logic(self):
        # simulate: daemon dies, supervisor loop would restart - verify health after restart
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            sock = td/'vodaui.sock'
            data = td/'data'
            proc = subprocess.Popen(['python3','-m','system.service_daemon','--socket',str(sock),'--data-dir',str(data)], cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for _ in range(50):
                if sock.exists(): break
                time.sleep(0.1)
            self.assertTrue(sock.exists())
            proc.terminate(); proc.wait(timeout=2)
            try: sock.unlink()
            except FileNotFoundError: pass
            # restart
            proc2 = subprocess.Popen(['python3','-m','system.service_daemon','--socket',str(sock),'--data-dir',str(data)], cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for _ in range(50):
                if sock.exists(): break
                time.sleep(0.1)
            r = call(sock, 'health')
            self.assertTrue(r['ok'])
            proc2.terminate(); proc2.wait(timeout=2)
            for s in (proc.stdout,proc.stderr,proc2.stdout,proc2.stderr):
                try: s.close()
                except Exception: pass

if __name__ == '__main__':
    unittest.main()
