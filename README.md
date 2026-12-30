# VodaUI

VodaUI is a lightweight Linux-based OS project targeting x86_64 PCs.

## Packaging (VodaPKG)

VodaUI uses `.vpkg` as its application package format.

```bash
# Pack current folder (auto-detects web/React/Rust/Python projects)
vodapkg pack --vpkg

# Or specify source
vodapkg pack ./my-app --vpkg
```

Supported source layouts (auto-detected when `vodapkg.toml` is missing):
- HTML/CSS/JS web app (`index.html`)
- React/web project (`package.json`)
- Rust project (`Cargo.toml`)
- Python app (`main.py`)

## Install policy

VodaUI accepts only:
- `.vpkg` installers
- `.AppImage` installers

## Components

- `apps/` — built-in applications
- `vodapkg/` — package format and manager
- `system/` — core services and runtime
- `shell/` — UI shell
- `input/` — input handling
- `graphics/` — graphics utilities
- `init/` — startup scripts
- `tests/` — automated tests

## Development

```bash
python -m unittest discover -s tests -v
```
