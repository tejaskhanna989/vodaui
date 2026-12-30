"""MTP file-transfer backend (transfer only — MTP cannot execute install commands).

Uses libmtp CLI tools (mtp-sendfile, mtp-getfile, mtp-files, mtp-newfolder)
when present, with a GVfs/GIO mounted-volume fallback. All operations are
pure file transfers; installation is initiated by the on-device VodaPKG
service watching the incoming directory.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

from .errors import DeviceError

DEFAULT_REMOTE_DIR = "VodaPKG/incoming"
DEFAULT_STATUS_DIR = "VodaPKG/status"


def _run(cmd: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DeviceError(f"MTP command failed: {exc}") from exc


class MtpBackend:
    def __init__(self, remote_dir: str = DEFAULT_REMOTE_DIR, status_dir: str = DEFAULT_STATUS_DIR):
        self.remote_dir = remote_dir.strip("/")
        self.status_dir = status_dir.strip("/")
        self.tools = {name: shutil.which(name) for name in ("mtp-sendfile", "mtp-getfile", "mtp-files", "mtp-newfolder")}

    @property
    def available(self) -> bool:
        return bool(self.tools["mtp-sendfile"] and self.tools["mtp-getfile"])

    def list_devices(self) -> list[str]:
        """Return raw MTP device descriptions from mtp-detect (read-only)."""
        tool = shutil.which("mtp-detect")
        if not tool:
            return []
        proc = _run([tool], timeout=15)
        lines = proc.stdout.splitlines()
        out = []
        for line in lines:
            if re.search(r"idVendor|idProduct|bcdDevice|Product|SerialNumber|Manufacturer", line, re.I):
                out.append(line.strip())
        return out

    def create_incoming_folder(self) -> None:
        if not self.tools["mtp-newfolder"]:
            return
        parent = "0"
        for part in self.remote_dir.split("/"):
            proc = _run([self.tools["mtp-newfolder"], part, parent, "0"], timeout=20)
            m = re.search(r"New folder created with ID:\s*(\d+)", proc.stdout)
            if m:
                parent = m.group(1)
        for part in self.status_dir.split("/"):
            proc = _run([self.tools["mtp-newfolder"], part, "0", "0"], timeout=20)
            m = re.search(r"New folder created with ID:\s*(\d+)", proc.stdout)
            if m:
                break

    def send_file(self, local: Path, remote_name: str | None = None, progress=None) -> str:
        """Upload a local file to the MTP incoming folder; returns remote path."""
        if not local.is_file():
            raise DeviceError(f"cannot transfer missing file: {local}")
        if not self.tools["mtp-sendfile"]:
            raise DeviceError(
                "mtp-sendfile (libmtp) not installed",
                hint="Install libmtp-utils or use a VodaUI USB service transport.",
            )
        remote = f"/{self.remote_dir}/{remote_name or local.name}"
        self.create_incoming_folder()
        if progress:
            progress(0, local.stat().st_size, remote)
        proc = _run([self.tools["mtp-sendfile"], str(local), remote], timeout=300)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            raise DeviceError(
                f"MTP transfer failed for {local.name}: {detail or f'exit {proc.returncode}'}",
                hint="Verify an MTP device is connected and its storage is unlocked.",
            )
        if progress:
            size = local.stat().st_size
            progress(size, size, remote)
        return remote

    def read_status(self, status_name: str) -> str | None:
        """Download a device-written status file (read-only)."""
        if not self.tools["mtp-getfile"]:
            return None
        remote = f"/{self.status_dir}/{status_name}"
        listing = _run([self.tools["mtp-files"]], timeout=30).stdout
        file_id = self._find_file_id(listing, status_name)
        if file_id is None:
            return None
        proc = _run([self.tools["mtp-getfile"], file_id, str(status_name)], timeout=30)
        if proc.returncode != 0:
            return None
        local = Path.cwd() / status_name
        if not local.is_file():
            return None
        try:
            return local.read_text(encoding="utf-8", errors="replace")
        finally:
            local.unlink(missing_ok=True)

    @staticmethod
    def _find_file_id(listing: str, name: str) -> str | None:
        blocks = re.split(r"\nFile ID:\s*", listing)
        for block in blocks[1:]:
            file_id = block.splitlines()[0].strip()
            if re.search(rf"^Filename:\s*{re.escape(name)}\s*$", block, re.M):
                return file_id
        return None
