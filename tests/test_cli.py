"""End-to-end host CLI tests against a simulated VodaPKG device service."""

import contextlib
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from vodapkg import __version__
from vodapkg.cli import build_parser, main
from vodapkg.device_service.permissions import Policy
from vodapkg.device_service.service import ServiceConfig, VonePkgService
from vodapkg.errors import DeviceError
from vodapkg.installer import pack_app
from tests.helpers import make_native_app, make_test_key

ROOT = Path(__file__).resolve().parent.parent


def run_cli(*args, env=None):
    cmd = [sys.executable, str(ROOT / "bin" / "vodapkg"), *[str(a) for a in args]]
    return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60, check=False)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.key = make_test_key(self.root)
        self.state = self.root / "state"
        from vodapkg.crypto import key_id, load_private_key

        trusted = {key_id(load_private_key(self.key).public_key())}
        self.service = VonePkgService(
            ServiceConfig(
                state_dir=self.state,
                incoming_dir=self.state / "incoming",
                status_dir=self.state / "status",
                launcher_apps_dir=self.root / "applications",
                launcher_index=self.root / "vodaui-apps.json",
                policy=Policy(require_signature=True, trusted_key_ids=trusted),
            )
        )
        self.socket_path = self.root / "vpkg.sock"
        self.thread = threading.Thread(
            target=self.service.serve_forever, args=(self.socket_path, 0.2), daemon=True
        )
        self.thread.start()
        for _ in range(50):
            if self.socket_path.exists():
                break
            time.sleep(0.02)
        self.env = dict(os.environ)
        self.env["PYTHONPATH"] = str(ROOT)
        self.env["VODAPKG_SERVICE_SOCKET"] = str(self.socket_path)
        self.env["VODAPKG_INCOMING_DIR"] = str(self.state / "incoming")

    def tearDown(self):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.connect(str(self.socket_path))
                s.sendall(b'{"id":0,"method":"health"}\n')
        except OSError:
            pass
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def test_version(self):
        res = run_cli("--version", env=self.env)
        self.assertEqual(res.returncode, 0)
        self.assertIn(__version__, res.stdout)

    def test_pack_default_output_name(self):
        src = make_native_app(self.root / "app")
        workdir = self.root / "work"
        workdir.mkdir()
        out = workdir / "app_pak.vpkg"
        buf = io.StringIO()
        cwd = os.getcwd()
        try:
            os.chdir(workdir)
            with contextlib.redirect_stdout(buf):
                code = main(["pack", str(src), "--sign", "--key", str(self.key)])
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 0, buf.getvalue())
        self.assertTrue(out.is_file())
        from vodapkg.package import read_package

        pkg = read_package(out)
        self.assertTrue(pkg.is_signed)
        self.assertEqual(pkg.package_id, "com.example.demo")

    def test_pack_install_list_logs_update_uninstall(self):
        src = make_native_app(self.root / "app")
        v1 = self.root / "v1.vpkg"
        res = run_cli(
            "pack", src, "--output", v1, "--sign", "--key", self.key,
            "--service", self.socket_path, "--install", "--allow-unsigned", env=self.env,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("installed: com.example.demo 1.0.0", res.stdout)

        res = run_cli("--service", self.socket_path, "app", "list", env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("com.example.demo", res.stdout)

        res = run_cli("--service", self.socket_path, "app", "logs", "com.example.demo", env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("installed", res.stdout)

        res = run_cli(
            "--service", self.socket_path, "app", "install", v1,
            "--allow-unsigned", env=self.env,
        )
        self.assertEqual(res.returncode, 7, res.stderr + res.stdout)
        self.assertIn("already installed", res.stderr)

        (src / "vodapkg.toml").write_text(
            (src / "vodapkg.toml").read_text(encoding="utf-8").replace('version = "1.0.0"', 'version = "1.1.0"'),
            encoding="utf-8",
        )
        res = run_cli(
            "--service", self.socket_path, "app", "update", src,
            "--sign", "--key", self.key, "--allow-unsigned", env=self.env,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("updated: com.example.demo 1.1.0", res.stdout)

        res = run_cli("--service", self.socket_path, "app", "uninstall", "com.example.demo", env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("uninstalled: com.example.demo", res.stdout)

    def test_install_unsigned_rejected_by_device(self):
        src = make_native_app(self.root / "app", "com.example.unsigned")
        out = self.root / "unsigned.vpkg"
        pack_app(src, output=out)
        res = run_cli("--service", self.socket_path, "app", "install", out, env=self.env)
        self.assertEqual(res.returncode, 5, res.stderr + res.stdout)
        self.assertIn("unsigned", res.stderr.lower())

    def test_device_list_and_info_report_sony_firmware(self):
        res = run_cli("device", "list", "--json", env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        sony = [d for d in data if d["id"] == "054c:0340"]
        if sony:
            self.assertEqual(sony[0]["kind"], "sony_original")
            self.assertFalse(sony[0]["supports_vodapkg_install"])

        res = run_cli("device", "info", env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("MTP/PTP transfers files only", res.stdout)

    def test_pack_install_without_service_fails_clearly(self):
        src = make_native_app(self.root / "app", "com.example.noservice")
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT)
        env.pop("VODAPKG_SERVICE_SOCKET", None)
        env.pop("VODAPKG_INCOMING_DIR", None)
        # Unsigned package is rejected before device contact by default (safe default).
        res = run_cli("pack", src, "--install", env=env)
        self.assertEqual(res.returncode, 5, res.stderr + res.stdout)
        self.assertIn("unsigned", res.stderr.lower())

        # When explicitly allowed for local dev, missing device/service is reported clearly.
        res = run_cli("pack", src, "--install", "--allow-unsigned", env=env)
        self.assertEqual(res.returncode, 6, res.stderr + res.stdout)
        self.assertTrue(
            ("no VodaUI installation service detected" in res.stderr) or ("no USB device found" in res.stderr),
            res.stderr,
        )

    def test_parser_accepts_options_before_and_after_subcommand(self):
        p = build_parser()
        a = p.parse_args(["--service", "/tmp/s", "app", "list"])
        self.assertEqual(a.service, "/tmp/s")
        b = p.parse_args(["app", "list", "--service", "/tmp/s"])
        self.assertEqual(b.service, "/tmp/s")

    def test_missing_package_error(self):
        res = run_cli("--service", self.socket_path, "app", "install", "/nonexistent.vpkg", env=self.env)
        self.assertEqual(res.returncode, 4, res.stderr + res.stdout)
        self.assertIn("package not found", res.stderr)


class SimulatedMtpTests(unittest.TestCase):
    """Verify the MTP transfer-then-install protocol without touching a camera."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.key = make_test_key(self.root)
        self.remote = self.root / "mtp"
        self.remote.mkdir()
        state = self.root / "state"
        from vodapkg.crypto import key_id, load_private_key

        self.service = VonePkgService(
            ServiceConfig(
                state_dir=state,
                incoming_dir=self.remote / "VodaPKG" / "incoming",
                status_dir=self.remote / "VodaPKG" / "status",
                launcher_apps_dir=self.root / "applications",
                launcher_index=self.root / "apps.json",
                policy=Policy(require_signature=True, trusted_key_ids={key_id(load_private_key(self.key).public_key())}),
            )
        )

        service = self.service

        class FakeMtp:
            available = True

            def send_file(self, local: Path, remote_name=None, progress=None):
                dest = service.config.incoming_dir / (remote_name or local.name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(local.read_bytes())
                if progress:
                    progress(dest.stat().st_size, dest.stat().st_size, str(dest))
                return str(dest)

            def read_status(self, status_name: str):
                path = service.config.status_dir / status_name
                return path.read_text(encoding="utf-8") if path.is_file() else None

        self.mtp = FakeMtp()

    def tearDown(self):
        self.tmp.cleanup()

    def test_transfer_then_install_protocol(self):
        from vodapkg.transport import StatusFileTransport

        transport = StatusFileTransport(mtp=self.mtp, poll_interval=0.02, timeout=5)
        src = make_native_app(self.root / "app", "com.example.mtp")
        pkg = self.root / "mtp.vpkg"
        pack_app(src, output=pkg, sign=True, key=self.key)

        stop = threading.Event()

        def device_loop():
            while not stop.is_set():
                self.service.process_incoming()
                time.sleep(0.02)

        t = threading.Thread(target=device_loop, daemon=True)
        t.start()
        try:
            remote = transport.send_package(pkg)
            self.assertTrue((self.service.config.incoming_dir / pkg.name).is_file())
            res = transport.call(
                "install",
                {
                    "package_path": Path(remote).name,
                    "expected_id": "com.example.mtp",
                    "allow_unsigned": False,
                },
                timeout=5,
            )
            self.assertEqual(res["id"], "com.example.mtp")
            self.assertEqual(self.service.info("com.example.mtp")["app"]["version"], "1.0.0")
            listed = transport.call("list", timeout=5)
            self.assertEqual(listed["count"], 1)
            transport.call("uninstall", {"id": "com.example.mtp"}, timeout=5)
            self.assertEqual(self.service.list()["count"], 0)
        finally:
            stop.set()
            t.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
