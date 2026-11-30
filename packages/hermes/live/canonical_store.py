"""Canonical session record store and transactional writer (`ctxvm-shadow-record/v1`).

Step 1 scope: envelope validation, session-partitioned durable commit, lock/idempotency, mirror
failure behavior, typed outcomes, and content-free diagnostics. No AttemptBundle, receipt,
admission, verifier, recovery, public projection, or lease authority lives here.

Every failure is a terminal typed result. Validation and PageKey authorization run before any file
is opened or any counter changes; a rejected attempt leaves no record and no mirror line.
"""

from __future__ import annotations

import errno
import fcntl
import hashlib
import json
import os
import re
import secrets
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

try:  # package import first: shares state with the adapter's live.context_engine
    from live import context_engine as _ce
    from live import page_key as _page_key
    from live import session_context as _sc
    from live.shadow_schema import ShadowSchemaError, validate_record
except ImportError:  # flat fallback (a bare live/ on sys.path without the package root)
    import context_engine as _ce  # type: ignore[no-redef]
    import page_key as _page_key  # type: ignore[no-redef]
    import session_context as _sc  # type: ignore[no-redef]
    from shadow_schema import ShadowSchemaError, validate_record  # type: ignore[no-redef]

__all__ = [
    "RECORD_SCHEMA",
    "COUNTERS",
    "CanonicalRecordError",
    "WriteResult",
    "build_envelope",
    "canonical_record_bytes",
    "counters",
    "record_id_for",
    "reset_counters",
    "write_record",
]

RECORD_SCHEMA = "ctxvm-shadow-record/v1"
INT_MAX = 2 ** 63 - 1

_TOP = {
    "schema", "record_id", "attempt_id", "session_key", "session_context_hash",
    "generation", "run_id", "fencing_token", "record",
}
_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
_RUN_RE = re.compile(r"^sha256:[0-9a-f]{32}$")
_NONCE_RE = re.compile(r"^[0-9a-f]{16}$")

DIAGNOSTICS: list = []
_STATE_LOCK = threading.Lock()

COUNTERS: Dict[str, int] = {
    "shadowPlanAttempts": 0,
    "shadowUnbound": 0,
    "shadowRejected": 0,
    "shadowSelections": 0,
    "mirrorFailed": 0,
}


class CanonicalRecordError(ValueError):
    """A validation failure with a finite, content-free reason code."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class WriteResult:
    outcome: str  # not_invoked | unbound | rejected | written
    reason: Optional[str] = None
    record_id: Optional[str] = None
    duplicate: bool = False
    mirror_failed: bool = False


def counters() -> Dict[str, int]:
    return dict(COUNTERS)


def diagnostics() -> list:
    return list(DIAGNOSTICS)


def _note(outcome: str, reason: Optional[str], record_id: Optional[str] = None) -> None:
    with _STATE_LOCK:
        DIAGNOSTICS.append({"outcome": outcome, "reason": reason, "record_id": record_id})
        del DIAGNOSTICS[:-50]


def reset_counters() -> None:
    with _STATE_LOCK:
        for key in COUNTERS:
            COUNTERS[key] = 0
        DIAGNOSTICS.clear()


def _bounded_int(value: Any) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 1 <= value <= INT_MAX else None


def record_id_for(attempt_id: str, session_context_hash: str, call_index: Any,
                  selection_hash: Any) -> str:
    """`digest({attempt_id, session_context_hash, call_index, selection_hash})` (addendum D.2)."""
    if not isinstance(attempt_id, str) or not _DIGEST_RE.fullmatch(attempt_id):
        raise CanonicalRecordError("invalid_attempt_id")
    if not isinstance(session_context_hash, str) or not _DIGEST_RE.fullmatch(session_context_hash):
        raise CanonicalRecordError("invalid_session_context_hash")
    if (isinstance(call_index, bool) or not isinstance(call_index, int)
            or not 0 <= call_index <= INT_MAX):
        raise CanonicalRecordError("invalid_call_index")
    if not isinstance(selection_hash, str) or not _DIGEST_RE.fullmatch(selection_hash):
        raise CanonicalRecordError("invalid_selection_hash")
    preimage = {
        "attempt_id": attempt_id,
        "session_context_hash": session_context_hash,
        "call_index": call_index,
        "selection_hash": selection_hash,
    }
    return "sha256:" + hashlib.sha256(_sc.canonical_json_bytes(preimage)).hexdigest()


def build_envelope(session_context: Any, attempt_id: Any, record: Any) -> Dict[str, Any]:
    """Validate the inner record and SessionContext, then return the exact nine-field envelope."""
    # Normalize imported dataclass values before parsing: a package-imported SessionContext is not
    # an instance of a flat-imported module's class, even though its mapping is identical.
    as_dict = getattr(session_context, "as_dict", None)
    candidate = as_dict() if callable(as_dict) else session_context
    try:
        context = _sc.parse_session_context(candidate)
    except _sc.SessionContextError as exc:
        raise CanonicalRecordError("invalid_session_context") from exc
    if context is None:
        raise CanonicalRecordError("invalid_session_context")
    if not isinstance(record, Mapping):
        raise CanonicalRecordError("invalid_record")
    try:
        inner = validate_record(dict(record))
    except ShadowSchemaError:
        raise CanonicalRecordError("invalid_record") from None
    if inner["session_id"] != context.session_id:
        raise CanonicalRecordError("session_mismatch")
    if not isinstance(attempt_id, str) or not _DIGEST_RE.fullmatch(attempt_id):
        raise CanonicalRecordError("invalid_attempt_id")
    session_key = _sc.session_key(context)
    context_hash = _sc.session_context_hash(context)
    rid = record_id_for(attempt_id, context_hash, inner["call_index"], inner["selection_hash"])
    return {
        "schema": RECORD_SCHEMA,
        "record_id": rid,
        "attempt_id": attempt_id,
        "session_key": session_key,
        "session_context_hash": context_hash,
        "generation": context.generation,
        "run_id": context.run_id,
        "fencing_token": context.fencing_token,
        "record": inner,
    }


def _validate_envelope(envelope: Any) -> Dict[str, Any]:
    if not isinstance(envelope, Mapping) or set(envelope) != _TOP:
        raise CanonicalRecordError("invalid_envelope")
    if envelope.get("schema") != RECORD_SCHEMA:
        raise CanonicalRecordError("invalid_envelope")
    for field in ("record_id", "attempt_id", "session_key", "session_context_hash"):
        value = envelope.get(field)
        if not isinstance(value, str) or not _DIGEST_RE.fullmatch(value):
            raise CanonicalRecordError("invalid_envelope")
    if _bounded_int(envelope.get("generation")) is None:
        raise CanonicalRecordError("invalid_envelope")
    run_id = envelope.get("run_id")
    fencing = envelope.get("fencing_token")
    if run_id is not None and (not isinstance(run_id, str) or not _RUN_RE.fullmatch(run_id)):
        raise CanonicalRecordError("invalid_envelope")
    if fencing is not None and _bounded_int(fencing) is None:
        raise CanonicalRecordError("invalid_envelope")
    if (run_id is None) != (fencing is None):
        raise CanonicalRecordError("invalid_envelope")
    try:
        inner = validate_record(envelope.get("record"))
    except ShadowSchemaError:
        raise CanonicalRecordError("invalid_record") from None
    expected = record_id_for(envelope["attempt_id"], envelope["session_context_hash"],
                             inner["call_index"], inner["selection_hash"])
    if envelope["record_id"] != expected:
        raise CanonicalRecordError("record_id_mismatch")
    return dict(envelope)


def canonical_record_bytes(envelope: Any) -> bytes:
    """Canonical bytes plus the single trailing LF a stored record file carries."""
    return _sc.canonical_json_bytes(_validate_envelope(envelope)) + b"\n"


def _terminal(result: WriteResult) -> WriteResult:
    _note(result.outcome, result.reason, result.record_id)
    with _STATE_LOCK:
        if result.outcome == "rejected":
            COUNTERS["shadowRejected"] += 1
            COUNTERS["shadowPlanAttempts"] += 1
        elif result.outcome == "unbound":
            # Unbound is diagnostic only (contract §5.4): no attempt increment.
            COUNTERS["shadowUnbound"] += 1
        elif result.outcome == "written" and not result.duplicate:
            COUNTERS["shadowSelections"] += 1
            COUNTERS["shadowPlanAttempts"] += 1
    return result


def _page_ids(record: Mapping[str, Any]) -> set:
    ids = set()
    for field in ("dropped_pages", "repositioned_pages"):
        for page in record.get(field) or ():
            if isinstance(page, Mapping):
                ids.add(page.get("page_id"))
    return ids


def _authorize_pages(session_id: Any, context: Any, record: Mapping[str, Any],
                     page_keys: Any) -> Optional[str]:
    """A rejection reason, or ``None`` when every page id is owned by this session generation."""
    ids = _page_ids(record)
    if not ids:
        return None
    authorized = _ce._registered_page_keys(context, page_keys)
    allowed = {_page_key.page_id(value) for value in authorized.values()}
    if not allowed:
        return "page_key_unbound"
    if not ids <= allowed:
        return "page_key_foreign"
    return None


def _fsync_dir(path: Path) -> None:
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_temp(directory: Path, payload: bytes, name: str) -> Path:
    temp = directory / name
    fd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb", closefd=False) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        try:
            os.unlink(str(temp))
        except OSError:
            pass
        raise
    finally:
        os.close(fd)
    return temp


def _append_mirror(root: Path, record: Mapping[str, Any]) -> bool:
    """Append the compatibility mirror line after commit; False means `mirror_failed`."""
    try:
        path = root / "ctxvm-shadow" / "selection.jsonl"
        line = json.dumps(record, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":")).encode("utf-8") + b"\n"
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
        return True
    except OSError:
        return False


def write_record(*, root: Any, session_id: Any, session_context: Any, attempt_id: Any,
                 record: Any, page_keys: Any = None) -> WriteResult:
    """Commit one canonical record. Validation precedes every file open and counter change."""
    if record is None:
        return _terminal(WriteResult(outcome="not_invoked", reason="no_record"))
    if session_context is None:
        return _terminal(WriteResult(outcome="unbound", reason="no_session_context"))
    valid = _ce.validate_session_context(session_id, session_context)
    if valid is None:
        return _terminal(WriteResult(outcome="unbound", reason="session_context_not_registered"))
    try:
        envelope = build_envelope(valid, attempt_id, record)
    except CanonicalRecordError as exc:
        return _terminal(WriteResult(outcome="rejected", reason=exc.reason))
    foreign = _authorize_pages(session_id, valid, envelope["record"], page_keys)
    if foreign is not None:
        return _terminal(WriteResult(outcome="rejected", reason=foreign))
    if not isinstance(root, str) or not os.path.isabs(root) or not os.path.isdir(root):
        return _terminal(WriteResult(outcome="rejected", reason="invalid_root"))

    try:
        payload = canonical_record_bytes(envelope)
    except (CanonicalRecordError, _sc.SessionContextError) as exc:
        reason = exc.reason if isinstance(exc, CanonicalRecordError) else "invalid_record"
        return _terminal(WriteResult(outcome="rejected", reason=reason))
    root = os.path.realpath(root)
    session_hash = envelope["session_key"].split(":", 1)[1]
    record_hash = envelope["record_id"].split(":", 1)[1]
    attempt_hash = envelope["attempt_id"].split(":", 1)[1]
    base = Path(root) / "ctxvm-shadow"
    partition = base / "sessions" / session_hash / str(envelope["generation"])
    records_dir = partition / "records"
    try:
        for directory in (base, base / "sessions", partition, records_dir):
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.chmod(directory, 0o700)
    except OSError:
        return _terminal(WriteResult(outcome="rejected", reason="io_error"))

    final = records_dir / f"{record_hash}.json"
    lock_path = partition / ".writer.lock"
    lock_fd = -1
    temp: Optional[Path] = None
    try:
        try:
            lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
            os.fchmod(lock_fd, 0o600)
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN):
                return _terminal(WriteResult(outcome="rejected", reason="writer_lock_busy"))
            return _terminal(WriteResult(outcome="rejected", reason="io_error"))

        if final.exists():
            try:
                existing = final.read_bytes()
            except OSError:
                return _terminal(WriteResult(outcome="rejected", reason="io_error"))
            if existing == payload:
                return _terminal(WriteResult(outcome="written", record_id=envelope["record_id"],
                                             duplicate=True))
            return _terminal(WriteResult(outcome="rejected", reason="canonical_record_mismatch"))

        nonce = secrets.token_hex(8)
        if not _NONCE_RE.fullmatch(nonce):  # pragma: no cover - token_hex is fixed width
            return _terminal(WriteResult(outcome="rejected", reason="io_error"))
        temp_name = f".record-{attempt_hash}-{record_hash}-{nonce}.tmp"
        try:
            temp = _write_temp(records_dir, payload, temp_name)
            os.link(str(temp), str(final))
            try:
                os.unlink(str(temp))
            except OSError:
                pass  # the canonical link is already committed; temp cleanup is best-effort
            temp = None
            try:
                _fsync_dir(records_dir)
            except OSError:
                # The link is committed; only the durability barrier failed.
                pass
        except FileExistsError:
            # A concurrent writer linked first: compare, never overwrite.
            try:
                existing = final.read_bytes()
            except OSError:
                return _terminal(WriteResult(outcome="rejected", reason="io_error"))
            if existing == payload:
                return _terminal(WriteResult(outcome="written", record_id=envelope["record_id"],
                                             duplicate=True))
            return _terminal(WriteResult(outcome="rejected", reason="canonical_record_mismatch"))
        except OSError:
            return _terminal(WriteResult(outcome="rejected", reason="io_error"))
        finally:
            if temp is not None:
                try:
                    os.unlink(str(temp))
                except OSError:
                    pass
    finally:
        if lock_fd >= 0:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
            finally:
                os.close(lock_fd)

    mirror_ok = _append_mirror(Path(root), envelope["record"])
    if not mirror_ok:
        with _STATE_LOCK:
            COUNTERS["mirrorFailed"] += 1
        _note("written", "mirror_failed", envelope["record_id"])
    return _terminal(WriteResult(outcome="written", record_id=envelope["record_id"],
                                 mirror_failed=not mirror_ok))
