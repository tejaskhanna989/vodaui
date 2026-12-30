"""Device-side VodaPKG service tests (simulated VodaUI Linux environment)."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from vodapkg.device_service.launcher import sync_launcher
from vodapkg.device_service.permissions import Policy, satisfies
from vodapkg.device_service.service import ServiceConfig, VonePkgService
from vodapkg.errors import SignatureError, ValidationError
from vodapkg.installer import pack_app
from vodapkg.manifest import load_source_manifest
from tests.helpers import make_icon, make_test_key


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.key = make_test_key(self.root)
        self.state = self.root / "state"
        self.cfg = ServiceConfig(
            state_dir=self.state,
            incoming_dir=self.state / "incoming",
            status_dir=self.state / "status",
            launcher_apps_dir=self.root / "applications",
            launcher_index=self.root / "vodaui-apps.json",
            policy=Policy(
                require_signature=True,
                trusted_key_ids={self._key_id()},
                allow_unsigned_dev=False,
            ),
        )
        self.service = VonePkgService(self.cfg)

    def tearDown(self):
        self.tmp.cleanup()

    def _key_id(self) -> str:
        from vodapkg.crypto import key_id, load_private_key

        return key_id(load_private_key(self.key).public_key())

    def _pkg(self, app_id="com.example.demo", version="1.0.0", *, sign=True,
             permissions=None, deps=None, name="Demo App", vodaui=">=0.1.0") -> Path:
        src = self.root / f"src_{app_id.replace('.', '_')}_{version}"
        (src / "src").mkdir(parents=True, exist_ok=True)
        make_icon(src / "assets" / "icon.png")
        perms = permissions if permissions is not None else {"camera": False, "storage": False, "network": False}
        perm_text = "\n".join(f"{k} = {str(v).lower()}" for k, v in perms.items())
        dep_text = ""
        if deps:
            dep_text = "\npackages = [" + ", ".join(f'"{d}"' for d in deps) + "]"
        (src / "vodapkg.toml").write_text(
            f'[app]\nid = "{app_id}"\nname = "{name}"\nversion = "{version}"\n'
            'icon = "assets/icon.png"\n\n'
            '[build]\ntype = "native"\nentry = "src/main.c"\n\n'
            f'[permissions]\n{perm_text}\n\n'
            f'[dependencies]\nvodaui = "{vodaui}"{dep_text}\n',
            encoding="utf-8",
        )
        (src / "src" / "main.c").write_text(
            '#include <stdio.h>\nint main(void){ puts("demo"); return 0; }\n', encoding="utf-8"
        )
        load_source_manifest(src)
        out = self.root / f"{app_id}-{version}.vpkg"
        pack_app(src, output=out, sign=sign, key=self.key if sign else None)
        return out

    def _upload(self, pkg: Path) -> str:
        dest = self.cfg.incoming_dir / pkg.name
        shutil.copyfile(pkg, dest)
        return dest.name

    def test_version_constraints(self):
        self.assertTrue(satisfies("1.2.0", ">=1.0.0"))
        self.assertTrue(satisfies("1.0.0", "==1.0.0"))
        self.assertFalse(satisfies("0.9.0", ">=1.0.0"))
        self.assertTrue(satisfies("2.0.0", "<3.0.0"))
        self.assertTrue(satisfies("1.0.0", "!=1.0.1"))

    def test_install_list_info_logs_uninstall(self):
        name = self._upload(self._pkg())
        result = self.service.install(name)
        self.assertEqual(result["id"], "com.example.demo")
        self.assertEqual(result["action"], "installed")
        self.assertTrue(result["signed"])
        desktop = self.root / "applications" / "vodapkg-com.example.demo.desktop"
        self.assertTrue(desktop.is_file())
        index = json.loads((self.root / "vodaui-apps.json").read_text(encoding="utf-8"))
        self.assertEqual(len(index["apps"]), 1)
        self.assertEqual(self.service.list()["count"], 1)
        self.assertTrue(self.service.info("com.example.demo")["installed"])
        logs = self.service.logs("com.example.demo")["logs"]
        self.assertTrue(any("installed" in e["message"] for e in logs))
        self.assertEqual(self.service.uninstall("com.example.demo")["action"], "uninstalled")
        self.assertFalse(desktop.exists())
        self.assertEqual(self.service.list()["count"], 0)
        self.assertEqual(json.loads((self.root / "vodaui-apps.json").read_text())["apps"], [])

    def test_duplicate_install_rejected(self):
        name = self._upload(self._pkg())
        self.service.install(name)
        with self.assertRaises(ValidationError):
            self.service.install(name)

    def test_update(self):
        name = self._upload(self._pkg(version="1.0.0"))
        self.service.install(name)
        v2 = self._upload(self._pkg(version="2.0.0"))
        result = self.service.update(v2)
        self.assertEqual(result["action"], "updated")
        self.assertEqual(self.service.info("com.example.demo")["app"]["version"], "2.0.0")
        self.assertEqual(len(self.service.registry.pending_journal()), 0)
        # Different app IDs can coexist.
        other = self._upload(self._pkg(app_id="com.example.other"))
        self.service.install(other)
        self.assertEqual(self.service.list()["count"], 2)

    def test_unsigned_rejected_when_policy_requires_signature(self):
        name = self._upload(self._pkg(sign=False))
        with self.assertRaises(SignatureError):
            self.service.install(name)
        self.assertEqual(self.service.list()["count"], 0)

    def test_untrusted_key_rejected(self):
        self.cfg.policy.trusted_key_ids = {"deadbeefdeadbeef"}
        name = self._upload(self._pkg())
        with self.assertRaises(SignatureError):
            self.service.install(name)

    def test_permission_policy_enforcement(self):
        self.cfg.policy.allowed_permissions = {"storage"}
        name = self._upload(self._pkg(permissions={"camera": True, "storage": False}))
        with self.assertRaises(ValidationError):
            self.service.install(name)
        self.assertEqual(self.service.list()["count"], 0)

    def test_dependency_check(self):
        name = self._upload(self._pkg(deps=["com.vodaui.libfoo >=1.0.0"]))
        with self.assertRaises(ValidationError) as ctx:
            self.service.install(name)
        self.assertIn("missing dependency", str(ctx.exception))

    def test_vodaui_version_check(self):
        self.cfg.policy.vodaui_version = "0.0.9"
        name = self._upload(self._pkg())
        with self.assertRaises(ValidationError) as ctx:
            self.service.install(name)
        self.assertIn("requires VodaUI", str(ctx.exception))

    def test_path_escape_rejected(self):
        with self.assertRaises(ValidationError):
            self.service.install("/etc/passwd")
        with self.assertRaises(ValidationError):
            self.service.install("../outside.vpkg")

    def test_expected_id_and_sha256(self):
        pkg = self._pkg()
        name = self._upload(pkg)
        with self.assertRaises(ValidationError):
            self.service.install(name, expected_id="com.example.wrong")
        with self.assertRaises(ValidationError):
            self.service.install(name, expected_sha256="0" * 64)

    def test_process_incoming_request_and_result(self):
        name = self._upload(self._pkg())
        req = {"method": "install", "params": {"package_path": name, "expected_id": "com.example.demo"}}
        (self.cfg.incoming_dir / "req0001.request").write_text(json.dumps(req), encoding="utf-8")
        self.assertEqual(self.service.process_incoming(), 1)
        result = json.loads((self.cfg.status_dir / "req0001.result").read_text(encoding="utf-8"))
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["id"], "com.example.demo")
        self.assertFalse((self.cfg.incoming_dir / "req0001.request").exists())

    def test_failed_request_writes_error_result(self):
        req = {"method": "install", "params": {"package_path": "nonexistent.vpkg"}}
        (self.cfg.incoming_dir / "req0002.request").write_text(json.dumps(req), encoding="utf-8")
        self.service.process_incoming()
        result = json.loads((self.cfg.status_dir / "req0002.result").read_text(encoding="utf-8"))
        self.assertFalse(result["ok"])
        self.assertIn("error", result)

    def test_recovery_after_interrupted_install(self):
        self._upload(self._pkg())
        target = self.service.apps_dir / "com.example.demo"
        target.mkdir()
        (target / "partial").write_text("incomplete", encoding="utf-8")
        self.service.registry.journal_start("install", "com.example.demo", str(target), None)
        self.assertEqual(len(self.service.registry.pending_journal()), 1)
        actions = self.service.recover()
        self.assertTrue(any("rolled back incomplete install" in a for a in actions))
        self.assertFalse(target.exists())
        self.assertEqual(self.service.registry.pending_journal(), [])

    def test_recovery_restores_backup_after_interrupted_update(self):
        name = self._upload(self._pkg())
        self.service.install(name)
        old_version = self.service.info("com.example.demo")["app"]["version"]
        target = self.service.apps_dir / "com.example.demo"
        backup = self.service.backup_dir / "com.example.demo-backup"
        shutil.move(str(target), str(backup))
        target.mkdir()
        (target / "partial").write_text("incomplete", encoding="utf-8")
        self.service.registry.journal_start("update", "com.example.demo", str(target), str(backup))
        actions = self.service.recover()
        self.assertTrue(any("restored" in a for a in actions))
        self.assertTrue((target / "bin").is_dir())
        self.assertEqual(self.service.info("com.example.demo")["app"]["version"], old_version)

    def test_unknown_method_rejected(self):
        with self.assertRaises(ValidationError):
            self.service.dispatch("reboot_device", {})

    def test_health_and_launcher_sync(self):
        health = self.service.health()
        self.assertEqual(health["service"], "vodaui-vpkg-service")
        self.assertTrue(health["require_signature"])
        self.cfg.launcher_apps_dir.mkdir(parents=True, exist_ok=True)
        sync_launcher([], self.cfg.launcher_apps_dir, self.cfg.launcher_index)
        self.assertEqual(json.loads(self.cfg.launcher_index.read_text())["apps"], [])


if __name__ == "__main__":
    unittest.main()
