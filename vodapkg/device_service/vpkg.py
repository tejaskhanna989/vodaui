"""Device-side package validation (strict, never executes package contents)."""

from __future__ import annotations

from pathlib import Path

from ..errors import SignatureError, ValidationError
from ..manifest import Manifest, validate_manifest
from ..package import Package, read_package
from .permissions import Policy, check_dependencies, check_permissions


def validate_for_install(
    archive: Path,
    *,
    policy: Policy,
    installed_versions: dict[str, str],
    allow_unsigned: bool = False,
    expected_id: str | None = None,
    expected_sha256: str | None = None,
) -> Package:
    """Full pre-install validation; no file from the package is ever executed."""
    if expected_sha256 is not None:
        from ..crypto import sha256

        if sha256(archive.read_bytes()) != expected_sha256:
            raise ValidationError("transferred package SHA-256 does not match host expectation")

    if policy.require_signature and not (allow_unsigned and policy.allow_unsigned_dev):
        pkg = read_package(archive, allow_unsigned=False)
    else:
        pkg = read_package(archive, allow_unsigned=True)

    validate_manifest(pkg.manifest)
    if expected_id and pkg.manifest.id != expected_id:
        raise ValidationError(
            f"package id mismatch: expected {expected_id!r}, got {pkg.manifest.id!r}"
        )
    if pkg.is_signed:
        key_id = pkg.signature.get("key_id")
        if policy.trusted_key_ids and key_id not in policy.trusted_key_ids:
            raise SignatureError(
                f"package signing key {key_id} is not trusted by this device",
                hint="Add the key ID to the device policy trusted_key_ids.",
            )
    check_permissions(pkg.manifest, policy)
    check_dependencies(pkg.manifest, installed_versions, policy)
    if pkg.executable and not any(f.path == pkg.executable for f in pkg.files):
        raise ValidationError(f"missing declared executable {pkg.executable!r}")
    return pkg


def permissions_of(manifest: Manifest) -> dict[str, bool]:
    return {k: bool(manifest.permissions.get(k, False)) for k in sorted(manifest.permissions)}
