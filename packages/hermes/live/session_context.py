"""`ctxvm-session-context/v1` and `ctxvm-host-capabilities/v1` — the Step 1 identity contract.

Pure, dependency-light value code shared by the plugin engine, the plugin live layer and the
host-boundary tests. Nothing here touches the store, the host, or process globals: every function is
a total function over its arguments, and every rejection is a `None` (parse) or `False`
(validate) — never a repaired value.

Canonical form is addendum B.1: UTF-8, keys sorted by code point, minimal separators, no trailing
LF, integers only. `digest(value) = "sha256:" + sha256(canonical_json_bytes(value))`.

Step 1 scope: no canonical store, AttemptBundle, receipt, admission, verifier or lease authority lives
here; PageKey identity is in `page_key.py`.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

__all__ = [
    "SESSION_CONTEXT_SCHEMA",
    "HOST_CAPABILITIES_SCHEMA",
    "EFFECTIVE_CONFIG_SCHEMA",
    "CAPABILITY_PROBE_SCHEMA",
    "CONTRACT_VERSION",
    "RESOLVER_VERSION",
    "CAPABILITY_ENUM",
    "CAPABILITY_IDS",
    "PROBE_CHECK_IDS",
    "EFFECTIVE_CONFIG_FIELDS",
    "SessionContext",
    "SessionContextError",
    "canonical_json_bytes",
    "load_json_strict",
    "valid_timestamp",
    "digest",
    "digest_bytes",
    "normalize_context_id",
    "parse_session_context",
    "canonical_session_context",
    "session_key",
    "session_key_for",
    "session_context_hash",
    "validate_generation",
    "parse_host_capabilities",
    "capability_core",
    "capability_hash",
    "parse_effective_config_values",
    "effective_config_hash",
    "parse_effective_config_values_v2",
    "effective_config_hash_v2",
    "build_capability_probe",
    "parse_capability_probe",
]

SESSION_CONTEXT_SCHEMA = "ctxvm-session-context/v1"
HOST_CAPABILITIES_SCHEMA = "ctxvm-host-capabilities/v1"
EFFECTIVE_CONFIG_SCHEMA = "ctxvm-effective-config/v1"
EFFECTIVE_CONFIG_SCHEMA_V2 = "ctxvm-effective-config/v2"
HOST_CAPABILITY_SNAPSHOT_SCHEMA = "ctxvm-host-capability-snapshot/v1"
CAPABILITY_PROBE_SCHEMA = "ctxvm-host-capability-probe/v1"
CONTRACT_VERSION = "1.0.0"
RESOLVER_VERSION = "1.0.0"

INT_MAX = 2 ** 63 - 1
CAPABILITY_ENUM = ("supported", "unsupported", "unknown")
PROBE_CHECK_IDS = (
    "experiment_lease",
    "hook_timeout_dispatch",
    "observer_lifecycle",
    "older_engine_compatibility",
    "request_neutrality",
    "select_context_session_id",
    "structured_status",
    "trace_dir_binding",
)
EFFECTIVE_CONFIG_FIELDS_V2 = (
    "session_context_schema",
    "host_capability_schema",
    "host_capability_snapshot_schema",
    "snapshot_digest",
    "source",
    "resolver_version",
    "host_build",
    "plugin_version",
    "profile_id",
    "engine",
    "budget_tokens",
    "selection_mode",
    "shadow_selection",
    "stub_mode",
    "trace_dir_id",
    "hook_timeout_ms",
    "hook_dispatch_mode",
    "fallback_provider_digest",
    "fallback_model_digest",
)
EFFECTIVE_CONFIG_FIELDS = (
    "session_context_schema",
    "host_capability_schema",
    "resolver_version",
    "host_build",
    "plugin_version",
    "profile_id",
    "engine",
    "budget_tokens",
    "selection_mode",
    "shadow_selection",
    "stub_mode",
    "trace_dir_id",
    "hook_timeout_ms",
    "hook_dispatch_mode",
    "fallback_provider_digest",
    "fallback_model_digest",
)

_SESSION_CONTEXT_FIELDS = (
    "schema", "session_id", "profile_id", "run_id", "generation", "fencing_token",
    "effective_config_hash",
)
_HOST_CAPABILITY_FIELDS = (
    "schema", "host_build", "contract_version", "resolved_at", "select_context_session_id",
    "hook_timeout_ms", "hook_dispatch_mode", "trace_dir_binding", "observer_lifecycle",
    "structured_status", "experiment_lease",
)
_PROBE_FIELDS = (
    "schema", "probe_id", "host_build", "contract_version", "tested_at", "capability_hash",
    "checks", "request_before_sha256", "request_after_sha256", "result",
)

_RUN_ID_RE = re.compile(r"^sha256:[0-9a-f]{32}$")
_HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
_HOST_BUILD_RE = re.compile(r"^git:[0-9a-f]{40}$")
_SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


def valid_timestamp(value: Any) -> bool:
    """RFC 3339 UTC millisecond form with a real calendar date and clock time."""
    if not isinstance(value, str) or not _TIMESTAMP_RE.fullmatch(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError:
        return False
    return True


class SessionContextError(ValueError):
    """A contract violation with a finite, content-free reason code."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class SessionContext:
    """The validated immutable value; equality is exact over the canonical object."""

    session_id: str
    profile_id: str
    run_id: Optional[str]
    generation: int
    fencing_token: Optional[int]
    effective_config_hash: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "schema": SESSION_CONTEXT_SCHEMA,
            "session_id": self.session_id,
            "profile_id": self.profile_id,
            "run_id": self.run_id,
            "generation": self.generation,
            "fencing_token": self.fencing_token,
            "effective_config_hash": self.effective_config_hash,
        }


def _validate_json_value(value: Any) -> None:
    """Total B.1 value check: no floats anywhere, string keys at every depth, strict UTF-8."""
    if isinstance(value, float):
        raise SessionContextError("float_not_allowed")
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise SessionContextError("invalid_utf8") from exc
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise SessionContextError("non_string_key")
            try:
                key.encode("utf-8")
            except UnicodeEncodeError as exc:
                raise SessionContextError("invalid_utf8") from exc
            _validate_json_value(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _validate_json_value(item)


def _reject_duplicate_keys(pairs: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise SessionContextError("duplicate_key")
        out[key] = value
    return out


def load_json_strict(text: Any) -> Any:
    """Parse raw JSON, rejecting duplicate keys and every non-B.1 value. Raises."""
    if not isinstance(text, str):
        raise SessionContextError("not_json")
    try:
        value = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except SessionContextError:
        raise
    except Exception as exc:
        raise SessionContextError("not_json") from exc
    _validate_json_value(value)
    return value


def canonical_json_bytes(value: Any) -> bytes:
    """Addendum B.1 canonical bytes. Rejects floats, lone surrogates and non-UTF-8 strings."""

    _validate_json_value(value)
    try:
        text = json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
        )
        return text.encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise SessionContextError("not_canonical_json") from exc


def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def digest_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def normalize_context_id(value: Any) -> Optional[str]:
    """A session/profile id in normalized form, or ``None``. Never coerces with ``str()``."""

    if not isinstance(value, str):
        return None
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return None
    if any(unicodedata.category(ch) == "Cc" for ch in value):
        return None
    normalized = unicodedata.normalize("NFC", value)
    if normalized != normalized.strip():
        return None
    if "/" in normalized or "\\" in normalized or normalized in (".", ".."):
        return None
    try:
        encoded = normalized.encode("utf-8")
    except UnicodeEncodeError:
        return None
    if not 1 <= len(encoded) <= 256:
        return None
    return normalized


def _bounded_int(value: Any, *, minimum: int = 1) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if minimum <= value <= INT_MAX else None


def canonical_session_context(context: Any) -> Dict[str, Any]:
    """The exact seven-field object. Raises for anything that is not a valid context."""

    if isinstance(context, SessionContext):
        # A trusted-type fast path is NOT a validation bypass: revalidate the instance's mapping.
        context = context.as_dict()
    if isinstance(context, str):
        context = load_json_strict(context)
    if not isinstance(context, Mapping):
        raise SessionContextError("not_a_mapping")
    if set(context.keys()) != set(_SESSION_CONTEXT_FIELDS):
        raise SessionContextError("field_set")
    if context.get("schema") != SESSION_CONTEXT_SCHEMA:
        raise SessionContextError("schema")
    sid = normalize_context_id(context.get("session_id"))
    pid = normalize_context_id(context.get("profile_id"))
    if sid is None or pid is None:
        raise SessionContextError("id")
    run_id = context.get("run_id")
    if run_id is not None and (not isinstance(run_id, str) or not _RUN_ID_RE.fullmatch(run_id)):
        raise SessionContextError("run_id")
    generation = _bounded_int(context.get("generation"))
    fencing = context.get("fencing_token")
    if fencing is not None:
        fencing = _bounded_int(fencing)
        if fencing is None:
            raise SessionContextError("fencing_token")
    if generation is None:
        raise SessionContextError("generation")
    if run_id is None and fencing is not None:
        raise SessionContextError("fencing_without_run")
    if run_id is not None and fencing is None:
        raise SessionContextError("run_without_fencing")
    config_hash = context.get("effective_config_hash")
    if not isinstance(config_hash, str) or not _HASH_RE.fullmatch(config_hash):
        raise SessionContextError("effective_config_hash")
    return {
        "schema": SESSION_CONTEXT_SCHEMA,
        "session_id": sid,
        "profile_id": pid,
        "run_id": run_id,
        "generation": generation,
        "fencing_token": fencing,
        "effective_config_hash": config_hash,
    }


def parse_session_context(value: Any) -> Optional[SessionContext]:
    """A validated ``SessionContext``, or ``None`` for anything malformed. Never repairs."""

    try:
        canonical = canonical_session_context(value)
    except SessionContextError:
        return None
    return SessionContext(
        session_id=canonical["session_id"],
        profile_id=canonical["profile_id"],
        run_id=canonical["run_id"],
        generation=canonical["generation"],
        fencing_token=canonical["fencing_token"],
        effective_config_hash=canonical["effective_config_hash"],
    )


def session_key_for(profile_id: str, session_id: str) -> str:
    """`digest({profile_id, session_id})` over normalized ids; profile-partitioned by construction."""
    return digest({"profile_id": profile_id, "session_id": session_id})


def session_key(context: Any) -> str:
    canonical = canonical_session_context(context)
    return session_key_for(canonical["profile_id"], canonical["session_id"])


def session_context_hash(context: Any) -> str:
    return digest(canonical_session_context(context))


def validate_generation(context: Any, current_generation: Any) -> bool:
    ours = _bounded_int(current_generation)
    parsed = parse_session_context(context)
    return bool(ours is not None and parsed is not None and parsed.generation == ours)


def parse_host_capabilities(value: Any) -> Optional[Dict[str, Any]]:
    """The exact B.8 object, or ``None``. ``hook_timeout_ms`` is bounded by 2**31-1."""

    if isinstance(value, str):
        try:
            value = load_json_strict(value)
        except SessionContextError:
            return None
    if not isinstance(value, Mapping) or set(value.keys()) != set(_HOST_CAPABILITY_FIELDS):
        return None
    if value.get("schema") != HOST_CAPABILITIES_SCHEMA:
        return None
    host_build = value.get("host_build")
    if not isinstance(host_build, str) or not _HOST_BUILD_RE.fullmatch(host_build):
        return None
    version = value.get("contract_version")
    if not isinstance(version, str) or not _SEMVER_RE.fullmatch(version):
        return None
    if not valid_timestamp(value.get("resolved_at")):
        return None
    for name in ("select_context_session_id", "trace_dir_binding", "observer_lifecycle",
                 "structured_status", "experiment_lease"):
        if value.get(name) not in CAPABILITY_ENUM:
            return None
    timeout = value.get("hook_timeout_ms")
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not 0 <= timeout <= 2 ** 31 - 1:
        return None
    if value.get("hook_dispatch_mode") not in ("inline", "bounded_worker"):
        return None
    return dict(value)


def capability_core(capability_object: Any) -> Dict[str, Any]:
    parsed = parse_host_capabilities(capability_object)
    if parsed is None:
        raise SessionContextError("capability_object")
    core = dict(parsed)
    core.pop("resolved_at", None)
    return core


def capability_hash(capability_object: Any) -> str:
    return digest(capability_core(capability_object))


def parse_effective_config_values(values: Any) -> Optional[Dict[str, Any]]:
    """The 16 B.5 values, validated and returned in their canonical order."""

    if not isinstance(values, Mapping) or set(values.keys()) != set(EFFECTIVE_CONFIG_FIELDS):
        return None
    ordered: Dict[str, Any] = {}
    for name in EFFECTIVE_CONFIG_FIELDS:
        item = values.get(name)
        if name in ("session_context_schema", "host_capability_schema"):
            expected = SESSION_CONTEXT_SCHEMA if name == "session_context_schema" else HOST_CAPABILITIES_SCHEMA
            if item != expected:
                return None
        elif name == "resolver_version":
            if not isinstance(item, str) or not _SEMVER_RE.fullmatch(item):
                return None
        elif name == "host_build":
            if not isinstance(item, str) or not _HOST_BUILD_RE.fullmatch(item):
                return None
        elif name == "plugin_version":
            if not isinstance(item, str) or not _SEMVER_RE.fullmatch(item):
                return None
        elif name == "profile_id":
            if not isinstance(item, str) or normalize_context_id(item) != item:
                return None  # already-normalized NFC id; never retain an NFD/repairable form
        elif name == "engine":
            if item not in ("compressor", "ctxvm"):
                return None
        elif name == "budget_tokens":
            if isinstance(item, bool) or not isinstance(item, int) or not 1 <= item <= 2 ** 31 - 1:
                return None
        elif name == "selection_mode":
            if item not in ("fresh", "stable"):
                return None
        elif name == "shadow_selection":
            if not isinstance(item, bool):
                return None
        elif name == "stub_mode":
            if item not in ("off", "recoverable"):
                return None
        elif name == "trace_dir_id":
            if not isinstance(item, str) or not _HASH_RE.fullmatch(item):
                return None
        elif name == "hook_timeout_ms":
            if isinstance(item, bool) or not isinstance(item, int) or not 0 <= item <= 2 ** 31 - 1:
                return None
        elif name == "hook_dispatch_mode":
            if item not in ("inline", "bounded_worker"):
                return None
        elif name in ("fallback_provider_digest", "fallback_model_digest"):
            if item is not None and (not isinstance(item, str) or not _HASH_RE.fullmatch(item)):
                return None
        ordered[name] = item
    timeout = ordered["hook_timeout_ms"]
    dispatch = ordered["hook_dispatch_mode"]
    if (timeout == 0) != (dispatch == "inline"):
        return None  # contradictory timeout/dispatch pair
    return ordered


def effective_config_hash(values: Any) -> Optional[str]:
    ordered = parse_effective_config_values(values)
    if ordered is None:
        return None
    return digest([ordered[name] for name in EFFECTIVE_CONFIG_FIELDS])


def parse_effective_config_values_v2(values: Any) -> Optional[Dict[str, Any]]:
    """The 19 B.5 v2 values, validated and returned in their canonical order."""
    if not isinstance(values, Mapping) or set(values.keys()) != set(EFFECTIVE_CONFIG_FIELDS_V2):
        return None
    ordered: Dict[str, Any] = {}
    for name in EFFECTIVE_CONFIG_FIELDS_V2:
        item = values.get(name)
        if name == "session_context_schema":
            if item != SESSION_CONTEXT_SCHEMA:
                return None
        elif name == "host_capability_schema":
            if item != HOST_CAPABILITIES_SCHEMA:
                return None
        elif name == "host_capability_snapshot_schema":
            if item != HOST_CAPABILITY_SNAPSHOT_SCHEMA:
                return None
        elif name in ("snapshot_digest", "trace_dir_id"):
            if not isinstance(item, str) or not _HASH_RE.fullmatch(item):
                return None
        elif name == "source":
            if item not in ("snapshot", "placeholder"):
                return None
        elif name == "resolver_version":
            if not isinstance(item, str) or not _SEMVER_RE.fullmatch(item):
                return None
        elif name == "host_build":
            if not isinstance(item, str) or not _HOST_BUILD_RE.fullmatch(item):
                return None
        elif name == "plugin_version":
            if not isinstance(item, str) or not _SEMVER_RE.fullmatch(item):
                return None
        elif name == "profile_id":
            if not isinstance(item, str) or normalize_context_id(item) != item:
                return None
        elif name == "engine":
            if item not in ("compressor", "ctxvm"):
                return None
        elif name == "budget_tokens":
            if isinstance(item, bool) or not isinstance(item, int) or not 1 <= item <= 2 ** 31 - 1:
                return None
        elif name == "selection_mode":
            if item not in ("fresh", "stable"):
                return None
        elif name == "shadow_selection":
            if not isinstance(item, bool):
                return None
        elif name == "stub_mode":
            if item not in ("off", "recoverable"):
                return None
        elif name == "hook_timeout_ms":
            if isinstance(item, bool) or not isinstance(item, int) or not 0 <= item <= 2 ** 31 - 1:
                return None
        elif name == "hook_dispatch_mode":
            if item not in ("inline", "bounded_worker"):
                return None
        elif name in ("fallback_provider_digest", "fallback_model_digest"):
            if item is not None and (not isinstance(item, str) or not _HASH_RE.fullmatch(item)):
                return None
        ordered[name] = item
    if (ordered["hook_timeout_ms"] == 0) != (ordered["hook_dispatch_mode"] == "inline"):
        return None
    return ordered


def effective_config_hash_v2(values: Any) -> Optional[str]:
    ordered = parse_effective_config_values_v2(values)
    if ordered is None:
        return None
    return digest([ordered[name] for name in EFFECTIVE_CONFIG_FIELDS_V2])


def _probe_checks(checks: Any) -> Optional[List[Dict[str, str]]]:
    if not isinstance(checks, Sequence) or isinstance(checks, (str, bytes)):
        return None
    entries: List[Dict[str, str]] = []
    for entry in checks:
        if not isinstance(entry, Mapping) or set(entry.keys()) != {"id", "status"}:
            return None
        check_id = entry.get("id")
        status = entry.get("status")
        if not isinstance(check_id, str) or status not in ("pass", "fail"):
            return None
        entries.append({"id": check_id, "status": status})
    ids = [entry["id"] for entry in entries]
    if len(ids) != len(set(ids)) or set(ids) != set(PROBE_CHECK_IDS):
        return None
    if ids != sorted(ids):
        return None  # exact lexicographic order is part of the emitted artifact
    return entries


def build_capability_probe(
    capability_object: Any, checks: Any, request_before: bytes, request_after: bytes,
    tested_at: str,
) -> Dict[str, Any]:
    """Build `ctxvm-host-capability-probe/v1`. ``capability_object`` is an input, not a field."""

    parsed_capability = parse_host_capabilities(capability_object)
    if parsed_capability is None:
        raise SessionContextError("capability_object")
    # The BUILDER may canonicalize its input; the parser below never does.
    try:
        ordered_checks = _probe_checks(sorted(checks, key=lambda entry: entry.get("id", "")))
    except (TypeError, AttributeError):
        ordered_checks = None
    if ordered_checks is None:
        raise SessionContextError("checks")
    if not isinstance(request_before, (bytes, bytearray)) or not isinstance(request_after, (bytes, bytearray)):
        raise SessionContextError("request_bytes")
    if not valid_timestamp(tested_at):
        raise SessionContextError("tested_at")
    before = digest_bytes(bytes(request_before))
    after = digest_bytes(bytes(request_after))
    probe: Dict[str, Any] = {
        "schema": CAPABILITY_PROBE_SCHEMA,
        "host_build": parsed_capability["host_build"],
        "contract_version": parsed_capability["contract_version"],
        "tested_at": tested_at,
        "capability_hash": capability_hash(parsed_capability),
        "checks": ordered_checks,
        "request_before_sha256": before,
        "request_after_sha256": after,
        "result": "pass" if before == after and all(c["status"] == "pass" for c in ordered_checks) else "fail",
    }
    core = dict(probe)
    core.pop("tested_at", None)
    probe["probe_id"] = digest(core)
    return {name: probe[name] for name in _PROBE_FIELDS}


def parse_capability_probe(value: Any, capability_object: Any = None) -> Optional[Dict[str, Any]]:
    """Validate an emitted probe against the trusted capability object.

    ``capability_object`` is required: without it the ``capability_hash`` cannot be recomputed, and
    a forged hash with a self-consistent ``probe_id`` would pass. Never repairs.
    """

    trusted = parse_host_capabilities(capability_object)
    if trusted is None:
        return None
    if isinstance(value, str):
        try:
            value = load_json_strict(value)
        except SessionContextError:
            return None
    if not isinstance(value, Mapping) or set(value.keys()) != set(_PROBE_FIELDS):
        return None
    probe = dict(value)
    if probe.get("schema") != CAPABILITY_PROBE_SCHEMA:
        return None
    if not isinstance(probe.get("host_build"), str) or not _HOST_BUILD_RE.fullmatch(probe["host_build"]):
        return None
    if not isinstance(probe.get("contract_version"), str) or not _SEMVER_RE.fullmatch(probe["contract_version"]):
        return None
    if not valid_timestamp(probe.get("tested_at")):
        return None
    if not isinstance(probe.get("capability_hash"), str) or not _HASH_RE.fullmatch(probe["capability_hash"]):
        return None
    if probe["capability_hash"] != capability_hash(trusted):
        return None
    if probe["host_build"] != trusted["host_build"] or probe["contract_version"] != trusted["contract_version"]:
        return None
    for name in ("request_before_sha256", "request_after_sha256"):
        if not isinstance(probe.get(name), str) or not _HASH_RE.fullmatch(probe[name]):
            return None
    checks = _probe_checks(probe.get("checks"))
    if checks is None:
        return None
    expected_result = "pass" if (
        probe["request_before_sha256"] == probe["request_after_sha256"]
        and all(c["status"] == "pass" for c in checks)
    ) else "fail"
    if probe.get("result") != expected_result:
        return None
    core = dict(probe)
    core.pop("probe_id", None)
    core.pop("tested_at", None)
    if probe.get("probe_id") != digest(core):
        return None
    probe["checks"] = checks
    return probe
