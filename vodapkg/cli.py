"""VodaPKG cross-platform command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import __version__
from .crypto import DEFAULT_KEY_DIR, generate_keypair
from .device import detect_devices, find_devices, require_vodaui_device
from .errors import VonePkgError
from .installer import install_package, pack_and_install, pack_app
from .mtp import MtpBackend
from .transport import make_transport


def _print_json(data) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def _transport_kwargs(args) -> dict:
    return {
        "service_socket": getattr(args, "service", None),
        "use_mtp": getattr(args, "mtp", False),
    }


def cmd_device_list(args) -> int:
    devices = find_devices(args.serial)
    if args.json:
        _print_json([d.to_dict() for d in devices])
        return 0
    if not devices:
        print("No USB devices found.")
        return 0
    print(f"{'BUS:PORT':<10} {'VID:PID':<12} {'MODE':<14} {'KIND':<14} PRODUCT")
    for d in devices:
        print(f"{d.bus}:{d.port:<6} {d.key:<12} {d.usb_mode:<14} {d.kind:<14} {d.product or '(unnamed)'}")
        for note in d.notes:
            print(f"           ! {note}")
    return 0


def cmd_device_info(args) -> int:
    devices = find_devices(args.serial)
    mtp = MtpBackend()
    socket_path = args.service or __import__("os").environ.get("VODAPKG_SERVICE_SOCKET")
    data = {
        "devices": [d.to_dict() for d in devices],
        "mtp_tools_available": mtp.available,
        "mtp_raw_devices": mtp.list_devices(),
        "service_socket": str(socket_path) if socket_path else None,
    }
    if args.json:
        _print_json(data)
        return 0
    if not devices:
        print("No USB device found. Check the cable and run `vodapkg device list`.")
    for d in devices:
        print(f"Device: {d.product or '(unnamed)'}  {d.key}  ({d.bus}:{d.port})")
        print(f"  Manufacturer : {d.manufacturer or '(unknown)'}")
        print(f"  Serial       : {d.serial or '(unknown)'}")
        print(f"  bcdDevice    : {d.bcd_device or '(unknown)'}")
        print(f"  USB mode     : {d.usb_mode}")
        print(f"  VodaPKG      : {'supported' if d.supports_vodapkg_install else 'NOT supported'}")
        print(f"  Interfaces   : {len(d.interfaces)}")
        for i in d.interfaces:
            print(f"    {i.name}: class={i.usb_class}/{i.subclass}/{i.protocol} driver={i.driver or '(none)'}")
        for note in d.notes:
            print(f"  Note: {note}")
    print(f"MTP tools available: {mtp.available}")
    if data["mtp_raw_devices"]:
        print("MTP raw devices:")
        for line in data["mtp_raw_devices"]:
            print(f"  {line}")
    print("Important: MTP/PTP transfers files only and cannot execute installation commands on the camera.")
    return 0


def cmd_pack(args) -> int:
    if getattr(args, 'appimage', False):
        from .installer import pack_appimage
        out = pack_appimage(args.source, output=args.output, target=args.target)
        if args.json:
            _print_json({"package": str(out), "type": "appimage"})
        else:
            print(f"created {out} ({out.stat().st_size} bytes)")
        return 0
    if args.install:
        packed, result = pack_and_install(
            args.source,
            output=args.output,
            sign=args.sign,
            key=args.key,
            signer=args.signer,
            target=args.target,
            device_serial=args.serial,
            service_socket=args.service,
            use_mtp=args.mtp,
            allow_unsigned=args.allow_unsigned,
        )
        if args.json:
            _print_json({"package": str(packed.package_path), "signed": packed.signed, "install": result})
        else:
            print(f"installed: {result['id']} {result['version']} (verified)")
        return 0
    packed = pack_app(
        args.source,
        output=args.output,
        sign=args.sign,
        key=args.key,
        signer=args.signer,
        target=args.target,
    )
    if args.json:
        _print_json(
            {
                "package": str(packed.package_path),
                "id": packed.app_id,
                "name": packed.name,
                "version": packed.package.manifest.version,
                "signed": packed.signed,
                "size": packed.package_path.stat().st_size,
                "files": len(packed.package.files),
            }
        )
    else:
        print(f"created {packed.package_path} ({packed.package_path.stat().st_size} bytes)")
        print(f"  id={packed.app_id} name={packed.name} version={packed.package.manifest.version}")
        print(f"  files={len(packed.package.files)} signed={packed.signed} target={args.target}")
        if not packed.signed:
            print("  note: unsigned development package; use --sign for release builds.")
    return 0


def cmd_app_install(args) -> int:
    pkg = getattr(args, 'package', None) or getattr(args, 'app_install_path', None)
    if pkg is None:
        raise VonePkgError("missing package path")
    result = install_package(
        pkg,
        device_serial=getattr(args,'serial',None),
        allow_unsigned=getattr(args,'allow_unsigned',False),
        **_transport_kwargs(args),
    )
    if args.json:
        _print_json(result)
    else:
        print(f"installed: {result.get('id')} {result.get('version')} (verified={result.get('verified')})")
    return 0


def cmd_app_update(args) -> int:
    with tempfile.TemporaryDirectory(prefix="vodapkg-update-") as tmp:
        out = Path(tmp) / "update.vpkg"
        packed = pack_app(
            args.source,
            output=out,
            sign=args.sign,
            key=args.key,
            signer=args.signer,
            target=args.target,
        )
        result = install_package(
            packed.package_path,
            device_serial=args.serial,
            allow_unsigned=args.allow_unsigned,
            update=True,
            **_transport_kwargs(args),
        )
    if args.json:
        _print_json(result)
    else:
        print(f"updated: {result.get('id')} {result.get('version')} (verified)")
    return 0


def cmd_app_list(args) -> int:
    with make_transport(**_transport_kwargs(args)) as transport:
        result = transport.call("list")
    if args.json:
        _print_json(result)
        return 0
    apps = result.get("apps", [])
    if not apps:
        print("No applications installed.")
        return 0
    print(f"{'ID':<32} {'NAME':<24} {'VERSION':<12} SIGNED")
    for app in apps:
        signed = "yes" if app.get("signature_key_id") else "no"
        print(f"{app['id']:<32} {app['name']:<24} {app['version']:<12} {signed}")
    return 0


def cmd_app_uninstall(args) -> int:
    with make_transport(**_transport_kwargs(args)) as transport:
        result = transport.call("uninstall", {"id": args.app_id})
    if args.json:
        _print_json(result)
    else:
        print(f"uninstalled: {args.app_id}")
    return 0


def cmd_app_logs(args) -> int:
    with make_transport(**_transport_kwargs(args)) as transport:
        result = transport.call("logs", {"id": args.app_id, "lines": args.lines})
    if args.json:
        _print_json(result)
        return 0
    logs = result.get("logs", [])
    if not logs:
        print(f"No logs for {args.app_id}.")
        return 0
    for entry in logs:
        print(f"{entry['created_at']} [{entry['level']}] {entry['message']}")
    return 0


def cmd_keygen(args) -> int:
    priv, pub = generate_keypair(Path(args.out).expanduser(), args.name)
    if args.json:
        _print_json({"private_key": str(priv), "public_key": str(pub)})
    else:
        print(f"generated keypair:\n  private: {priv}\n  public : {pub}")
    return 0


def _add_common(p: argparse.ArgumentParser, *, suppress: bool) -> None:
    """Shared options accepted before or after subcommands."""
    def D(default):
        return argparse.SUPPRESS if suppress else default

    p.add_argument("--json", action="store_true", default=D(False), help="machine-readable JSON output")
    p.add_argument("--service", metavar="SOCKET", default=D(None), help="VodaPKG service Unix socket path")
    p.add_argument("--mtp", action="store_true", default=D(False), help="use MTP transfer-then-install transport")
    p.add_argument("--device", dest="serial", metavar="SERIAL", default=D(None), help="target device serial number")
    p.add_argument("--allow-unsigned", action="store_true", default=D(False), help="allow unsigned dev packages")
    p.add_argument("--sign", action="store_true", default=D(False), help="sign package with Ed25519 key")
    p.add_argument("--no-sign", action="store_false", dest="sign", default=D(False), help="do not sign package")
    p.add_argument("--key", type=Path, default=D(None), help="Ed25519 private key path")
    p.add_argument("--signer", default=D("dev"), help="key name for --sign")
    p.add_argument(
        "--target",
        default=D("host"),
        help="build target (e.g. armv6k-vodaui-linux)",
    )
    p.add_argument("--output", "-o", type=Path, default=D(None), help="output .vpkg path")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vodapkg",
        description="VodaUI application packaging, deployment and installation",
    )
    parser.add_argument("--version", action="version", version=f"vodapkg {__version__}")
    _add_common(parser, suppress=False)

    sub = parser.add_subparsers(dest="command", required=True)

    p_pack = sub.add_parser("pack", help="inspect, validate, build and package an app directory")
    _add_common(p_pack, suppress=True)
    p_pack.add_argument("source", nargs='?', default=Path('.'), type=Path, help="application source directory (default: current folder)")
    p_pack.add_argument("--vpkg", action="store_true", help="package as .vpkg (default)")
    p_pack.add_argument("--appimage", "--app", action="store_true", dest='appimage', help="package as AppImage")
    p_pack.add_argument("--install", action="store_true", help="detect device and install after packing")
    p_pack.set_defaults(func=cmd_pack)

    p_dev = sub.add_parser("device", help="USB device inspection (read-only)")
    dev_sub = p_dev.add_subparsers(dest="device_command", required=True)
    for name, func in (("list", cmd_device_list), ("info", cmd_device_info)):
        sp = dev_sub.add_parser(name)
        _add_common(sp, suppress=True)
        sp.add_argument("--serial", help="filter by device serial")
        sp.set_defaults(func=func)

    p_app = sub.add_parser("app", help="application management")
    _add_common(p_app, suppress=True)
    p_app.add_argument('--install', dest='app_install_path', type=Path, default=None, help='install a .vpkg or .AppImage')
    app_sub = p_app.add_subparsers(dest="app_command", required=False)

    sp = app_sub.add_parser("install", help="install a .vpkg package")
    _add_common(sp, suppress=True)
    sp.add_argument("package", type=Path)
    sp.set_defaults(func=cmd_app_install)

    sp = app_sub.add_parser("update", help="pack and update an installed application")
    _add_common(sp, suppress=True)
    sp.add_argument("source", type=Path)
    sp.set_defaults(func=cmd_app_update)

    sp = app_sub.add_parser("list", help="list installed applications")
    _add_common(sp, suppress=True)
    sp.set_defaults(func=cmd_app_list)

    sp = app_sub.add_parser("uninstall", help="uninstall an application by id")
    _add_common(sp, suppress=True)
    sp.add_argument("app_id")
    sp.set_defaults(func=cmd_app_uninstall)

    sp = app_sub.add_parser("logs", help="show installation/application logs")
    _add_common(sp, suppress=True)
    sp.add_argument("app_id")
    sp.add_argument("--lines", type=int, default=100)
    sp.set_defaults(func=cmd_app_logs)

    p_key = sub.add_parser("keygen", help="generate an Ed25519 developer signing keypair")
    _add_common(p_key, suppress=True)
    p_key.add_argument("--out", default=str(DEFAULT_KEY_DIR))
    p_key.add_argument("--name", default="dev")
    p_key.set_defaults(func=cmd_keygen)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if getattr(args, 'command', None) == 'app' and getattr(args, 'app_install_path', None):
            return cmd_app_install(args)
        if not hasattr(args, 'func'):
            parser.print_help()
            return 2
        return args.func(args)
    except VonePkgError as exc:
        print(exc.format(), file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        print("error: interrupted", file=sys.stderr)
        return 130
    except Exception as exc:  # pragma: no cover - defensive
        print(f"error: unexpected failure: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
