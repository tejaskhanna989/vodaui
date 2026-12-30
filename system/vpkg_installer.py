from __future__ import annotations
from pathlib import Path
from vodapkg.package import read_package
from vodapkg.installer import install_package

class InstallerDecision:
    APPROVE = 'approve'
    REJECT = 'reject'


def inspect_package(path: str | Path) -> dict:
    pkg = read_package(Path(path), allow_unsigned=False)
    m = pkg.manifest
    return {"id": m.id, "name": m.name, "version": m.version, "permissions": m.permissions, "signed": pkg.is_signed, "path": str(path)}


def install_with_approval(path: str | Path, decision: str, **kwargs) -> dict:
    if decision != InstallerDecision.APPROVE:
        return {"installed": False, "reason": "user_rejected"}
    return install_package(Path(path), allow_unsigned=False, **kwargs)
