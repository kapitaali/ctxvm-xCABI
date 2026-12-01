"""Collector attempt lifecycle seam (Step 1 evidence plane).

`tools/collect-shadow.py` executes sessions; this module owns the durable attempt lifecycle around
that execution: lease-bound attempt identity, single-winner intent publication, canonical record
writes, terminal receipt publication, AttemptBundle freeze/link/verify/admission, and reconciliation.
The CLI stays thin and supplies explicit store/lease/proof inputs.

No model call, scheduler, public export, or legacy shadow authority lives here. `selection.jsonl`
remains a compatibility mirror only.
"""

from __future__ import annotations

import fcntl
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence

try:  # package import (`live.collector_lifecycle`)
    from . import attempt_bundle as _ab
    from . import canonical_store as _cs
    from . import context_engine as _ce
    from . import experiment_lease as _lease
    from . import session_context as _sc
except ImportError:  # flat fallback
    import attempt_bundle as _ab  # type: ignore[no-redef]
    import canonical_store as _cs  # type: ignore[no-redef]
    import context_engine as _ce  # type: ignore[no-redef]
    import experiment_lease as _lease  # type: ignore[no-redef]
    import session_context as _sc  # type: ignore[no-redef]

__all__ = [
    "LifecycleError",
    "StartResult",
    "FinishResult",
    "mint_attempt_id",
    "publish_intent",
    "preflight",
    "start_attempt",
    "finish_attempt",
    "write_records",
    "reconcile",
]

INTENT_SCHEMA = "ctxvm-attempt-intent/v1"
SHAPES = {"read-once-pressure", "deliberate-later-reread", "dependency-chain"}


class LifecycleError(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class StartResult:
    outcome: str  # created | already_started | busy | conflict | rejected
    reason: Optional[str] = None
    attempt_id: Optional[str] = None
    lock_fd: Optional[int] = None


@dataclass(frozen=True, slots=True)
class FinishResult:
    outcome: str  # receipt_published | bundle_admitted | bundle_verified | incomplete | rejected
    reason: Optional[str] = None
    receipt_id: Optional[str] = None
    bundle_id: Optional[str] = None
    admission_id: Optional[str] = None


def _hex(value: str) -> str:
    return value.split(":", 1)[1]


def _fsync_dir(path: Path) -> None:
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mint_attempt_id(*, run_id: Any, attempt: Any, shape: Any) -> str:
    """Collector attempt identity: `digest({run_id, attempt, shape})` for leased attempts."""
    if not isinstance(run_id, str) or not run_id.startswith("sha256:") or len(run_id) != 39:
        raise LifecycleError("intent_schema")
    if not isinstance(attempt, int) or isinstance(attempt, bool) or attempt < 1:
        raise LifecycleError("intent_schema")
    if not isinstance(shape, str) or not shape:
        raise LifecycleError("intent_schema")
    return _sc.digest({"run_id": run_id, "attempt": attempt, "shape": shape})


def _intent(value: Mapping[str, Any]) -> Dict[str, Any]:
    required = {"schema", "attempt_id", "run_id", "owner_instance_id", "attempt", "shape",
                "started_at", "profile_id", "fencing_token"}
    if not isinstance(value, Mapping) or set(value.keys()) != required:
        raise LifecycleError("intent_schema")
    if value.get("schema") != INTENT_SCHEMA:
        raise LifecycleError("intent_schema")
    # Reuse the lease module's exact intent validation (normalized profile, digests, pairing).
    try:
        _lease.check_quiescence  # noqa: B018 - presence check for the accepted validator
        _lease._validate_intent(value)
    except Exception as exc:  # noqa: BLE001 - any failure is a schema rejection
        raise LifecycleError("intent_schema") from exc
    shape = value.get("shape")
    if shape not in SHAPES:
        raise LifecycleError("intent_schema")
    run_id = value.get("run_id")
    attempt = value.get("attempt")
    attempt_id = value.get("attempt_id")
    if run_id is not None:
        expected = _sc.digest({"run_id": run_id, "attempt": attempt, "shape": shape})
        if attempt_id != expected:
            raise LifecycleError("intent_schema")
    return dict(value)


def _read_strict(path: Path) -> Any:
    return _sc.load_json_strict(path.read_text(encoding="utf-8"))


def _publish(path: Path, payload: bytes, nonce_tag: str) -> str:
    """Create-if-absent publication. Returns `created`, `same`, or `conflict`."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    if path.exists():
        try:
            return "same" if path.read_bytes() == payload else "conflict"
        except OSError as exc:
            raise LifecycleError("io_error") from exc
    temp = path.parent / f".{nonce_tag}-{secrets.token_hex(8)}.tmp"
    fd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, payload)
        os.fsync(fd)
    except BaseException:
        os.close(fd)
        temp.unlink(missing_ok=True)
        raise
    else:
        os.close(fd)
    try:
        os.link(str(temp), str(path))
        _fsync_dir(path.parent)
        return "created"
    except FileExistsError:
        try:
            return "same" if path.read_bytes() == payload else "conflict"
        except OSError as exc:
            raise LifecycleError("io_error") from exc
    finally:
        temp.unlink(missing_ok=True)


def publish_intent(store_root: Any, intent: Any) -> StartResult:
    """Publish one intent under the global publish lock; only `created` may execute."""
    try:
        value = _intent(intent)
        root = Path(store_root)
        if not root.is_absolute() or not root.is_dir():
            raise LifecycleError("io_error")
    except LifecycleError as exc:
        return StartResult("rejected", exc.reason)
    attempts = root / "ctxvm-shadow" / "attempts"
    lock_path = attempts / ".publish.lock"
    attempts.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(attempts, 0o700)
    lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    os.fchmod(lock_fd, 0o600)
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return StartResult("busy", "publish_lock_busy")
        try:
            payload = _sc.canonical_json_bytes(value) + b"\n"
            state = _publish(attempts / f"{_hex(value['attempt_id'])}.json", payload, "attempt")
            if state == "created":
                return StartResult("created", None, value["attempt_id"])
            if state == "same":
                return StartResult("already_started", "intent_exists", value["attempt_id"])
            return StartResult("conflict", "attempt_conflict", value["attempt_id"])
        finally:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
            finally:
                os.close(lock_fd)
    except OSError:
        return StartResult("rejected", "io_error")


def preflight(store_root: Any, *, lease_id: Any = None, session_context: Any = None,
              fixture_manifest: Any = None, trace_dir: Any = None) -> Dict[str, Any]:
    """Fail-closed checks before execution; returns a content-free fact map."""
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise LifecycleError("store_root")
    context = _sc.parse_session_context(session_context)
    if context is None:
        raise LifecycleError("session_context")
    if lease_id is not None:
        if context.run_id != lease_id:
            raise LifecycleError("lease_stale")
        lease = _lease.get_lease(root, lease_id)
        if lease is None or lease.get("status") != "active":
            raise LifecycleError("lease_missing")
        if lease.get("fencing_token") != context.fencing_token:
            raise LifecycleError("lease_stale")
        if lease.get("profile_id") != context.profile_id:
            raise LifecycleError("lease_mismatch")
    if fixture_manifest is not None and not isinstance(fixture_manifest, Mapping):
        raise LifecycleError("fixture_schema")
    if trace_dir is not None and (not isinstance(trace_dir, str) or not Path(trace_dir).is_absolute()):
        raise LifecycleError("trace_dir")
    return {
        "store_root": True,
        "session_context": True,
        "lease": "bound" if lease_id is not None else "none",
        "fixture": "bound" if fixture_manifest is not None else "none",
        "trace_dir": "bound" if trace_dir is not None else "none",
    }


def start_attempt(store_root: Any, intent: Any) -> StartResult:
    """Publish the intent and hold the attempt lock from before execution."""
    published = publish_intent(store_root, intent)
    if published.outcome != "created":
        return published
    try:
        value = _intent(intent)
        fd = _lease.acquire_attempt_lock(store_root, value["attempt_id"])
    except LifecycleError as exc:
        return StartResult("rejected", exc.reason)
    if fd is None:
        return StartResult("already_started", "attempt_lock_busy", value["attempt_id"])
    return StartResult("created", None, value["attempt_id"], fd)


def write_records(store_root: Any, *, session_id: Any, session_context: Any, attempt_id: Any,
                  records: Sequence[Mapping[str, Any]], page_keys: Any = None) -> Dict[str, Any]:
    """Publish each canonical record through the only authoritative writer."""
    context = _sc.parse_session_context(session_context)
    if context is None:
        raise LifecycleError("session_context")
    _ce.register_session_context(_sc.canonical_session_context(session_context))
    written = {}
    for record in records:
        result = _cs.write_record(root=str(store_root), session_id=session_id,
                                  session_context=session_context, attempt_id=attempt_id,
                                  record=record, page_keys=page_keys)
        if result.outcome != "written":
            raise LifecycleError(result.reason or "record_rejected")
        path = (Path(store_root) / "ctxvm-shadow" / "sessions"
                / _hex(_sc.session_key(context)) / str(context.generation) / "records"
                / f"{_hex(result.record_id)}.json")
        written[f"records/{_hex(result.record_id)}.json"] = path.read_bytes()
    return written


def _publish_receipt(store_root: Any, receipt: Mapping[str, Any]) -> None:
    value = _ab.validate_receipt(receipt)
    base = Path(store_root) / "ctxvm-shadow" / "receipts"
    payload = _sc.canonical_json_bytes(value) + b"\n"
    state = _publish(base / f"{_hex(value['attempt_id'])}.json", payload, "receipt")
    if state == "conflict":
        raise LifecycleError("receipt_conflict")


def finish_attempt(store_root: Any, *, receipt: Any, session_context: Any,
                   lock_fd: Optional[int] = None, records: Sequence[Mapping[str, Any]] = (),
                   members: Optional[Mapping[str, bytes]] = None,
                   page_keys: Any = None, checkers: Optional[Mapping[str, Any]] = None) -> FinishResult:
    """Publish a terminal receipt; for `written`, freeze/link/verify/admit the bundle."""
    try:
        value = _ab.validate_receipt(receipt)
        context = _sc.parse_session_context(session_context)
        if context is None:
            raise LifecycleError("session_context")
        intent_path = Path(store_root) / "ctxvm-shadow" / "attempts" / f"{_hex(value['attempt_id'])}.json"
        if not intent_path.is_file():
            raise LifecycleError("intent_missing")
        intent = _read_strict(intent_path)
        if (intent.get("attempt_id") != value["attempt_id"]
                or intent.get("run_id") != value["run_id"]
                or intent.get("attempt") != value["attempt"]
                or intent.get("shape") != value["shape"]
                or intent.get("profile_id") != context.profile_id
                or intent.get("fencing_token") != context.fencing_token):
            raise LifecycleError("intent_mismatch")
    except LifecycleError as exc:
        _lease.release_attempt_lock(lock_fd)
        return FinishResult("rejected", exc.reason)
    except _ab.BundleError as exc:
        _lease.release_attempt_lock(lock_fd)
        return FinishResult("rejected", exc.reason)

    if value["outcome"] != "written":
        try:
            _publish_receipt(store_root, value)
        except (LifecycleError, _ab.BundleError, OSError) as exc:
            _lease.release_attempt_lock(lock_fd)
            reason = getattr(exc, "reason", "io_error")
            return FinishResult("rejected", reason)
        _lease.release_attempt_lock(lock_fd)
        return FinishResult("receipt_published", None, value["receipt_id"])

    try:
        record_members = write_records(store_root, session_id=context.session_id,
                                       session_context=session_context, attempt_id=value["attempt_id"],
                                       records=records, page_keys=page_keys)
        prepared = dict(members or {})
        prepared.update(record_members)
        prepared["receipt.json"] = _sc.canonical_json_bytes(value) + b"\n"
        prepared["session-context.json"] = _sc.canonical_json_bytes(
            _sc.canonical_session_context(session_context)) + b"\n"
        frozen = _ab.freeze_bundle(store_root=store_root, attempt_id=value["attempt_id"],
                                   receipt=value, session_context=session_context,
                                   members=prepared)
    except (_ab.BundleError, LifecycleError, OSError) as exc:
        _lease.release_attempt_lock(lock_fd)
        return FinishResult("rejected", getattr(exc, "reason", "io_error"),
                            receipt_id=value.get("receipt_id"))
    bundle_id = frozen.get("bundle_id")
    try:
        _publish_receipt(store_root, value)
        link = {
            "schema": "ctxvm-attempt-bundle-link/v1",
            "attempt_id": value["attempt_id"],
            "bundle_id": bundle_id,
            "receipt_id": value["receipt_id"],
            "link_id": _sc.digest({"attempt_id": value["attempt_id"], "bundle_id": bundle_id,
                                   "receipt_id": value["receipt_id"]}),
            "published_at": _ab._now(),
        }
        state = _publish(Path(store_root) / "ctxvm-shadow" / "attempt-bundles"
                         / f"{_hex(value['attempt_id'])}.json",
                         _sc.canonical_json_bytes(link) + b"\n", "bundle-link")
        if state == "conflict":
            raise LifecycleError("bundle_link_mismatch")
        result = _ab.verify_bundle(Path(store_root) / "ctxvm-shadow" / "bundles"
                                   / _hex(value["attempt_id"]) / _hex(bundle_id),
                                   store_root, checkers=checkers)
        if result.get("status") in ("pass", "fail"):
            if context.run_id is None:
                # Non-experiment/diagnostic run: freeze+verify only, no experiment admission.
                _lease.release_attempt_lock(lock_fd)
                return FinishResult("bundle_verified", None, value["receipt_id"], bundle_id)
            admission = _ab.record_admission(result, store_root)
            _lease.release_attempt_lock(lock_fd)
            return FinishResult("bundle_admitted", None, value["receipt_id"], bundle_id,
                                admission.get("admission_id"))
        _lease.release_attempt_lock(lock_fd)
        return FinishResult("incomplete", "verification_incomplete", value["receipt_id"], bundle_id)
    except (_ab.BundleError, LifecycleError, OSError) as exc:
        _lease.release_attempt_lock(lock_fd)
        return FinishResult("rejected", getattr(exc, "reason", "io_error"),
                            value.get("receipt_id"), bundle_id)


def reconcile(store_root: Any) -> Dict[str, Any]:
    return _ab.reconcile_run(store_root)
