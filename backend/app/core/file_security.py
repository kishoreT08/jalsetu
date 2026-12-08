"""
Per-GP File Storage & HMAC-Signed URL Utilities for JalSetu (Phase M5).

Guarantees:
1. Uploaded files & evidence blobs reside inside per-GP directories (`gp_<gp_id>/<category>/...`).
2. Signed download URLs carry HMAC-SHA256 signatures bound to `(gp_id, file_key, exp)`.
3. Path traversal is strictly blocked.
"""

import hashlib
import hmac
import os
import re
import time
from typing import Tuple

from app.core.config import settings

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def get_storage_root() -> str:
    if os.environ.get("VERCEL"):
        base = "/tmp/jalsetu_storage"
    else:
        base = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "storage"))
    os.makedirs(base, exist_ok=True)
    return base


def safe_filename(name: str, default: str = "attachment.bin") -> str:
    base = os.path.basename((name or "").strip())
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned or default


def gp_relative_path(gp_id: int, category: str, filename: str) -> str:
    cat = safe_filename(category, default="evidence")
    fname = safe_filename(filename)
    return f"gp_{int(gp_id)}/{cat}/{fname}"


def write_gp_file(gp_id: int, category: str, filename: str, content: bytes) -> Tuple[str, str]:
    """Writes bytes inside per-GP storage directory and returns (relative_key_path, abs_path)."""
    rel = gp_relative_path(gp_id, category, filename)
    root = get_storage_root()
    abs_path = os.path.abspath(os.path.join(root, rel))
    if not abs_path.startswith(root):
        raise ValueError("Invalid storage path traversal attempt.")
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with open(abs_path, "wb") as f:
        f.write(content)
    return rel, abs_path


def resolve_gp_file_abs_path(relative_path: str) -> str:
    root = get_storage_root()
    cleaned = (relative_path or "").lstrip("/\\")
    abs_path = os.path.abspath(os.path.join(root, cleaned))
    if not abs_path.startswith(root):
        raise ValueError("Path traversal blocked.")
    return abs_path


def _compute_signature(file_key: str, gp_id: int, exp: int) -> str:
    payload = f"{int(gp_id)}:{file_key}:{int(exp)}".encode("utf-8")
    secret = (settings.SECRET_KEY or "jalsetu-dev-secret").encode("utf-8")
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def sign_file_url(file_key: str, gp_id: int, expires_in_seconds: int = 3600) -> str:
    exp = int(time.time()) + max(60, int(expires_in_seconds))
    sig = _compute_signature(file_key, gp_id, exp)
    return f"/api/v1/evidence/files/{file_key}/download?gp_id={int(gp_id)}&exp={exp}&sig={sig}"


def verify_signed_file_params(file_key: str, gp_id: int, exp: int, sig: str) -> bool:
    if not file_key or not sig:
        return False
    if int(exp) < int(time.time()):
        return False
    expected = _compute_signature(file_key, gp_id, exp)
    return hmac.compare_digest(expected, sig)
