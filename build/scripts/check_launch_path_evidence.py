#!/usr/bin/env python3
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

REQUIRED = [
    'docs/STOCK_FIRMWARE_LAUNCH_PATH.md',
    'docs/STOCK_APP_LAUNCH_FEASIBILITY.md',
    'docs/STOCK_FIRMWARE_ACCESS.md',
    'docs/DSC_T90_ROOTFS_STARTUP_EVIDENCE.md',
    'evidence/sony_gpl_dsc_w290_kernel_config',
    'evidence/sources/oss_w290.html',
]

REPORT_MARKERS = [
    'NO VERIFIED LAUNCH PATH',
    'E2', 'init=/linuxrc',
    'CONFIG_BINFMT_ELF=y',
    'TMPFS=y',
    'Exact missing artifact',
    'Smallest legitimate way to obtain missing artifact',
    'Not permitted:** camera USB extraction',
    'vodaui-launcher --base',
]

FORBIDDEN_CLAIMS = [
    'verified launch hook on camera',
    'VodaUI launched on camera',
    'executed on DSC-T90',
]

def main():
    missing = [p for p in REQUIRED if not (ROOT/p).exists()]
    if missing:
        print(json.dumps({'status':'fail','missing_files':missing}, indent=2))
        return 1
    report = (ROOT/'docs/STOCK_FIRMWARE_LAUNCH_PATH.md').read_text(errors='ignore')
    missing_markers = [m for m in REPORT_MARKERS if m not in report]
    bad = [c for c in FORBIDDEN_CLAIMS if c.lower() in report.lower()]
    # sanity check key config facts exist in config
    cfg = (ROOT/'evidence/sony_gpl_dsc_w290_kernel_config').read_text(errors='ignore')
    cfg_checks = {
        'cmdline_linuxrc': 'init=/linuxrc' in cfg,
        'binfmt_elf': 'CONFIG_BINFMT_ELF=y' in cfg,
        'tmpfs': 'CONFIG_TMPFS=y' in cfg,
        'cramfs': 'CONFIG_CRAMFS=y' in cfg,
        'initrd': 'CONFIG_BLK_DEV_INITRD=y' in cfg,
    }
    ok = not missing_markers and not bad and all(cfg_checks.values())
    out = {
        'status': 'pass' if ok else 'fail',
        'missing_markers': missing_markers,
        'forbidden_claims_found': bad,
        'config_checks': cfg_checks,
    }
    print(json.dumps(out, indent=2))
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
