"""vodapkg.toml manifest parsing, normalisation and validation.

The host source manifest is TOML; the compiled .vpkg carries a versioned
manifest.json derived from it. Nothing in this module executes package data.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

from . import FORMAT_NAME, FORMAT_VERSION
from .errors import ManifestError, ValidationError

APP_ID_RE = re.compile(r"^[a-z][a-z0-9_-]*(\.[a-z][a-z0-9_-]*)+$")
VERSION_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$"
)
CONSTRAINT_RE = re.compile(r"^(>=|<=|==|!=|>|<)?\s*(\d+\.\d+\.\d+)$")

BUILD_TYPES = ("native", "python", "script", "web", "static")
PERMISSION_KEYS = ("camera", "storage", "network", "audio", "usb", "system")
MAX_ID_LEN = 128
MAX_NAME_LEN = 64


@dataclass
class Dependency:
    id: str
    constraint: str = ">=0.0.0"


@dataclass
class Manifest:
    format: str = FORMAT_NAME
    schema: int = FORMAT_VERSION
    id: str = ""
    name: str = ""
    version: str = ""
    description: str = ""
    author: str = ""
    icon: str = ""
    build_type: str = "native"
    entry: str = ""
    sources: list[str] = field(default_factory=list)
    cflags: list[str] = field(default_factory=list)
    ldflags: list[str] = field(default_factory=list)
    interpreter: str = "python3"
    permissions: dict[str, bool] = field(default_factory=dict)
    vodaui_version: str = ""
    dependencies: list[Dependency] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["dependencies"] = [asdict(d) for d in self.dependencies]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Manifest":
        if not isinstance(data, dict):
            raise ManifestError("manifest must be a mapping")
        if data.get("format") != FORMAT_NAME:
            raise ManifestError(
                f"unsupported package format {data.get('format')!r}; expected {FORMAT_NAME!r}"
            )
        if data.get("schema") != FORMAT_VERSION:
            raise ManifestError(
                f"unsupported manifest schema {data.get('schema')!r}; expected {FORMAT_VERSION}"
            )
        deps = []
        for dep in data.get("dependencies", []):
            if isinstance(dep, str):
                dep_id, constraint = parse_dependency_string(dep)
            elif isinstance(dep, dict):
                dep_id, constraint = dep.get("id", ""), dep.get("constraint", ">=0.0.0")
            else:
                raise ManifestError(f"invalid dependency entry: {dep!r}")
            deps.append(Dependency(id=dep_id, constraint=constraint))
        return cls(
            format=data["format"],
            schema=data["schema"],
            id=data.get("id", ""),
            name=data.get("name", ""),
            version=data.get("version", ""),
            description=data.get("description", ""),
            author=data.get("author", ""),
            icon=data.get("icon", ""),
            build_type=data.get("build_type", "native"),
            entry=data.get("entry", ""),
            sources=list(data.get("sources", [])),
            cflags=list(data.get("cflags", [])),
            ldflags=list(data.get("ldflags", [])),
            interpreter=data.get("interpreter", "python3"),
            permissions=dict(data.get("permissions", {})),
            vodaui_version=data.get("vodaui_version", ""),
            dependencies=deps,
        )


def parse_dependency_string(text: str) -> tuple[str, str]:
    """Parse 'com.vodaui.libfoo >=1.2.0' into (id, constraint)."""
    parts = str(text).strip().split(None, 1)
    dep_id = parts[0] if parts else ""
    constraint = parts[1].strip() if len(parts) > 1 else ">=0.0.0"
    if not APP_ID_RE.fullmatch(dep_id) or len(dep_id) > MAX_ID_LEN:
        raise ManifestError(f"invalid dependency id: {dep_id!r}")
    validate_constraint(constraint)
    return dep_id, constraint


def validate_constraint(constraint: str) -> None:
    if not CONSTRAINT_RE.fullmatch(str(constraint).strip()):
        raise ManifestError(
            f"invalid version constraint {constraint!r}; expected e.g. '>=1.0.0'"
        )


def validate_manifest(m: Manifest) -> None:
    """Validate metadata, dependencies and permissions (pure data checks)."""
    if not isinstance(m.id, str) or not APP_ID_RE.fullmatch(m.id) or len(m.id) > MAX_ID_LEN:
        raise ManifestError(
            f"invalid app id {m.id!r}; use reverse-DNS like 'com.example.myapp'"
        )
    if not isinstance(m.name, str) or not m.name.strip() or len(m.name) > MAX_NAME_LEN:
        raise ManifestError("app name must be 1-64 printable characters")
    if not isinstance(m.version, str) or not VERSION_RE.fullmatch(m.version):
        raise ManifestError(
            f"invalid version {m.version!r}; expected semantic version like '1.0.0'"
        )
    if m.build_type not in BUILD_TYPES:
        raise ManifestError(
            f"unknown build type {m.build_type!r}; supported: {', '.join(BUILD_TYPES)}"
        )
    if m.vodaui_version:
        validate_constraint(m.vodaui_version)
    if not isinstance(m.permissions, dict):
        raise ManifestError("[permissions] must be a table")
    for key, value in m.permissions.items():
        if key not in PERMISSION_KEYS:
            raise ManifestError(
                f"unknown permission {key!r}; supported: {', '.join(PERMISSION_KEYS)}"
            )
        if not isinstance(value, bool):
            raise ManifestError(f"permission {key!r} must be true or false")
    for dep in m.dependencies:
        if not APP_ID_RE.fullmatch(dep.id) or len(dep.id) > MAX_ID_LEN:
            raise ManifestError(f"invalid dependency id {dep.id!r}")
        validate_constraint(dep.constraint)
    if m.build_type in ("native", "python", "script", "web") and not m.entry:
        raise ManifestError(f"build.type = {m.build_type!r} requires 'entry'")


def safe_relpath(path: str | Path, root: Path | None = None) -> Path:
    """Convert to a safe relative POSIX path; reject traversal and absolute paths.

    Returns a normalized relative Path. If *root* is given, also verifies the
    resolved location stays inside root and is not a symlink.
    """
    text = str(path).replace("\\", "/")
    p = Path(text)
    if p.is_absolute() or ".." in p.parts or text.startswith("/"):
        raise ValidationError(f"unsafe path: {path!r}")
    parts = [part for part in p.parts if part not in ("", ".")]
    if not parts:
        raise ValidationError(f"empty path: {path!r}")
    result = Path(*parts)
    if root is not None:
        target = (root / result).resolve()
        root_resolved = root.resolve()
        try:
            target.relative_to(root_resolved)
        except ValueError as exc:
            raise ValidationError(f"path escapes source root: {path!r}") from exc
        if (root / result).is_symlink():
            raise ValidationError(f"symlinks are not allowed in packages: {path!r}")
    return result


def detect_source_manifest(source: Path) -> Manifest:
    """Auto-detect a simple app project when vodapkg.toml is absent."""
    source = Path(source)
    name = re.sub(r'[^a-z0-9-]+', '-', source.name.lower()).strip('-') or 'app'
    app_id = f"com.vodaui.{name.replace('-', '')}"
    # React/JS web project
    pkg = source / 'package.json'
    if pkg.is_file():
        import json
        try:
            data = json.loads(pkg.read_text())
        except Exception:
            data = {}
        pkg_name = str(data.get('name') or name)
        app_id = f"com.vodaui.{re.sub(r'[^a-z0-9]+','',pkg_name.lower()) or name.replace('-','')}"
        entry = 'dist/index.html' if (source/'dist/index.html').is_file() else ('build/index.html' if (source/'build/index.html').is_file() else 'index.html')
        if not (source/entry).is_file():
            # fall back to common web entry
            entry = 'index.html'
        return Manifest(id=app_id, name=str(data.get('name') or source.name), version=str(data.get('version') or '0.1.0'), description=str(data.get('description') or ''), build_type='web', entry=entry)
    # Rust project
    cargo = source / 'Cargo.toml'
    if cargo.is_file():
        entry = 'src/main.rs'
        return Manifest(id=app_id, name=source.name, version='0.1.0', description='Rust app', build_type='native', entry=entry, sources=['src/main.rs'] if (source/'src/main.rs').is_file() else [])
    # Plain web app
    if (source / 'index.html').is_file():
        return Manifest(id=app_id, name=source.name, version='0.1.0', description='Web app', build_type='web', entry='index.html')
    # Python
    if (source / 'main.py').is_file():
        return Manifest(id=app_id, name=source.name, version='0.1.0', description='Python app', build_type='python', entry='main.py')
    raise ManifestError(
        f"missing vodapkg.toml in {source} and could not auto-detect app type",
        hint="Add vodapkg.toml, or include index.html / package.json / Cargo.toml / main.py.",
    )


def load_source_manifest(source: Path) -> Manifest:
    """Load and validate vodapkg.toml from an application source directory."""
    if not source.is_dir():
        raise ManifestError(f"source directory not found: {source}")
    manifest_path = source / "vodapkg.toml"
    if not manifest_path.is_file():
        return detect_source_manifest(source)
    with manifest_path.open("rb") as fh:
        try:
            raw = tomllib.load(fh)
        except tomllib.TOMLDecodeError as exc:
            raise ManifestError(f"invalid TOML in {manifest_path}: {exc}") from exc
    app = raw.get("app", raw.get("package"))
    if not isinstance(app, dict):
        raise ManifestError("vodapkg.toml requires an [app] table")
    build = raw.get("build", {})
    if not isinstance(build, dict):
        raise ManifestError("[build] must be a table")
    permissions = raw.get("permissions", {})
    if not isinstance(permissions, dict):
        raise ManifestError("[permissions] must be a table")
    deps = raw.get("dependencies", {})
    if not isinstance(deps, dict):
        raise ManifestError("[dependencies] must be a table")
    dep_list = []
    for item in deps.get("packages", []):
        dep_id, constraint = parse_dependency_string(item)
        dep_list.append(Dependency(id=dep_id, constraint=constraint))

    m = Manifest(
        id=app.get("id", ""),
        name=app.get("name", ""),
        version=app.get("version", ""),
        description=app.get("description", ""),
        author=app.get("author", ""),
        icon=app.get("icon", ""),
        build_type=build.get("type", "native"),
        entry=build.get("entry", ""),
        sources=[str(x) for x in build.get("sources", [])],
        cflags=[str(x) for x in build.get("cflags", [])],
        ldflags=[str(x) for x in build.get("ldflags", [])],
        interpreter=str(build.get("interpreter", "python3")),
        permissions=permissions,
        vodaui_version=str(deps.get("vodaui", "")),
        dependencies=dep_list,
    )
    validate_manifest(m)
    if m.icon:
        icon_rel = safe_relpath(m.icon, source)
        if not (source / icon_rel).is_file():
            raise ManifestError(f"icon not found: {m.icon}")
    if m.entry:
        entry_rel = safe_relpath(m.entry, source)
        if not (source / entry_rel).is_file():
            raise ManifestError(f"entry file not found: {m.entry}")
    for item in m.sources:
        safe_relpath(item, source)
    return m


def validate_package_manifest(data: dict[str, Any]) -> Manifest:
    """Validate a manifest.json embedded in a .vpkg."""
    m = Manifest.from_dict(data)
    validate_manifest(m)
    return m
