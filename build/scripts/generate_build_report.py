#!/usr/bin/env python3
from pathlib import Path
import hashlib, json, os, platform, subprocess, time
ROOT = Path(__file__).resolve().parents[2]
out = ROOT/"artifacts"
out.mkdir(exist_ok=True)
commit = subprocess.run(["git","rev-parse","HEAD"], cwd=ROOT, capture_output=True, text=True)
report = {
    "project":"VoneUI","version":"0.1.0-alpha","generated_at":time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
    "commit": commit.stdout.strip() if commit.returncode==0 else "unknown",
    "host":{"platform":platform.platform(),"python":platform.python_version()},
    "components":{"vonepkg_tests":"pending","os_unit_tests":"pending","kernel_build":"blocked_no_verified_target_toolchain_in_repo","boot_image":"blocked_no_verified_bootable_target"},
    "notes":["No camera flashing performed.","No fake bootable image generated."]
}
(out/"build-report.json").write_text(json.dumps(report, indent=2)+"\n")
print(str(out/"build-report.json"))
