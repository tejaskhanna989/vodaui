"""VodaUI on-device VodaPKG installation service.

Features: strict package validation, Ed25519 signature + SHA-256 verification,
atomic install/update/uninstall with journal rollback, dependency and permission
enforcement, installation logs, launcher integration, recovery from interrupted
installations, Unix-socket RPC and an MTP-safe transfer-then-install watcher.

MTP is only used for transferring *.vpkg and *.request files; installation is
performed entirely by this on-device service.
"""

from __future__ import annotations

import argparse
import json
import os
import select
import shutil
import signal
import socket
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import __version__
from ..errors import ServiceError, ValidationError, VonePkgError
from ..package import extract_package
from .launcher import remove_launcher, sync_launcher
from .permissions import Policy
from .registry import AppRegistry, now
from .vpkg import permissions_of, validate_for_install

MAX_LINE = 1024 * 1024
ALLOWED_METHODS = {"install", "update", "uninstall", "list", "info", "logs", "health", "status"}


@dataclass
class ServiceConfig:
    state_dir: Path = Path("/var/lib/vodaui/vpkg")
    incoming_dir: Path = Path("/var/lib/vodaui/vpkg/incoming")
    status_dir: Path = Path("/var/lib/vodaui/vpkg/status")
    launcher_apps_dir: Path = Path("/usr/share/applications")
    launcher_index: Path = Path("/usr/share/vodaui/apps.json")
    policy: Policy | None = None

    def __post_init__(self) -> None:
        self.state_dir = Path(self.state_dir)
        self.incoming_dir = Path(self.incoming_dir)
        self.status_dir = Path(self.status_dir)
        self.launcher_apps_dir = Path(self.launcher_apps_dir)
        self.launcher_index = Path(self.launcher_index)
        for path in (self.state_dir, self.incoming_dir, self.status_dir):
            path.mkdir(parents=True, exist_ok=True)
        if self.policy is None:
            self.policy = Policy()


class VonePkgService:
    def __init__(self, config: ServiceConfig | None = None):
        self.config = config or ServiceConfig()
        self.registry = AppRegistry(self.config.state_dir / "registry.sqlite")
        self.apps_dir = self.config.state_dir / "apps"
        self.staging_dir = self.config.state_dir / "staging"
        self.backup_dir = self.config.state_dir / "backup"
        for path in (self.apps_dir, self.staging_dir, self.backup_dir):
            path.mkdir(parents=True, exist_ok=True)
        self.recover()

    # ---------- recovery ----------

    def recover(self) -> list[str]:
        """Roll back incomplete operations recorded in the journal."""
        actions = []
        for entry in self.registry.pending_journal():
            target = Path(entry["target_dir"])
            backup = Path(entry["backup_dir"]) if entry["backup_dir"] else None
            if backup and backup.exists():
                if target.exists():
                    shutil.rmtree(target)
                shutil.move(str(backup), str(target))
                actions.append(f"restored {entry['app_id']} from backup after interrupted {entry['op']}")
            else:
                if target.exists():
                    shutil.rmtree(target)
                if entry["op"] == "uninstall":
                    actions.append(f"cleaned partial uninstall of {entry['app_id']}")
                else:
                    self.registry.delete(entry["app_id"])
                    actions.append(f"rolled back incomplete install of {entry['app_id']}")
            self.registry.journal_finish(entry["id"], "rolled_back")
            self.registry.add_log(entry["app_id"], "warn", actions[-1])
        sync_launcher(self.registry.list(), self.config.launcher_apps_dir, self.config.launcher_index)
        return actions

    # ---------- path safety ----------

    def _safe_incoming_path(self, raw: str) -> Path:
        path = Path(raw)
        if not path.is_absolute():
            path = self.config.incoming_dir / path
        resolved = path.resolve()
        try:
            resolved.relative_to(self.config.incoming_dir.resolve())
        except ValueError as exc:
            raise ValidationError("package path must be inside the device incoming directory") from exc
        return resolved

    # ---------- core operations ----------

    def install(self, package_path: str, *, update: bool = False, allow_unsigned: bool = False,
                expected_id: str | None = None, expected_sha256: str | None = None,
                request_id: str | None = None) -> dict[str, Any]:
        archive = self._safe_incoming_path(package_path)
        pkg = validate_for_install(
            archive,
            policy=self.config.policy,
            installed_versions=self.registry.installed_versions(),
            allow_unsigned=allow_unsigned,
            expected_id=expected_id,
            expected_sha256=expected_sha256,
        )
        app_id = pkg.manifest.id
        existing = self.registry.get(app_id)
        if update and existing is None:
            raise ValidationError(f"cannot update {app_id}: application is not installed")
        if not update and existing is not None:
            raise ValidationError(
                f"{app_id} {existing['version']} is already installed; use `app update`"
            )

        target = self.apps_dir / app_id.replace("/", "_")
        staging = self.staging_dir / f"{app_id}-{uuid.uuid4().hex[:8]}"
        backup = self.backup_dir / f"{app_id}-{uuid.uuid4().hex[:8]}"
        journal_id = None
        moved_target = False
        moved_staging = False
        self.registry.add_log(app_id, "info", f"validated {archive.name} (v{pkg.manifest.version})")
        try:
            extract_package(pkg, archive, staging)
            if target.exists():
                shutil.move(str(target), str(backup))
                moved_target = True
            journal_id = self.registry.journal_start(
                "update" if update else "install", app_id, str(target), str(backup) if moved_target else None
            )
            shutil.move(str(staging), str(target))
            moved_staging = True
            record = {
                "id": app_id,
                "name": pkg.manifest.name,
                "version": pkg.manifest.version,
                "icon": pkg.manifest.icon,
                "build_type": pkg.manifest.build_type,
                "executable": pkg.executable,
                "permissions": permissions_of(pkg.manifest),
                "dependencies": [
                    {"id": d.id, "constraint": d.constraint} for d in pkg.manifest.dependencies
                ],
                "install_dir": str(target),
                "signature_key_id": pkg.signature.get("key_id"),
                "package_sha256": expected_sha256 or "",
                "installed_at": existing["installed_at"] if existing else now(),
                "updated_at": now(),
            }
            self.registry.upsert(record)
            sync_launcher(self.registry.list(), self.config.launcher_apps_dir, self.config.launcher_index)
            self.registry.journal_finish(journal_id, "committed")
            self.registry.add_log(app_id, "info", f"installed {app_id} {pkg.manifest.version}")
            result = {
                "id": app_id,
                "name": pkg.manifest.name,
                "version": pkg.manifest.version,
                "action": "updated" if update else "installed",
                "signed": pkg.is_signed,
                "install_dir": str(target),
                "launcher_entry": str(
                    self.config.launcher_apps_dir / f"vodapkg-{app_id.replace('.', '_')}.desktop"
                ),
            }
            if request_id:
                self._write_result(request_id, True, result=result)
            return result
        except Exception as exc:
            if journal_id is not None:
                self.registry.journal_finish(journal_id, "rolled_back")
            if moved_staging and target.exists():
                shutil.rmtree(target)
            if moved_target and backup.exists():
                shutil.move(str(backup), str(target))
            if staging.exists():
                shutil.rmtree(staging)
            self.registry.add_log(app_id, "error", f"install failed: {exc}")
            if request_id:
                self._write_result(request_id, False, error=str(exc))
            raise

    def update(self, package_path: str, **kwargs) -> dict[str, Any]:
        return self.install(package_path, update=True, **kwargs)

    def uninstall(self, app_id: str, *, request_id: str | None = None) -> dict[str, Any]:
        record = self.registry.get(app_id)
        if record is None:
            raise ValidationError(f"application not installed: {app_id}")
        target = Path(record["install_dir"])
        backup = self.backup_dir / f"{app_id}-uninstall-{uuid.uuid4().hex[:8]}"
        journal_id = self.registry.journal_start("uninstall", app_id, str(target), None)
        try:
            if target.exists():
                shutil.move(str(target), str(backup))
            self.registry.delete(app_id)
            remove_launcher(app_id, self.config.launcher_apps_dir, self.config.launcher_index)
            self.registry.journal_finish(journal_id, "committed")
            if backup.exists():
                shutil.rmtree(backup)
            self.registry.add_log(app_id, "info", f"uninstalled {app_id} {record['version']}")
            result = {"id": app_id, "action": "uninstalled"}
            if request_id:
                self._write_result(request_id, True, result=result)
            return result
        except Exception as exc:
            self.registry.journal_finish(journal_id, "rolled_back")
            if self.registry.get(app_id) is None:
                self.registry.upsert(record)
            if target.exists():
                shutil.rmtree(target)
            if backup.exists():
                shutil.move(str(backup), str(target))
            sync_launcher(self.registry.list(), self.config.launcher_apps_dir, self.config.launcher_index)
            self.registry.add_log(app_id, "error", f"uninstall failed: {exc}")
            if request_id:
                self._write_result(request_id, False, error=str(exc))
            raise

    def list(self) -> dict[str, Any]:
        return {"apps": self.registry.list(), "count": len(self.registry.list())}

    def info(self, app_id: str) -> dict[str, Any]:
        record = self.registry.get(app_id)
        return {"installed": record is not None, "app": record}

    def logs(self, app_id: str, lines: int = 100) -> dict[str, Any]:
        return {"id": app_id, "logs": self.registry.logs(app_id, lines)}

    def health(self) -> dict[str, Any]:
        return {
            "service": "vodaui-vpkg-service",
            "version": __version__,
            "state_dir": str(self.config.state_dir),
            "vodaui_version": self.config.policy.vodaui_version,
            "require_signature": self.config.policy.require_signature,
            "allow_unsigned_dev": self.config.policy.allow_unsigned_dev,
            "installed_apps": len(self.registry.list()),
            "pending_operations": len(self.registry.pending_journal()),
        }

    def status(self, request_id: str) -> dict[str, Any]:
        path = self.config.status_dir / f"{request_id}.result"
        if not path.is_file():
            raise ValidationError(f"unknown request id: {request_id}")
        return json.loads(path.read_text(encoding="utf-8"))

    # ---------- request/result dispatch ----------

    def _write_result(self, request_id: str, ok: bool, *, result: Any = None, error: str | None = None,
                      hint: str | None = None) -> None:
        payload = {"id": request_id, "ok": ok, "result": result}
        if not ok:
            payload["error"] = {"message": error or "operation failed", "hint": hint}
        dest = self.config.status_dir / f"{request_id}.result"
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, dest)

    def dispatch(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if method not in ALLOWED_METHODS:
            raise ValidationError(f"unknown service method: {method!r}")
        params = dict(params or {})
        request_id = params.get("request_id")
        try:
            if method == "health":
                result = self.health()
            elif method == "list":
                result = self.list()
            elif method == "info":
                result = self.info(str(params.get("id", "")))
            elif method == "logs":
                result = self.logs(str(params.get("id", "")), int(params.get("lines", 100)))
            elif method == "status":
                result = self.status(str(params.get("id", "")))
            elif method in ("install", "update"):
                result = self.install(
                    str(params.get("package_path", "")),
                    update=(method == "update"),
                    allow_unsigned=bool(params.get("allow_unsigned", False)),
                    expected_id=params.get("expected_id"),
                    expected_sha256=params.get("expected_sha256"),
                    request_id=request_id,
                )
            else:  # uninstall
                result = self.uninstall(str(params.get("id", "")), request_id=request_id)
        except VonePkgError as exc:
            if request_id:
                self._write_result(request_id, False, error=exc.message, hint=exc.hint)
            raise
        return result

    def process_incoming(self) -> int:
        """Process *.request markers dropped via MTP; return number processed."""
        count = 0
        for req_file in sorted(self.config.incoming_dir.glob("*.request")):
            if req_file.stat().st_size > MAX_LINE:
                continue
            request_id = req_file.stem
            try:
                data = json.loads(req_file.read_text(encoding="utf-8"))
                method = str(data.get("method", ""))
                params = dict(data.get("params") or {})
                params["request_id"] = request_id
                if method in ("install", "update") and not params.get("package_path"):
                    candidate = self.config.incoming_dir / f"{params.get('expected_id', 'app')}.vpkg"
                    if candidate.is_file():
                        params["package_path"] = str(candidate)
                result = self.dispatch(method, params)
                self._write_result(request_id, True, result=result)
            except VonePkgError as exc:
                self._write_result(request_id, False, error=exc.message, hint=exc.hint)
            except Exception as exc:
                self._write_result(request_id, False, error=str(exc))
            finally:
                req_file.unlink(missing_ok=True)
                count += 1
        return count

    # ---------- Unix socket server ----------

    def serve_forever(self, socket_path: str | Path, watch_interval: float = 1.0) -> None:
        sock_path = Path(socket_path)
        sock_path.parent.mkdir(parents=True, exist_ok=True)
        if sock_path.exists():
            sock_path.unlink()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(sock_path))
        server.listen(16)
        running = {"value": True}

        def _stop(signum, frame):
            running["value"] = False

        # Signal handlers only work in the main thread (tests run service in threads).
        try:
            signal.signal(signal.SIGTERM, _stop)
            signal.signal(signal.SIGINT, _stop)
        except ValueError:
            pass
        try:
            while running["value"]:
                ready, _, _ = select.select([server], [], [], watch_interval)
                if ready:
                    conn, _ = server.accept()
                    try:
                        conn.settimeout(30)
                        buf = b""
                        while b"\n" not in buf and len(buf) < MAX_LINE:
                            chunk = conn.recv(65536)
                            if not chunk:
                                break
                            buf += chunk
                        if buf:
                            req: dict[str, Any] = {}
                            try:
                                req = json.loads(buf.split(b"\n", 1)[0].decode("utf-8"))
                                result = self.dispatch(str(req.get("method")), req.get("params"))
                                resp = {"id": req.get("id"), "ok": True, "result": result}
                            except VonePkgError as exc:
                                resp = {
                                    "id": req.get("id"),
                                    "ok": False,
                                    "error": {"message": exc.message, "hint": exc.hint},
                                }
                            except Exception as exc:
                                resp = {
                                    "id": req.get("id") if isinstance(req, dict) else None,
                                    "ok": False,
                                    "error": {"message": str(exc)},
                                }
                            conn.sendall((json.dumps(resp, sort_keys=True) + "\n").encode("utf-8"))
                    finally:
                        conn.close()
                self.process_incoming()
        finally:
            server.close()
            sock_path.unlink(missing_ok=True)


def load_policy(path: Path | None) -> Policy:
    if path is None:
        return Policy()
    data = json.loads(path.read_text(encoding="utf-8"))
    return Policy(
        require_signature=bool(data.get("require_signature", True)),
        trusted_key_ids=set(data.get("trusted_key_ids", [])),
        allow_unsigned_dev=bool(data.get("allow_unsigned_dev", False)),
        allowed_permissions=set(data.get("allowed_permissions", Policy().allowed_permissions)),
        vodaui_version=str(data.get("vodaui_version", "0.1.0")),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="VodaUI VodaPKG installation service")
    parser.add_argument("--state-dir", type=Path, default=Path("/var/lib/vodaui/vpkg"))
    parser.add_argument("--incoming-dir", type=Path, default=None)
    parser.add_argument("--status-dir", type=Path, default=None)
    parser.add_argument("--launcher-apps-dir", type=Path, default=Path("/usr/share/applications"))
    parser.add_argument("--launcher-index", type=Path, default=Path("/usr/share/vodaui/apps.json"))
    parser.add_argument("--socket", type=Path, default=Path("/run/vodaui/vpkg.sock"))
    parser.add_argument("--policy", type=Path, default=None)
    parser.add_argument("--once", action="store_true", help="process pending incoming requests and exit")
    parser.add_argument("--recover", action="store_true", help="run journal recovery and exit")
    parser.add_argument("--version", action="version", version=f"vodaui-vpkg-service {__version__}")
    args = parser.parse_args(argv)
    cfg = ServiceConfig(
        state_dir=args.state_dir,
        incoming_dir=args.incoming_dir or args.state_dir / "incoming",
        status_dir=args.status_dir or args.state_dir / "status",
        launcher_apps_dir=args.launcher_apps_dir,
        launcher_index=args.launcher_index,
        policy=load_policy(args.policy),
    )
    service = VonePkgService(cfg)
    if args.recover:
        for action in service.recover():
            print(action)
        return 0
    if args.once:
        count = service.process_incoming()
        print(f"processed {count} request(s)")
        return 0
    service.serve_forever(args.socket)
    return 0


if __name__ == "__main__":
    sys.exit(main())
