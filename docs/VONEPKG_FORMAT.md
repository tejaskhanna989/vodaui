# VonePKG Package Format (v1)

`.vpkg` is a versioned, ZIP-based container for VoneUI applications. It is
designed to be integrity-checked and signature-verified **before any payload
file is extracted or executed**.

## Container layout

| Entry | Compression | Description |
|---|---|---|
| `mimetype` | STORED (first entry) | `application/vnd.voneui.vpkg+zip; version=1` |
| `manifest.json` | DEFLATED | Canonical JSON (sorted keys, UTF-8, no whitespace) describing app metadata, build info, deps, permissions and payload file digests |
| `signature.json` | DEFLATED | Signing metadata: `algorithm` (`Ed25519` or `none`), `key_id`, `signer`, `signed_at`, `public_key` (PEM SPKI), `signature` (base64) |
| `files/<logical-path>` | DEFLATED | Payload files: executable/script/web entry, icon, resources, assets |

Rules:
- No symlinks, no absolute paths, no `..` path components, no reserved top-level
  payload directory named `files`.
- `manifest.json` and `signature.json` are mandatory (`signature.json` may
  declare `"algorithm": "none"` for explicitly unsigned development builds).
- No unexpected ZIP entries are permitted.
- Max package size: 64 MiB; max entries: 4096; max icon: 2 MiB (PNG/JPEG, ≤1024 px).

## Source manifest (`vonepkg.toml`)

```toml
[app]
id = "com.example.myapp"
name = "My App"
version = "1.0.0"
icon = "assets/icon.png"
description = "Optional description"
author = "Optional author"

[build]
type = "native"       # native | python | script | web | static
entry = "src/main.c"
sources = []          # optional extra C/C++ sources or globs (native)
cflags = []           # optional compiler flags (native)
ldflags = []          # optional linker flags (native)
interpreter = "python3"

[permissions]
camera = false
storage = false
network = false
audio = false
usb = false
system = false

[dependencies]
voneui = ">=0.1.0"
packages = ["com.voneui.libfoo >=1.0.0"]
```

`[package]` is accepted as an alias for `[app]` for compatibility.

### Validation rules
- `id`: reverse-DNS lowercase (`^[a-z][a-z0-9_-]*(\.[a-z][a-z0-9_-]*)+$`), ≤128 chars.
- `version`: semantic version `MAJOR.MINOR.PATCH` with optional prerelease/build.
- `build.type`: one of the registered builders; `entry` required for all except `static`.
- `permissions`: known boolean keys only; denied by default.
- `dependencies`: `id` + optional comparator `>=`, `<=`, `==`, `!=`, `>`, `<` with semver.
- Every referenced `icon`, `entry`, and source path must exist inside the source directory.

## `manifest.json` (compiled)

Contains the normalised `[app]`/`[build]`/`[permissions]`/`[dependencies]` data plus:

```json
{
  "package_id": "com.example.myapp",
  "build_info": {"target": "host", "builder": "vonepkg 0.1.0", "built_at": "..."},
  "payload": {
    "executable": "bin/myapp",
    "icon": "assets/icon.png",
    "files": [
      {"path": "bin/myapp", "sha256": "...", "size": 8120, "mode": "0755", "kind": "executable"}
    ]
  }
}
```

## Integrity and signing

1. The device reads `mimetype`, `manifest.json`, and `signature.json`.
2. If `algorithm == "Ed25519"`, the Ed25519 signature over the **exact bytes of
   `manifest.json`** is verified and `key_id` must be in the device's trusted key
   set (when configured).
3. Every `files/<path>` entry's byte length and SHA-256 are checked against
   `payload.files` before extraction.
4. Only then is the payload extracted into an isolated staging directory.
   **No executable, script, HTML, or asset is ever run during validation.**

Development builds can be unsigned (`--no-sign`, default), but the on-device
service rejects unsigned packages unless `allow_unsigned_dev = true` in its
policy and the caller explicitly sets `allow_unsigned`.

## Build types

| Type | Build action | Payload executable |
|---|---|---|
| `native` | Compiles C/C++ with `VONEPKG_CC` (or detected `gcc`/`clang`; ARM cross-compiler for ARM targets) | `bin/<app-name>` ELF |
| `python` | Syntax-checks (`ast.parse`), copies modules, writes shebang launcher | `bin/<app-name>` Python script |
| `script` | Writes shebang, checks `sh -n` for shell scripts | `bin/<app-name>` shell script |
| `web` | Copies HTML/CSS/JS/assets verbatim | `entry` HTML file |
| `static` | Copies icon and resource directories only | none |

New build types can be registered in `vonepkg/builder.py` (`BUILDERS`).
