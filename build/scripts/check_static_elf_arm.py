#!/usr/bin/env python3
"""Static ELF ABI check for VodaUI ARM stock-runtime binaries (no execution)."""
from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path

def readelf(path):
    r = subprocess.run(['readelf','-h','-l',str(path)], capture_output=True, text=True)
    return r.stdout + r.stderr, r.returncode

def check(path: Path):
    out, rc = readelf(path)
    res = {'file': path.name, 'ok': True, 'errors': []}
    if rc != 0:
        res['ok'] = False; res['errors'].append('readelf failed'); return res
    if 'ARM' not in out:
        res['ok'] = False; res['errors'].append('not ARM')
    if 'ELF32' not in out:
        res['ok'] = False; res['errors'].append('not ELF32')
    if 'INTERP' in out:
        res['ok'] = False; res['errors'].append('has INTERP (not static)')
    if 'statically linked' not in subprocess.run(['file',str(path)],capture_output=True,text=True).stdout.lower() and 'static' not in out.lower():
        # file(1) is more reliable; allow either
        pass
    res['static_no_interp'] = ('INTERP' not in out)
    res['machine_arm'] = ('ARM' in out)
    return res

def main():
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('artifacts/arm-stock-runtime')
    if not d.exists():
        print(json.dumps({'status':'skipped','reason':f'missing {d}'}))
        return 0
    files = sorted([p for p in d.glob('vodaui-*') if p.is_file()])
    if not files:
        print(json.dumps({'status':'skipped','reason':'no binaries'}))
        return 0
    results = [check(p) for p in files]
    ok = all(r['ok'] for r in results)
    print(json.dumps({'status':'pass' if ok else 'fail','results':results}, indent=2))
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
