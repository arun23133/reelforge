"""On-chain-ready content provenance: fingerprinting + signed manifests.

A provenance manifest is a small JSON document binding a creator identity
(name and/or wallet address) to SHA-256 fingerprints of the script and any
media files, plus a timestamp. The ``content_hash`` (SHA-256 of the
canonical manifest body) is the value registered on-chain in
``contracts/CreatorRegistry.sol``; anyone can later recompute the file
hashes and check them against the manifest and the registry.

Signing honesty note: when a key is supplied, the manifest carries an
HMAC-SHA256 signature. HMAC is a *shared-secret* MAC, not a public-key
signature — it proves the manifest was produced by someone holding the
key, but a third party cannot verify it without that key. It is a
tamper-evidence convenience for the creator's own pipeline. The public,
third-party-verifiable proof is the on-chain registry entry made from the
creator's wallet. Without a key, ``signature`` is null and the manifest
relies on the registry entry alone.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MANIFEST_VERSION = 1
_WALLET_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
_CHUNK = 1024 * 1024


def fingerprint_bytes(data: bytes) -> str:
    """SHA-256 hex digest (``0x``-prefixed, ready for Solidity bytes32)."""
    return "0x" + hashlib.sha256(data).hexdigest()


def fingerprint_file(path: str | Path) -> dict:
    """Stream-hash a file (a rendered reel can be hundreds of MB)."""
    p = Path(path)
    digest = hashlib.sha256()
    size = 0
    try:
        with p.open("rb") as handle:
            for chunk in iter(lambda: handle.read(_CHUNK), b""):
                digest.update(chunk)
                size += len(chunk)
    except FileNotFoundError:
        raise FileNotFoundError(f"file to fingerprint not found: {p}") from None
    except OSError as exc:
        raise OSError(f"cannot read {p}: {exc.strerror or exc}") from None
    return {"path": str(path), "sha256": "0x" + digest.hexdigest(),
            "size_bytes": size}


def canonical_json(data: Any) -> str:
    """Deterministic JSON encoding used for all hashing/signing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def fingerprint_script(script_data: dict) -> str:
    """Fingerprint a script dict independent of key order/whitespace."""
    return fingerprint_bytes(canonical_json(script_data).encode("utf-8"))


def _manifest_body(manifest: dict) -> dict:
    return {k: v for k, v in manifest.items()
            if k not in ("content_hash", "signature", "signature_note")}


def _sign(body: dict, key: bytes) -> str:
    mac = hmac.new(key, canonical_json(body).encode("utf-8"), hashlib.sha256)
    return "hmac-sha256:" + mac.hexdigest()


def create_manifest(
    *,
    creator: str,
    title: str = "",
    wallet: str = "",
    script_data: dict | None = None,
    files: list[str | Path] | None = None,
    metadata_uri: str = "",
    signing_key: bytes | None = None,
    created_at: str | None = None,
) -> dict:
    """Build a provenance manifest dict (JSON-serialisable)."""
    if not isinstance(creator, str) or not creator.strip():
        raise ValueError("creator is required")
    if not isinstance(wallet, str):
        raise ValueError("wallet must be a string")
    wallet = wallet.strip()
    if wallet and not _WALLET_RE.match(wallet):
        raise ValueError("wallet must be a 0x-prefixed 40-hex-character "
                         "address (or empty)")
    for name, value in (("title", title), ("metadata_uri", metadata_uri)):
        if not isinstance(value, str):
            raise ValueError(f"{name} must be a string")
    if script_data is not None and not isinstance(script_data, dict):
        raise ValueError("script_data must be an object")
    manifest: dict[str, Any] = {
        "manifest_version": MANIFEST_VERSION,
        "creator": creator,
        "wallet": wallet,
        "title": title,
        "metadata_uri": metadata_uri,
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
        "script_sha256": fingerprint_script(script_data) if script_data else None,
        "files": [fingerprint_file(f) for f in (files or [])],
    }
    manifest["content_hash"] = fingerprint_bytes(
        canonical_json(manifest).encode("utf-8"))
    manifest["signature"] = (
        _sign(_manifest_body(manifest), signing_key) if signing_key else None)
    manifest["signature_note"] = (
        "HMAC-SHA256 shared-secret MAC (tamper evidence); public proof is "
        "the on-chain CreatorRegistry entry for content_hash."
        if signing_key else
        "Unsigned manifest; public proof is the on-chain CreatorRegistry "
        "entry for content_hash.")
    return manifest


def verify_manifest(manifest: dict, *, signing_key: bytes | None = None,
                    base_dir: str | Path = ".",
                    script_data: dict | None = None) -> dict:
    """Verify a manifest: content hash, optional HMAC, files, script.

    Returns ``{"valid": bool, "checks": {...}, "problems": [...]}``.
    Relative file paths in the manifest are resolved inside
    ``base_dir`` and may not escape it (``../`` traversal is reported,
    not followed); explicit absolute paths are honoured as stored.
    """
    problems: list[str] = []
    checks: dict[str, Any] = {}
    if not isinstance(manifest, dict):
        return {"valid": False, "checks": {},
                "problems": ["manifest must be a JSON object"]}
    if manifest.get("manifest_version") != MANIFEST_VERSION:
        problems.append("unsupported manifest_version: "
                        f"{manifest.get('manifest_version')!r}")

    body = {k: v for k, v in manifest.items()
            if k not in ("content_hash", "signature", "signature_note")}
    expected = fingerprint_bytes(canonical_json(body).encode("utf-8"))
    checks["content_hash"] = expected == manifest.get("content_hash")
    if not checks["content_hash"]:
        problems.append("content_hash does not match manifest body (tampered?)")

    if signing_key is not None:
        signature = manifest.get("signature")
        if not isinstance(signature, str):
            signature = ""
        checks["signature"] = hmac.compare_digest(
            signature, _sign(_manifest_body(manifest), signing_key))
        if not checks["signature"]:
            problems.append("HMAC signature verification failed")

    if script_data is not None:
        checks["script_sha256"] = (
            fingerprint_script(script_data) == manifest.get("script_sha256"))
        if not checks["script_sha256"]:
            problems.append("script fingerprint does not match manifest")

    file_checks = []
    entries = manifest.get("files", [])
    if not isinstance(entries, list):
        problems.append("manifest files must be a list")
        entries = []
    for entry in entries:
        if not isinstance(entry, dict):
            problems.append(f"manifest file entry is not an object: {entry!r}")
            continue
        raw_path = entry.get("path", "")
        if not isinstance(raw_path, str) or not raw_path.strip():
            problems.append("manifest file entry has no usable path")
            file_checks.append({"path": str(raw_path), "ok": False,
                                "error": "missing path"})
            continue
        stored = Path(raw_path)
        if stored.is_absolute():
            # Explicit absolute paths are honoured (local CLI tool);
            # relative paths are confined to base_dir below.
            path = stored
        else:
            base = Path(base_dir).resolve()
            path = (base / stored).resolve()
            if not path.is_relative_to(base):
                file_checks.append({"path": str(stored), "ok": False,
                                    "error": "path escapes base_dir"})
                problems.append(
                    f"file path escapes base_dir (use --base-dir): {stored}")
                continue
        if not path.is_file():
            file_checks.append({"path": str(stored), "ok": False,
                                "error": "file not found"})
            problems.append(f"file not found: {stored}")
            continue
        try:
            actual = fingerprint_file(path)
        except OSError as exc:
            file_checks.append({"path": str(stored), "ok": False,
                                "error": str(exc)})
            problems.append(f"cannot read file: {stored}")
            continue
        ok = actual["sha256"] == entry.get("sha256")
        if ok and "size_bytes" in entry \
                and entry["size_bytes"] != actual["size_bytes"]:
            ok = False
            problems.append(f"size mismatch: {stored}")
        file_checks.append({"path": str(stored), "ok": ok,
                            "sha256": actual["sha256"]})
        if not ok:
            problems.append(f"hash mismatch: {stored}")
    checks["files"] = file_checks

    return {"valid": not problems, "checks": checks, "problems": problems}
