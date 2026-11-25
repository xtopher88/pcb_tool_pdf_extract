from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any


def file_sha256(path: Path) -> str:
    """Source hash: SHA-256 of the input PDF bytes. Identity of the record."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _json_default(value: Any) -> str:
    # YAML reads an unquoted 2026-11-24 back as a date; a profile that quotes
    # a datasheet revision date must still hash. ISO form is what YAML wrote.
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def canonical_json(data: Any) -> str:
    """Canonical serialization for content hashing: sorted keys, compact
    separators, no embedded timestamps (callers must exclude them)."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      default=_json_default)


def content_sha256(data: Any) -> str:
    """Content hash: SHA-256 of the canonicalized output. Same PDF + same
    extractor version should yield the same content hash; a mismatch
    indicates nondeterminism or a hand edit."""
    return hashlib.sha256(canonical_json(data).encode("utf-8")).hexdigest()
