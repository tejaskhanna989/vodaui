#!/usr/bin/env python3
"""Validate DSC-T90 camera bundle manifest against verified source-derived memory layout.

This validates a RAM-only reference bundle. It does NOT authorize or perform any camera boot.
"""
from __future__ import annotations
import argparse, json, os
from pathlib import Path

# Verified from Sony GPL source (.config + mach-cxd4115/Makefile.boot)
PHYS_OFFSET = 0x10600000
ZRELADDR = PHYS_OFFSET + 0x8000      # 0x10608000
PARAMS_PHYS = PHYS_OFFSET + 0x100     # 0x10600100
INITRD_DEFAULT = PHYS_OFFSET + 0x800000  # 0x10E00000 (make boot default)
# Observed stock cmdline from Sony .config
STOCK_INITRD_ADDR = 0x1082E000
STOCK_INITRD_SIZE = 0x004FF000
MEMMAP_RESERVED_START = 0x11FA6000
MEMMAP_RESERVED_SIZE = 0x0605A000
LINUX_MEM_END = PHYS_OFFSET + 122 * 1024 * 1024  # mem=122M => 0x18000000


def parse_int(s: str) -> int:
    return int(s, 16) if s.lower().startswith('0x') else int(s)


def overlaps(a_start, a_size, b_start, b_size):
    a_end = a_start + max(a_size, 0)
    b_end = b_start + max(b_size, 0)
    return a_start < b_end and b_start < a_end


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default='kernel/camera/dsc-t90/boot-manifest.toml')
    ap.add_argument('--initrd')
    ap.add_argument('--kernel')
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[2]
    manifest = (root / args.manifest).read_text()
    errors = []
    checks = []

    def ok(name, cond, detail=""):
        checks.append({"check": name, "ok": bool(cond), "detail": detail})
        if not cond:
            errors.append(f"{name}: {detail}")

    ok('manifest_has_phys_offset', '0x10600000' in manifest, 'expected PHYS_OFFSET 0x10600000')
    ok('manifest_has_zreladdr', '0x10608000' in manifest, 'expected zreladdr 0x10608000')
    ok('manifest_has_params', '0x10600100' in manifest, 'expected params 0x10600100')
    ok('manifest_has_memmap', 'memmap=0x605A000@0x11FA6000' in manifest, 'expected stock memmap reservation')
    ok('manifest_no_flash', 'no_flash = true' in manifest.lower() or 'no_flash = true' in manifest, 'must be non-flashing')
    ok('manifest_not_bootable', 'reference-only-not-bootable' in manifest, 'must be marked reference-only-not-bootable')

    initrd_path = Path(args.initrd) if args.initrd else None
    kernel_path = Path(args.kernel) if args.kernel else None
    initrd_size = initrd_path.stat().st_size if initrd_path and initrd_path.exists() else None
    kernel_size = kernel_path.stat().st_size if kernel_path and kernel_path.exists() else None

    if initrd_size is not None:
        end = STOCK_INITRD_ADDR + initrd_size
        ok('initrd_fits_before_reserved', end <= MEMMAP_RESERVED_START,
           f'initrd ends 0x{end:x}, reserved starts 0x{MEMMAP_RESERVED_START:x}')
        ok('initrd_below_linux_mem_end', end <= LINUX_MEM_END,
           f'initrd ends 0x{end:x}, linux mem end 0x{LINUX_MEM_END:x}')
        ok('initrd_not_overlap_zreladdr', not overlaps(STOCK_INITRD_ADDR, initrd_size, ZRELADDR, 0x400000),
           f'initrd may overlap kernel area near zreladdr 0x{ZRELADDR:x} (conservative 4MiB kernel window)')
        checks.append({"check": "initrd_size", "ok": True, "detail": str(initrd_size)})
    else:
        checks.append({"check": "initrd_size", "ok": True, "detail": "not provided (skipped)"})

    if kernel_size is not None:
        # conservative: kernel loaded at zreladdr, must not reach reserved region
        kend = ZRELADDR + kernel_size
        ok('kernel_before_reserved', kend <= MEMMAP_RESERVED_START,
           f'kernel ends 0x{kend:x}, reserved starts 0x{MEMMAP_RESERVED_START:x}')
        ok('kernel_not_overlap_initrd_stock', not overlaps(ZRELADDR, kernel_size, STOCK_INITRD_ADDR, STOCK_INITRD_SIZE),
           f'kernel overlaps stock initrd region 0x{STOCK_INITRD_ADDR:x}')
    else:
        checks.append({"check": "kernel_size", "ok": True, "detail": "not provided (skipped)"})

    report = {
        "status": "pass" if not errors else "fail",
        "verified_layout": {
            "phys_offset": hex(PHYS_OFFSET),
            "zreladdr": hex(ZRELADDR),
            "params_phys": hex(PARAMS_PHYS),
            "stock_initrd_addr": hex(STOCK_INITRD_ADDR),
            "stock_initrd_size": hex(STOCK_INITRD_SIZE),
            "memmap_reserved_start": hex(MEMMAP_RESERVED_START),
            "memmap_reserved_size": hex(MEMMAP_RESERVED_SIZE),
            "linux_mem_end": hex(LINUX_MEM_END),
        },
        "checks": checks,
        "errors": errors,
        "note": "Validation only. No camera boot/flash performed. No RAM-load mechanism established for DSC-T90.",
    }
    out = root / 'artifacts' / 'camera-dsc-t90' / 'validation-report.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 1 if errors else 0

if __name__ == '__main__':
    raise SystemExit(main())
