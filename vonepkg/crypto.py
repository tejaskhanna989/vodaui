"""Ed25519 signing and SHA-256 integrity helpers for VonePKG."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from .errors import SignatureError

DEFAULT_KEY_DIR = Path.home() / ".config" / "vonepkg" / "keys"


def canonical_json(data: object) -> bytes:
    """Deterministic UTF-8 JSON used for signing and hashing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def sha256(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def key_id(public_key: Ed25519PublicKey) -> str:
    raw = public_key.public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return sha256(raw)[:16]


def generate_keypair(out_dir: Path = DEFAULT_KEY_DIR, name: str = "dev") -> tuple[Path, Path]:
    """Generate a developer Ed25519 keypair; private key is mode 0600."""
    out_dir.mkdir(parents=True, exist_ok=True)
    private = Ed25519PrivateKey.generate()
    pub = private.public_key()
    priv_path = out_dir / f"{name}.ed25519"
    pub_path = out_dir / f"{name}.pub"
    priv_bytes = private.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    pub_bytes = pub.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    priv_path.write_bytes(priv_bytes)
    priv_path.chmod(0o600)
    pub_path.write_bytes(pub_bytes)
    return priv_path, pub_path


def load_private_key(path: Path) -> Ed25519PrivateKey:
    try:
        key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    except Exception as exc:
        raise SignatureError(f"cannot load private key {path}: {exc}") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise SignatureError(f"key {path} is not Ed25519")
    return key


def load_public_key_pem(pem: str | bytes) -> Ed25519PublicKey:
    try:
        key = serialization.load_pem_public_key(
            pem.encode("utf-8") if isinstance(pem, str) else pem
        )
    except Exception as exc:
        raise SignatureError(f"invalid Ed25519 public key: {exc}") from exc
    if not isinstance(key, Ed25519PublicKey):
        raise SignatureError("public key is not Ed25519")
    return key


def sign_manifest(manifest_bytes: bytes, private_key_path: Path, signer: str = "dev") -> dict:
    """Produce signature.json metadata covering the exact manifest.json bytes."""
    private = load_private_key(private_key_path)
    pub = private.public_key()
    signature = private.sign(manifest_bytes)
    return {
        "algorithm": "Ed25519",
        "key_id": key_id(pub),
        "signer": signer,
        "signed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "public_key": pub.public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode("ascii"),
        "signature": base64.b64encode(signature).decode("ascii"),
    }


def verify_signature(manifest_bytes: bytes, signature_data: dict) -> str:
    """Verify Ed25519 signature; returns key_id on success."""
    if not isinstance(signature_data, dict):
        raise SignatureError("missing signature metadata")
    if signature_data.get("algorithm") != "Ed25519":
        raise SignatureError(
            f"unsupported signature algorithm: {signature_data.get('algorithm')!r}"
        )
    try:
        sig = base64.b64decode(signature_data["signature"], validate=True)
        pub = load_public_key_pem(signature_data["public_key"])
    except SignatureError:
        raise
    except Exception as exc:
        raise SignatureError(f"malformed signature metadata: {exc}") from exc
    expected_kid = key_id(pub)
    if signature_data.get("key_id") and signature_data["key_id"] != expected_kid:
        raise SignatureError("signature key_id does not match public key")
    try:
        pub.verify(sig, manifest_bytes)
    except InvalidSignature as exc:
        raise SignatureError("package signature verification failed (tampered or wrong key)") from exc
    return expected_kid
