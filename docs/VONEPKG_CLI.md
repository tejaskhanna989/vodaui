# VonePKG CLI

VonePKG is VoneUI's PC-to-camera application packaging, deployment and
installation system. Linux is supported first; the Python implementation is
cross-platform with a Windows/macOS compatibility plan below.

## Build & installation (host)

Requirements: Python ≥3.11, `cryptography`, `Pillow`, and a C compiler for
`native` apps (`gcc` or `clang`, or an ARM cross-toolchain via `VONEPKG_CC`).

```bash
cd ~/Projects/VoneUI
python3 -m pip install --user -e .
# or run directly without installing:
./bin/vonepkg --version
```

Bash completion:

```bash
source completions/vonepkg.bash
```

## Commands

```bash
# Inspect and validate source, compile, create package in CWD (app_pak.vpkg)
vonepkg pack ~/MyApp
vonepkg pack ~/MyApp --output /tmp/myapp.vpkg

# Sign with an Ed25519 developer key
vonepkg keygen
vonepkg pack ~/MyApp --sign

# Pack, detect device, transfer, request installation and verify
vonepkg pack ~/MyApp --install

# Install an existing package
vonepkg app install ~/app_pak.vpkg

# Read-only USB inspection
vonepkg device list
vonepkg device info

# Application management (requires a running VonePKG service)
vonepkg app list
vonepkg app update ~/MyApp
vonepkg app uninstall com.example.myapp
vonepkg app logs com.example.myapp --lines 50
vonepkg --version
```

Global options (accepted before or after subcommands): `--json`, `--service
SOCKET`, `--mtp`, `--device SERIAL`, `--allow-unsigned`, `--sign`, `--no-sign`,
`--key PATH`, `--signer NAME`, `--target TARGET`, `--output PATH`.

### Connecting to a VoneUI device service

```bash
# Direct Unix-socket RPC (on-device service or forwarded USB bridge)
vonepkg --service /run/voneui/vpkg.sock app list

# Transfer-then-install over MTP (no remote commands over MTP)
vonepkg --mtp app install app_pak.vpkg --allow-unsigned
```

Environment variables:
- `VONEPKG_SERVICE_SOCKET` — default Unix socket path (`/run/voneui/vpkg.sock`).
- `VONEPKG_INCOMING_DIR` — local staging dir when using a local socket transport.
- `VONEUI_USB_ID=VID:PID` — optional VoneUI USB gadget ID(s), comma-separated,
  used by read-only detection. No VoneUI ID is assumed for the Sony hardware.
- `VONEPKG_CC` — C/C++ compiler or cross-compiler path.
- `VONEPKG_TARGET` / `--target` — build target string (e.g. `armv6k-voneui-linux`).

## Diagnostics and error codes

| Exit code | Meaning |
|---|---|
| 1 | General error |
| 2 | Validation error (manifest, permissions, dependencies, unsafe path) |
| 3 | Build error (compiler/syntax failure) |
| 4 | Package error (bad archive, SHA-256 mismatch) |
| 5 | Signature error (unsigned or untrusted/bad signature) |
| 6 | Device error (no device, transfer failed, no VoneUI service) |
| 7 | Device service error (install rejected, app not installed) |

`--json` emits structured output for scripting; `vonepkg device info` reports
USB interfaces, detected MTP tools, and whether VonePKG installation is
supported on each connected device.

## Examples

See `examples/hello-native`, `examples/hello-python`, and `examples/hello-web`.

## Windows / macOS compatibility plan

Core packaging, validation, signing and CLI are pure Python and already
platform-independent. Pending items before shipping Windows/macOS installers:
- Replace sysfs-based USB detection with `libusb` (`pyusb`, optional extra
  `vonepkg[usb]`) on Windows/macOS, keeping read-only enumeration.
- On macOS, use `system_profiler SPUSBDataType` / IOKit; on Windows, use
  WinUSB/descriptor enumeration via `pyusb` (Zadig driver handling documented).
- MTP transfer backend: Windows Portable Devices COM API / WinRT and macOS
  `mtp` helpers; libmtp remains the Linux backend.
- Unix-socket transport is Unix-only; add a TCP/USB-CDC serial framed transport
  for Windows hosts and provide a signed Windows installer + shell completion
  (PowerShell).
