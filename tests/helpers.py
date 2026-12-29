"""Shared test fixtures and builders."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

from vonepkg.crypto import generate_keypair
from vonepkg.installer import pack_app


def make_icon(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (32, 32), (20, 100, 200, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    path.write_bytes(buf.getvalue())


def make_native_app(root: Path, app_id: str = "com.example.demo", version: str = "1.0.0") -> Path:
    src = root / "app"
    (src / "src").mkdir(parents=True, exist_ok=True)
    make_icon(src / "assets" / "icon.png")
    (src / "vonepkg.toml").write_text(
        f"""[app]
id = "{app_id}"
name = "Demo App"
version = "{version}"
icon = "assets/icon.png"

[build]
type = "native"
entry = "src/main.c"

[permissions]
camera = false
storage = false
network = false

[dependencies]
voneui = ">=0.1.0"
""",
        encoding="utf-8",
    )
    (src / "src" / "main.c").write_text(
        '#include <stdio.h>\nint main(void){ puts("demo"); return 0; }\n', encoding="utf-8"
    )
    (src / "assets" / "note.txt").write_text("hello\n", encoding="utf-8")
    return src


def make_python_app(root: Path, app_id: str = "com.example.pyapp", version: str = "1.0.0") -> Path:
    src = root / "pyapp"
    (src / "src").mkdir(parents=True, exist_ok=True)
    make_icon(src / "assets" / "icon.png")
    (src / "vonepkg.toml").write_text(
        f"""[app]
id = "{app_id}"
name = "Python App"
version = "{version}"
icon = "assets/icon.png"

[build]
type = "python"
entry = "src/main.py"

[permissions]
network = false
""",
        encoding="utf-8",
    )
    (src / "src" / "main.py").write_text('print("hello")\n', encoding="utf-8")
    return src


def make_test_key(tmp: Path, name: str = "dev") -> Path:
    priv, _ = generate_keypair(tmp / "keys", name)
    return priv


def make_package(tmp: Path, *, sign_key: Path | None = None, app_id: str = "com.example.demo",
                 version: str = "1.0.0", source_kind: str = "native") -> Path:
    src = make_native_app(tmp / f"src_{app_id.replace('.', '_')}_{version}", app_id, version) if source_kind == "native" else make_python_app(tmp / "pysrc", app_id, version)
    out = tmp / f"{app_id}-{version}.vpkg"
    pack_app(src, output=out, sign=sign_key is not None, key=sign_key)
    return out
