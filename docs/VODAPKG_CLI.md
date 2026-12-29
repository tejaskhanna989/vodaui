# VodaPKG CLI

VodaPKG is VodaUI's PC-to-camera application packaging, deployment and
installation system. Linux is supported first; the Python implementation is
cross-platform with a Windows/macOS compatibility plan below.

## Build & installation (host)

Requirements: Python ≥3.11, `cryptography`, `Pillow`, and a C compiler for
`native` apps (`gcc` or `clang`, or an ARM cross-toolchain via `VODAPKG_CC`).

```bash
cd ~/Projects/VodaUI
python3 -m pip install --user -e .
# or run directly without installing:
./bin/vodapkg --version
```

Bash completion:

```bash
source completions/vodapkg.bash
```

## Commands

```bash
# Inspect and validate source, compile, create package in CWD (app_pak.vpkg)
vodapkg pack ~/MyApp
vodapkg pack ~/MyApp --output /tmp/myapp.vpkg

# Sign with an Ed25519 developer key
vodapkg keygen
vodapkg pack ~/MyApp --sign

# Pack, detect device, transfer, request installation and verify
vodapkg pack ~/MyApp --install

# Install an existing package
vodapkg app install ~/app_pak.vpkg

# Read-only USB inspection
vodapkg device list
vodapkg device info

# Application management (requires a running VodaPKG service)
vodapkg app list
vodapkg app update ~/MyApp
vodapkg app uninstall com.example.myapp
vodapkg app logs com.example.myapp --lines 50
vodapkg --version
```

Global options (accepted before or after subcommands): `--json`, `--service
SOCKET`, `--mtp`, `--device SERIAL`, `--allow-unsigned`, `--sign`, `--no-sign`,
`--key PATH`, `--signer NAME`, `--target TARGET`, `--output PATH`.

### Connecting to a VodaUI device service

```bash
# Direct Unix-socket RPC (on-device service or forwarded USB bridge)
vodapkg --service /run/vodaui/vpkg.sock app list

# Transfer-then-install over MTP (no remote commands over MTP)
vodapkg --mtp app install app_pak.vpkg --allow-unsigned
```

Environment variables:
- `VODAPKG_SERVICE_SOCKET` — default Unix socket path (`/run/vodaui/vpkg.sock`).
- `VODAPKG_INCOMING_DIR` — local staging dir when using a local socket transport.
- `VODAUI_USB_ID=VID:PID` — optional VodaUI USB gadget ID(s), comma-separated,
  used by read-only detection. No VodaUI ID is assumed for the Sony hardware.
- `VODAPKG_CC` — C/C++ compiler or cross-compiler path.
- `VODAPKG_TARGET` / `--target` — build target string (e.g. `armv6k-vodaui-linux`).

## Diagnostics and error codes

| Exit code | Meaning |
|---|---|
| 1 | General error |
| 2 | Validation error (manifest, permissions, dependencies, unsafe path) |
| 3 | Build error (compiler/syntax failure) |
| 4 | Package error (bad archive, SHA-256 mismatch) |
| 5 | Signature error (unsigned or untrusted/bad signature) |
| 6 | Device error (no device, transfer failed, no VodaUI service) |
| 7 | Device service error (install rejected, app not installed) |

`--json` emits structured output for scripting; `vodapkg device info` reports
USB interfaces, detected MTP tools, and whether VodaPKG installation is
supported on each connected device.

## Examples

See `examples/hello-native`, `examples/hello-python`, and `examples/hello-web`.

## Windows / macOS compatibility plan

Core packaging, validation, signing and CLI are pure Python and already
platform-independent. Pending items before shipping Windows/macOS installers:
- Replace sysfs-based USB detection with `libusb` (`pyusb`, optional extra
  `vodapkg[usb]`) on Windows/macOS, keeping read-only enumeration.
- On macOS, use `system_profiler SPUSBDataType` / IOKit; on Windows, use
  WinUSB/descriptor enumeration via `pyusb` (Zadig driver handling documented).
- MTP transfer backend: Windows Portable Devices COM API / WinRT and macOS
  `mtp` helpers; libmtp remains the Linux backend.
- Unix-socket transport is Unix-only; add a TCP/USB-CDC serial framed transport
  for Windows hosts and provide a signed Windows installer + shell completion
  (PowerShell).
