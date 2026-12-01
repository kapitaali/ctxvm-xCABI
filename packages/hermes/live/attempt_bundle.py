"""Step 1 AttemptBundle freeze, verifier, receipt verification, and admission.

Pure plugin/tool module. No live-path wiring, receipt minting, lease authority, or public export lives
here. Mandatory checks that need an external oracle (trace schema, replay, coverage, shadow schema,
session purity where host-attested) are injected; absent or failing oracles fail closed.
"""

from __future__ import annotations

import errno
import fcntl
import hashlib
import json
import os
import re
import secrets
import shutil
import threading
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

try:  # package import first: share registries with the adapter
    from live import canonical_store as _cs
    from live import experiment_lease as _lease
    from live import host_capability as _host_capability
    from live import intent_contract as _intent_contract
    from live import session_context as _sc
    from live.shadow_schema import SCHEMA as SHADOW_SCHEMA, validate_record as validate_shadow
except ImportError:  # flat fallback
    import canonical_store as _cs  # type: ignore[no-redef]
    import experiment_lease as _lease  # type: ignore[no-redef]
    import host_capability as _host_capability  # type: ignore[no-redef]
    import intent_contract as _intent_contract  # type: ignore[no-redef]
    import session_context as _sc  # type: ignore[no-redef]
    from shadow_schema import SCHEMA as SHADOW_SCHEMA  # type: ignore[no-redef]
    from shadow_schema import validate_record as validate_shadow  # type: ignore[no-redef]

__all__ = [
    "BUNDLE_SCHEMA", "RECEIPT_SCHEMA", "INTENT_SCHEMA", "MANIFEST_SCHEMA", "ADMISSION_SCHEMA",
    "VERIFICATION_SCHEMA", "RECEIPT_VERIFICATION_SCHEMA", "REVISED",
    "VERIFIER_VERSION", "CONTRACT_VERSION", "CHECK_IDS", "FREEZE_MEMBERS",
    "BundleError", "validate_intent", "publish_intent", "freeze_bundle",
    "verify_bundle_internal", "verify_bundle_record_set", "verify_bundle",
    "verify_receipt", "read_receipt", "verify_receipt_timing",
    "reconcile_run", "record_admission", "quarantine_temp", "recover_store",
]

BUNDLE_SCHEMA = "ctxvm-attempt-bundle/v1"
RECEIPT_SCHEMA = "ctxvm-attempt-receipt/v1"
INTENT_SCHEMA = "ctxvm-attempt-intent/v1"
MANIFEST_SCHEMA = BUNDLE_SCHEMA
ADMISSION_SCHEMA = "ctxvm-attempt-admission/v1"
VERIFICATION_SCHEMA = "ctxvm-bundle-verification/v1"
RECEIPT_VERIFICATION_SCHEMA = "ctxvm-receipt-verification/v1"
RECONCILIATION_SCHEMA = "ctxvm-run-reconciliation/v1"
QUARANTINE_RESULT_SCHEMA = "ctxvm-quarantine-result/v1"
RECOVERY_RESULT_SCHEMA = "ctxvm-recovery-result/v1"
VERIFIER_VERSION = "1.0.0"
CONTRACT_VERSION = BUNDLE_SCHEMA
REVISED = "2026-11-30"

_DIGEST64 = re.compile(r"^sha256:[0-9a-f]{64}$")
_DIGEST32 = re.compile(r"^sha256:[0-9a-f]{32}$")
_SEMVER = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_NONCE = re.compile(r"^[0-9a-f]{16}$")
_GIT_BUILD = re.compile(r"^git:[0-9a-f]{40}$")
_SHAPES = _intent_contract.INTENT_SHAPES
_OUTCOMES = {"not_invoked", "unbound", "rejected", "written"}
_REJECTIONS = {
    "host_capability_missing", "host_capability_placeholder", "host_capability_schema",
    "writer_lock_busy", "invalid_session_context", "stale_generation", "lease_missing",
    "lease_stale", "page_key_missing", "page_id_collision", "shadow_schema", "bundle_freeze",
    "preflight", "auth_model", "model_provider", "route_mismatch", "io_error", "interrupted",
}
_FAILED_GATES = {
    "trace_schema", "replay", "coverage", "shadow_schema", "session_purity", "route",
    "fallback", "config", "lease", "fixture", "writer", "bundle_freeze", "attempt_interrupted",
}
_QUARANTINE_REASONS = {"operator_resolved", "invalid_temp", "orphan_temp", "conflict_temp"}
_CHECK_IDS = (
    "attempt_intent", "bundle_digest", "bundle_link", "canonical_records", "config", "coverage",
    "fallback", "fixture", "lease", "manifest_schema", "member_digests", "prompt", "receipt",
    "receipt_store", "replay", "required_members", "route", "session_context", "session_purity",
    "shadow_schema", "trace_schema",
)
CHECK_IDS = list(_CHECK_IDS)
FREEZE_MEMBERS = (
    "trace.jsonl", "coverage.json", "shadow-delta.jsonl", "route-proof.json",
    "effective-config.json", "receipt.json", "session-context.json",
)
_COUNT_KEYS = (
    "plan_attempts", "records_written", "unbound", "rejected", "selections", "dropped_records",
    "dropped_pages", "page_opportunities", "later_tool_recall_opportunities",
    "later_identifier_scan_opportunities", "never_observed_opportunities", "ambiguous_opportunities",
)
_TIMING_KEYS = ("preflight_ms", "attempt_ms", "freeze_ms", "total_ms")
_ERROR_CODES = {
    "host_capability_missing", "host_capability_placeholder", "host_capability_schema",
    "usage", "io_error", "unsupported_version", "incomplete_staging", "manifest_schema",
    "manifest_digest", "member_missing", "member_digest", "trace_schema", "replay_divergence",
    "coverage_mismatch", "shadow_schema", "session_purity", "session_context_schema",
    "session_context_hash", "canonical_record_schema", "canonical_record_mismatch", "route_mismatch",
    "fallback_active", "config_hash", "lease_missing", "lease_stale", "receipt_mismatch",
    "fixture_schema", "fixture_path", "fixture_digest", "prompt_hash", "receipt_schema",
    "receipt_digest", "receipt_conflict", "receipt_outcome", "attempt_id", "intent_schema",
    "intent_missing", "intent_mismatch", "attempt_conflict", "bundle_link_schema",
    "bundle_link_missing", "bundle_link_mismatch", "bundle_conflict", "receipt_missing",
    "reconciliation_mismatch", "live_attempt", "unresolved_temp", "quarantine_path",
    "quarantine_pending", "quarantine_conflict", "quarantine_io",
    "owner_proof_invalid", "owner_proof_missing", "owner_alive", "lease_active",
    "lease_mismatch", "lease_terminal",
    "public_source_mismatch", "public_projection_mismatch", "public_schema",
    "public_forbidden_field", "public_digest",
}
_WARNING_CODES = {"mirror_failed", "optional_stdout_missing", "optional_stderr_missing",
                  "timing_skew", "legacy_projection"}
_LOCK = threading.RLock()


class BundleError(ValueError):
    """Finite reason-coded validation/IO failure."""

    def __init__(self, reason: str) -> None:
        code = reason if reason in _ERROR_CODES else "io_error"
        super().__init__(code)
        self.reason = code


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_sc.canonical_json_bytes(value)).hexdigest()


def _stored(value: Any) -> bytes:
    return _sc.canonical_json_bytes(value) + b"\n"


def _hex(value: str) -> str:
    return value.split(":", 1)[1]


def _finite_message(check_id: str, code: str) -> str:
    return f"check_failed:{check_id}:{code}"[:512]


def _error(code: str, path: Optional[str] = None, check_id: str = "usage") -> Dict[str, Any]:
    if code not in _ERROR_CODES:
        code = "io_error"
    path_value = path if path is None or (isinstance(path, str) and _safe_relative_path(path)) else None
    return {"code": code, "path": path_value, "message": _finite_message(check_id, code)}


def _warning(code: str, path: Optional[str] = None, message: str = "warning") -> Dict[str, Any]:
    if code not in _WARNING_CODES:
        code = "timing_skew"
    path_value = path if path is None or (isinstance(path, str) and _safe_relative_path(path)) else None
    msg = "".join(ch for ch in str(message) if ord(ch) >= 32)[:512]
    return {"code": code, "path": path_value, "message": msg or "warning"}


def _check(check_id: str, ok: bool, code: str = "io_error", mandatory: bool = True,
           skipped: bool = False) -> Dict[str, Any]:
    status = "skip" if skipped else ("pass" if ok else "fail")
    if status == "skip" and mandatory:
        status = "fail"
    error_code = None if status == "pass" else code
    return {"id": check_id, "status": status, "mandatory": bool(mandatory), "error_code": error_code}


def _sort_entries(entries: Sequence[Dict[str, Any]]) -> list:
    dedup: Dict[tuple, Dict[str, Any]] = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        key = (item.get("code"), item.get("path"), item.get("message"))
        dedup[key] = {
            "code": item.get("code"),
            "path": item.get("path"),
            "message": item.get("message"),
        }
    return sorted(
        dedup.values(),
        key=lambda item: (
            str(item.get("code", "")),
            (0, b"") if item.get("path") is None else (1, str(item.get("path")).encode("utf-8")),
            str(item.get("message", "")).encode("utf-8"),
        ),
    )


def _safe_relative_path(value: Any) -> bool:
    if not isinstance(value, str) or not value or value.endswith("/"):
        return False
    if "\\" in value or "\x00" in value or any(ord(ch) < 32 for ch in value):
        return False
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    if value != unicodedata.normalize("NFC", value):
        return False
    return True


def _validate_int(value: Any, *, minimum: int = 0, maximum: Optional[int] = None) -> bool:
    return (isinstance(value, int) and not isinstance(value, bool)
            and value >= minimum and (maximum is None or value <= maximum))


def _validate_timestamp(value: Any) -> bool:
    return isinstance(value, str) and bool(_TIMESTAMP.fullmatch(value))


def _reject_duplicate_keys(reason: str):
    def hook(pairs: list) -> Dict[str, Any]:
        obj: Dict[str, Any] = {}
        for key, value in pairs:
            if key in obj:
                raise BundleError(reason)
            obj[key] = value
        return obj
    return hook


def _read_json(path: Path, *, reason: str = "io_error") -> Dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
        value = json.loads(text, object_pairs_hook=_reject_duplicate_keys(reason))
    except BundleError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BundleError(reason) from exc
    if not isinstance(value, dict):
        raise BundleError(reason)
    return value


def _sha256_file(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        raise BundleError("io_error") from exc


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(str(path), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def validate_receipt(value: Any) -> Dict[str, Any]:
    """Validate the exact B.3 receipt shape; never repairs."""
    if not isinstance(value, dict):
        raise BundleError("receipt_schema")
    top = {"schema", "receipt_id", "attempt_id", "run_id", "attempt", "shape", "outcome",
           "rejection_reason", "started_at", "ended_at", "rc", "auth_model_failure",
           "model_provider_failure", "failed_gates", "counts", "timings"}
    if set(value) != top or value.get("schema") != RECEIPT_SCHEMA:
        raise BundleError("receipt_schema")
    for field in ("receipt_id", "attempt_id"):
        if not isinstance(value.get(field), str) or not _DIGEST64.fullmatch(value[field]):
            raise BundleError("receipt_schema")
    run_id = value.get("run_id")
    if run_id is not None and (not isinstance(run_id, str) or not _DIGEST32.fullmatch(run_id)):
        raise BundleError("receipt_schema")
    if not _validate_int(value.get("attempt"), minimum=1, maximum=2 ** 31 - 1):
        raise BundleError("receipt_schema")
    if value.get("shape") not in _SHAPES or value.get("outcome") not in _OUTCOMES:
        raise BundleError("receipt_outcome")
    rejection = value.get("rejection_reason")
    if rejection is not None and rejection not in _REJECTIONS:
        raise BundleError("receipt_outcome")
    if (value["outcome"] in ("not_invoked", "unbound") and rejection is not None) or \
            (value["outcome"] == "rejected" and rejection is None) or \
            (value["outcome"] == "written" and rejection is not None):
        raise BundleError("receipt_outcome")
    for field in ("started_at", "ended_at"):
        if not _validate_timestamp(value.get(field)):
            raise BundleError("receipt_schema")
    if not _validate_int(value.get("rc"), minimum=0, maximum=255):
        raise BundleError("receipt_schema")
    for field in ("auth_model_failure", "model_provider_failure"):
        if not isinstance(value.get(field), bool):
            raise BundleError("receipt_schema")
    gates = value.get("failed_gates")
    if (not isinstance(gates, list) or gates != sorted(set(gates))
            or any(gate not in _FAILED_GATES for gate in gates)):
        raise BundleError("receipt_schema")
    counts = value.get("counts")
    if not isinstance(counts, dict) or set(counts) != set(_COUNT_KEYS) or \
            any(not _validate_int(counts[key]) for key in _COUNT_KEYS):
        raise BundleError("receipt_schema")
    timings = value.get("timings")
    if not isinstance(timings, dict) or set(timings) != set(_TIMING_KEYS) or \
            any(not _validate_int(timings[key]) for key in _TIMING_KEYS):
        raise BundleError("receipt_schema")
    if not verify_receipt_timing(value):
        raise BundleError("receipt_schema")
    verify_outcome_invariants(value)
    core = {key: item for key, item in value.items() if key != "receipt_id"}
    if value["receipt_id"] != _digest(core):
        raise BundleError("receipt_digest")
    return dict(value)


def validate_intent(value: Any) -> Dict[str, Any]:
    """Validate the exact ctxvm-attempt-intent/v1 shape; never repairs."""
    try:
        return _intent_contract.validate_intent(value)
    except _intent_contract.IntentSchemaError:
        raise BundleError("intent_schema") from None


def publish_intent(store_root: Any, intent: Any) -> str:
    """Create-if-absent durable attempt intent publication. Returns created|already_started|conflict|busy."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("io_error")
    value = validate_intent(intent)
    base = root / "ctxvm-shadow"
    attempts = base / "attempts"
    attempts.mkdir(mode=0o700, parents=True, exist_ok=True)
    _fsync_dir(base) if base.is_dir() else None
    publish_lock = attempts / ".publish.lock"
    fd = os.open(str(publish_lock), os.O_CREAT | os.O_RDWR, 0o600)
    os.fchmod(fd, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return "busy"
        attempt_hex = _hex(value["attempt_id"])
        final = attempts / f"{attempt_hex}.json"
        nonce = secrets.token_hex(8)
        temp = attempts / f".attempt-{attempt_hex}-{nonce}.tmp"
        payload = _stored(value)
        tfd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.fchmod(tfd, 0o600)
            os.write(tfd, payload)
            os.fsync(tfd)
        finally:
            os.close(tfd)
        try:
            os.link(str(temp), str(final))
            temp.unlink(missing_ok=True)
            _fsync_dir(attempts)
            return "created"
        except FileExistsError:
            temp.unlink(missing_ok=True)
            try:
                existing = _read_json(final, reason="intent_schema")
            except BundleError:
                return "conflict"
            if existing == value:
                return "already_started"
            return "conflict"
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def verify_receipt_timing(receipt: Any) -> bool:
    """Pure timing law: started<=ended and total=sum of stages."""
    try:
        started, ended = receipt["started_at"], receipt["ended_at"]
        if not (_validate_timestamp(started) and _validate_timestamp(ended)) or started > ended:
            return False
        timings = receipt["timings"]
        return timings["total_ms"] == timings["preflight_ms"] + timings["attempt_ms"] + timings["freeze_ms"]
    except Exception:
        return False


def verify_outcome_invariants(receipt: Mapping[str, Any]) -> bool:
    """Pure B.3 outcome/count invariants."""
    counts, timings = receipt["counts"], receipt["timings"]
    outcome = receipt["outcome"]
    opportunity = ("page_opportunities", "later_tool_recall_opportunities",
                   "later_identifier_scan_opportunities", "never_observed_opportunities",
                   "ambiguous_opportunities")
    base_zero = {"plan_attempts", "records_written", "unbound", "rejected", "selections",
                 "dropped_records", "dropped_pages"}
    if outcome == "not_invoked":
        ok = (all(counts[key] == 0 for key in base_zero)
              and all(counts[key] == 0 for key in opportunity)
              and timings["freeze_ms"] == 0)
    elif outcome == "unbound":
        ok = (counts["plan_attempts"] >= 1 and counts["records_written"] == 0
              and counts["unbound"] >= 1 and counts["rejected"] == 0
              and all(counts[key] == 0 for key in ("selections", "dropped_records", "dropped_pages"))
              and all(counts[key] == 0 for key in opportunity)
              and timings["freeze_ms"] == 0)
    elif outcome == "rejected":
        ok = (bool(receipt["rejection_reason"])
              and bool(counts["rejected"] >= 1 or receipt["failed_gates"]
                       or receipt["auth_model_failure"] or receipt["model_provider_failure"]))
    else:
        ok = (counts["records_written"] >= 1 and counts["unbound"] == 0
              and receipt["rejection_reason"] is None)
    if not ok:
        raise BundleError("receipt_outcome")
    return True


def _manifest_core_fields() -> Sequence[str]:
    return ("schema", "created_at", "attempt_id", "receipt_id", "session_context_hash",
            "experiment", "verifier_version", "lease_id", "generation", "members")


def _manifest_core_fields_value(value: Mapping[str, Any]) -> Dict[str, Any]:
    return {key: value[key] for key in _manifest_core_fields()}


def _validate_manifest_core(value: Mapping[str, Any]) -> None:
    if value.get("schema") != MANIFEST_SCHEMA:
        raise BundleError("manifest_schema")
    if not _validate_timestamp(value.get("created_at")):
        raise BundleError("manifest_schema")
    for field in ("attempt_id", "receipt_id", "session_context_hash"):
        if not isinstance(value.get(field), str) or not _DIGEST64.fullmatch(value[field]):
            raise BundleError("manifest_schema")
    if not isinstance(value.get("experiment"), bool):
        raise BundleError("manifest_schema")
    ver = value.get("verifier_version")
    if not isinstance(ver, str) or not _SEMVER.fullmatch(ver):
        raise BundleError("manifest_schema")
    if ver != VERIFIER_VERSION:
        raise BundleError("unsupported_version")
    lease_id = value.get("lease_id")
    if lease_id is not None and (not isinstance(lease_id, str) or not _DIGEST32.fullmatch(lease_id)):
        raise BundleError("manifest_schema")
    if bool(value["experiment"]) != (lease_id is not None):
        raise BundleError("manifest_schema")
    if not _validate_int(value.get("generation"), minimum=1, maximum=2 ** 63 - 1):
        raise BundleError("manifest_schema")
    members = value.get("members")
    if not isinstance(members, list):
        raise BundleError("manifest_schema")
    paths = []
    for member in members:
        if not isinstance(member, dict) or set(member) != {"path", "bytes", "sha256", "required", "visibility"}:
            raise BundleError("manifest_schema")
        name = member.get("path")
        if not _safe_relative_path(name):
            raise BundleError("manifest_schema")
        paths.append(name)
        if not _validate_int(member["bytes"]) or not isinstance(member["sha256"], str) or \
                not _HEX64.fullmatch(member["sha256"]):
            raise BundleError("manifest_schema")
        if not isinstance(member["required"], bool):
            raise BundleError("manifest_schema")
        if member["visibility"] != "private":
            raise BundleError("manifest_schema")
    if len(paths) != len(set(paths)) or paths != sorted(paths):
        raise BundleError("manifest_schema")


def validate_manifest(value: Any) -> Dict[str, Any]:
    """Validate manifest.json including recomputed bundle_id."""
    if not isinstance(value, dict):
        raise BundleError("manifest_schema")
    top = set(_manifest_core_fields()) | {"bundle_id"}
    if set(value) != top:
        raise BundleError("manifest_schema")
    if not isinstance(value.get("bundle_id"), str) or not _DIGEST64.fullmatch(value["bundle_id"]):
        raise BundleError("manifest_digest")
    _validate_manifest_core(value)
    if value["bundle_id"] != _digest(_manifest_core_fields_value(value)):
        raise BundleError("manifest_digest")
    return dict(value)


def validate_route_proof(value: Any) -> Dict[str, Any]:
    top = {"schema", "session_context_hash", "requested_model", "observed_model",
           "requested_provider", "observed_provider", "source", "exact_match", "fallback_active",
           "host_build", "plugin_version", "lease_proof"}
    if not isinstance(value, dict) or set(value) != top or value.get("schema") != "ctxvm-route-proof/v1":
        raise BundleError("route_mismatch")
    if not isinstance(value.get("session_context_hash"), str) or not _DIGEST64.fullmatch(value["session_context_hash"]):
        raise BundleError("route_mismatch")
    for field in ("requested_model", "observed_model", "requested_provider", "observed_provider"):
        if not isinstance(value.get(field), str) or not value[field]:
            raise BundleError("route_mismatch")
    if value.get("source") not in {"session_store", "gateway_status", "request_hook", "runner_receipt"}:
        raise BundleError("route_mismatch")
    if not isinstance(value.get("exact_match"), bool) or not isinstance(value.get("fallback_active"), bool):
        raise BundleError("route_mismatch")
    if not isinstance(value.get("host_build"), str) or not _GIT_BUILD.fullmatch(value["host_build"]):
        raise BundleError("route_mismatch")
    if not isinstance(value.get("plugin_version"), str) or not _SEMVER.fullmatch(value["plugin_version"]):
        raise BundleError("route_mismatch")
    proof = value.get("lease_proof")
    if proof is not None:
        proof_top = {"run_id", "owner_instance_id", "fencing_token", "verified_at", "host_build",
                     "status_at_verification"}
        if not isinstance(proof, dict) or set(proof) != proof_top:
            raise BundleError("lease_missing")
        if not isinstance(proof.get("run_id"), str) or not _DIGEST32.fullmatch(proof["run_id"]):
            raise BundleError("lease_missing")
        if not isinstance(proof.get("owner_instance_id"), str) or not _DIGEST32.fullmatch(proof["owner_instance_id"]):
            raise BundleError("lease_missing")
        if not _validate_int(proof.get("fencing_token"), minimum=1, maximum=2 ** 63 - 1):
            raise BundleError("lease_stale")
        if not _validate_timestamp(proof.get("verified_at")) or proof.get("status_at_verification") != "active":
            raise BundleError("lease_stale")
        if not isinstance(proof.get("host_build"), str) or not _GIT_BUILD.fullmatch(proof["host_build"]):
            raise BundleError("lease_stale")
    return dict(value)


def validate_effective_config(value: Any) -> Dict[str, Any]:
    top = {"schema", "session_context_hash", "values", "ordered_values", "effective_config_hash"}
    if not isinstance(value, dict) or set(value) != top:
        raise BundleError("config_hash")
    if not isinstance(value.get("session_context_hash"), str) or not _DIGEST64.fullmatch(value["session_context_hash"]):
        raise BundleError("config_hash")
    values, ordered = value.get("values"), value.get("ordered_values")
    if not isinstance(values, dict) or not isinstance(ordered, list):
        raise BundleError("config_hash")
    if value.get("schema") == "ctxvm-effective-config/v1":
        if len(ordered) != 16:
            raise BundleError("config_hash")
        expected_order = [
            "session_context_schema", "host_capability_schema", "resolver_version", "host_build",
            "plugin_version", "profile_id", "engine", "budget_tokens", "selection_mode",
            "shadow_selection", "stub_mode", "trace_dir_id", "hook_timeout_ms",
            "hook_dispatch_mode", "fallback_provider_digest", "fallback_model_digest",
        ]
    elif value.get("schema") == "ctxvm-effective-config/v2":
        if len(ordered) != 19:
            raise BundleError("config_hash")
        expected_order = [
            "session_context_schema", "host_capability_schema",
            "host_capability_snapshot_schema", "snapshot_digest", "source",
            "resolver_version", "host_build", "plugin_version", "profile_id", "engine",
            "budget_tokens", "selection_mode", "shadow_selection", "stub_mode", "trace_dir_id",
            "hook_timeout_ms", "hook_dispatch_mode", "fallback_provider_digest",
            "fallback_model_digest",
        ]
        if values.get("host_capability_snapshot_schema") != "ctxvm-host-capability-snapshot/v1":
            raise BundleError("host_capability_schema")
        if values.get("source") not in ("snapshot", "placeholder"):
            raise BundleError("host_capability_schema")
        if not isinstance(values.get("snapshot_digest"), str) or not _DIGEST64.fullmatch(values["snapshot_digest"]):
            raise BundleError("host_capability_schema")
    else:
        raise BundleError("config_hash")
    if set(values) != set(expected_order):
        raise BundleError("config_hash")
    if ordered != [values[name] for name in expected_order]:
        raise BundleError("config_hash")
    if value.get("effective_config_hash") != _digest(ordered):
        raise BundleError("config_hash")
    return dict(value)


def validate_fixture_manifest(value: Any) -> Dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {"schema", "shape", "prompt_sha256", "files"} or \
            value.get("schema") != "ctxvm-fixture-manifest/v1":
        raise BundleError("fixture_schema")
    if value.get("shape") not in _SHAPES or not isinstance(value.get("prompt_sha256"), str) or \
            not _DIGEST64.fullmatch(value["prompt_sha256"]):
        raise BundleError("fixture_schema")
    files = value.get("files")
    if not isinstance(files, list) or not files:
        raise BundleError("fixture_schema")
    seen = set()
    for item in files:
        if not isinstance(item, dict) or set(item) != {"path", "sha256", "bytes"}:
            raise BundleError("fixture_schema")
        if not _safe_relative_path(item["path"]) or item["path"] in seen:
            raise BundleError("fixture_path")
        seen.add(item["path"])
        if not isinstance(item["sha256"], str) or not _HEX64.fullmatch(item["sha256"]) or \
                not _validate_int(item["bytes"]):
            raise BundleError("fixture_digest")
    if [item["path"] for item in files] != sorted(seen):
        raise BundleError("fixture_schema")
    return dict(value)


def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _record_map(bundle: Path) -> Dict[str, str]:
    records: Dict[str, str] = {}
    directory = bundle / "records"
    if not directory.is_dir():
        return records
    for path in sorted(directory.glob("*.json")):
        try:
            envelope = _read_json(path, reason="canonical_record_schema")
            raw = path.read_bytes()
            if raw != _cs.canonical_record_bytes(envelope):
                raise BundleError("canonical_record_mismatch")
            rid = envelope["record_id"]
            records[rid] = hashlib.sha256(raw).hexdigest()
        except (_cs.CanonicalRecordError, _sc.SessionContextError) as exc:
            raise BundleError("canonical_record_schema") from exc
    return records


def _store_record_map(store_root: Path, attempt_id: str) -> Dict[str, str]:
    stored: Dict[str, str] = {}
    sessions = store_root / "ctxvm-shadow" / "sessions"
    if not sessions.is_dir():
        return stored
    for path in sorted(sessions.rglob("*.json")):
        if path.parent.name != "records" or not _HEX64.fullmatch(path.stem):
            continue
        try:
            envelope = _read_json(path, reason="canonical_record_schema")
            raw = path.read_bytes()
            expected = _cs.canonical_record_bytes(envelope)
        except (_cs.CanonicalRecordError, _sc.SessionContextError) as exc:
            raise BundleError("canonical_record_schema") from exc
        if envelope.get("attempt_id") != attempt_id:
            continue
        if raw != expected:
            raise BundleError("canonical_record_mismatch")
        rid = envelope["record_id"]
        if rid != "sha256:" + path.stem:
            raise BundleError("canonical_record_mismatch")
        stored[rid] = hashlib.sha256(raw).hexdigest()
    return stored


def verify_bundle_record_set(bundle_path: Any, store_root: Any) -> Dict[str, Any]:
    """Pure bundled-record vs canonical-store comparison for the bundle's attempt (no link/receipt required)."""
    bundle, root = Path(bundle_path), Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    manifest = validate_manifest(_read_json(bundle / "manifest.json", reason="manifest_schema"))
    attempt_id = manifest["attempt_id"]
    bundled = _record_map(bundle)
    stored = _store_record_map(root, attempt_id)
    if bundled != stored:
        raise BundleError("canonical_record_mismatch")
    return {"schema": "ctxvm-record-set-verification/v1", "attempt_id": attempt_id,
            "records": dict(sorted(bundled.items()))}


def _verification_result(bundle_id: Optional[str], checks: Sequence[Dict[str, Any]],
                         errors: Sequence[Dict[str, Any]], warnings: Sequence[Dict[str, Any]],
                         *, incomplete: bool = False) -> Dict[str, Any]:
    by_id: Dict[str, Dict[str, Any]] = {}
    for item in checks:
        if isinstance(item, dict) and item.get("id") in _CHECK_IDS:
            by_id[item["id"]] = dict(item)
    ordered = [by_id[cid] for cid in sorted(by_id)]
    mandatory_bad = [item for item in ordered
                     if item.get("mandatory") and item.get("status") in ("fail", "skip")]
    has_errors = bool(errors)
    if has_errors or (mandatory_bad and not incomplete):
        status = "fail"
    elif incomplete:
        status = "incomplete"
    elif mandatory_bad:
        status = "fail"
    else:
        status = "pass"
    return {
        "schema": VERIFICATION_SCHEMA,
        "verifier_version": VERIFIER_VERSION,
        "contract_version": CONTRACT_VERSION,
        "bundle_id": bundle_id,
        "status": status,
        "admissible": status == "pass",
        "checked_at": _now(),
        "checks": ordered,
        "errors": _sort_entries(errors),
        "warnings": _sort_entries(warnings),
        "recovery_required": status == "incomplete",
    }


Checker = Callable[[Path, Mapping[str, bytes]], bool]


def _bundle_read_json(bundle: Path, name: str, reason: str) -> Dict[str, Any]:
    return _read_json(bundle / name, reason=reason)


def verify_bundle_internal(path: Any, *, checkers: Optional[Mapping[str, Checker]] = None) -> Dict[str, Any]:
    """Validate only the immutable bundle; no external store state is read."""
    bundle = Path(path)
    checkers = dict(checkers or {})
    checks: list = []
    errors: list = []
    warnings: list = []
    manifest: Optional[Dict[str, Any]] = None
    members: Dict[str, bytes] = {}
    records: Dict[str, str] = {}
    context = None

    try:
        manifest = validate_manifest(_read_json(bundle / "manifest.json", reason="manifest_schema"))
        checks.append(_check("manifest_schema", True))
        checks.append(_check("bundle_digest", True))
    except BundleError as exc:
        code = exc.reason
        checks.append(_check("manifest_schema", False, code))
        checks.append(_check("bundle_digest", False, code if code in {"manifest_digest", "unsupported_version"} else "manifest_digest"))
        errors.append(_error(code, "manifest.json", "manifest_schema"))
        # Ensure mandatory check ids exist for a well-formed failure result.
        for cid in _CHECK_IDS:
            if not any(c.get("id") == cid for c in checks):
                checks.append(_check(cid, False, code, mandatory=(cid not in {"fixture", "prompt"}),
                                     skipped=True))
        return _verification_result(None, checks, errors, warnings)

    missing = [item["path"] for item in manifest["members"] if not (bundle / item["path"]).is_file()]
    if missing:
        checks.append(_check("required_members", False, "member_missing"))
        for name in missing:
            errors.append(_error("member_missing", name, "required_members"))
    else:
        checks.append(_check("required_members", True))

    digest_ok = True
    for item in manifest["members"]:
        name = item["path"]
        try:
            raw = (bundle / name).read_bytes()
            members[name] = raw
            if hashlib.sha256(raw).hexdigest() != item["sha256"] or len(raw) != item["bytes"]:
                digest_ok = False
                errors.append(_error("member_digest", name, "member_digests"))
        except OSError:
            digest_ok = False
            errors.append(_error("member_missing", name, "member_digests"))
    # detect extra on-disk members
    manifest_paths = {item["path"] for item in manifest["members"]}
    for pth in sorted(bundle.rglob("*")):
        if not pth.is_file():
            continue
        rel = pth.relative_to(bundle).as_posix()
        if rel == "manifest.json":
            continue
        if rel not in manifest_paths:
            digest_ok = False
            errors.append(_error("member_digest", rel, "member_digests"))
    checks.append(_check("member_digests", digest_ok, "member_digest"))

    # External/oracular mandatory checks: injected, fail closed.
    for check_id, default_code in (("trace_schema", "trace_schema"), ("replay", "replay_divergence"),
                                   ("coverage", "coverage_mismatch"), ("shadow_schema", "shadow_schema")):
        checker = checkers.get(check_id)
        if checker is None:
            checks.append(_check(check_id, False, default_code, skipped=True))
            errors.append(_error(default_code, None, check_id))
        else:
            try:
                ok = bool(checker(bundle, members))
            except Exception:
                ok = False
            checks.append(_check(check_id, ok, default_code))
            if not ok:
                errors.append(_error(default_code, None, check_id))

    # Session context
    try:
        context = _sc.parse_session_context(json.loads(members["session-context.json"].decode("utf-8")))
        if context is None:
            raise BundleError("session_context_schema")
        if _sc.session_context_hash(context) != manifest["session_context_hash"]:
            raise BundleError("session_context_hash")
        checks.append(_check("session_context", True))
    except (BundleError, _sc.SessionContextError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "session_context_schema"
        checks.append(_check("session_context", False, code))
        errors.append(_error(code, "session-context.json", "session_context"))
        context = None

    # Canonical records
    try:
        records = _record_map(bundle)
        rec_ok = True
        for rid, path in sorted((rid, bundle / "records" / f"{_hex(rid)}.json") for rid in records):
            envelope = _read_json(path, reason="canonical_record_schema")
            if envelope.get("attempt_id") != manifest["attempt_id"]:
                rec_ok = False
                errors.append(_error("canonical_record_mismatch", f"records/{_hex(rid)}.json", "canonical_records"))
            if envelope.get("session_context_hash") != manifest["session_context_hash"]:
                rec_ok = False
                errors.append(_error("canonical_record_mismatch", f"records/{_hex(rid)}.json", "canonical_records"))
            if context is not None and envelope.get("session_key") != _sc.session_key(context):
                rec_ok = False
                errors.append(_error("session_purity", f"records/{_hex(rid)}.json", "canonical_records"))
        checks.append(_check("canonical_records", rec_ok, "canonical_record_mismatch"))
    except (BundleError, _cs.CanonicalRecordError, _sc.SessionContextError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "canonical_record_schema"
        checks.append(_check("canonical_records", False, code))
        errors.append(_error(code, "records", "canonical_records"))
        records = {}

    # Session purity (mandatory)
    purity_checker = checkers.get("session_purity")
    if purity_checker is not None:
        try:
            purity_ok = bool(purity_checker(bundle, members))
        except Exception:
            purity_ok = False
        checks.append(_check("session_purity", purity_ok, "session_purity"))
        if not purity_ok:
            errors.append(_error("session_purity", None, "session_purity"))
    else:
        purity_ok = True
        if context is None:
            purity_ok = False
        else:
            seen_session_keys = set()
            for rid in records:
                try:
                    envelope = _read_json(bundle / "records" / f"{_hex(rid)}.json", reason="canonical_record_schema")
                except BundleError:
                    purity_ok = False
                    continue
                seen_session_keys.add(envelope.get("session_key"))
                if envelope.get("session_context_hash") != manifest["session_context_hash"]:
                    purity_ok = False
                if envelope.get("attempt_id") != manifest["attempt_id"]:
                    purity_ok = False
            if seen_session_keys and seen_session_keys != {_sc.session_key(context)}:
                purity_ok = False
        checks.append(_check("session_purity", purity_ok, "session_purity"))
        if not purity_ok:
            errors.append(_error("session_purity", None, "session_purity"))

    # Route/fallback/lease
    try:
        route = validate_route_proof(json.loads(members["route-proof.json"].decode("utf-8")))
        route_ok = route["exact_match"] is True
        fallback_ok = route["fallback_active"] is False
        checks.append(_check("route", route_ok, "route_mismatch"))
        checks.append(_check("fallback", fallback_ok, "fallback_active"))
        if not route_ok:
            errors.append(_error("route_mismatch", "route-proof.json", "route"))
        if not fallback_ok:
            errors.append(_error("fallback_active", "route-proof.json", "fallback"))
        if route["session_context_hash"] != manifest["session_context_hash"]:
            for c in checks:
                if c.get("id") == "session_context":
                    c.update(_check("session_context", False, "session_context_hash"))
                    break
            else:
                checks.append(_check("session_context", False, "session_context_hash"))
            errors.append(_error("session_context_hash", "route-proof.json", "session_context"))
        lease_ok = True
        lease_code = "lease_missing"
        proof = route.get("lease_proof")
        if manifest["experiment"]:
            if proof is None:
                lease_ok = False
                lease_code = "lease_missing"
            else:
                if proof.get("run_id") != manifest.get("lease_id"):
                    lease_ok = False
                    lease_code = "lease_stale"
                if context is not None:
                    if proof.get("run_id") != context.run_id:
                        lease_ok = False
                        lease_code = "lease_stale"
                    if proof.get("fencing_token") != context.fencing_token:
                        lease_ok = False
                        lease_code = "lease_stale"
                if proof.get("status_at_verification") != "active":
                    lease_ok = False
                    lease_code = "lease_stale"
        else:
            if proof is not None or manifest.get("lease_id") is not None:
                lease_ok = False
                lease_code = "lease_stale"
        if manifest["experiment"]:
            checks.append(_check("lease", lease_ok, lease_code, mandatory=True))
            if not lease_ok:
                errors.append(_error(lease_code, "route-proof.json", "lease"))
        else:
            checks.append(_check("lease", True, "lease_missing", mandatory=False, skipped=True))
    except (BundleError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "route_mismatch"
        if not any(c.get("id") == "route" for c in checks):
            checks.append(_check("route", False, code))
        if not any(c.get("id") == "fallback" for c in checks):
            checks.append(_check("fallback", False, code))
        if manifest.get("experiment"):
            checks.append(_check("lease", False, code, mandatory=True))
        else:
            checks.append(_check("lease", True, "lease_missing", mandatory=False, skipped=True))
        errors.append(_error(code, "route-proof.json", "route"))

    # Config
    try:
        config = validate_effective_config(json.loads(members["effective-config.json"].decode("utf-8")))
        ok = config["session_context_hash"] == manifest["session_context_hash"]
        checks.append(_check("config", ok, "config_hash"))
        if not ok:
            errors.append(_error("config_hash", "effective-config.json", "config"))
    except (BundleError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "config_hash"
        checks.append(_check("config", False, code))
        errors.append(_error(code, "effective-config.json", "config"))

    # Receipt
    receipt = None
    try:
        receipt = validate_receipt(json.loads(members["receipt.json"].decode("utf-8")))
        ok = (receipt["outcome"] == "written"
              and receipt["receipt_id"] == manifest["receipt_id"]
              and receipt["attempt_id"] == manifest["attempt_id"]
              and len(records) == receipt["counts"]["records_written"])
        checks.append(_check("receipt", ok, "receipt_mismatch"))
        if not ok:
            errors.append(_error("receipt_mismatch", "receipt.json", "receipt"))
    except (BundleError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "receipt_schema"
        checks.append(_check("receipt", False, code))
        errors.append(_error(code, "receipt.json", "receipt"))

    # Fixture/prompt: mandatory check ids. Collector bundles include fixture-manifest.json/prompt.txt;
    # non-collector bundles report an explicit non-failure skip.
    if "fixture-manifest.json" in members:
        try:
            fixture = validate_fixture_manifest(json.loads(members["fixture-manifest.json"].decode("utf-8")))
            prompt = members.get("prompt.txt", b"")
            prompt_ok = hashlib.sha256(prompt).hexdigest() == _hex(fixture["prompt_sha256"])
            fixture_ok = True
            for item in fixture.get("files", []):
                rel = "fixtures/" + item["path"]
                rawf = members.get(rel)
                if rawf is None or hashlib.sha256(rawf).hexdigest() != item["sha256"] or len(rawf) != item["bytes"]:
                    fixture_ok = False
                    errors.append(_error("fixture_digest", rel, "fixture"))
            checks.append(_check("fixture", fixture_ok, "fixture_digest", mandatory=True))
            checks.append(_check("prompt", prompt_ok, "prompt_hash", mandatory=True))
            if not prompt_ok:
                errors.append(_error("prompt_hash", "prompt.txt", "prompt"))
        except (BundleError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            code = exc.reason if isinstance(exc, BundleError) else "fixture_schema"
            checks.append(_check("fixture", False, code, mandatory=True))
            checks.append(_check("prompt", False, code, mandatory=True))
            errors.append(_error(code, "fixture-manifest.json", "fixture"))
    else:
        checks.append(_check("fixture", True, "fixture_schema", mandatory=False, skipped=True))
        checks.append(_check("prompt", True, "prompt_hash", mandatory=False, skipped=True))

    return _verification_result(manifest["bundle_id"], checks, errors, warnings)


def freeze_bundle(*, store_root: Any, attempt_id: Any, receipt: Any,
                  session_context: Any, members: Mapping[str, bytes],
                  verifier_version: str = VERIFIER_VERSION) -> Dict[str, Any]:
    """Freeze an immutable private bundle with no-replace finalization."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    receipt_value = validate_receipt(receipt)
    context = _sc.parse_session_context(session_context)
    if context is None or receipt_value["outcome"] != "written":
        raise BundleError("invalid_session_context")
    if not isinstance(members, Mapping) or not members:
        raise BundleError("member_missing")
    prepared: Dict[str, bytes] = {}
    for name, raw in members.items():
        if not _safe_relative_path(name) or name == "manifest.json" or not isinstance(raw, (bytes, bytearray)):
            raise BundleError("member_missing")
        prepared[name] = bytes(raw)
    for required in FREEZE_MEMBERS:
        if required not in prepared:
            raise BundleError("member_missing")
    # Ensure receipt/session context bytes are the exact provided members when present? No, caller owns.
    if _hex(receipt_value["attempt_id"]) != _hex(str(attempt_id)):
        raise BundleError("attempt_id")
    context_hash = _sc.session_context_hash(context)
    member_entries = []
    for name in sorted(prepared):
        member_entries.append({
            "path": name,
            "bytes": len(prepared[name]),
            "sha256": hashlib.sha256(prepared[name]).hexdigest(),
            "required": True,
            "visibility": "private",
        })
    manifest_core = {
        "schema": MANIFEST_SCHEMA,
        "created_at": _now(),
        "attempt_id": receipt_value["attempt_id"],
        "receipt_id": receipt_value["receipt_id"],
        "session_context_hash": context_hash,
        "experiment": receipt_value["run_id"] is not None,
        "verifier_version": verifier_version,
        "lease_id": receipt_value["run_id"],
        "generation": context.generation,
        "members": member_entries,
    }
    bundle_id = _digest(manifest_core)
    manifest = dict(manifest_core, bundle_id=bundle_id)
    validate_manifest(manifest)

    # Pre-finalization validation: schemas, session purity, route/config/lease facts, digests.
    if _stored(receipt_value) != prepared.get("receipt.json"):
        raise BundleError("receipt_mismatch")
    if _stored(_sc.canonical_session_context(context)) != prepared.get("session-context.json"):
        raise BundleError("session_context_hash")
    try:
        route = validate_route_proof(json.loads(prepared["route-proof.json"].decode("utf-8")))
    except Exception as exc:
        raise BundleError(exc.reason) if isinstance(exc, BundleError) else BundleError("route_mismatch")
    if route.get("session_context_hash") != context_hash:
        raise BundleError("session_context_hash")
    if route.get("exact_match") is not True:
        raise BundleError("route_mismatch")
    if route.get("fallback_active") is not False:
        raise BundleError("fallback_active")
    if manifest_core["experiment"]:
        proof = route.get("lease_proof")
        if not isinstance(proof, dict) or proof.get("run_id") != manifest_core["lease_id"] or proof.get("run_id") != context.run_id or proof.get("fencing_token") != context.fencing_token:
            raise BundleError("lease_missing")
    elif route.get("lease_proof") is not None:
        raise BundleError("lease_stale")
    try:
        config = validate_effective_config(json.loads(prepared["effective-config.json"].decode("utf-8")))
    except Exception as exc:
        raise BundleError(exc.reason) if isinstance(exc, BundleError) else BundleError("config_hash")
    if config.get("session_context_hash") != context_hash:
        raise BundleError("config_hash")
    if config.get("schema") == "ctxvm-effective-config/v2":
        values = config["values"]
        snapshot_raw = prepared.get("host-capability-snapshot.json")
        if manifest_core["experiment"] and values["source"] != "snapshot":
            raise BundleError("host_capability_placeholder")
        if manifest_core["experiment"] and snapshot_raw is None:
            raise BundleError("host_capability_missing")
        if snapshot_raw is not None:
            try:
                snapshot = _host_capability.validate_snapshot(
                    json.loads(snapshot_raw.decode("utf-8")))
            except Exception:
                raise BundleError("host_capability_schema") from None
            if _host_capability.snapshot_digest(snapshot) != values["snapshot_digest"]:
                raise BundleError("host_capability_schema")
            for field in ("host_build", "plugin_version", "resolver_version", "hook_timeout_ms",
                          "hook_dispatch_mode", "trace_dir_id"):
                expected = values.get(field)
                if field in ("plugin_version", "resolver_version"):
                    expected = values.get(field)
                if snapshot.get(field) != expected:
                    raise BundleError("host_capability_schema")
    elif manifest_core["experiment"]:
        raise BundleError("host_capability_missing")
    # records
    record_count = 0
    for name, raw in prepared.items():
        if name.startswith("records/") and name.endswith(".json"):
            try:
                env = json.loads(raw.decode("utf-8"))
                _cs.canonical_record_bytes(env)
            except Exception as exc:
                raise BundleError("canonical_record_schema")
            if env.get("attempt_id") != receipt_value["attempt_id"] or env.get("session_context_hash") != context_hash or env.get("session_key") != _sc.session_key(context):
                raise BundleError("session_purity")
            record_count += 1
    if record_count != receipt_value["counts"]["records_written"]:
        raise BundleError("receipt_mismatch")
    if "fixture-manifest.json" in prepared:
        try:
            fixture = validate_fixture_manifest(json.loads(prepared["fixture-manifest.json"].decode("utf-8")))
            prompt = prepared.get("prompt.txt", b"")
            if hashlib.sha256(prompt).hexdigest() != _hex(fixture["prompt_sha256"]):
                raise BundleError("prompt_hash")
            for item in fixture.get("files", []):
                rel = "fixtures/" + item["path"]
                rawf = prepared.get(rel)
                if rawf is None or hashlib.sha256(rawf).hexdigest() != item["sha256"] or len(rawf) != item["bytes"]:
                    raise BundleError("fixture_digest")
        except BundleError:
            raise
        except Exception:
            raise BundleError("fixture_schema")

    attempt_hex = _hex(receipt_value["attempt_id"])
    bundle_hex = _hex(bundle_id)
    parent = root / "ctxvm-shadow" / "bundles"
    final = parent / attempt_hex / bundle_hex
    nonce = secrets.token_hex(8)
    if not _NONCE.fullmatch(nonce):
        raise BundleError("io_error")
    staging = parent / f".staging-{attempt_hex}-{bundle_hex}-{nonce}"
    lock_path = parent / ".publish.lock"

    with _LOCK:
        try:
            parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.chmod(parent, 0o700)
            fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                if final.exists():
                    existing_manifest = validate_manifest(_read_json(final / "manifest.json", reason="manifest_schema"))
                    if existing_manifest.get("bundle_id") != bundle_id:
                        raise BundleError("bundle_conflict")
                    for item in existing_manifest.get("members", []):
                        pth = final / item["path"]
                        if not pth.is_file() or _sha256_file(pth) != item["sha256"]:
                            raise BundleError("bundle_conflict")
                    return {"bundle_id": bundle_id, "path": str(final), "duplicate": True}

                staging.mkdir(mode=0o700, parents=False)
                for name, raw in prepared.items():
                    target = staging / name
                    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    sfd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    try:
                        os.fchmod(sfd, 0o600)
                        os.write(sfd, raw)
                        os.fsync(sfd)
                    finally:
                        os.close(sfd)
                mpath = staging / "manifest.json"
                mfd = os.open(str(mpath), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                try:
                    os.fchmod(mfd, 0o600)
                    os.write(mfd, _stored(manifest))
                    os.fsync(mfd)
                finally:
                    os.close(mfd)
                _fsync_dir(staging)
                # Also fsync record subdir if present
                rec_dir = staging / "records"
                if rec_dir.is_dir():
                    _fsync_dir(rec_dir)
                final.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                if final.exists():
                    raise BundleError("bundle_conflict")
                os.rename(str(staging), str(final))
                _fsync_dir(final.parent)
                _fsync_dir(parent)
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)
        except BundleError:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            raise
        except OSError as exc:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            raise BundleError("io_error") from exc
    return {"bundle_id": bundle_id, "path": str(final), "duplicate": False}


def _replace_check(checks: list, check: Dict[str, Any]) -> None:
    for i, existing in enumerate(checks):
        if existing.get("id") == check.get("id"):
            checks[i] = check
            return
    checks.append(check)


def _bundle_dirs_for_attempt(root: Path, attempt_hex: str) -> list:
    parent = root / "ctxvm-shadow" / "bundles" / attempt_hex
    if not parent.is_dir():
        return []
    return sorted([p for p in parent.iterdir() if p.is_dir() and not p.name.startswith(".staging-")])


def verify_bundle(path: Any, store_root: Any, *,
                  checkers: Optional[Mapping[str, Checker]] = None) -> Dict[str, Any]:
    """Internal verification plus intent/link/receipt-store and canonical record-set checks."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    result = verify_bundle_internal(path, checkers=checkers)
    bundle = Path(path)
    checks = list(result["checks"])
    errors = list(result["errors"])
    warnings = list(result["warnings"])
    incomplete = False
    bundle_id = result["bundle_id"]
    if bundle_id is None:
        # keep status as-is (fail)
        return _verification_result(None, checks, errors, warnings, incomplete=False)

    # If internal was invalid, status is fail.
    internal_ok = result["status"] == "pass"
    try:
        manifest = validate_manifest(_read_json(bundle / "manifest.json", reason="manifest_schema"))
        receipt = validate_receipt(_read_json(bundle / "receipt.json", reason="receipt_schema"))
    except BundleError as exc:
        errors.append(_error(exc.reason, None, "manifest_schema"))
        return _verification_result(bundle_id, checks, errors, warnings, incomplete=False)

    attempt_hex = _hex(receipt["attempt_id"])
    bundle_hex = _hex(bundle_id)
    intent_path = root / "ctxvm-shadow" / "attempts" / f"{attempt_hex}.json"
    link_path = root / "ctxvm-shadow" / "attempt-bundles" / f"{attempt_hex}.json"
    store_receipt = root / "ctxvm-shadow" / "receipts" / f"{attempt_hex}.json"

    # attempt_intent: missing/mismatched is terminal fail
    if not intent_path.is_file():
        _replace_check(checks, _check("attempt_intent", False, "intent_missing"))
        errors.append(_error("intent_missing", f"attempts/{attempt_hex}.json", "attempt_intent"))
    else:
        try:
            intent = _read_json(intent_path, reason="intent_schema")
            intent_ok = intent.get("attempt_id") == receipt["attempt_id"]
            if not intent_ok:
                errors.append(_error("intent_mismatch", f"attempts/{attempt_hex}.json", "attempt_intent"))
            _replace_check(checks, _check("attempt_intent", intent_ok, "intent_mismatch"))
        except BundleError as exc:
            _replace_check(checks, _check("attempt_intent", False, exc.reason))
            errors.append(_error(exc.reason, f"attempts/{attempt_hex}.json", "attempt_intent"))

    # bundle_link
    bundle_dirs = _bundle_dirs_for_attempt(root, attempt_hex)
    multiple_bundles = len(bundle_dirs) > 1
    if not link_path.is_file():
        if internal_ok and not multiple_bundles and len(bundle_dirs) == 1:
            incomplete = True
            _replace_check(checks, _check("bundle_link", False, "bundle_link_missing", skipped=True))
        else:
            # missing link with multiple bundles or internal invalid is terminal
            code = "bundle_conflict" if multiple_bundles else "bundle_link_missing"
            _replace_check(checks, _check("bundle_link", False, code))
            errors.append(_error(code, f"attempt-bundles/{attempt_hex}.json", "bundle_link"))
    else:
        try:
            link = _read_json(link_path, reason="bundle_link_schema")
            expected_link = _digest({"attempt_id": receipt["attempt_id"],
                                     "bundle_id": bundle_id, "receipt_id": receipt["receipt_id"]})
            link_ok = (link.get("attempt_id") == receipt["attempt_id"]
                       and link.get("bundle_id") == bundle_id
                       and link.get("receipt_id") == receipt["receipt_id"]
                       and link.get("link_id") == expected_link)
            if multiple_bundles:
                link_ok = False
                errors.append(_error("bundle_conflict", f"attempt-bundles/{attempt_hex}.json", "bundle_link"))
            elif not link_ok:
                errors.append(_error("bundle_link_mismatch", f"attempt-bundles/{attempt_hex}.json", "bundle_link"))
            _replace_check(checks, _check("bundle_link", link_ok,
                                          "bundle_conflict" if multiple_bundles else "bundle_link_mismatch"))
        except BundleError as exc:
            _replace_check(checks, _check("bundle_link", False, exc.reason))
            errors.append(_error(exc.reason, f"attempt-bundles/{attempt_hex}.json", "bundle_link"))

    # receipt_store
    if not store_receipt.is_file():
        if internal_ok:
            incomplete = True
            _replace_check(checks, _check("receipt_store", False, "receipt_missing", skipped=True))
        else:
            _replace_check(checks, _check("receipt_store", False, "receipt_missing"))
            errors.append(_error("receipt_missing", f"receipts/{attempt_hex}.json", "receipt_store"))
    else:
        try:
            stored_bytes = store_receipt.read_bytes()
            bundle_bytes = (bundle / "receipt.json").read_bytes()
            ok = stored_bytes == bundle_bytes
            _replace_check(checks, _check("receipt_store", ok, "receipt_mismatch"))
            if not ok:
                errors.append(_error("receipt_mismatch", f"receipts/{attempt_hex}.json", "receipt_store"))
        except OSError:
            _replace_check(checks, _check("receipt_store", False, "io_error"))
            errors.append(_error("io_error", f"receipts/{attempt_hex}.json", "receipt_store"))

    # canonical_records: reconcile bundled records to canonical store for attempt
    try:
        verify_bundle_record_set(bundle, root)
        # only mark pass if internal canonical_records didn't already fail
        existing = next((c for c in checks if c.get("id") == "canonical_records"), None)
        if existing is None or existing.get("status") == "pass":
            _replace_check(checks, _check("canonical_records", True, "canonical_record_mismatch"))
    except BundleError as exc:
        code = exc.reason if exc.reason in _ERROR_CODES else "canonical_record_mismatch"
        _replace_check(checks, _check("canonical_records", False, code))
        errors.append(_error(code, "records", "canonical_records"))

    # full verification cannot be pass if internal was not pass
    if not internal_ok:
        incomplete = False
    # Determine final status by precedence
    return _verification_result(bundle_id, checks, errors, warnings, incomplete=incomplete)

def verify_receipt(path: Any, store_root: Any, *,
                  checkers: Optional[Mapping[str, Checker]] = None) -> Dict[str, Any]:
    """Pure receipt verifier; bundle_id is null for non-written outcomes."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    errors = []
    warnings = []
    try:
        receipt = validate_receipt(_read_json(Path(path), reason="receipt_schema"))
    except BundleError as exc:
        errors.append(_error(exc.reason, str(Path(path).name), "receipt"))
        return {
            "schema": RECEIPT_VERIFICATION_SCHEMA, "receipt_id": None, "attempt_id": None,
            "bundle_id": None, "outcome": None, "status": "invalid",
            "errors": _sort_entries(errors), "warnings": [], "checked_at": _now(),
        }

    receipt_id = receipt["receipt_id"]
    attempt_id = receipt["attempt_id"]
    outcome = receipt["outcome"]
    attempt_hex = _hex(attempt_id)
    bundle_id = None
    incomplete = False

    intent_path = root / "ctxvm-shadow" / "attempts" / f"{attempt_hex}.json"
    if not intent_path.is_file():
        errors.append(_error("intent_missing", f"attempts/{attempt_hex}.json", "attempt_intent"))
    else:
        try:
            intent = _read_json(intent_path, reason="intent_schema")
            if intent.get("attempt_id") != attempt_id:
                errors.append(_error("intent_mismatch", f"attempts/{attempt_hex}.json", "attempt_intent"))
        except BundleError as exc:
            errors.append(_error(exc.reason, f"attempts/{attempt_hex}.json", "attempt_intent"))

    # canonical-record count reconciliation (mandatory)
    try:
        store_records = _store_record_map(root, attempt_id)
        if receipt["counts"]["records_written"] != len(store_records):
            errors.append(_error("canonical_record_mismatch", "records", "receipt"))
    except BundleError as exc:
        errors.append(_error(exc.reason, "records", "receipt"))

    if outcome == "written":
        link_path = root / "ctxvm-shadow" / "attempt-bundles" / f"{attempt_hex}.json"
        store_receipt_path = root / "ctxvm-shadow" / "receipts" / f"{attempt_hex}.json"
        bundle_dirs = _bundle_dirs_for_attempt(root, attempt_hex)
        link = None
        if not link_path.is_file():
            if len(bundle_dirs) > 1:
                errors.append(_error("bundle_conflict", f"bundles/{attempt_hex}", "bundle_link"))
            else:
                incomplete = True
                errors.append(_error("bundle_link_missing", f"attempt-bundles/{attempt_hex}.json", "bundle_link"))
        else:
            try:
                link = _read_json(link_path, reason="bundle_link_schema")
                bid = link.get("bundle_id")
                if isinstance(bid, str) and _DIGEST64.fullmatch(bid):
                    bundle_id = bid
                expected_link = _digest({"attempt_id": attempt_id, "bundle_id": bundle_id, "receipt_id": receipt_id}) if bundle_id else None
                if (link.get("attempt_id") != attempt_id or link.get("receipt_id") != receipt_id
                        or bundle_id is None or link.get("link_id") != expected_link):
                    errors.append(_error("bundle_link_mismatch", f"attempt-bundles/{attempt_hex}.json", "bundle_link"))
            except BundleError as exc:
                errors.append(_error(exc.reason, f"attempt-bundles/{attempt_hex}.json", "bundle_link"))

        if not store_receipt_path.is_file():
            incomplete = True
            errors.append(_error("receipt_missing", f"receipts/{attempt_hex}.json", "receipt_store"))
        else:
            try:
                if store_receipt_path.read_bytes() != Path(path).read_bytes():
                    errors.append(_error("receipt_mismatch", f"receipts/{attempt_hex}.json", "receipt_store"))
            except OSError:
                errors.append(_error("io_error", f"receipts/{attempt_hex}.json", "receipt_store"))

        if bundle_id is not None:
            bundle_path = root / "ctxvm-shadow" / "bundles" / attempt_hex / _hex(bundle_id)
            if not bundle_path.is_dir():
                incomplete = True
                errors.append(_error("bundle_link_missing", f"bundles/{attempt_hex}/{_hex(bundle_id)}", "bundle_link"))
            else:
                if len(bundle_dirs) > 1:
                    errors.append(_error("bundle_conflict", f"bundles/{attempt_hex}", "bundle_link"))
                try:
                    full = verify_bundle(bundle_path, root, checkers=checkers)
                    if full.get("status") == "incomplete":
                        incomplete = True
                    elif full.get("status") != "pass":
                        errors.extend([e for e in full.get("errors", []) if isinstance(e, dict)])
                    b_receipt_bytes = (bundle_path / "receipt.json").read_bytes()
                    if b_receipt_bytes != _stored(receipt):
                        errors.append(_error("receipt_mismatch", f"bundles/{attempt_hex}/{_hex(bundle_id)}/receipt.json", "receipt"))
                except BundleError as exc:
                    errors.append(_error(exc.reason, f"bundles/{attempt_hex}/{_hex(bundle_id)}", "receipt"))
                except OSError:
                    errors.append(_error("io_error", f"bundles/{attempt_hex}/{_hex(bundle_id)}", "receipt"))
        elif link_path.is_file() and not errors:
            incomplete = True
            errors.append(_error("bundle_link_missing", f"attempt-bundles/{attempt_hex}.json", "bundle_link"))
    else:
        link_path = root / "ctxvm-shadow" / "attempt-bundles" / f"{attempt_hex}.json"
        if link_path.exists():
            errors.append(_error("bundle_link_mismatch", f"attempt-bundles/{attempt_hex}.json", "bundle_link"))

    # status precedence for receipt verification
    dedup_errors = _sort_entries(errors)
    has_fatal = any(e.get("code") not in {"bundle_link_missing", "receipt_missing"} for e in dedup_errors)
    if not dedup_errors:
        status = "valid"
    elif incomplete and not has_fatal:
        status = "incomplete"
    elif incomplete and not any(e.get("code") not in {"bundle_link_missing", "receipt_missing", "bundle_link_mismatch", "bundle_conflict", "receipt_mismatch"} for e in dedup_errors) and not has_fatal:
        status = "incomplete"
    else:
        # if only missing link/bundle/receipt store copy errors => incomplete
        recoverable = {"bundle_link_missing", "receipt_missing"}
        if dedup_errors and all(e.get("code") in recoverable for e in dedup_errors):
            status = "incomplete"
        else:
            status = "invalid"
    return {
        "schema": RECEIPT_VERIFICATION_SCHEMA,
        "receipt_id": receipt_id, "attempt_id": attempt_id, "bundle_id": bundle_id,
        "outcome": outcome, "status": status,
        "errors": dedup_errors, "warnings": _sort_entries(warnings), "checked_at": _now(),
    }


def read_receipt(store_root: Any, attempt_id: Any, *,
                 checkers: Optional[Mapping[str, Checker]] = None) -> Dict[str, Any]:
    """Resolve a durable receipt and verify it; never reads a live sidecar."""
    root = Path(store_root)
    path = root / "ctxvm-shadow" / "receipts" / f"{_hex(str(attempt_id))}.json"
    return verify_receipt(path, root, checkers=checkers)


def _admission_temp_name(attempt_hex: str, bundle_hex: str, nonce: str) -> str:
    return f".admission-{attempt_hex}-{bundle_hex}-{nonce}.tmp"


def record_admission(result: Mapping[str, Any], store_root: Any) -> Dict[str, Any]:
    """Persist only a terminal pass/fail full-verification result, create-if-absent."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    if not isinstance(result, Mapping) or result.get("schema") != VERIFICATION_SCHEMA or result.get("status") not in ("pass", "fail"):
        raise BundleError("receipt_outcome")
    bundle_id = result.get("bundle_id")
    if not isinstance(bundle_id, str) or not _DIGEST64.fullmatch(bundle_id):
        raise BundleError("bundle_conflict")

    bundle_manifest = None
    bundle_path = None
    bundles_root = root / "ctxvm-shadow" / "bundles"
    if bundles_root.is_dir():
        for mp in bundles_root.rglob("manifest.json"):
            try:
                m = _read_json(mp, reason="manifest_schema")
            except BundleError:
                continue
            if m.get("bundle_id") == bundle_id:
                bundle_manifest = m
                bundle_path = mp.parent
                break
    if bundle_manifest is None or bundle_path is None:
        raise BundleError("bundle_conflict")
    attempt_id = bundle_manifest["attempt_id"]
    attempt_hex = _hex(attempt_id)
    intent_path = root / "ctxvm-shadow" / "attempts" / f"{attempt_hex}.json"
    link_path = root / "ctxvm-shadow" / "attempt-bundles" / f"{attempt_hex}.json"
    receipt_path = root / "ctxvm-shadow" / "receipts" / f"{attempt_hex}.json"
    if not intent_path.is_file():
        raise BundleError("intent_missing")
    if not link_path.is_file():
        raise BundleError("bundle_link_missing")
    if not receipt_path.is_file():
        raise BundleError("receipt_missing")
    link = _read_json(link_path, reason="bundle_link_schema")
    expected_link = _digest({"attempt_id": attempt_id, "bundle_id": bundle_id, "receipt_id": bundle_manifest["receipt_id"]})
    if (link.get("link_id") != expected_link or link.get("bundle_id") != bundle_id
            or link.get("receipt_id") != bundle_manifest["receipt_id"] or link.get("attempt_id") != attempt_id):
        raise BundleError("bundle_link_mismatch")
    try:
        if receipt_path.read_bytes() != (bundle_path / "receipt.json").read_bytes():
            raise BundleError("receipt_mismatch")
    except OSError as exc:
        raise BundleError("io_error") from exc

    core = {
        "schema": ADMISSION_SCHEMA,
        "bundle_id": bundle_id,
        "verifier_version": VERIFIER_VERSION,
        "contract_version": CONTRACT_VERSION,
        "status": result["status"],
        "admissible": result["status"] == "pass",
        "checks": sorted([dict(c) for c in result.get("checks", []) if isinstance(c, dict)], key=lambda c: str(c.get("id", ""))),
        "errors": _sort_entries(result.get("errors", [])),
        "warnings": _sort_entries(result.get("warnings", [])),
        "recovery_required": bool(result.get("recovery_required")),
    }
    admission_id = _digest(core)
    admission = dict(core, admission_id=admission_id, verified_at=_now())
    directory = root / "ctxvm-shadow" / "admissions"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    final = directory / f"{_hex(bundle_id)}.json"
    nonce = secrets.token_hex(8)
    temp = directory / _admission_temp_name(attempt_hex, _hex(bundle_id), nonce)
    tfd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchmod(tfd, 0o600)
        os.write(tfd, _stored(admission))
        os.fsync(tfd)
    finally:
        os.close(tfd)
    try:
        os.link(str(temp), str(final))
        _fsync_dir(directory)
        temp.unlink(missing_ok=True)
        return dict(admission)
    except FileExistsError:
        temp.unlink(missing_ok=True)
        existing = _read_json(final, reason="io_error")
        existing_core = {k: v for k, v in existing.items() if k not in ("admission_id", "verified_at")}
        if existing.get("admission_id") == admission_id and existing_core == core:
            return dict(existing)
        raise BundleError("receipt_conflict")


def _iter_json(dirpath: Path) -> list:
    if not dirpath.is_dir():
        return []
    return sorted([p for p in dirpath.glob("*.json") if p.is_file()])


def reconcile_run(store_root: Any, run_id: Optional[str] = None) -> Dict[str, Any]:
    """Pure durable-store reconciliation; live sidecars are never read."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    if run_id is not None and (not isinstance(run_id, str) or not _DIGEST32.fullmatch(run_id)):
        raise BundleError("usage")
    base = root / "ctxvm-shadow"
    errors = []
    warnings = []

    # Durable intents
    intent_ids = []
    intent_by_id: Dict[str, Dict[str, Any]] = {}
    for path in _iter_json(base / "attempts"):
        try:
            intent = _read_json(path, reason="intent_schema")
            aid = intent.get("attempt_id")
            if not isinstance(aid, str) or not _DIGEST64.fullmatch(aid):
                raise BundleError("intent_schema")
            if run_id is not None and intent.get("run_id") != run_id:
                continue
            intent_ids.append(aid)
            intent_by_id[aid] = intent
        except BundleError as exc:
            errors.append(_error(exc.reason, str(path.relative_to(base)), "attempt_intent"))

    # Receipts
    receipt_ids = []
    receipt_by_id: Dict[str, Dict[str, Any]] = {}
    counts = {key: 0 for key in (
        "attempts_started", "attempts_not_invoked", "attempts_unbound", "attempts_rejected",
        "attempts_written", "attempts_admitted", "plan_attempts", "records_written", "selections",
        "dropped_records", "dropped_pages", "page_opportunities", "later_tool_recall_opportunities",
        "later_identifier_scan_opportunities", "never_observed_opportunities",
        "ambiguous_opportunities")}
    for path in _iter_json(base / "receipts"):
        try:
            receipt = validate_receipt(_read_json(path, reason="receipt_schema"))
            if run_id is not None and receipt.get("run_id") != run_id:
                # keep if intent in scope? intent scoping already applied
                if receipt.get("attempt_id") not in intent_by_id:
                    continue
            aid = receipt["attempt_id"]
            receipt_ids.append(aid)
            receipt_by_id[aid] = receipt
            counts["attempts_" + receipt["outcome"]] += 1
            for key in _COUNT_KEYS:
                if key in counts:
                    counts[key] += int(receipt["counts"].get(key, 0))
            if aid not in intent_by_id and not (base / "attempts" / f"{_hex(aid)}.json").is_file():
                errors.append(_error("intent_missing", str(path.relative_to(base)), "receipt"))
        except BundleError as exc:
            errors.append(_error(exc.reason, str(path.relative_to(base)), "receipt"))

    counts["attempts_started"] = len(set(intent_ids))

    # Links
    link_ids = []
    link_by_attempt: Dict[str, Dict[str, Any]] = {}
    for path in _iter_json(base / "attempt-bundles"):
        try:
            link = _read_json(path, reason="bundle_link_schema")
            aid = link.get("attempt_id")
            if not isinstance(aid, str):
                raise BundleError("bundle_link_schema")
            if run_id is not None and aid not in intent_by_id and aid not in receipt_by_id:
                # check intent file run_id
                ip = base / "attempts" / f"{_hex(aid)}.json"
                if ip.is_file():
                    try:
                        intent = _read_json(ip, reason="intent_schema")
                        if intent.get("run_id") != run_id:
                            continue
                    except BundleError:
                        continue
                else:
                    continue
            link_ids.append(aid)
            if aid in link_by_attempt:
                errors.append(_error("bundle_conflict", str(path.relative_to(base)), "bundle_link"))
            link_by_attempt[aid] = link
        except BundleError as exc:
            errors.append(_error(exc.reason, str(path.relative_to(base)), "bundle_link"))

    # Bundles
    bundle_ids = []
    bundles_by_attempt: Dict[str, list] = {}
    bundles_root = base / "bundles"
    if bundles_root.is_dir():
        for attempt_dir in sorted([p for p in bundles_root.iterdir() if p.is_dir()]):
            for bundle_dir in sorted([p for p in attempt_dir.iterdir() if p.is_dir()]):
                mp = bundle_dir / "manifest.json"
                if not mp.is_file():
                    continue
                try:
                    m = validate_manifest(_read_json(mp, reason="manifest_schema"))
                except BundleError as exc:
                    errors.append(_error(exc.reason, str(mp.relative_to(base)), "manifest_schema"))
                    continue
                aid = m["attempt_id"]
                if run_id is not None and aid not in intent_by_id and aid not in receipt_by_id:
                    ip = base / "attempts" / f"{_hex(aid)}.json"
                    if ip.is_file():
                        try:
                            intent = _read_json(ip, reason="intent_schema")
                            if intent.get("run_id") != run_id:
                                continue
                        except BundleError:
                            continue
                    else:
                        continue
                bid = m["bundle_id"]
                bundle_ids.append(bid)
                bundles_by_attempt.setdefault(aid, []).append(bid)
    for aid, bids in bundles_by_attempt.items():
        if len(set(bids)) > 1:
            errors.append(_error("bundle_conflict", f"bundles/{_hex(aid)}", "bundle_link"))

    # Admissions
    admission_ids = []
    admission_by_bundle: Dict[str, Dict[str, Any]] = {}
    for path in _iter_json(base / "admissions"):
        try:
            admission = _read_json(path, reason="io_error")
            bid = admission.get("bundle_id")
            if not isinstance(bid, str):
                raise BundleError("receipt_conflict")
            if run_id is not None:
                # include only admissions for in-scope bundles
                in_scope = bid in set(bundle_ids)
                if not in_scope:
                    continue
            admission_ids.append(bid)
            admission_by_bundle[bid] = admission
        except BundleError as exc:
            errors.append(_error(exc.reason, str(path.relative_to(base)), "receipt_conflict"))

    # attempts_admitted: distinct attempt_id with exactly one linked bundle and a durable passing admission
    admitted_attempts = set()
    for aid, link in link_by_attempt.items():
        if run_id is not None and aid not in intent_by_id and aid not in receipt_by_id:
            continue
        bid = link.get("bundle_id")
        if not isinstance(bid, str):
            continue
        if len(set(bundles_by_attempt.get(aid, []))) != 1:
            continue
        admission = admission_by_bundle.get(bid)
        if not admission:
            continue
        if admission.get("status") == "pass" and admission.get("admissible") is True:
            # verify link matches attempt
            if link.get("attempt_id") == aid:
                admitted_attempts.add(aid)
    counts["attempts_admitted"] = len(admitted_attempts)

    # Canonical records
    record_ids = []
    sessions_root = base / "sessions"
    if sessions_root.is_dir():
        for p in sorted(sessions_root.rglob("*.json")):
            if p.parent.name != "records" or not _HEX64.fullmatch(p.stem):
                continue
            try:
                env = _read_json(p, reason="canonical_record_schema")
                _cs.canonical_record_bytes(env)
            except Exception:
                if run_id is None:
                    errors.append(_error("canonical_record_schema", str(p.relative_to(base)), "canonical_records"))
                continue
            aid = env.get("attempt_id")
            if run_id is not None and aid not in intent_by_id and aid not in receipt_by_id:
                continue
            record_ids.append(env.get("record_id"))

    run_ids = set()
    if run_id is not None:
        run_ids.add(run_id)
    else:
        run_ids.add(None)
    core = {
        "schema": RECONCILIATION_SCHEMA,
        "run_id": run_id,
        "counts": counts,
        "intent_ids": sorted(set(intent_ids)),
        "receipt_ids": sorted(set(receipt_ids)),
        "bundle_link_ids": sorted(set(link_ids)),
        "record_ids": sorted(set([r for r in record_ids if isinstance(r, str)])),
        "bundle_ids": sorted(set(bundle_ids)),
        "admission_ids": sorted(set(admission_ids)),
        "errors": _sort_entries(errors),
        "warnings": _sort_entries(warnings),
    }
    reconciliation_id = _digest(core)
    return dict(core, reconciliation_id=reconciliation_id, checked_at=_now())


def _publish_marker(directory: Path, name: str, marker: Mapping[str, Any], *, temp_prefix: str) -> None:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    final = directory / name
    nonce = secrets.token_hex(8)
    temp = directory / f".{temp_prefix}-{nonce}.tmp"
    fd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, _stored(marker))
        os.fsync(fd)
    finally:
        os.close(fd)
    try:
        os.link(str(temp), str(final))
        temp.unlink(missing_ok=True)
        _fsync_dir(directory)
    except FileExistsError:
        temp.unlink(missing_ok=True)
        try:
            existing = _read_json(final, reason="quarantine_conflict")
        except BundleError as exc:
            raise BundleError("quarantine_conflict") from exc
        if existing != dict(marker):
            raise BundleError("quarantine_conflict")
        _fsync_dir(directory)


def _quarantine_error(reason: str, path: Optional[str] = None) -> Dict[str, Any]:
    return {"code": reason if reason in _ERROR_CODES else "quarantine_io", "path": path,
            "message": _finite_message("quarantine", reason if reason in _ERROR_CODES else "quarantine_io")}


def quarantine_temp(store_root: Any, temp_path: Any, reason: str,
                    *, host_quiescent: bool = False,
                    owner_dead: Any = None) -> Dict[str, Any]:
    """Explicitly quarantine one temp artifact without deleting evidence."""
    root = Path(store_root).resolve()
    try:
        source = Path(temp_path).resolve()
    except Exception as exc:
        raise BundleError("quarantine_path") from exc
    if reason not in _QUARANTINE_REASONS:
        raise BundleError("quarantine_path")
    if not root.is_dir():
        raise BundleError("quarantine_path")
    try:
        rel = source.relative_to(root)
    except Exception:
        raise BundleError("quarantine_path")
    if not source.is_file() or source.is_symlink() or not any(part == "ctxvm-shadow" for part in rel.parts):
        raise BundleError("quarantine_path")
    name = source.name
    allowed = (
        re.fullmatch(r"\.attempt-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.receipt-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.attempt-bundle-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.record-[0-9a-f]{64}-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.admission-[0-9a-f]{64}-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.pending-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.marker-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.conflict-[0-9a-f]{64}-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.unresolved-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name) or
        re.fullmatch(r"\.meta-[0-9a-f]{64}-[0-9a-f]{16}\.tmp", name)
    )
    if not allowed:
        raise BundleError("quarantine_path")
    m = re.search(r"([0-9a-f]{64})", name)
    attempt_hex = m.group(1)
    artifact_id = _digest(str(rel))
    artifact_hex = _hex(artifact_id)
    quarantine = root / "ctxvm-shadow" / "quarantine"
    quarantine.mkdir(mode=0o700, parents=True, exist_ok=True)
    intent_path = root / "ctxvm-shadow" / "attempts" / f"{attempt_hex}.json"
    has_intent = intent_path.is_file()
    is_attempt_temp = source.name.startswith(".attempt-") and source.name.endswith(".tmp")

    def fail(code: str) -> Dict[str, Any]:
        return {
            "schema": QUARANTINE_RESULT_SCHEMA, "artifact_id": artifact_id,
            "status": "failed", "quarantined_at": _now(),
            "errors": _sort_entries([_quarantine_error(code, str(rel))]), "warnings": [],
        }

    intent_lock = None
    if has_intent:
        if host_quiescent:
            return fail("live_attempt")  # forbidden when matching intent exists
        lock_path = root / "ctxvm-shadow" / "attempts" / f"{attempt_hex}.lock"
        lfd = _try_lock_nb(lock_path)
        if lfd is None:
            return fail("live_attempt")
        try:
            intent = _read_json(intent_path, reason="intent_schema")
            proof = _lease.check_quiescence(root, intent, host_owner_dead=owner_dead)
        except BundleError:
            _unlock_fd(lfd)
            return fail("intent_schema")
        except OSError:
            _unlock_fd(lfd)
            return fail("quarantine_io")
        if not proof.proved:
            _unlock_fd(lfd)
            code = proof.reason if proof.reason in _ERROR_CODES else "live_attempt"
            return fail(code)
        intent_lock = lfd  # hold through the quarantine mutation

    # No matching intent
    if not has_intent and not host_quiescent:
        # only orphan_temp may proceed without quiescence in limited cases; be conservative.
        if reason != "orphan_temp":
            return fail("quarantine_conflict")
    pfd = None
    if is_attempt_temp:
        plock = root / "ctxvm-shadow" / "attempts" / ".publish.lock"
        pfd = _try_lock_nb(plock)
        if pfd is None:
            _unlock_fd(intent_lock)
            return fail("live_attempt")
        if intent_path.is_file():
            _unlock_fd(pfd)
            _unlock_fd(intent_lock)
            return fail("live_attempt")
    try:
        qfd = _try_lock_nb(quarantine / ".lock")
        if qfd is None:
            return fail("quarantine_conflict")
        try:
            pending_path = quarantine / f"{artifact_hex}.pending.json"
            operator_id_hash = _digest("ctxvm-recovery/v1")
            target_name_hash = _digest(source.name)
            if pending_path.is_file():
                try:
                    existing_pending = _read_json(pending_path, reason="quarantine_conflict")
                except BundleError:
                    return fail("quarantine_conflict")
                if (existing_pending.get("schema") != "ctxvm-quarantine-pending/v1"
                        or existing_pending.get("artifact_id") != artifact_id
                        or existing_pending.get("target_name_hash") != target_name_hash
                        or existing_pending.get("operator_id_hash") != operator_id_hash
                        or existing_pending.get("reason") not in _QUARANTINE_REASONS
                        or not isinstance(existing_pending.get("quarantined_at"), str)):
                    return fail("quarantine_conflict")
                if existing_pending.get("reason") != reason:
                    return fail("quarantine_conflict")
                pending = {k: existing_pending[k] for k in (
                    "schema", "artifact_id", "target_name_hash", "reason",
                    "quarantined_at", "operator_id_hash")}
            else:
                pending = {"schema": "ctxvm-quarantine-pending/v1", "artifact_id": artifact_id,
                           "target_name_hash": target_name_hash, "reason": reason,
                           "quarantined_at": _now(), "operator_id_hash": operator_id_hash}
                try:
                    _publish_marker(quarantine, f"{artifact_hex}.pending.json", pending,
                                    temp_prefix=f"pending-{artifact_hex}")
                except BundleError as exc:
                    return fail("quarantine_conflict" if exc.reason == "quarantine_conflict" else "quarantine_io")
            target_dir = quarantine / artifact_hex
            target_dir.mkdir(mode=0o700, exist_ok=True)
            target = target_dir / source.name
            marker = {"schema": "ctxvm-quarantine-marker/v1", "artifact_id": artifact_id,
                      "original_name_hash": _digest(source.name), "reason": reason,
                      "quarantined_at": pending["quarantined_at"],
                      "operator_id_hash": pending["operator_id_hash"]}
            final_marker_path = quarantine / f"{artifact_hex}.json"
            if not source.exists():
                if target.exists() and final_marker_path.is_file():
                    try:
                        existing_marker = _read_json(final_marker_path, reason="quarantine_conflict")
                    except BundleError:
                        return fail("quarantine_conflict")
                    if existing_marker == marker:
                        return {
                            "schema": QUARANTINE_RESULT_SCHEMA, "artifact_id": artifact_id,
                            "status": "quarantined", "quarantined_at": pending["quarantined_at"],
                            "errors": [], "warnings": [],
                        }
                return fail("quarantine_io")
            if target.exists():
                try:
                    existing_marker = _read_json(final_marker_path, reason="quarantine_conflict") if final_marker_path.is_file() else None
                except BundleError:
                    existing_marker = None
                if existing_marker == marker:
                    try:
                        os.unlink(str(source))
                        _fsync_dir(source.parent)
                    except OSError:
                        pass
                    return {
                        "schema": QUARANTINE_RESULT_SCHEMA, "artifact_id": artifact_id,
                        "status": "quarantined", "quarantined_at": pending["quarantined_at"],
                        "errors": [], "warnings": [],
                    }
                return fail("quarantine_conflict")
            try:
                fd_src = os.open(str(source), os.O_RDONLY)
                try:
                    os.fsync(fd_src)
                finally:
                    os.close(fd_src)
            except OSError:
                pass
            try:
                os.link(str(source), str(target))
                os.unlink(str(source))
            except OSError:
                return fail("quarantine_io")
            try:
                _fsync_dir(source.parent)
            except OSError:
                pass
            _fsync_dir(target_dir)
            try:
                _publish_marker(quarantine, f"{artifact_hex}.json", marker, temp_prefix=f"marker-{artifact_hex}")
            except BundleError as exc:
                return fail("quarantine_conflict" if exc.reason == "quarantine_conflict" else "quarantine_io")
            _fsync_dir(quarantine)
        finally:
            _unlock_fd(qfd)
    finally:
        _unlock_fd(pfd)
        _unlock_fd(intent_lock)
    return {
        "schema": QUARANTINE_RESULT_SCHEMA, "artifact_id": artifact_id,
        "status": "quarantined", "quarantined_at": pending["quarantined_at"], "errors": [], "warnings": [],
    }


def _terminal_receipt(intent: Mapping[str, Any], store_root: Path) -> Dict[str, Any]:
    """Build deterministic interrupted rejection receipt from durable canonical records."""
    attempt_id = intent["attempt_id"]
    counts = {key: 0 for key in _COUNT_KEYS}
    records = _store_record_map(store_root, attempt_id)
    counts["records_written"] = len(records)
    counts["plan_attempts"] = len(records)
    counts["selections"] = len(records)
    counts["rejected"] = 1
    core = {
        "schema": RECEIPT_SCHEMA,
        "attempt_id": attempt_id,
        "run_id": intent.get("run_id") if isinstance(intent.get("run_id"), str) or intent.get("run_id") is None else None,
        "attempt": intent.get("attempt", 1),
        "shape": intent.get("shape", "read-once-pressure"),
        "outcome": "rejected",
        "rejection_reason": "interrupted",
        "started_at": intent.get("started_at", _now()),
        "ended_at": intent.get("started_at", _now()),
        "rc": 124,
        "auth_model_failure": False,
        "model_provider_failure": False,
        "failed_gates": ["attempt_interrupted"],
        "counts": counts,
        "timings": {key: 0 for key in _TIMING_KEYS},
    }
    # validate shape/attempt fields minimally
    if core["shape"] not in _SHAPES:
        core["shape"] = "read-once-pressure"
    if not _validate_int(core["attempt"], minimum=1, maximum=2 ** 31 - 1):
        core["attempt"] = 1
    if not _validate_timestamp(core["started_at"]):
        now = _now()
        core["started_at"] = now
        core["ended_at"] = now
    core["ended_at"] = core["started_at"]
    return dict(core, receipt_id=_digest(core))


def _owner_proof_for(proofs: Optional[Mapping[str, Any]], intent: Mapping[str, Any]):
    if not proofs:
        return None
    attempt_id = intent.get("attempt_id")
    owner_id = intent.get("owner_instance_id")
    by_attempt = proofs.get(attempt_id) if isinstance(attempt_id, str) else None
    by_owner = proofs.get(owner_id) if isinstance(owner_id, str) else None
    return by_attempt or by_owner


def _try_lock_nb(path: Path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def _unlock_fd(fd) -> None:
    if fd is None:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def recover_store(store_root: Any, *, checkers: Optional[Mapping[str, Checker]] = None,
                  owner_dead_proofs: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Explicit idempotent recovery with deterministic result; unresolved evidence stays incomplete."""
    root = Path(store_root).resolve()
    if not root.is_dir():
        raise BundleError("usage")
    started = _now()
    nonce = secrets.token_hex(8)
    store_root_id = _digest(str(root))
    recovery_run_id = _digest({"started_at": started, "store_root_id": store_root_id, "recovery_nonce": nonce})
    base = root / "ctxvm-shadow"
    actions = []
    errors = []
    warnings = []
    quarantined = []
    reconciled_run_ids = set()

    def add_action(kind: str, item_id: str):
        actions.append({"kind": kind, "id": item_id})

    temps = sorted([p for p in base.rglob("*.tmp") if p.is_file()]) if base.is_dir() else []
    for temp in temps:
        m = re.fullmatch(r"\.receipt-([0-9a-f]{64})-([0-9a-f]{16})\.tmp", temp.name)
        if m and temp.parent.name == "receipts":
            attempt_hex = m.group(1)
            final = temp.parent / f"{attempt_hex}.json"
            try:
                receipt = validate_receipt(_read_json(temp, reason="receipt_schema"))
            except BundleError:
                errors.append(_error("unresolved_temp", str(temp.relative_to(base)), "temp_promoted"))
                continue
            if receipt.get("attempt_id") != "sha256:" + attempt_hex or receipt.get("outcome") == "written":
                errors.append(_error("unresolved_temp", str(temp.relative_to(base)), "temp_promoted"))
                continue
            # D.6 step 6 validation: intent, timing, outcome invariants, canonical-record count reconciliation
            intent_path = base / "attempts" / f"{attempt_hex}.json"
            if not intent_path.is_file():
                errors.append(_error("intent_missing", str(temp.relative_to(base)), "temp_promoted"))
                continue
            try:
                store_records = _store_record_map(root, "sha256:" + attempt_hex)
                if receipt["counts"]["records_written"] != len(store_records):
                    errors.append(_error("receipt_mismatch", str(temp.relative_to(base)), "temp_promoted"))
                    continue
            except BundleError as exc:
                errors.append(_error(exc.reason, str(temp.relative_to(base)), "temp_promoted"))
                continue
            if final.exists():
                try:
                    if final.read_bytes() == _stored(receipt):
                        temp.unlink(missing_ok=True)
                        add_action("temp_promoted", receipt["receipt_id"])
                    else:
                        errors.append(_error("receipt_conflict", str(temp.relative_to(base)), "temp_promoted"))
                except OSError:
                    errors.append(_error("io_error", str(temp.relative_to(base)), "temp_promoted"))
                continue
            lock = _try_lock_nb(base / "attempts" / f"{attempt_hex}.lock")
            if lock is None:
                errors.append(_error("live_attempt", str(temp.relative_to(base)), "temp_promoted"))
                continue
            try:
                try:
                    intent_value = _read_json(intent_path, reason="intent_schema")
                    proof = _lease.check_quiescence(
                        root, intent_value,
                        host_owner_dead=_owner_proof_for(owner_dead_proofs, intent_value))
                    if not proof.proved:
                        errors.append(_error(
                            proof.reason if proof.reason in _ERROR_CODES else "live_attempt",
                            str(temp.relative_to(base)), "temp_promoted"))
                        continue
                except BundleError:
                    errors.append(_error("intent_schema", str(temp.relative_to(base)),
                                         "temp_promoted"))
                    continue
                try:
                    os.link(str(temp), str(final))
                    _fsync_dir(final.parent)
                    temp.unlink(missing_ok=True)
                    add_action("receipt_published", receipt["receipt_id"])
                except FileExistsError:
                    if final.read_bytes() == _stored(receipt):
                        temp.unlink(missing_ok=True)
                        add_action("temp_promoted", receipt["receipt_id"])
                    else:
                        errors.append(_error("receipt_conflict", str(final.relative_to(base)), "receipt_published"))
            except OSError:
                errors.append(_error("io_error", str(final.relative_to(base)), "receipt_published"))
            finally:
                _unlock_fd(lock)
            continue
        errors.append(_error("unresolved_temp", str(temp.relative_to(base)), "temp_promoted"))

    # D.6 preflight: validate all final bundles and record sets before any publication.
    bundle_preflight_ok = True
    bundle_infos = []
    if (base / "bundles").is_dir():
        for attempt_dir in sorted([p for p in (base / "bundles").iterdir() if p.is_dir()]):
            for bdir in sorted([p for p in attempt_dir.iterdir() if p.is_dir()]):
                info = {"dir": bdir, "ok": False}
                bundle_infos.append(info)
                try:
                    manifest = validate_manifest(_read_json(bdir / "manifest.json", reason="manifest_schema"))
                    internal = verify_bundle_internal(bdir, checkers=checkers)
                    if internal.get("status") != "pass":
                        bundle_preflight_ok = False
                        errors.append(_error("reconciliation_mismatch", str(bdir.relative_to(base)), "canonical_records"))
                        continue
                    verify_bundle_record_set(bdir, root)
                    info["ok"] = True
                    info["manifest"] = manifest
                except BundleError as exc:
                    bundle_preflight_ok = False
                    errors.append(_error(exc.reason, str(bdir.relative_to(base)), "canonical_records"))

    # Publish only if every record set/bundle preflight is equal/pass.
    if bundle_preflight_ok:
        for attempt_dir in sorted([p for p in (base / "bundles").iterdir() if p.is_dir()]) if (base / "bundles").is_dir() else []:
            bundle_dirs = sorted([p for p in attempt_dir.iterdir() if p.is_dir()])
            for bdir in bundle_dirs:
                try:
                    manifest = validate_manifest(_read_json(bdir / "manifest.json", reason="manifest_schema"))
                    receipt_obj = validate_receipt(_read_json(bdir / "receipt.json", reason="receipt_schema"))
                except BundleError as exc:
                    errors.append(_error(exc.reason, str(bdir.relative_to(base)), "receipt"))
                    continue
                aid = manifest["attempt_id"]
                ah = _hex(aid)
                receipt_path = base / "receipts" / f"{ah}.json"
                if not receipt_path.exists():
                    receipts_dir = base / "receipts"
                    receipts_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
                    t = receipts_dir / f".receipt-{ah}-{secrets.token_hex(8)}.tmp"
                    fd = os.open(str(t), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    try:
                        os.write(fd, _stored(receipt_obj))
                        os.fsync(fd)
                    finally:
                        os.close(fd)
                    try:
                        os.link(str(t), str(receipt_path))
                        _fsync_dir(receipts_dir)
                        add_action("receipt_published", receipt_obj["receipt_id"])
                    except FileExistsError:
                        try:
                            if receipt_path.read_bytes() != _stored(receipt_obj):
                                errors.append(_error("receipt_conflict", str(receipt_path.relative_to(base)), "receipt_published"))
                        except OSError:
                            errors.append(_error("io_error", str(receipt_path.relative_to(base)), "receipt_published"))
                    t.unlink(missing_ok=True)
                link_path = base / "attempt-bundles" / f"{ah}.json"
                if not link_path.exists() and len(bundle_dirs) == 1:
                    link = {
                        "schema": "ctxvm-attempt-bundle-link/v1",
                        "attempt_id": aid,
                        "bundle_id": manifest["bundle_id"],
                        "receipt_id": manifest["receipt_id"],
                        "link_id": _digest({"attempt_id": aid, "bundle_id": manifest["bundle_id"], "receipt_id": manifest["receipt_id"]}),
                        "published_at": _now(),
                    }
                    ldir = base / "attempt-bundles"
                    ldir.mkdir(mode=0o700, parents=True, exist_ok=True)
                    t = ldir / f".attempt-bundle-{ah}-{secrets.token_hex(8)}.tmp"
                    fd = os.open(str(t), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    try:
                        os.write(fd, _stored(link))
                        os.fsync(fd)
                    finally:
                        os.close(fd)
                    try:
                        os.link(str(t), str(link_path))
                        _fsync_dir(ldir)
                        add_action("bundle_linked", link["link_id"])
                    except FileExistsError:
                        try:
                            if link_path.read_bytes() != _stored(link):
                                errors.append(_error("bundle_link_mismatch", str(link_path.relative_to(base)), "bundle_linked"))
                        except OSError:
                            errors.append(_error("io_error", str(link_path.relative_to(base)), "bundle_linked"))
                    t.unlink(missing_ok=True)

    # D.6 steps 10-11: publish missing terminal admissions; compare existing admissions.
    for attempt_dir in sorted([p for p in (base / "bundles").iterdir() if p.is_dir()]) if (base / "bundles").is_dir() else []:
        for bdir in sorted([p for p in attempt_dir.iterdir() if p.is_dir()]):
            try:
                manifest = validate_manifest(_read_json(bdir / "manifest.json", reason="manifest_schema"))
            except BundleError as exc:
                errors.append(_error(exc.reason, str(bdir.relative_to(base)), "receipt_conflict"))
                continue
            bundle_id = manifest.get("bundle_id")
            attempt_id = manifest.get("attempt_id")
            if not isinstance(bundle_id, str) or not isinstance(attempt_id, str):
                continue
            ah = _hex(attempt_id)
            link_path = base / "attempt-bundles" / f"{ah}.json"
            receipt_path = base / "receipts" / f"{ah}.json"
            if not link_path.is_file() or not receipt_path.is_file():
                continue
            admission_path = base / "admissions" / f"{_hex(bundle_id)}.json"
            if admission_path.is_file():
                try:
                    existing = _read_json(admission_path, reason="io_error")
                    core = {k: v for k, v in existing.items() if k not in ("admission_id", "verified_at")}
                    expected_id = _digest(core)
                    if existing.get("admission_id") != expected_id or existing.get("bundle_id") != bundle_id:
                        errors.append(_error("receipt_conflict", str(admission_path.relative_to(base)), "receipt_conflict"))
                except BundleError as exc:
                    errors.append(_error(exc.reason, str(admission_path.relative_to(base)), "receipt_conflict"))
                continue
            try:
                result = verify_bundle(bdir, root, checkers=checkers)
            except BundleError as exc:
                errors.append(_error(exc.reason, str(bdir.relative_to(base)), "receipt_conflict"))
                continue
            if result.get("status") not in ("pass", "fail"):
                continue
            try:
                adm = record_admission(result, root)
                add_action("admission_published", adm.get("admission_id", _digest({"bundle_id": bundle_id})))
            except BundleError as exc:
                errors.append(_error(exc.reason, str(admission_path.relative_to(base)), "receipt_conflict"))

    # Terminalize intents lacking receipts, only with lock.
    intents_dir = base / "attempts"
    receipts_dir = base / "receipts"
    if intents_dir.is_dir():
        for ipath in sorted(intents_dir.glob("*.json")):
            ah = ipath.stem
            rpath = receipts_dir / f"{ah}.json"
            if rpath.exists():
                continue
            lock = _try_lock_nb(intents_dir / f"{ah}.lock")
            if lock is None:
                errors.append(_error("live_attempt", str(ipath.relative_to(base)), "intent_terminalized"))
                continue
            try:
                intent = _read_json(ipath, reason="intent_schema")
                proof = _lease.check_quiescence(
                    root, intent,
                    host_owner_dead=_owner_proof_for(owner_dead_proofs, intent))
                if not proof.proved:
                    errors.append(_error(
                        proof.reason if proof.reason in _ERROR_CODES else "live_attempt",
                        str(ipath.relative_to(base)), "intent_terminalized"))
                    continue
                rec = _terminal_receipt(intent, root)
                receipts_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
                t = receipts_dir / f".receipt-{ah}-{secrets.token_hex(8)}.tmp"
                fd = os.open(str(t), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                try:
                    os.write(fd, _stored(rec))
                    os.fsync(fd)
                finally:
                    os.close(fd)
                try:
                    os.link(str(t), str(rpath))
                    _fsync_dir(receipts_dir)
                    add_action("intent_terminalized", rec["receipt_id"])
                    add_action("receipt_published", rec["receipt_id"])
                except FileExistsError:
                    pass
                t.unlink(missing_ok=True)
            except BundleError as exc:
                errors.append(_error(exc.reason, str(ipath.relative_to(base)), "intent_terminalized"))
            finally:
                _unlock_fd(lock)

    try:
        rec = reconcile_run(root)
        add_action("counter_reconciled", rec["reconciliation_id"])
        errors.extend(rec.get("errors", []))
        warnings.extend(rec.get("warnings", []))
        reconciled_run_ids.add(rec.get("run_id"))
    except BundleError as exc:
        errors.append(_error(exc.reason, None, "counter_reconciled"))
        reconciled_run_ids.add(None)

    dedup_errors = _sort_entries(errors)
    dedup_warnings = _sort_entries(warnings)
    status = "failed" if any(e.get("code") in {"quarantine_conflict", "attempt_conflict", "receipt_conflict"} for e in dedup_errors) else \
             ("incomplete" if dedup_errors else "complete")
    finished = _now()
    core = {
        "schema": RECOVERY_RESULT_SCHEMA,
        "recovery_run_id": recovery_run_id,
        "recovery_nonce": nonce,
        "status": status,
        "started_at": started,
        "finished_at": finished,
        "actions": sorted({(a["kind"], a["id"]): a for a in actions if isinstance(a, dict)}.values(),
                          key=lambda a: (str(a.get("kind", "")), str(a.get("id", "")))),
        "quarantined": sorted(set(quarantined)),
        "reconciled_run_ids": sorted(reconciled_run_ids, key=lambda x: (0, "") if x is None else (1, str(x))),
        "errors": dedup_errors,
        "warnings": dedup_warnings,
    }
    recovery_id = _digest({
        "recovery_run_id": core["recovery_run_id"],
        "started_at": core["started_at"],
        "finished_at": core["finished_at"],
        "status": core["status"],
        "actions": core["actions"],
        "quarantined": core["quarantined"],
        "reconciled_run_ids": core["reconciled_run_ids"],
        "errors": core["errors"],
        "warnings": core["warnings"],
    })
    return dict(core, recovery_id=recovery_id)
