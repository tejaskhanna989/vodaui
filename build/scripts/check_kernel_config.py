#!/usr/bin/env python3
from pathlib import Path
import json, sys
ROOT = Path(__file__).resolve().parents[2]
frag = (ROOT/"kernel/config/dsc-t90.config.fragment").read_text().splitlines()
required = ["CONFIG_ARCH_CXD4115=y","CONFIG_CPU_ARM11MP=y","CONFIG_ARM_V6K=y"]
missing = [r for r in required if r not in frag]
forbidden = ["CONFIG_ANDROID=y"]
bad = [f for f in forbidden if f in frag]
print(json.dumps({"fragment": "kernel/config/dsc-t90.config.fragment", "required_missing": missing, "forbidden_present": bad}, indent=2))
sys.exit(1 if missing or bad else 0)
