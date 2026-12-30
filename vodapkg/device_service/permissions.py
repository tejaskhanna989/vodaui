"""Permission and dependency enforcement for the VodaPKG device service."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..errors import ValidationError
from ..manifest import PERMISSION_KEYS, Manifest, validate_constraint

CONSTRAINT_RE = re.compile(r"^(>=|<=|==|!=|>|<)\s*(\d+)\.(\d+)\.(\d+)$")


@dataclass
class Policy:
    require_signature: bool = True
    trusted_key_ids: set[str] = field(default_factory=set)
    allow_unsigned_dev: bool = False
    allowed_permissions: set[str] = field(
        default_factory=lambda: set(PERMISSION_KEYS) - {"system"}
    )
    vodaui_version: str = "0.1.0"


def version_tuple(text: str) -> tuple[int, int, int]:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", text)
    if not m:
        raise ValidationError(f"invalid semantic version: {text!r}")
    return tuple(int(x) for x in m.groups())


def satisfies(version: str, constraint: str) -> bool:
    validate_constraint(constraint)
    m = CONSTRAINT_RE.fullmatch(constraint)
    if not m:
        return True
    op, *parts = m.groups()
    actual = version_tuple(version)
    required = tuple(int(x) for x in parts)
    return {
        ">=": actual >= required,
        "<=": actual <= required,
        "==": actual == required,
        "!=": actual != required,
        ">": actual > required,
        "<": actual < required,
    }[op]


def check_permissions(manifest: Manifest, policy: Policy) -> None:
    for perm, enabled in manifest.permissions.items():
        if not enabled:
            continue
        if perm not in policy.allowed_permissions:
            raise ValidationError(
                f"permission '{perm}' is not permitted by device policy",
                hint=f"Allowed permissions: {', '.join(sorted(policy.allowed_permissions))}",
            )


def check_vodaui_version(manifest: Manifest, policy: Policy) -> None:
    if manifest.vodaui_version and not satisfies(policy.vodaui_version, manifest.vodaui_version):
        raise ValidationError(
            f"requires VodaUI {manifest.vodaui_version}, but device runs {policy.vodaui_version}"
        )


def check_dependencies(manifest: Manifest, installed_apps: dict[str, str], policy: Policy) -> None:
    check_vodaui_version(manifest, policy)
    for dep in manifest.dependencies:
        current = installed_apps.get(dep.id)
        if current is None:
            raise ValidationError(
                f"missing dependency: {dep.id} ({dep.constraint})",
                hint=f"Install {dep.id} before installing {manifest.id}.",
            )
        if not satisfies(current, dep.constraint):
            raise ValidationError(
                f"dependency version mismatch: {dep.id} {current} does not satisfy {dep.constraint}"
            )
