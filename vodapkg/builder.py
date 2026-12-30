"""Prepare and compile application payloads for the VodaUI target.

Build types are pluggable via BUILDERS. Compilation operates only on the
developer's local source directory; package validation never executes payloads.
"""

from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from .errors import BuildError, ValidationError
from .manifest import Manifest, safe_relpath

COPY_DIRS = ("assets", "res", "resources", "data", "share", "www", "locale")
IGNORE_NAMES = {"vodapkg.toml", ".git", "__pycache__", ".DS_Store"}


@dataclass
class BuildResult:
    payload_dir: Path
    executable: str = ""
    target: str = "host"
    compiler_output: str = ""


class BaseBuilder(ABC):
    @abstractmethod
    def build(self, manifest: Manifest, source: Path, payload_dir: Path, target: str) -> BuildResult:
        """Populate payload_dir and return the build result."""


def copy_resources(manifest: Manifest, source: Path, payload_dir: Path) -> None:
    """Copy declared icon plus resource directories, rejecting symlinks."""
    to_copy: list[Path] = []
    if manifest.icon:
        to_copy.append(safe_relpath(manifest.icon, source))
    for name in COPY_DIRS:
        candidate = source / name
        if candidate.is_dir():
            for path in sorted(candidate.rglob("*")):
                if path.is_symlink():
                    raise ValidationError(f"symlink not allowed in source: {path}")
                if path.is_file():
                    to_copy.append(path.relative_to(source))
    seen = set()
    for rel in to_copy:
        rel = safe_relpath(rel)
        if rel in seen or rel.name in IGNORE_NAMES:
            continue
        seen.add(rel)
        dest = payload_dir / safe_relpath(rel, payload_dir)
        dest.parent.mkdir(parents=True, exist_ok=True)
        src_path = source / rel
        if not src_path.is_file():
            continue
        shutil.copyfile(src_path, dest)
        mode = src_path.stat().st_mode & 0o777
        dest.chmod(mode)


def select_compiler(target: str) -> str:
    env = os.environ.get("VODAPKG_CC")
    if env:
        return env
    if target.startswith("arm"):
        for candidate in ("arm-linux-gnueabihf-gcc", "arm-linux-gnueabi-gcc"):
            if shutil.which(candidate):
                return candidate
        raise BuildError(
            f"no ARM cross-compiler found for target {target!r}",
            hint="Install an ARMv6K cross toolchain or set VODAPKG_CC=/path/to/arm-linux-gnueabi-gcc.",
        )
    return shutil.which("clang") or shutil.which("gcc") or ""


class NativeBuilder(BaseBuilder):
    def build(self, manifest: Manifest, source: Path, payload_dir: Path, target: str) -> BuildResult:
        # Rust project support (Cargo)
        if (source / "Cargo.toml").is_file() and shutil.which("cargo"):
            out_name = "bin/" + re.sub(r"[^a-zA-Z0-9._-]", "_", manifest.id.split(".")[-1])
            output = payload_dir / out_name
            output.parent.mkdir(parents=True, exist_ok=True)
            cmd = ["cargo", "build", "--release"]
            try:
                proc = subprocess.run(cmd, cwd=source, capture_output=True, text=True, timeout=600, check=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise BuildError(f"cargo build failed: {exc}") from exc
            if proc.returncode != 0:
                raise BuildError(f"cargo build failed (exit {proc.returncode})", hint=(proc.stderr or proc.stdout).strip()[-2000:])
            # find built binary
            bin_dir = source / "target" / "release"
            candidates = [p for p in bin_dir.glob("*") if p.is_file() and os.access(p, os.X_OK) and p.suffix not in (".d",".rlib",".so")]
            if not candidates:
                raise BuildError("cargo build succeeded but no binary found in target/release")
            shutil.copyfile(candidates[0], output)
            output.chmod(0o755)
            copy_resources(manifest, source, payload_dir)
            return BuildResult(payload_dir, executable=out_name, target=target, compiler_output=proc.stderr.strip())

        cc = select_compiler(target)
        if not cc:
            raise BuildError("no C compiler found", hint="Install gcc/clang or set VODAPKG_CC.")
        entry = safe_relpath(manifest.entry, source)
        if entry.suffix.lower() not in (".c", ".cc", ".cpp", ".rs"):
            raise BuildError(f"native entry must be a C/C++ source file (or use Cargo.toml for Rust): {entry}")
        if entry.suffix.lower() == ".rs":
            raise BuildError("Rust source requires Cargo.toml and cargo toolchain", hint="Install Rust/cargo or build a release binary.")
        sources = [entry]
        for pattern in manifest.sources:
            if any(ch in pattern for ch in "*?["):
                matched = sorted(source.glob(pattern))
                if not matched:
                    raise BuildError(f"source pattern matched no files: {pattern}")
                for m in matched:
                    sources.append(safe_relpath(m.relative_to(source), source))
            else:
                sources.append(safe_relpath(pattern, source))
        resolved = []
        for src in sources:
            path = safe_relpath(src, source)
            full = source / path
            if full.is_symlink():
                raise ValidationError(f"symlink source not allowed: {src}")
            if not full.is_file():
                raise BuildError(f"source file not found: {src}")
            resolved.append(path.as_posix())
        out_name = "bin/" + re.sub(r"[^a-zA-Z0-9._-]", "_", manifest.id.split(".")[-1])
        output = payload_dir / out_name
        output.parent.mkdir(parents=True, exist_ok=True)
        cmd = [cc, "-O2", "-Wall", "-Wextra", *manifest.cflags, *resolved, "-o", str(output), *manifest.ldflags]
        try:
            proc = subprocess.run(
                cmd, cwd=source, capture_output=True, text=True, timeout=180, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise BuildError(f"compiler invocation failed: {exc}") from exc
        if proc.returncode != 0:
            raise BuildError(
                f"compilation failed (exit {proc.returncode})",
                hint=(proc.stderr or proc.stdout).strip()[-2000:],
            )
        output.chmod(0o755)
        copy_resources(manifest, source, payload_dir)
        return BuildResult(payload_dir, executable=out_name, target=target, compiler_output=proc.stderr.strip())


class PythonBuilder(BaseBuilder):
    def build(self, manifest: Manifest, source: Path, payload_dir: Path, target: str) -> BuildResult:
        entry = safe_relpath(manifest.entry, source)
        try:
            ast.parse((source / entry).read_text(encoding="utf-8"), filename=str(entry))
        except (SyntaxError, UnicodeDecodeError) as exc:
            raise BuildError(f"Python syntax error in {entry}: {exc}") from exc
        interpreter = manifest.interpreter or "python3"
        out_name = "bin/" + re.sub(r"[^a-zA-Z0-9._-]", "_", manifest.id.split(".")[-1])
        out = payload_dir / out_name
        out.parent.mkdir(parents=True, exist_ok=True)
        shebang = interpreter if interpreter.startswith("/") else "/usr/bin/env " + interpreter
        out.write_text(f"#!{shebang}\n" + (source / entry).read_text(encoding="utf-8"), encoding="utf-8")
        out.chmod(0o755)
        for py in sorted(source.glob("src/**/*.py")):
            if py.is_symlink():
                continue
            rel = py.relative_to(source)
            if rel.as_posix() == entry.as_posix():
                continue
            dest = payload_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(py, dest)
        copy_resources(manifest, source, payload_dir)
        return BuildResult(payload_dir, executable=out_name, target=target)


class ScriptBuilder(BaseBuilder):
    def build(self, manifest: Manifest, source: Path, payload_dir: Path, target: str) -> BuildResult:
        entry = safe_relpath(manifest.entry, source)
        content = (source / entry).read_text(encoding="utf-8")
        interpreter = manifest.interpreter or "sh"
        shebang = interpreter if interpreter.startswith("/") else "/usr/bin/env " + interpreter
        out_name = "bin/" + re.sub(r"[^a-zA-Z0-9._-]", "_", manifest.id.split(".")[-1])
        out = payload_dir / out_name
        out.parent.mkdir(parents=True, exist_ok=True)
        text = content if content.startswith("#!") else f"#!{shebang}\n" + content
        out.write_text(text, encoding="utf-8")
        out.chmod(0o755)
        if shebang.endswith("sh") and shutil.which("sh"):
            proc = subprocess.run(["sh", "-n", str(out)], capture_output=True, text=True, check=False)
            if proc.returncode != 0:
                raise BuildError(f"shell syntax error in {entry}: {proc.stderr.strip()}")
        copy_resources(manifest, source, payload_dir)
        return BuildResult(payload_dir, executable=out_name, target=target)


class WebBuilder(BaseBuilder):
    def build(self, manifest: Manifest, source: Path, payload_dir: Path, target: str) -> BuildResult:
        entry = safe_relpath(manifest.entry, source)
        if entry.suffix.lower() not in (".html", ".htm"):
            raise BuildError(f"web entry must be an HTML file: {entry}")
        for path in sorted(source.rglob("*")):
            if path.is_symlink():
                raise ValidationError(f"symlink not allowed in source: {path}")
            if path.is_file() and path.name not in IGNORE_NAMES:
                rel = safe_relpath(path.relative_to(source))
                dest = payload_dir / safe_relpath(rel, payload_dir)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, dest)
        return BuildResult(payload_dir, executable=entry.as_posix(), target=target)


class StaticBuilder(BaseBuilder):
    def build(self, manifest: Manifest, source: Path, payload_dir: Path, target: str) -> BuildResult:
        if manifest.icon:
            icon = safe_relpath(manifest.icon, source)
            dest = payload_dir / safe_relpath(icon, payload_dir)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / icon, dest)
        for name in COPY_DIRS:
            candidate = source / name
            if candidate.is_dir():
                for path in sorted(candidate.rglob("*")):
                    if path.is_symlink():
                        raise ValidationError(f"symlink not allowed in source: {path}")
                    if path.is_file():
                        rel = safe_relpath(path.relative_to(source))
                        dest = payload_dir / safe_relpath(rel, payload_dir)
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(path, dest)
        return BuildResult(payload_dir, target=target)


BUILDERS: dict[str, BaseBuilder] = {
    "native": NativeBuilder(),
    "python": PythonBuilder(),
    "script": ScriptBuilder(),
    "web": WebBuilder(),
    "static": StaticBuilder(),
}


def build_app(manifest: Manifest, source: Path, payload_dir: Path, target: str = "host") -> BuildResult:
    builder = BUILDERS.get(manifest.build_type)
    if builder is None:
        raise BuildError(f"no builder registered for type {manifest.build_type!r}")
    return builder.build(manifest, source, payload_dir, target)
