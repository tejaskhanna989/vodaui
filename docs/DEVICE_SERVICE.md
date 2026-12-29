# VoneUI VonePKG Device Service

`voneui-vpkg-service` is the on-device installation service. It is implemented
in `vonepkg/device_service/` and can be run and tested on any Linux system,
including a future VoneUI Linux environment on the camera. **It is NOT running
on the connected Sony DSC-T90** (see `USB_MTP_FINDINGS.md`).

## Responsibilities

- Strict package validation and Ed25519 signature + SHA-256 verification
  **before** extracting or executing any payload.
- Atomic install/update/uninstall with a SQLite registry, install journal and
  rollback on failure; automatic recovery of interrupted operations at startup.
- Dependency checks (`voneui` version + installed app constraints) and
  permission enforcement (`camera`, `storage`, `network`, `audio`, `usb`,
  `system`; `system` denied by default).
- App drawer integration: one `.desktop` entry per app in
  `/usr/share/applications` plus `voneui-apps.json` index for the VoneUI launcher.
- Installation/application logs stored in SQLite (`vonepkg app logs <id>`).

## Running (on a VoneUI Linux system)

```bash
voneui-vpkg-service \
  --state-dir /var/lib/voneui/vpkg \
  --launcher-apps-dir /usr/share/applications \
  --launcher-index /usr/share/voneui/apps.json \
  --socket /run/voneui/vpkg.sock \
  --policy /etc/voneui/vpkg-policy.json
```

Policy JSON example:

```json
{
  "require_signature": true,
  "trusted_key_ids": ["0123456789abcdef"],
  "allow_unsigned_dev": false,
  "allowed_permissions": ["camera", "storage", "network", "audio", "usb"],
  "voneui_version": "0.1.0"
}
```

Options: `--once` (process pending `*.request` files and exit), `--recover`
(run journal recovery and exit), `--version`.

## Two transports, one honest protocol

### 1. Direct Unix-socket JSON-lines RPC
Newline-delimited JSON:

```json
{"id": 1, "method": "install", "params": {"package_path": "app_pak.vpkg", "expected_id": "com.example.myapp", "expected_sha256": "..."}}
{"id": 1, "ok": true, "result": {"id": "com.example.myapp", "version": "1.0.0", "action": "installed"}}
```

Methods: `install`, `update`, `uninstall`, `list`, `info`, `logs`, `health`,
`status`. For `install`/`update`, `package_path` is restricted to the
service's `incoming_dir` — the socket cannot read arbitrary host files.

On a future VoneUI USB composite gadget, a USB CDC/bulk bridge can expose this
same JSON-lines RPC to the host as a local socket forward. **This interface
does not exist on the original Sony firmware.**

### 2. Transfer-then-install over MTP (safe fallback)
MTP can transfer files but **cannot execute installation commands**. Workflow:

1. Host uploads `<name>.vpkg` and `<uuid>.request` (JSON containing `method`
   and `params`) to `/VonePKG/incoming/` over MTP using `mtp-sendfile`.
2. The on-device service watches `incoming_dir` and processes `*.request`
   markers, validating and installing the referenced package.
3. The service writes `<uuid>.result` JSON atomically to
   `/VonePKG/status/`; the host polls it read-only with `mtp-getfile`.

No package content is executed during validation, and the host never invokes
a command on the camera over MTP.

## Recovery from interrupted installations

Every install/update/uninstall writes a journal entry (`in_progress` →
`committed` / `rolled_back`) before modifying the app directory. On startup,
`recover()` scans `in_progress` entries: if a backup exists it restores the
previous version; otherwise it removes the partial install and clears the
registry row. The launcher index is rebuilt from the registry.
