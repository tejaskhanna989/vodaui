#!/usr/bin/env python3
from pathlib import Path
import json, sys

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = [
    "README.md","ARCHITECTURE.md","BUILD.md","HARDWARE_REPORT.md","BOOT_ARCHITECTURE.md",
    "KERNEL_REPORT.md","DRIVER_STATUS.md","UNKNOWN_BLOCKERS.md","BUTTON_MAPPING.md","VODAPKG.md",
    "kernel/config/dsc-t90.config.fragment","boot/boot.toml","init/init.toml","build/build-manifest.json",
]
REQUIRED_DIRS = ["kernel","boot","init","system","graphics","input","shell","apps","vodapkg","hardware","build","tests","docs",".github/workflows"]

missing = [p for p in REQUIRED if not (ROOT/p).exists()]
missing_dirs = [d for d in REQUIRED_DIRS if not (ROOT/d).is_dir()]
manifest = json.loads((ROOT/"build/build-manifest.json").read_text())
print(json.dumps({"missing_files": missing, "missing_dirs": missing_dirs, "manifest_version": manifest.get("version")}, indent=2))
sys.exit(1 if missing or missing_dirs else 0)
