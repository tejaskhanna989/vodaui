"""VodaUI launcher / app drawer integration.

Writes desktop entries and a machine-readable index consumed by the VodaUI
launcher. Desktop fields are sanitised to prevent key injection.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

SAFE_FIELD = re.compile(r"[^\x20-\x7e]")


def _desktop_value(value: str) -> str:
    return SAFE_FIELD.sub(" ", str(value)).replace("\n", " ").replace(";", "\\;").strip()


def desktop_path(apps_dir: Path, app_id: str) -> Path:
    safe = re.sub(r"[^a-zA-Z0-9._-]", "_", app_id)
    return apps_dir / f"vodapkg-{safe}.desktop"


def sync_launcher(records: list[dict[str, Any]], apps_dir: Path, index_path: Path) -> None:
    apps_dir.mkdir(parents=True, exist_ok=True)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    entries = []
    existing = set(apps_dir.glob("vodapkg-*.desktop"))
    written = set()
    for rec in records:
        app_id = rec["id"]
        exec_path = str(Path(rec["install_dir"]) / rec["executable"]) if rec.get("executable") else ""
        icon_path = str(Path(rec["install_dir"]) / rec["icon"]) if rec.get("icon") else ""
        path = desktop_path(apps_dir, app_id)
        written.add(path)
        lines = [
            "[Desktop Entry]",
            "Type=Application",
            f"Name={_desktop_value(rec['name'])}",
            f"X-VodaUI-AppId={_desktop_value(app_id)}",
            f"X-VodaUI-Version={_desktop_value(rec['version'])}",
            f"X-VodaUI-BuildType={_desktop_value(rec['build_type'])}",
            f"X-VodaUI-Permissions={_desktop_value(','.join(k for k, v in rec['permissions'].items() if v))}",
            "Categories=Utility;",
        ]
        if exec_path:
            lines.append(f"Exec={_desktop_value(exec_path)}")
        if icon_path:
            lines.append(f"Icon={_desktop_value(icon_path)}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        entries.append(
            {
                "id": app_id,
                "name": rec["name"],
                "version": rec["version"],
                "executable": exec_path or None,
                "icon": icon_path or None,
                "desktop_file": str(path),
                "permissions": {k: v for k, v in rec["permissions"].items() if v},
            }
        )
    for stale in existing - written:
        stale.unlink(missing_ok=True)
    index_path.write_text(
        json.dumps({"schema": 1, "apps": entries}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def remove_launcher(app_id: str, apps_dir: Path, index_path: Path) -> None:
    desktop_path(apps_dir, app_id).unlink(missing_ok=True)
    if index_path.is_file():
        try:
            data = json.loads(index_path.read_text(encoding="utf-8"))
        except Exception:
            return
        data["apps"] = [a for a in data.get("apps", []) if a.get("id") != app_id]
        index_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
