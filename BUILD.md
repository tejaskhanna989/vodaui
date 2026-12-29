# Build

## CI-first
Builds/tests run in GitHub Actions (`.github/workflows/`). No local camera flashing.

## Local host checks
```bash
python3 -m pip install cryptography pillow
python3 build/scripts/validate_repo.py
python3 build/scripts/check_kernel_config.py
python3 -m compileall -q vonepkg system shell apps input graphics build/scripts tests
python3 -m unittest discover -s tests -v
python3 build/scripts/generate_build_report.py
```

## Artifacts
CI uploads `artifacts/build-report.json` and checksums. No fake bootable/flashable DSC-T90 image is produced.
