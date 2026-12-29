"""Versioned .vpkg container format (ZIP-based) with integrity and signature checks.

Layout (v1):
  mimetype        STORED, first entry: application/vnd.vodaui.vpkg+zip; version=1
  manifest.json   canonical JSON describing app metadata, deps, permissions, files
  signature.json  {"algorithm": "Ed25519"|"none", ...}
  files/<path>    payload entries referenced by manifest.json payload.files

Validation order: zip structure -> signature -> manifest -> per-file SHA-256 ->
safe path check. No package content is ever executed during validation.
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import FORMAT_VERSION, MIMETYPE, __version__
from .crypto import canonical_json, sha256, sign_manifest, verify_signature
from .errors import PackageError, SignatureError, ValidationError
from .manifest import Manifest, safe_relpath, validate_package_manifest

MAX_PACKAGE_BYTES = 64 * 1024 * 1024
MAX_ENTRIES = 4096
UNSIGNED_METADATA = {
    "algorithm": "none",
    "key_id": None,
    "signer": "unsigned",
    "signed_at": None,
    "public_key": None,
    "signature": None,
}


@dataclass
class PackageFile:
    path: str
    sha256: str
    size: int
    mode: str = "0644"
    kind: str = "resource"


@dataclass
class Package:
    manifest: Manifest
    files: list[PackageFile] = field(default_factory=list)
    executable: str = ""
    build_info: dict[str, Any] = field(default_factory=dict)
    signature: dict[str, Any] = field(default_factory=lambda: dict(UNSIGNED_METADATA))
    raw_manifest: bytes = b""

    @property
    def is_signed(self) -> bool:
        return self.signature.get("algorithm") == "Ed25519"

    @property
    def package_id(self) -> str:
        return self.manifest.id

    def to_manifest_dict(self) -> dict[str, Any]:
        data = self.manifest.to_dict()
        data["package_id"] = self.manifest.id
        data["build_info"] = self.build_info
        data["payload"] = {
            "executable": self.executable or None,
            "icon": self.manifest.icon or None,
            "files": [vars(f) for f in self.files],
        }
        return data


def build_package(
    manifest: Manifest,
    payload_dir: Path,
    output: Path,
    *,
    executable: str = "",
    target: str = "host",
    sign_key: Path | None = None,
    signer: str = "dev",
) -> Path:
    """Create a .vpkg from a prepared payload directory."""
    validate_package_manifest(manifest.to_dict())
    if executable:
        safe_relpath(executable)

    actual_files = []
    for path in sorted(payload_dir.rglob("*")):
        rel = path.relative_to(payload_dir)
        if path.is_symlink():
            raise ValidationError(f"symlinks are not allowed in package payload: {rel}")
        if path.is_dir():
            continue
        if not path.is_file():
            continue
        rel_str = safe_relpath(rel)
        if rel_str.parts[0] == "files":
            raise ValidationError("payload path 'files' is reserved by the .vpkg format")
        data = path.read_bytes()
        if rel_str.as_posix() == manifest.icon:
            _validate_icon_bytes(data, manifest.icon)
        actual_files.append(
            PackageFile(
                path=rel_str.as_posix(),
                sha256=sha256(data),
                size=len(data),
                mode="0755" if path.stat().st_mode & 0o111 else "0644",
                kind=_file_kind(rel_str.as_posix(), executable, manifest.icon),
            )
        )

    if executable and not any(f.path == executable for f in actual_files):
        raise PackageError(f"declared executable missing from payload: {executable}")
    if manifest.icon and not any(f.path == manifest.icon for f in actual_files):
        raise PackageError(f"declared icon missing from payload: {manifest.icon}")
    total = sum(f.size for f in actual_files)
    if total > MAX_PACKAGE_BYTES:
        raise ValidationError(f"payload too large ({total} bytes > {MAX_PACKAGE_BYTES})")

    pkg = Package(
        manifest=manifest,
        files=actual_files,
        executable=executable,
        build_info={
            "target": target,
            "builder": f"vodapkg {__version__}",
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
    )
    manifest_bytes = canonical_json(pkg.to_manifest_dict())
    pkg.raw_manifest = manifest_bytes
    if sign_key is not None:
        pkg.signature = sign_manifest(manifest_bytes, sign_key, signer=signer)

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mimetype", MIMETYPE, compress_type=zipfile.ZIP_STORED)
        zf.writestr("manifest.json", manifest_bytes)
        zf.writestr("signature.json", canonical_json(pkg.signature))
        for item in pkg.files:
            info = zipfile.ZipInfo(f"files/{item.path}")
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (int(item.mode, 8) & 0xFFFF) << 16
            zf.writestr(info, (payload_dir / item.path).read_bytes())
    return output


def _file_kind(path: str, executable: str, icon: str) -> str:
    if path == executable:
        return "executable"
    if path == icon:
        return "icon"
    suffix = Path(path).suffix.lower()
    if suffix in (".png", ".jpg", ".jpeg", ".svg"):
        return "asset"
    return "resource"


def _validate_icon_bytes(data: bytes, name: str) -> None:
    if len(data) > 2 * 1024 * 1024:
        raise ValidationError(f"icon too large: {name} (max 2 MiB)")
    if Path(name).suffix.lower() in (".png", ".jpg", ".jpeg"):
        from io import BytesIO

        from PIL import Image

        try:
            with Image.open(BytesIO(data)) as img:
                img.verify()
                if max(img.size) > 1024:
                    raise ValidationError(f"icon dimensions too large: {name} ({img.size})")
        except ValidationError:
            raise
        except Exception as exc:
            raise ValidationError(f"invalid image icon {name}: {exc}") from exc


def read_package(path: Path, *, allow_unsigned: bool = False) -> Package:
    """Read and fully validate a .vpkg without extracting or executing anything."""
    if not path.is_file():
        raise PackageError(f"package not found: {path}")
    if path.stat().st_size > MAX_PACKAGE_BYTES:
        raise ValidationError(f"package file too large: {path}")
    try:
        zf = zipfile.ZipFile(path, "r")
    except (zipfile.BadZipFile, OSError) as exc:
        raise PackageError(f"not a valid .vpkg archive: {exc}") from exc
    with zf:
        entries = zf.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ValidationError("package has too many entries")
        if not entries or entries[0].filename != "mimetype":
            raise PackageError("invalid .vpkg: 'mimetype' must be the first entry")
        if zf.read("mimetype").decode("utf-8") != MIMETYPE:
            raise PackageError("invalid .vpkg mimetype or version")
        if entries[0].compress_type != zipfile.ZIP_STORED:
            raise PackageError("invalid .vpkg: 'mimetype' must be stored uncompressed")
        names = {e.filename for e in entries}
        for required in ("manifest.json", "signature.json"):
            if required not in names:
                raise PackageError(f"invalid .vpkg: missing {required}")

        manifest_bytes = zf.read("manifest.json")
        signature = json.loads(zf.read("signature.json").decode("utf-8"))
        if signature.get("algorithm") == "Ed25519":
            verify_signature(manifest_bytes, signature)
        elif signature.get("algorithm") == "none":
            if not allow_unsigned:
                raise SignatureError(
                    "package is unsigned",
                    hint="Sign with `vodapkg keygen` + `vodapkg pack --sign`, or pass --allow-unsigned for development.",
                )
        else:
            raise SignatureError(f"unsupported signature algorithm: {signature.get('algorithm')!r}")

        try:
            data = json.loads(manifest_bytes.decode("utf-8"))
        except Exception as exc:
            raise PackageError(f"invalid manifest.json: {exc}") from exc
        manifest = validate_package_manifest(data)
        payload = data.get("payload", {})
        file_entries = payload.get("files", [])
        if not isinstance(file_entries, list) or not file_entries:
            raise PackageError("package payload has no files")
        parsed: list[PackageFile] = []
        seen: set[str] = set()
        for entry in file_entries:
            try:
                rel = safe_relpath(entry["path"]).as_posix()
                digest = entry["sha256"]
                size = int(entry["size"])
                mode = str(entry.get("mode", "0644"))
                kind = str(entry.get("kind", "resource"))
            except (KeyError, TypeError, ValueError) as exc:
                raise PackageError(f"malformed payload file entry: {exc}") from exc
            if rel in seen or rel.startswith("files/"):
                raise PackageError(f"duplicate or reserved payload path: {rel}")
            seen.add(rel)
            member = f"files/{rel}"
            if member not in names:
                raise PackageError(f"missing payload entry: {rel}")
            info = zf.getinfo(member)
            if info.is_dir() or (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValidationError(f"unsafe payload entry (directory or symlink): {rel}")
            content = zf.read(member)
            if len(content) != size or sha256(content) != digest:
                raise PackageError(f"integrity check failed for {rel} (SHA-256 mismatch)")
            parsed.append(PackageFile(path=rel, sha256=digest, size=size, mode=mode, kind=kind))
        expected = {"mimetype", "manifest.json", "signature.json"} | {
            f"files/{f.path}" for f in parsed
        }
        unexpected = names - expected
        if unexpected:
            raise PackageError(f"unexpected entries in package: {sorted(unexpected)[:5]}")

        executable = payload.get("executable") or ""
        if executable:
            safe_relpath(executable)
            if executable not in seen:
                raise PackageError(f"declared executable missing: {executable}")
        icon = manifest.icon
        if icon:
            if icon not in seen:
                raise PackageError(f"declared icon missing: {icon}")
            _validate_icon_bytes(zf.read(f"files/{icon}"), icon)

        return Package(
            manifest=manifest,
            files=parsed,
            executable=executable,
            build_info=data.get("build_info", {}),
            signature=signature,
            raw_manifest=manifest_bytes,
        )


def extract_package(pkg: Package, archive: Path, dest: Path) -> Path:
    """Safely extract a *validated* package into dest; returns dest."""
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "r") as zf:
        for item in pkg.files:
            target = dest / safe_relpath(item.path, dest)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(f"files/{item.path}"))
            mode = int(item.mode, 8) & 0o777
            if item.kind == "executable":
                mode |= 0o111
            target.chmod(mode)
    return dest
