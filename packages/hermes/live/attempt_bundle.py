"""Step 1 AttemptBundle freeze, verifier, receipt verification, and admission.

Pure plugin/tool module. No live-path wiring, receipt minting, lease authority, or public export lives
here. Mandatory checks that need an external oracle (trace schema, replay, coverage) are injected; absent
or failing oracles fail closed, so no bundle is admitted without evidence.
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
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

try:  # package import first: share registries with the adapter
    from live import canonical_store as _cs
    from live import session_context as _sc
    from live.shadow_schema import SCHEMA as SHADOW_SCHEMA, validate_record as validate_shadow
except ImportError:  # flat fallback
    import canonical_store as _cs  # type: ignore[no-redef]
    import session_context as _sc  # type: ignore[no-redef]
    from shadow_schema import SCHEMA as SHADOW_SCHEMA  # type: ignore[no-redef]
    from shadow_schema import validate_record as validate_shadow  # type: ignore[no-redef]

__all__ = [
    "BUNDLE_SCHEMA", "RECEIPT_SCHEMA", "MANIFEST_SCHEMA", "ADMISSION_SCHEMA",
    "VERIFICATION_SCHEMA", "RECEIPT_VERIFICATION_SCHEMA", "REVISED",
    "VERIFIER_VERSION", "CONTRACT_VERSION", "CHECK_IDS", "FREEZE_MEMBERS",
    "BundleError", "freeze_bundle", "verify_bundle_internal", "verify_bundle_record_set",
    "verify_bundle", "verify_receipt", "read_receipt", "verify_receipt_timing",
    "reconcile_run", "record_admission", "quarantine_temp", "recover_store",
]

BUNDLE_SCHEMA = "ctxvm-attempt-bundle/v1"
RECEIPT_SCHEMA = "ctxvm-attempt-receipt/v1"
MANIFEST_SCHEMA = BUNDLE_SCHEMA
ADMISSION_SCHEMA = "ctxvm-attempt-admission/v1"
VERIFICATION_SCHEMA = "ctxvm-bundle-verification/v1"
RECEIPT_VERIFICATION_SCHEMA = "ctxvm-receipt-verification/v1"
RECONCILIATION_SCHEMA = "ctxvm-run-reconciliation/v1"
QUARANTINE_RESULT_SCHEMA = "ctxvm-quarantine-result/v1"
RECOVERY_RESULT_SCHEMA = "ctxvm-recovery-result/v1"
VERIFIER_VERSION = "1.0.0"
CONTRACT_VERSION = BUNDLE_SCHEMA

_DIGEST64 = re.compile(r"^sha256:[0-9a-f]{64}$")
_DIGEST32 = re.compile(r"^sha256:[0-9a-f]{32}$")
_SEMVER = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_NONCE = re.compile(r"^[0-9a-f]{16}$")
_REASON = re.compile(r"^[a-z_]+$")
_QUARANTINE_REASONS = {"operator_resolved", "invalid_temp", "orphan_temp", "conflict_temp"}
_SHAPES = {"read-once-pressure", "deliberate-later-reread", "dependency-chain"}
_OUTCOMES = {"not_invoked", "unbound", "rejected", "written"}
_REJECTIONS = {
    "writer_lock_busy", "invalid_session_context", "stale_generation", "lease_missing",
    "lease_stale", "page_key_missing", "page_id_collision", "shadow_schema", "bundle_freeze",
    "preflight", "auth_model", "model_provider", "route_mismatch", "io_error", "interrupted",
}
_FAILED_GATES = {
    "trace_schema", "replay", "coverage", "shadow_schema", "session_purity", "route",
    "fallback", "config", "lease", "fixture", "writer", "bundle_freeze", "attempt_interrupted",
}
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
}
_WARNING_CODES = {"mirror_failed", "optional_stdout_missing", "optional_stderr_missing",
                  "timing_skew", "legacy_projection"}
_LOCK = threading.RLock()


class BundleError(ValueError):
    """Finite reason-coded validation/IO failure."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason if reason in _ERROR_CODES else "io_error"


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
    return {"code": code, "path": path, "message": _finite_message(check_id, code)}


def _check(check_id: str, ok: bool, code: str = "io_error", mandatory: bool = True,
           skipped: bool = False) -> Dict[str, Any]:
    status = "skip" if skipped else ("pass" if ok and not skipped else "fail")
    if skipped and mandatory:
        status = "fail"  # a skipped mandatory check is invalid
    return {"id": check_id, "status": status, "mandatory": mandatory,
            "error_code": None if status == "pass" else code}


def _sort_entries(entries: Sequence[Dict[str, Any]]) -> list:
    def key(item: Dict[str, Any]):
        path = item.get("path")
        return (item.get("code", ""), (0, "") if path is None else (1, str(path)),
                item.get("message", ""))
    return sorted({(item.get("code"), item.get("path"), item.get("message")): item
                   for item in entries}.values(), key=key)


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


import unicodedata  # noqa: E402  (kept near use to avoid import-order noise)


def _validate_int(value: Any, *, minimum: int = 0, maximum: Optional[int] = None) -> bool:
    return (isinstance(value, int) and not isinstance(value, bool)
            and value >= minimum and (maximum is None or value <= maximum))


def _validate_timestamp(value: Any) -> bool:
    return isinstance(value, str) and bool(_TIMESTAMP.fullmatch(value))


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
    verify_receipt_timing(value)
    verify_outcome_invariants(value)
    core = {key: item for key, item in value.items() if key != "receipt_id"}
    if value["receipt_id"] != _digest(core):
        raise BundleError("receipt_digest")
    return dict(value)


def verify_receipt_timing(receipt: Any) -> bool:
    """Pure timing law: started<=ended and total=sum of stages."""
    try:
        started, ended = receipt["started_at"], receipt["ended_at"]
        if not (_validate_timestamp(started) and _validate_timestamp(ended)) or started > ended:
            return False
        timings = receipt["timings"]
        return (timings["total_ms"] == timings["preflight_ms"] + timings["attempt_ms"]
                + timings["freeze_ms"])
    except Exception:
        return False


def verify_outcome_invariants(receipt: Mapping[str, Any]) -> bool:
    """Pure B.3 outcome/count invariants."""
    counts, timings = receipt["counts"], receipt["timings"]
    outcome = receipt["outcome"]
    if outcome == "not_invoked":
        ok = (counts["plan_attempts"] == 0 and counts["records_written"] == 0
              and counts["unbound"] == 0 and counts["rejected"] == 0
              and all(counts[key] == 0 for key in _COUNT_KEYS[4:]) and timings["freeze_ms"] == 0)
    elif outcome == "unbound":
        ok = (counts["plan_attempts"] >= 1 and counts["records_written"] == 0
              and counts["unbound"] >= 1 and all(counts[key] == 0 for key in _COUNT_KEYS[4:])
              and timings["freeze_ms"] == 0)
    elif outcome == "rejected":
        ok = bool(receipt["rejection_reason"]) and bool(
            counts["rejected"] >= 1 or receipt["failed_gates"]
            or receipt["auth_model_failure"] or receipt["model_provider_failure"])
    else:
        ok = counts["records_written"] >= 1 and receipt["rejection_reason"] is None
    if not ok:
        raise BundleError("receipt_outcome")
    return True


def validate_manifest(value: Any) -> Dict[str, Any]:
    """Validate manifest.json including recomputed bundle_id."""
    if not isinstance(value, dict):
        raise BundleError("manifest_schema")
    top = set(_manifest_core_fields()) | {"bundle_id"}
    if set(value) != top or value.get("schema") != MANIFEST_SCHEMA:
        raise BundleError("manifest_schema")
    if not isinstance(value.get("bundle_id"), str) or not _DIGEST64.fullmatch(value["bundle_id"]):
        raise BundleError("manifest_digest")
    _validate_manifest_core(value)
    if value["bundle_id"] != _digest(_manifest_core_fields_value(value)):
        raise BundleError("manifest_digest")
    return dict(value)


def _manifest_core_fields() -> Sequence[str]:
    return ("schema", "created_at", "attempt_id", "receipt_id", "session_context_hash",
            "experiment", "verifier_version", "lease_id", "generation", "members")


def _manifest_core_fields_value(value: Mapping[str, Any]) -> Dict[str, Any]:
    return {key: value[key] for key in _manifest_core_fields()}


def _validate_manifest_core(value: Mapping[str, Any]) -> None:
    if not _validate_timestamp(value.get("created_at")):
        raise BundleError("manifest_schema")
    for field in ("attempt_id", "receipt_id", "session_context_hash"):
        if not isinstance(value.get(field), str) or not _DIGEST64.fullmatch(value[field]):
            raise BundleError("manifest_schema")
    if not isinstance(value.get("experiment"), bool) or value.get("verifier_version") != VERIFIER_VERSION:
        raise BundleError("manifest_schema")
    lease_id = value.get("lease_id")
    if lease_id is not None and (not isinstance(lease_id, str) or not _DIGEST32.fullmatch(lease_id)):
        raise BundleError("manifest_schema")
    if not _validate_int(value.get("generation"), minimum=1, maximum=2 ** 63 - 1):
        raise BundleError("manifest_schema")
    members = value.get("members")
    if not isinstance(members, list):
        raise BundleError("manifest_schema")
    paths = [member.get("path") for member in members if isinstance(member, dict)]
    if (len(paths) != len(members) or paths != sorted(paths)
            or any(not _safe_relative_path(path) for path in paths)):
        raise BundleError("manifest_schema")
    for member in members:
        if set(member) != {"path", "bytes", "sha256", "required", "visibility"}:
            raise BundleError("manifest_schema")
        if not _validate_int(member["bytes"]) or not isinstance(member["sha256"], str) or \
                not _HEX64.fullmatch(member["sha256"]):
            raise BundleError("manifest_schema")
        if not isinstance(member["required"], bool) or member["visibility"] not in ("private", "public"):
            raise BundleError("manifest_schema")


def validate_route_proof(value: Any) -> Dict[str, Any]:
    top = {"schema", "session_context_hash", "requested_model", "observed_model",
           "requested_provider", "observed_provider", "source", "exact_match", "fallback_active",
           "host_build", "plugin_version", "lease_proof"}
    if not isinstance(value, dict) or set(value) != top or value.get("schema") != "ctxvm-route-proof/v1":
        raise BundleError("route_mismatch")
    for field in ("requested_model", "observed_model", "requested_provider", "observed_provider"):
        if not isinstance(value.get(field), str) or not value[field]:
            raise BundleError("route_mismatch")
    if value.get("source") not in {"session_store", "gateway_status", "request_hook", "runner_receipt"}:
        raise BundleError("route_mismatch")
    if not isinstance(value.get("exact_match"), bool) or not isinstance(value.get("fallback_active"), bool):
        raise BundleError("route_mismatch")
    if not isinstance(value.get("host_build"), str) or not re.fullmatch(r"git:[0-9a-f]{40}", value["host_build"]):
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
        if not isinstance(proof.get("host_build"), str) or not re.fullmatch(r"git:[0-9a-f]{40}", proof["host_build"]):
            raise BundleError("lease_stale")
    return dict(value)


def validate_effective_config(value: Any) -> Dict[str, Any]:
    top = {"schema", "session_context_hash", "values", "ordered_values", "effective_config_hash"}
    if not isinstance(value, dict) or set(value) != top or \
            value.get("schema") != "ctxvm-effective-config/v1":
        raise BundleError("config_hash")
    if not isinstance(value.get("session_context_hash"), str) or not _DIGEST64.fullmatch(value["session_context_hash"]):
        raise BundleError("config_hash")
    values, ordered = value.get("values"), value.get("ordered_values")
    if not isinstance(values, dict) or not isinstance(ordered, list) or len(ordered) != 16:
        raise BundleError("config_hash")
    if ordered != [values[name] for name in [
            "session_context_schema", "host_capability_schema", "resolver_version", "host_build",
            "plugin_version", "profile_id", "engine", "budget_tokens", "selection_mode",
            "shadow_selection", "stub_mode", "trace_dir_id", "hook_timeout_ms",
            "hook_dispatch_mode", "fallback_provider_digest", "fallback_model_digest"]]:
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


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BundleError("io_error") from exc
    if not isinstance(value, dict):
        raise BundleError("io_error")
    return value


def _sha256_file(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        raise BundleError("io_error") from exc


def _record_map(bundle: Path) -> Dict[str, str]:
    records: Dict[str, str] = {}
    directory = bundle / "records"
    if not directory.is_dir():
        return records
    for path in sorted(directory.glob("*.json")):
        try:
            envelope = _read_json(path)
            validated = _cs.canonical_record_bytes(envelope)
            if path.read_bytes() != validated:
                raise BundleError("canonical_record_mismatch")
            rid = envelope["record_id"]
            if not isinstance(rid, str) or not _DIGEST64.fullmatch(rid):
                raise BundleError("canonical_record_schema")
            records[rid] = _sha256_file(path)
        except (_cs.CanonicalRecordError, _sc.SessionContextError) as exc:
            raise BundleError("canonical_record_schema") from exc
    return records


def verify_bundle_record_set(bundle_path: Any, store_root: Any) -> Dict[str, Any]:
    """Pure bundled-record vs canonical-store comparison (no link/receipt required)."""
    bundle, root = Path(bundle_path), Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    bundled = _record_map(bundle)
    stored: Dict[str, str] = {}
    sessions = root / "ctxvm-shadow" / "sessions"
    if sessions.is_dir():
        for path in sorted(sessions.rglob("*.json")):
            if path.parent.name == "records":
                rid = path.stem
                if _HEX64.fullmatch(rid):
                    stored["sha256:" + rid] = _sha256_file(path)
    if bundled != stored:
        raise BundleError("canonical_record_mismatch")
    return {"schema": "ctxvm-record-set-verification/v1", "records": dict(sorted(bundled.items()))}


def _verification_result(bundle_id: Optional[str], checks: Sequence[Dict[str, Any]],
                         errors: Sequence[Dict[str, Any]], warnings: Sequence[Dict[str, Any]],
                         *, incomplete: bool = False) -> Dict[str, Any]:
    ordered = sorted(checks, key=lambda item: item["id"])
    mandatory_bad = [item for item in ordered if item["mandatory"]
                     and item["status"] in ("fail", "skip")]
    if incomplete and not errors:
        status = "incomplete"
    elif mandatory_bad or errors:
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


def verify_bundle_internal(path: Any, *, checkers: Optional[Mapping[str, Checker]] = None) -> Dict[str, Any]:
    """Validate only the immutable bundle; no external store state is read."""
    bundle = Path(path)
    checkers = dict(checkers or {})
    checks: list = []
    errors: list = []
    warnings: list = []
    manifest: Optional[Dict[str, Any]] = None
    receipt: Optional[Dict[str, Any]] = None
    members: Dict[str, bytes] = {}
    try:
        manifest = validate_manifest(_read_json(bundle / "manifest.json"))
        checks.append(_check("manifest_schema", True))
        checks.append(_check("bundle_digest", True))
    except BundleError as exc:
        checks.append(_check("manifest_schema", False, exc.reason))
        checks.append(_check("bundle_digest", False, exc.reason))
        errors.append(_error(exc.reason, "manifest.json", "manifest_schema"))
        return _verification_result(None, checks, errors, warnings)

    missing = [item["path"] for item in manifest["members"] if not (bundle / item["path"]).is_file()]
    if missing:
        checks.append(_check("required_members", False, "member_missing"))
        errors.append(_error("member_missing", missing[0], "required_members"))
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
    checks.append(_check("member_digests", digest_ok, "member_digest"))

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

    try:
        context = _sc.parse_session_context(json.loads(members["session-context.json"].decode("utf-8")))
        if context is None or _sc.session_context_hash(context) != manifest["session_context_hash"]:
            raise BundleError("session_context_hash")
        checks.append(_check("session_context", True))
    except (BundleError, _sc.SessionContextError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "session_context_schema"
        checks.append(_check("session_context", False, code))
        errors.append(_error(code, "session-context.json", "session_context"))

    try:
        records = _record_map(bundle)
        for path in sorted((bundle / "records").glob("*.json")):
            envelope = json.loads(path.read_text(encoding="utf-8"))
            if (envelope.get("attempt_id") != manifest["attempt_id"]
                    or envelope.get("session_context_hash") != manifest["session_context_hash"]):
                raise BundleError("canonical_record_mismatch")
        checks.append(_check("canonical_records", True))
    except (BundleError, _sc.SessionContextError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "canonical_record_schema"
        checks.append(_check("canonical_records", False, code))
        errors.append(_error(code, "records", "canonical_records"))
        records = {}

    try:
        route = validate_route_proof(json.loads(members["route-proof.json"].decode("utf-8")))
        checks.append(_check("route", route["exact_match"] is True, "route_mismatch"))
        checks.append(_check("fallback", route["fallback_active"] is False, "fallback_active"))
        if not route["exact_match"]:
            errors.append(_error("route_mismatch", "route-proof.json", "route"))
        if route["fallback_active"]:
            errors.append(_error("fallback_active", "route-proof.json", "fallback"))
        if route["session_context_hash"] != manifest["session_context_hash"]:
            raise BundleError("session_context_hash")
        lease_ok = (route["lease_proof"] is not None) if manifest["experiment"] else \
                   (route["lease_proof"] is None)
        checks.append(_check("lease", lease_ok, "lease_missing", mandatory=manifest["experiment"]))
        if not lease_ok:
            errors.append(_error("lease_missing" if manifest["experiment"] else "lease_stale",
                                 "route-proof.json", "lease"))
    except (BundleError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "route_mismatch"
        checks.append(_check("route", False, code))
        checks.append(_check("fallback", False, code))
        checks.append(_check("lease", False, code, mandatory=manifest["experiment"]))
        errors.append(_error(code, "route-proof.json", "route"))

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

    try:
        receipt = validate_receipt(json.loads(members["receipt.json"].decode("utf-8")))
        ok = (receipt["outcome"] == "written" and receipt["receipt_id"] == manifest["receipt_id"]
              and len(records) == receipt["counts"]["records_written"])
        checks.append(_check("receipt", ok, "receipt_mismatch"))
        if not ok:
            errors.append(_error("receipt_mismatch", "receipt.json", "receipt"))
    except (BundleError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        code = exc.reason if isinstance(exc, BundleError) else "receipt_schema"
        checks.append(_check("receipt", False, code))
        errors.append(_error(code, "receipt.json", "receipt"))

    if "fixture-manifest.json" in members:
        try:
            fixture = validate_fixture_manifest(json.loads(members["fixture-manifest.json"].decode("utf-8")))
            prompt = members.get("prompt.txt", b"")
            ok = hashlib.sha256(prompt).hexdigest() == _hex(fixture["prompt_sha256"])
            checks.append(_check("fixture", True, "fixture_schema"))
            checks.append(_check("prompt", ok, "prompt_hash"))
            if not ok:
                errors.append(_error("prompt_hash", "prompt.txt", "prompt"))
        except (BundleError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            code = exc.reason if isinstance(exc, BundleError) else "fixture_schema"
            checks.append(_check("fixture", False, code))
            checks.append(_check("prompt", False, code))
            errors.append(_error(code, "fixture-manifest.json", "fixture"))
    else:
        checks.append(_check("fixture", True, "fixture_schema", mandatory=False, skipped=True))
        checks.append(_check("prompt", True, "prompt_hash", mandatory=False, skipped=True))

    return _verification_result(manifest["bundle_id"], checks, errors, warnings)


_VISIBILITY = {
    "trace.jsonl": "private", "coverage.json": "public", "shadow-delta.jsonl": "public",
    "route-proof.json": "public", "effective-config.json": "public", "receipt.json": "public",
    "session-context.json": "private",
}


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
        if not _safe_relative_path(name) or name == "manifest.json" or not isinstance(raw, bytes):
            raise BundleError("member_missing")
        prepared[name] = raw
    for required in FREEZE_MEMBERS:
        if required not in prepared:
            raise BundleError("member_missing")
    if _hex(receipt_value["attempt_id"]) != _hex(str(attempt_id)):
        raise BundleError("attempt_id")
    context_hash = _sc.session_context_hash(context)
    member_entries = [{
        "path": name, "bytes": len(prepared[name]),
        "sha256": hashlib.sha256(prepared[name]).hexdigest(),
        "required": True, "visibility": _VISIBILITY.get(name, "private"),
    } for name in sorted(prepared)]
    manifest_core = {
        "schema": MANIFEST_SCHEMA, "created_at": _now(), "attempt_id": receipt_value["attempt_id"],
        "receipt_id": receipt_value["receipt_id"], "session_context_hash": context_hash,
        "experiment": receipt_value["run_id"] is not None, "verifier_version": verifier_version,
        "lease_id": receipt_value["run_id"], "generation": context.generation,
        "members": member_entries,
    }
    bundle_id = _digest(manifest_core)
    manifest = dict(manifest_core, bundle_id=bundle_id)
    validate_manifest(manifest)
    attempt_hex = _hex(receipt_value["attempt_id"])
    bundle_hex = _hex(bundle_id)
    parent = root / "ctxvm-shadow" / "bundles"
    final = parent / attempt_hex / bundle_hex
    nonce = secrets.token_hex(8)
    if not _NONCE.fullmatch(nonce):
        raise BundleError("io_error")
    staging = parent / f".staging-{attempt_hex}-{bundle_hex}-{nonce}"
    lock_path = parent / ".publish.lock"
    try:
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(parent, 0o700)
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            if final.exists():
                existing = validate_manifest(_read_json(final / "manifest.json"))
                if existing != manifest or any(
                        (final / name).read_bytes() != raw for name, raw in prepared.items()):
                    raise BundleError("bundle_conflict")
                return {"bundle_id": bundle_id, "path": str(final), "duplicate": True}
            staging.mkdir(mode=0o700, parents=False)
            for name, raw in prepared.items():
                path = staging / name
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                sfd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                try:
                    os.fchmod(sfd, 0o600)
                    os.write(sfd, raw)
                    os.fsync(sfd)
                finally:
                    os.close(sfd)
            (staging / "manifest.json").write_bytes(_stored(manifest))
            os.chmod(staging / "manifest.json", 0o600)
            final.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.rename(str(staging), str(final))  # protected by .publish.lock + existence preflight
            try:
                dfd = os.open(str(parent), os.O_RDONLY)
                try:
                    os.fsync(dfd)
                finally:
                    os.close(dfd)
            except OSError:
                pass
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
    incomplete = result["status"] == "incomplete"
    bundle_id = result["bundle_id"]
    if bundle_id is None:
        return result
    try:
        manifest = validate_manifest(_read_json(bundle / "manifest.json"))
        receipt = validate_receipt(json.loads((bundle / "receipt.json").read_text(encoding="utf-8")))
        attempt_hex, bundle_hex = _hex(receipt["attempt_id"]), _hex(bundle_id)
        intent_path = root / "ctxvm-shadow" / "attempts" / f"{attempt_hex}.json"
        link_path = root / "ctxvm-shadow" / "attempt-bundles" / f"{attempt_hex}.json"
        store_receipt = root / "ctxvm-shadow" / "receipts" / f"{attempt_hex}.json"
        if not intent_path.is_file():
            incomplete = True
            checks.append(_check("attempt_intent", False, "intent_missing", skipped=True))
        else:
            intent = _read_json(intent_path)
            if intent.get("attempt_id") != receipt["attempt_id"]:
                errors.append(_error("intent_mismatch", "attempts", "attempt_intent"))
            checks.append(_check("attempt_intent", intent.get("attempt_id") == receipt["attempt_id"],
                                 "intent_mismatch"))
        if not link_path.is_file():
            incomplete = True
            checks.append(_check("bundle_link", False, "bundle_link_missing", skipped=True))
        else:
            link = _read_json(link_path)
            expected_link = _digest({"attempt_id": receipt["attempt_id"],
                                     "bundle_id": bundle_id, "receipt_id": receipt["receipt_id"]})
            ok = (link.get("link_id") == expected_link and link.get("receipt_id") == receipt["receipt_id"]
                  and link.get("bundle_id") == bundle_id)
            checks.append(_check("bundle_link", ok, "bundle_link_mismatch"))
            if not ok:
                errors.append(_error("bundle_link_mismatch", "attempt-bundles", "bundle_link"))
        if not store_receipt.is_file():
            incomplete = True
            checks.append(_check("receipt_store", False, "receipt_missing", skipped=True))
        else:
            ok = store_receipt.read_bytes() == (bundle / "receipt.json").read_bytes()
            checks.append(_check("receipt_store", ok, "receipt_mismatch"))
            if not ok:
                errors.append(_error("receipt_mismatch", "receipts", "receipt_store"))
        verify_bundle_record_set(bundle, root)
        checks.append(_check("canonical_records", True, "canonical_record_mismatch"))
    except BundleError as exc:
        if exc.reason in {"intent_missing", "bundle_link_missing", "receipt_missing"}:
            incomplete = True
        else:
            errors.append(_error(exc.reason, None, "receipt_store"))
    return _verification_result(bundle_id, checks, errors, result["warnings"], incomplete=incomplete)


def verify_receipt(path: Any, store_root: Any) -> Dict[str, Any]:
    """Pure receipt verifier; bundle_id is null for non-written outcomes."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    errors: list = []
    checks: list = []
    try:
        receipt = validate_receipt(_read_json(Path(path)))
        checks.append(_check("receipt", True))
        intent = root / "ctxvm-shadow" / "attempts" / f"{_hex(receipt['attempt_id'])}.json"
        if not intent.is_file():
            raise BundleError("intent_missing")
        if _read_json(intent).get("attempt_id") != receipt["attempt_id"]:
            raise BundleError("intent_mismatch")
        checks.append(_check("attempt_intent", True))
        bundle_id = None
        if receipt["outcome"] == "written":
            link_path = root / "ctxvm-shadow" / "attempt-bundles" / f"{_hex(receipt['attempt_id'])}.json"
            if not link_path.is_file():
                checks.append(_check("bundle_link", False, "bundle_link_missing", skipped=True))
                return {
                    "schema": RECEIPT_VERIFICATION_SCHEMA, "receipt_id": receipt["receipt_id"],
                    "attempt_id": receipt["attempt_id"], "bundle_id": None,
                    "outcome": receipt["outcome"], "status": "incomplete", "errors": errors,
                    "warnings": [], "checked_at": _now(),
                }
            link = _read_json(link_path)
            bundle_id = link.get("bundle_id")
            checks.append(_check("bundle_link", True))
    except BundleError as exc:
        checks.append(_check("receipt", False, exc.reason))
        errors.append(_error(exc.reason, None, "receipt"))
        return {
            "schema": RECEIPT_VERIFICATION_SCHEMA, "receipt_id": None, "attempt_id": None,
            "bundle_id": None, "outcome": None, "status": "invalid", "errors": _sort_entries(errors),
            "warnings": [], "checked_at": _now(),
        }
    status = "valid" if all(item["status"] == "pass" for item in checks) else "invalid"
    return {
        "schema": RECEIPT_VERIFICATION_SCHEMA, "receipt_id": receipt["receipt_id"],
        "attempt_id": receipt["attempt_id"], "bundle_id": bundle_id, "outcome": receipt["outcome"],
        "status": status, "errors": _sort_entries(errors), "warnings": [], "checked_at": _now(),
    }


def read_receipt(store_root: Any, attempt_id: Any) -> Dict[str, Any]:
    """Resolve a durable receipt and verify it; never reads a live sidecar."""
    root = Path(store_root)
    path = root / "ctxvm-shadow" / "receipts" / f"{_hex(str(attempt_id))}.json"
    return verify_receipt(path, root)


def record_admission(result: Mapping[str, Any], store_root: Any) -> Dict[str, Any]:
    """Persist only a terminal pass/fail full-verification result, create-if-absent."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    if result.get("schema") != VERIFICATION_SCHEMA or result.get("status") not in ("pass", "fail"):
        raise BundleError("receipt_outcome")
    bundle_id = result.get("bundle_id")
    if not isinstance(bundle_id, str) or not _DIGEST64.fullmatch(bundle_id):
        raise BundleError("bundle_conflict")
    core = {
        "schema": ADMISSION_SCHEMA, "bundle_id": bundle_id, "verifier_version": VERIFIER_VERSION,
        "contract_version": CONTRACT_VERSION, "status": result["status"],
        "admissible": result["status"] == "pass", "checks": result["checks"],
        "errors": result["errors"], "warnings": result["warnings"],
        "recovery_required": bool(result.get("recovery_required")),
    }
    admission_id = _digest(core)
    admission = dict(core, admission_id=admission_id, verified_at=_now())
    directory = root / "ctxvm-shadow" / "admissions"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    final = directory / f"{_hex(bundle_id)}.json"
    nonce = secrets.token_hex(8)
    temp = directory / f".admission-{_hex(bundle_id)}-{nonce}.tmp"
    tfd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchmod(tfd, 0o600)
        os.write(tfd, _stored(admission))
        os.fsync(tfd)
    finally:
        os.close(tfd)
    try:
        os.link(str(temp), str(final))
    except FileExistsError:
        temp.unlink(missing_ok=True)
        existing = _read_json(final)
        existing_core = {key: item for key, item in existing.items()
                         if key not in ("admission_id", "verified_at")}
        if existing_core == core and existing.get("admission_id") == admission_id:
            return dict(existing)
        raise BundleError("receipt_conflict")
    temp.unlink(missing_ok=True)
    try:
        dfd = os.open(str(directory), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass
    return dict(admission)


def reconcile_run(store_root: Any, run_id: Optional[str] = None) -> Dict[str, Any]:
    """Pure durable-store reconciliation; live sidecars are never read."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise BundleError("usage")
    if run_id is not None and (not isinstance(run_id, str) or not _DIGEST32.fullmatch(run_id)):
        raise BundleError("usage")
    base = root / "ctxvm-shadow"
    intent_ids, receipt_ids, link_ids, record_ids, bundle_ids, admission_ids = ([] for _ in range(6))
    errors: list = []
    counts = {key: 0 for key in (
        "attempts_started", "attempts_not_invoked", "attempts_unbound", "attempts_rejected",
        "attempts_written", "attempts_admitted", "plan_attempts", "records_written", "selections",
        "dropped_records", "dropped_pages", "page_opportunities", "later_tool_recall_opportunities",
        "later_identifier_scan_opportunities", "never_observed_opportunities",
        "ambiguous_opportunities")}
    intents = base / "attempts"
    if intents.is_dir():
        for path in sorted(intents.glob("*.json")):
            intent_ids.append("sha256:" + path.stem)
            if not (base / "receipts" / path.name).is_file():
                errors.append(_error("intent_missing", str(path.relative_to(base)), "attempt_intent"))
    receipts = base / "receipts"
    if receipts.is_dir():
        for path in sorted(receipts.glob("*.json")):
            receipt_ids.append("sha256:" + path.stem)
            try:
                receipt = validate_receipt(_read_json(path))
                counts["attempts_" + receipt["outcome"]] += 1
                for key in _COUNT_KEYS:
                    if key in counts:
                        counts[key] += receipt["counts"][key]
            except BundleError as exc:
                errors.append(_error(exc.reason, str(path.relative_to(base)), "receipt"))
    for folder, target in (("attempt-bundles", link_ids), ("admissions", admission_ids)):
        directory = base / folder
        if directory.is_dir():
            target.extend("sha256:" + path.stem for path in sorted(directory.glob("*.json")))
    sessions = base / "sessions"
    if sessions.is_dir():
        record_ids.extend("sha256:" + path.stem for path in sorted(sessions.rglob("*.json"))
                          if path.parent.name == "records")
    bundles = base / "bundles"
    if bundles.is_dir():
        bundle_ids.extend(sorted({"sha256:" + path.name
                                  for path in bundles.glob("*/")
                                  if (path / "manifest.json").is_file()}))
    counts["attempts_admitted"] = len(set(
        _hex(item) for item in admission_ids if _hex(item) in {_hex(link) for link in link_ids}))
    core = {
        "schema": RECONCILIATION_SCHEMA, "run_id": run_id, "counts": counts,
        "intent_ids": sorted(set(intent_ids)), "receipt_ids": sorted(set(receipt_ids)),
        "bundle_link_ids": sorted(set(link_ids)), "record_ids": sorted(set(record_ids)),
        "bundle_ids": sorted(set(bundle_ids)), "admission_ids": sorted(set(admission_ids)),
        "errors": _sort_entries(errors), "warnings": [],
    }
    reconciliation_id = _digest(core)
    return dict(core, reconciliation_id=reconciliation_id, checked_at=_now())


def _publish_marker(directory: Path, name: str, marker: Mapping[str, Any]) -> None:
    """Create-if-absent JSON marker publication with fsync, hard-link, unlink, dir fsync."""
    final = directory / name
    nonce = secrets.token_hex(8)
    temp = directory / f".{Path(name).stem}-{nonce}.tmp"
    fd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, _stored(marker))
        os.fsync(fd)
    finally:
        os.close(fd)
    try:
        os.link(str(temp), str(final))
    except FileExistsError:
        temp.unlink(missing_ok=True)
        if _read_json(final) != dict(marker):
            raise BundleError("quarantine_conflict")
        return
    temp.unlink(missing_ok=True)
    try:
        dfd = os.open(str(directory), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


def quarantine_temp(store_root: Any, temp_path: Any, reason: str,
                    *, host_quiescent: bool = False) -> Dict[str, Any]:
    """Explicitly quarantine one temp artifact without deleting evidence."""
    root = Path(store_root).resolve()
    source = Path(temp_path).resolve()
    if not root.is_dir() or not source.is_file() or root not in source.parents:
        raise BundleError("quarantine_path")
    if source.is_symlink() or reason not in _QUARANTINE_REASONS:
        raise BundleError("quarantine_path")
    if not re.search(r"[0-9a-f]{64}", source.name):
        raise BundleError("quarantine_path")
    quarantine = root / "ctxvm-shadow" / "quarantine"
    quarantine.mkdir(mode=0o700, parents=True, exist_ok=True)
    artifact_id = _digest(str(source.relative_to(root)))
    artifact_hex = _hex(artifact_id)
    lock_path = quarantine / ".lock"
    lfd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    fcntl.flock(lfd, fcntl.LOCK_EX)
    try:
        pending = {"schema": "ctxvm-quarantine-pending/v1", "artifact_id": artifact_id,
                   "target_name_hash": _digest(source.name), "reason": reason,
                   "quarantined_at": _now(), "operator_id_hash": _digest("ctxvm-recovery/v1")}
        _publish_marker(quarantine, f"{artifact_hex}.pending.json", pending)
        target_dir = quarantine / artifact_hex
        target_dir.mkdir(mode=0o700, exist_ok=True)
        target = target_dir / source.name
        if target.exists():
            raise BundleError("quarantine_conflict")
        os.rename(str(source), str(target))
        marker = {"schema": "ctxvm-quarantine-marker/v1", "artifact_id": artifact_id,
                  "original_name_hash": _digest(source.name), "reason": reason,
                  "quarantined_at": pending["quarantined_at"],
                  "operator_id_hash": pending["operator_id_hash"]}
        _publish_marker(quarantine, f"{artifact_hex}.json", marker)
    finally:
        fcntl.flock(lfd, fcntl.LOCK_UN)
        os.close(lfd)
    return {"schema": QUARANTINE_RESULT_SCHEMA, "artifact_id": artifact_id,
            "status": "quarantined", "quarantined_at": _now(), "errors": [], "warnings": []}


def _terminal_receipt(intent: Mapping[str, Any], store_root: Path) -> Dict[str, Any]:
    """Build the deterministic interrupted rejection receipt for a still-live intent."""
    core = {
        "schema": RECEIPT_SCHEMA, "attempt_id": intent["attempt_id"], "run_id": intent.get("run_id"),
        "attempt": intent["attempt"], "shape": intent["shape"], "outcome": "rejected",
        "rejection_reason": "interrupted", "started_at": intent["started_at"],
        "ended_at": intent["started_at"], "rc": 124, "auth_model_failure": False,
        "model_provider_failure": False, "failed_gates": ["attempt_interrupted"],
        "counts": {key: 0 for key in _COUNT_KEYS},
        "timings": {key: 0 for key in _TIMING_KEYS},
    }
    core["counts"]["rejected"] = 1
    core["plan_attempts"] = 1
    return dict(core, receipt_id=_digest(core))


def recover_store(store_root: Any) -> Dict[str, Any]:
    """Explicit idempotent recovery with a deterministic result; unresolved evidence stays incomplete."""
    root = Path(store_root).resolve()
    if not root.is_dir():
        raise BundleError("usage")
    started = _now()
    nonce = secrets.token_hex(8)
    store_root_id = _digest(str(root))
    recovery_run_id = _digest({"started_at": started, "store_root_id": store_root_id,
                               "recovery_nonce": nonce})
    base = root / "ctxvm-shadow"
    actions: list = []
    errors: list = []
    warnings: list = []
    quarantined: list = []
    # Promote temp artifacts whose identical final artifact is already durable.
    for temp in sorted(base.rglob("*.tmp")):
        final = temp.with_name(temp.name.split("-", 2)[-1]) if temp.name.startswith(".") else None
        if final is not None and final.exists() and final.read_bytes() == temp.read_bytes():
            temp.unlink(missing_ok=True)
            actions.append({"kind": "temp_promoted", "id": _digest(str(temp.relative_to(base)))})
        else:
            errors.append(_error("unresolved_temp", str(temp.relative_to(base)), "temp_promoted"))
    # Terminalize intents lacking a durable receipt.
    intents = base / "attempts"
    receipts = base / "receipts"
    if intents.is_dir():
        for path in sorted(intents.glob("*.json")):
            if (receipts / path.name).is_file():
                continue
            receipt = _terminal_receipt(_read_json(path), root)
            receipts.mkdir(mode=0o700, parents=True, exist_ok=True)
            final = receipts / path.name
            temp = receipts / f".receipt-{path.stem}-{secrets.token_hex(8)}.tmp"
            fd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                os.write(fd, _stored(receipt))
                os.fsync(fd)
            finally:
                os.close(fd)
            try:
                os.link(str(temp), str(final))
                actions.append({"kind": "intent_terminalized", "id": receipt["receipt_id"]})
                actions.append({"kind": "receipt_published", "id": receipt["receipt_id"]})
            except FileExistsError:
                warnings.append({"code": "timing_skew", "path": str(final.relative_to(base)),
                                 "message": "receipt_already_published"})
            temp.unlink(missing_ok=True)
    try:
        rec = reconcile_run(root)
        actions.append({"kind": "counter_reconciled", "id": rec["reconciliation_id"]})
        errors.extend(rec["errors"])
        reconciled_run_ids = [None]
    except BundleError as exc:
        errors.append(_error(exc.reason, None, "counter_reconciled"))
        reconciled_run_ids = [None]
    status = "failed" if any(item["code"] in {"quarantine_conflict", "attempt_conflict",
                                               "receipt_mismatch"} for item in errors) else \
              ("incomplete" if errors else "complete")
    finished = _now()
    core = {"schema": RECOVERY_RESULT_SCHEMA, "recovery_run_id": recovery_run_id,
            "recovery_nonce": nonce, "status": status, "started_at": started,
            "finished_at": finished,
            "actions": sorted({(item["kind"], item["id"]): item for item in actions}.values(),
                              key=lambda item: (item["kind"], item["id"])),
            "quarantined": sorted(set(quarantined)), "reconciled_run_ids": reconciled_run_ids,
            "errors": _sort_entries(errors), "warnings": _sort_entries(warnings)}
    recovery_id = _digest(core)
    return dict(core, recovery_id=recovery_id)
