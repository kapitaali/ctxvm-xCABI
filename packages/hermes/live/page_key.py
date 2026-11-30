"""`ctxvm-page-key/v1` — the Step 1 immutable page identity contract.

The document has exactly `schema`, `logical_ref`, and `content_hash`. It is memory-only:
the canonical store will persist only derived hashes. Canonical bytes and digests follow
addendum B.1; the historical `page_id` is derived from `logical_ref + "|" + content_hash`.

No PageKey is reconstructed from display tokens, stems, latest-by-ref maps, or tracer history.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

try:  # package import (`live.page_key`)
    from .session_context import canonical_json_bytes, digest, load_json_strict
except ImportError:  # flat import (the test suite puts `live/` itself on sys.path)
    from session_context import canonical_json_bytes, digest, load_json_strict  # type: ignore[no-redef]

__all__ = [
    "PAGE_KEY_SCHEMA",
    "PageKey",
    "PageKeyError",
    "canonical_page_key",
    "detect_page_id_collision",
    "page_id",
    "page_key_from_wire",
    "page_key_hash",
    "parse_page_key",
]

PAGE_KEY_SCHEMA = "ctxvm-page-key/v1"
_WIRE_HASH_RE = re.compile(r"^sha256:[0-9a-f]{8}$")
_MAX_LOGICAL_REF_BYTES = 64 * 1024


class PageKeyError(ValueError):
    """A finite, content-free reason for rejecting a PageKey."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class PageKey:
    """The validated immutable value. Equality is exact on its two identity fields."""

    logical_ref: str
    content_hash: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "schema": PAGE_KEY_SCHEMA,
            "logical_ref": self.logical_ref,
            "content_hash": self.content_hash,
        }


def _validate_logical_ref(value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise PageKeyError("logical_ref")
    if "\x00" in value:
        raise PageKeyError("logical_ref_nul")
    try:
        raw = value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise PageKeyError("logical_ref_utf8") from exc
    if len(raw) > _MAX_LOGICAL_REF_BYTES:
        raise PageKeyError("logical_ref_too_long")
    return value  # opaque exact identity: no NFC normalization here


def canonical_page_key(value: Any) -> Dict[str, Any]:
    """The exact three-field object, or a PageKeyError. Never repairs."""
    as_dict = getattr(value, "as_dict", None)
    if callable(as_dict):
        value = as_dict()  # duck-type across package/flat imports
    elif isinstance(value, PageKey):
        value = value.as_dict()
    if isinstance(value, str):
        try:
            value = load_json_strict(value)
        except Exception as exc:
            raise PageKeyError("not_json") from exc
    if not isinstance(value, Mapping):
        raise PageKeyError("not_a_mapping")
    if set(value.keys()) != {"schema", "logical_ref", "content_hash"}:
        raise PageKeyError("field_set")
    if value.get("schema") != PAGE_KEY_SCHEMA:
        raise PageKeyError("schema")
    ref = _validate_logical_ref(value.get("logical_ref"))
    content_hash = value.get("content_hash")
    if not isinstance(content_hash, str) or not _WIRE_HASH_RE.fullmatch(content_hash):
        raise PageKeyError("content_hash")
    return {"schema": PAGE_KEY_SCHEMA, "logical_ref": ref, "content_hash": content_hash}


def parse_page_key(value: Any) -> Optional[PageKey]:
    """A validated `PageKey`, or `None` for anything malformed."""
    try:
        canonical = canonical_page_key(value)
    except PageKeyError:
        return None
    return PageKey(canonical["logical_ref"], canonical["content_hash"])


def page_key_hash(value: Any) -> str:
    """Contract digest of the canonical PageKey document (preimage has no LF)."""
    return digest(canonical_page_key(value))


def page_id(value: Any) -> str:
    """Historical shadow-sidecar identity derived from exact declared fields."""
    canonical = canonical_page_key(value)
    preimage = canonical["logical_ref"] + "|" + canonical["content_hash"]
    return "sha256:" + hashlib.sha256(preimage.encode("utf-8")).hexdigest()


def detect_page_id_collision(existing: Any, candidate: Any) -> bool:
    """True when two distinct PageKeys derive the same `page_id`; never merges them."""
    left = canonical_page_key(existing)
    right = canonical_page_key(candidate)
    if left == right:
        return False
    return page_id(left) == page_id(right)


def page_key_from_wire(logical_ref: Any, content_hash: Any) -> PageKey:
    """Offline adapter from exact `page.declare` wire identity fields."""
    parsed = parse_page_key({
        "schema": PAGE_KEY_SCHEMA,
        "logical_ref": logical_ref,
        "content_hash": content_hash,
    })
    if parsed is None:
        raise PageKeyError("wire_identity")
    return parsed
