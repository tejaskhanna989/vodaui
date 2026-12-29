"""Host-side packaging, deployment and installation workflows."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .builder import build_app
from .crypto import DEFAULT_KEY_DIR
from .device import DeviceInfo, require_voneui_device
from .errors import DeviceError, ServiceError
from .manifest import load_source_manifest
from .package import Package, build_package, read_package
from .transport import DeviceTransport, make_transport

ProgressFn = Callable[[int, int, str], None] | None


@dataclass
class PackResult:
    package_path: Path
    package: Package
    signed: bool

    @property
    def name(self) -> str:
        return self.package.manifest.name

    @property
    def app_id(self) -> str:
        return self.package.manifest.id


def default_output_name(manifest, directory: Path | None = None) -> Path:
    base = (directory or Path.cwd()) / "app_pak.vpkg"
    return base


def pack_app(
    source: Path,
    *,
    output: Path | None = None,
    sign: bool = False,
    key: Path | None = None,
    signer: str = "dev",
    target: str = "host",
    allow_unsigned: bool = True,
) -> PackResult:
    """Inspect, validate, compile and package an application directory."""
    source = Path(source).expanduser().resolve()
    manifest = load_source_manifest(source)
    out = Path(output).expanduser() if output else Path.cwd() / "app_pak.vpkg"
    if out.is_dir():
        out = out / "app_pak.vpkg"
    if out.suffix != ".vpkg":
        out = out.with_suffix(".vpkg")
    sign_key = key or (DEFAULT_KEY_DIR / f"{signer}.ed25519" if sign else None)
    if sign and sign_key is not None and not sign_key.is_file():
        from .crypto import generate_keypair

        raise DeviceError(
            f"signing key not found: {sign_key}",
            hint="Run `vonepkg keygen` first, or pass --key /path/to/key.ed25519.",
        )
    with tempfile.TemporaryDirectory(prefix="vonepkg-build-") as tmp:
        payload_dir = Path(tmp) / "payload"
        payload_dir.mkdir()
        result = build_app(manifest, source, payload_dir, target=target)
        build_package(
            manifest,
            payload_dir,
            out,
            executable=result.executable,
            target=result.target,
            sign_key=sign_key,
            signer=signer,
        )
    pkg = read_package(out, allow_unsigned=allow_unsigned)
    return PackResult(package_path=out, package=pkg, signed=pkg.is_signed)


def print_progress(done: int, total: int, label: str) -> None:
    if total > 0:
        pct = min(100, int(done * 100 / total))
        print(f"  transfer [{pct:3d}%] {label}", flush=True)
    else:
        print(f"  transfer [done] {label}", flush=True)


def install_package(
    package_path: Path,
    *,
    device_serial: str | None = None,
    service_socket: str | Path | None = None,
    use_mtp: bool = False,
    allow_unsigned: bool = False,
    update: bool = False,
    progress: ProgressFn = print_progress,
    skip_usb_check: bool = False,
    incoming_dir: Path | None = None,
) -> dict:
    """Validate, transfer, request installation and verify a .vpkg."""
    package_path = Path(package_path).expanduser().resolve()
    pkg = read_package(package_path, allow_unsigned=allow_unsigned)

    device: DeviceInfo | None = None
    if not skip_usb_check and service_socket is None and not use_mtp:
        device = require_voneui_device(device_serial)
        print(f"device: {device.product} ({device.key}, serial={device.serial or 'unknown'})")

    transport = make_transport(
        socket_path=service_socket,
        use_mtp=use_mtp,
        incoming_dir=incoming_dir,
    )
    with transport:
        remote = transport.send_package(package_path, on_progress=progress)
        method = "update" if update else "install"
        print(f"requesting {method} for {pkg.package_id} ({pkg.manifest.version}) ...")
        result = transport.call(
            method,
            {
                "package_path": remote,
                "package_file": package_path.name,
                "expected_id": pkg.package_id,
                "expected_sha256": _package_sha256(package_path),
                "allow_unsigned": allow_unsigned,
            },
        )
        # Independent verification of installation state.
        verification = transport.call("info", {"id": pkg.package_id})
        if verification.get("installed") is False:
            raise ServiceError(f"installation verification failed for {pkg.package_id}")
        result["verified"] = True
        return result


def _package_sha256(path: Path) -> str:
    from .crypto import sha256

    return sha256(path.read_bytes())


def pack_and_install(source: Path, **kwargs) -> tuple[PackResult, dict | None]:
    """`vonepkg pack SOURCE --install`."""
    packed = pack_app(
        source,
        output=kwargs.get("output"),
        sign=kwargs.get("sign", False),
        key=kwargs.get("key"),
        signer=kwargs.get("signer", "dev"),
        target=kwargs.get("target", "host"),
        allow_unsigned=True,
    )
    print(f"package: {packed.package_path} ({packed.package_path.stat().st_size} bytes)")
    result = install_package(
        packed.package_path,
        device_serial=kwargs.get("device_serial"),
        service_socket=kwargs.get("service_socket"),
        use_mtp=kwargs.get("use_mtp", False),
        allow_unsigned=kwargs.get("allow_unsigned", False),
        update=kwargs.get("update", False),
        skip_usb_check=kwargs.get("skip_usb_check", False),
        incoming_dir=kwargs.get("incoming_dir"),
    )
    return packed, result
