"""Canonical `ctxvm-attempt-intent/v1` shape validator.

One implementation for the lease, bundle, and collector seams. Modules map the neutral
`IntentSchemaError` to their own finite reason code (`LeaseError("intent_schema")`,
`BundleError("intent_schema")`, `LifecycleError`). No file or lock access lives here.
"""

from __future__ import annotations

import re
from typing import Any, Dict

try:
    from . import session_context as _sc
except ImportError:  # flat import
    import session_context as _sc  # type: ignore[no-redef]

INTENT_SCHEMA = "ctxvm-attempt-intent/v1"
INTENT_SHAPES = frozenset({"read-once-pressure", "deliberate-later-reread", "dependency-chain"})
_INTENT_FIELDS = frozenset({"schema", "attempt_id", "run_id", "owner_instance_id", "attempt",
                            "shape", "started_at", "profile_id", "fencing_token"})
_DIGEST32 = re.compile(r"^sha256:[0-9a-f]{32}$")
_DIGEST64 = re.compile(r"^sha256:[0-9a-f]{64}$")


class IntentSchemaError(ValueError):
    pass


def _int(value: Any, *, minimum: int, maximum: int) -> bool:
    return (not isinstance(value, bool) and isinstance(value, int)
            and minimum <= value <= maximum)


def validate_intent(value: Any) -> Dict[str, Any]:
    """Validate the exact intent shape and leased derivation; never repairs."""
    if not isinstance(value, dict) or set(value) != _INTENT_FIELDS:
        raise IntentSchemaError("intent_schema")
    if value.get("schema") != INTENT_SCHEMA:
        raise IntentSchemaError("intent_schema")
    attempt_id = value.get("attempt_id")
    if not isinstance(attempt_id, str) or not _DIGEST64.fullmatch(attempt_id):
        raise IntentSchemaError("intent_schema")
    run_id = value.get("run_id")
    if run_id is not None and (not isinstance(run_id, str) or not _DIGEST32.fullmatch(run_id)):
        raise IntentSchemaError("intent_schema")
    owner = value.get("owner_instance_id")
    if not isinstance(owner, str) or not _DIGEST32.fullmatch(owner):
        raise IntentSchemaError("intent_schema")
    if not _int(value.get("attempt"), minimum=1, maximum=2 ** 31 - 1):
        raise IntentSchemaError("intent_schema")
    if value.get("shape") not in INTENT_SHAPES:
        raise IntentSchemaError("intent_schema")
    if not _sc.valid_timestamp(value.get("started_at")):
        raise IntentSchemaError("intent_schema")
    profile = value.get("profile_id")
    if not isinstance(profile, str):
        raise IntentSchemaError("intent_schema")
    normalized = _sc.normalize_context_id(profile)
    if normalized is None or normalized != profile:
        raise IntentSchemaError("intent_schema")
    fencing = value.get("fencing_token")
    if (run_id is None) != (fencing is None):
        raise IntentSchemaError("intent_schema")
    if fencing is not None and not _int(fencing, minimum=1, maximum=2 ** 63 - 1):
        raise IntentSchemaError("intent_schema")
    if run_id is not None:
        expected = _sc.digest({"run_id": run_id, "attempt": value.get("attempt"),
                              "shape": value.get("shape")})
        if attempt_id != expected:
            raise IntentSchemaError("intent_schema")
    return dict(value)
