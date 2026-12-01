"""Host capability snapshot (`ctxvm-host-capability-snapshot/v1`).

A provenance object, not an implicit constant. The nine fields below are hashed as one canonical
object; the digest is carried in the B.5 v2 effective-config array. No host, PID, or process
inspection happens here.
"""

from __future__ import annotations

import re
from typing import Any, Dict

try:
    from . import session_context as _sc
except ImportError:  # flat import
    import session_context as _sc  # type: ignore[no-redef]

SNAPSHOT_SCHEMA = "ctxvm-host-capability-snapshot/v1"
CAPABILITY_SCHEMA = "ctxvm-host-capabilities/v1"
SNAPSHOT_FIELDS = frozenset({"schema", "collected_at", "host_build", "plugin_version",
                             "resolver_version", "capability_schema", "hook_timeout_ms",
                             "hook_dispatch_mode", "trace_dir_id"})
_DIGEST64 = re.compile(r"^sha256:[0-9a-f]{64}$")
_GIT_BUILD = re.compile(r"^git:[0-9a-f]{40}$")
_SEMVER = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


class SnapshotError(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def validate_snapshot(value: Any) -> Dict[str, Any]:
    if not isinstance(value, dict) or set(value) != SNAPSHOT_FIELDS:
        raise SnapshotError("host_capability_schema")
    if value.get("schema") != SNAPSHOT_SCHEMA:
        raise SnapshotError("host_capability_schema")
    if not _sc.valid_timestamp(value.get("collected_at")):
        raise SnapshotError("host_capability_schema")
    if not isinstance(value.get("host_build"), str) or not _GIT_BUILD.fullmatch(value["host_build"]):
        raise SnapshotError("host_capability_schema")
    for field in ("plugin_version", "resolver_version"):
        item = value.get(field)
        if not isinstance(item, str) or not _SEMVER.fullmatch(item):
            raise SnapshotError("host_capability_schema")
    if value.get("capability_schema") != CAPABILITY_SCHEMA:
        raise SnapshotError("host_capability_schema")
    timeout = value.get("hook_timeout_ms")
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not 0 <= timeout <= 2 ** 31 - 1:
        raise SnapshotError("host_capability_schema")
    if value.get("hook_dispatch_mode") not in ("inline", "bounded_worker"):
        raise SnapshotError("host_capability_schema")
    if not isinstance(value.get("trace_dir_id"), str) or not _DIGEST64.fullmatch(value["trace_dir_id"]):
        raise SnapshotError("host_capability_schema")
    return dict(value)


def snapshot_core(value: Any) -> Dict[str, Any]:
    return validate_snapshot(value)


def snapshot_digest(value: Any) -> str:
    return _sc.digest(snapshot_core(value))


def build_snapshot(*, collected_at: Any, host_build: Any, plugin_version: Any,
                   resolver_version: Any, hook_timeout_ms: Any, hook_dispatch_mode: Any,
                   trace_dir_id: Any) -> Dict[str, Any]:
    return validate_snapshot({
        "schema": SNAPSHOT_SCHEMA,
        "collected_at": collected_at,
        "host_build": host_build,
        "plugin_version": plugin_version,
        "resolver_version": resolver_version,
        "capability_schema": CAPABILITY_SCHEMA,
        "hook_timeout_ms": hook_timeout_ms,
        "hook_dispatch_mode": hook_dispatch_mode,
        "trace_dir_id": trace_dir_id,
    })
