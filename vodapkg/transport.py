"""Device communication transports for VodaPKG.

Two honest transports are supported:
  1. UnixSocketTransport — direct JSON-lines RPC to a running vodaui-vpkg-service
     (on-device Unix socket, or a forwarded USB CDC/bulk bridge on VodaUI Linux).
  2. StatusFileTransport — transfer-then-install over MTP: package files and
     *.request JSON markers are transferred with MTP, and the on-device service
     writes *.result JSON files. MTP never executes commands on the camera.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import time
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from .errors import DeviceError, ServiceError
from .mtp import MtpBackend

DEFAULT_SOCKET = "/run/vodaui/vpkg.sock"
DEFAULT_LOCAL_INCOMING = Path("/var/lib/vodaui/vpkg/incoming")


class DeviceTransport(ABC):
    @abstractmethod
    def call(self, method: str, params: dict[str, Any] | None = None, *, timeout: float = 120.0) -> dict:
        """Invoke a device-side service method and return its result dict."""

    @abstractmethod
    def send_package(self, local: Path, on_progress=None) -> str:
        """Transfer a .vpkg to the device; return the device-side path or name."""

    def close(self) -> None:
        return None

    def __enter__(self) -> "DeviceTransport":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class UnixSocketTransport(DeviceTransport):
    def __init__(self, socket_path: str | Path | None = None, incoming_dir: Path | None = None):
        self.socket_path = Path(
            socket_path or os.environ.get("VODAPKG_SERVICE_SOCKET", DEFAULT_SOCKET)
        )
        self.incoming_dir = Path(
            incoming_dir or os.environ.get("VODAPKG_INCOMING_DIR", DEFAULT_LOCAL_INCOMING)
        )
        self._seq = 0

    def send_package(self, local: Path, on_progress=None) -> str:
        if not local.is_file():
            raise DeviceError(f"package not found: {local}")
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        dest = self.incoming_dir / local.name
        if dest.resolve() != local.resolve():
            shutil.copyfile(local, dest)
        if on_progress:
            size = local.stat().st_size
            on_progress(size, size, str(dest))
        return str(dest)

    def call(self, method: str, params: dict[str, Any] | None = None, *, timeout: float = 120.0) -> dict:
        if not self.socket_path.exists():
            raise DeviceError(
                f"VodaPKG service socket not found: {self.socket_path}",
                hint="Start `vodaui-vpkg-service` on the VodaUI device, or set VODAPKG_SERVICE_SOCKET.",
            )
        self._seq += 1
        request = {"id": self._seq, "method": method, "params": params or {}}
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(timeout)
                sock.connect(str(self.socket_path))
                sock.sendall((json.dumps(request) + "\n").encode("utf-8"))
                buf = b""
                while b"\n" not in buf:
                    chunk = sock.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
        except (OSError, socket.timeout) as exc:
            raise DeviceError(f"VodaPKG service communication failed: {exc}") from exc
        if not buf:
            raise DeviceError("VodaPKG service closed connection without a response")
        try:
            response = json.loads(buf.split(b"\n", 1)[0].decode("utf-8"))
        except Exception as exc:
            raise ServiceError(f"invalid service response: {exc}") from exc
        if not response.get("ok"):
            err = response.get("error") or {}
            raise ServiceError(err.get("message", f"{method} failed"), hint=err.get("hint"))
        return response.get("result", {})


class StatusFileTransport(DeviceTransport):
    """Transfer-then-install transport using MTP file drops only.

    The host never executes commands on the device. It uploads a .vpkg and a
    *.request JSON file; the on-device service picks them up, validates and
    installs the package, then writes *.result JSON to the status folder.
    """

    def __init__(
        self,
        mtp: MtpBackend | None = None,
        *,
        poll_interval: float = 1.0,
        timeout: float = 120.0,
    ):
        self.mtp = mtp or MtpBackend()
        self.poll_interval = poll_interval
        self.timeout = timeout
        if not self.mtp.available:
            raise DeviceError(
                "MTP tools (mtp-sendfile, mtp-getfile) are not available",
                hint="Install libmtp-utils or use --service SOCKET with a running VodaPKG service.",
            )

    def send_package(self, local: Path, on_progress=None) -> str:
        return self.mtp.send_file(local, local.name, progress=on_progress)

    def call(self, method: str, params: dict[str, Any] | None = None, *, timeout: float | None = None) -> dict:
        request_id = uuid.uuid4().hex[:12]
        request_name = f"{request_id}.request"
        result_name = f"{request_id}.result"
        payload = {"id": request_id, "method": method, "params": params or {}}
        tmp = Path(os.environ.get("TMPDIR", "/tmp")) / request_name
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        try:
            self.mtp.send_file(tmp, request_name)
        finally:
            tmp.unlink(missing_ok=True)
        deadline = time.monotonic() + (timeout or self.timeout)
        while time.monotonic() < deadline:
            text = self.mtp.read_status(result_name)
            if text:
                try:
                    response = json.loads(text)
                except Exception as exc:
                    raise ServiceError(f"malformed status result: {exc}") from exc
                if not response.get("ok"):
                    err = response.get("error") or {}
                    raise ServiceError(err.get("message", f"{method} failed"), hint=err.get("hint"))
                return response.get("result", {})
            time.sleep(self.poll_interval)
        raise DeviceError(
            f"timed out waiting for device service result ({result_name})",
            hint="Check that vodaui-vpkg-service is running on the VodaUI device and watching VodaPKG/incoming.",
        )


def make_transport(
    *,
    socket_path: str | Path | None = None,
    service_socket: str | Path | None = None,
    use_mtp: bool = False,
    incoming_dir: Path | None = None,
) -> DeviceTransport:
    if use_mtp:
        return StatusFileTransport()
    return UnixSocketTransport(socket_path=service_socket or socket_path, incoming_dir=incoming_dir)
