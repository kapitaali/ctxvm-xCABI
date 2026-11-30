"""Experiment lease authority and owner/lease quiescence proof (`ctxvm-experiment-lease/v1`).

Step 1 plugin lane. The authority is a private durable store under the canonical store root:

```
ctxvm-shadow/leases/<run_id_hex>.json              materialized current lease
ctxvm-shadow/leases/<run_id_hex>.transitions.jsonl append-only transition audit
ctxvm-shadow/leases/.authority.lock
```

The audit file is authoritative: a crash between the audit append and the current-record
materialization leaves `get_lease()` returning the audit's latest valid snapshot. Current records
are canonical JSON mode 0600 with one trailing LF; transitions never resurrect a terminal lease
and fencing tokens never decrease.

Owner-death proof is an explicit caller-supplied object (`ctxvm-owner-proof/v1`); this module never
inspects processes, host registries, or paths. Operator `--host-quiescent` is not accepted for a
matching intent.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

try:  # package import (`live.experiment_lease`)
    from . import session_context as _sc
except ImportError:  # flat import (the test suite puts `live/` itself on sys.path)
    import session_context as _sc  # type: ignore[no-redef]

__all__ = [
    "LEASE_SCHEMA",
    "LEASE_TRANSITION_SCHEMA",
    "OWNER_PROOF_SCHEMA",
    "LeaseError",
    "LeaseResult",
    "QuiescenceResult",
    "acquire_attempt_lock",
    "build_lease_proof",
    "check_quiescence",
    "get_lease",
    "issue_lease",
    "release_attempt_lock",
    "transition_lease",
    "validate_lease",
    "validate_lease_proof",
    "validate_owner_proof",
    "verify_lease_proof",
    "prove_quiescence",
]

LEASE_SCHEMA = "ctxvm-experiment-lease/v1"
LEASE_TRANSITION_SCHEMA = "ctxvm-experiment-lease-transition/v1"
OWNER_PROOF_SCHEMA = "ctxvm-owner-proof/v1"
INT_MAX = 2 ** 63 - 1
_STATUSES = ("active", "released", "expired", "revoked")
_TERMINAL = ("released", "expired", "revoked")
_DIGEST32 = re.compile(r"^sha256:[0-9a-f]{32}$")
_DIGEST64 = re.compile(r"^sha256:[0-9a-f]{64}$")
_GIT_BUILD = re.compile(r"^git:[0-9a-f]{40}$")
_TOP = {"schema", "run_id", "profile_id", "owner_instance_id", "fencing_token",
        "issued_at", "expires_at", "status"}
_OWNER_TOP = {"schema", "owner_instance_id", "state", "source_digest", "verified_at"}
_PROOF_TOP = {"run_id", "owner_instance_id", "fencing_token", "verified_at", "host_build",
              "status_at_verification"}

_LOCK = __import__("threading").Lock()


class LeaseError(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class LeaseResult:
    outcome: str  # created | existing | transitioned | conflict | rejected
    reason: Optional[str] = None
    lease: Optional[dict] = None


@dataclass(frozen=True, slots=True)
class QuiescenceResult:
    proved: bool
    reason: str
    owner_instance_id: Optional[str] = None
    run_id: Optional[str] = None
    fencing_token: Optional[int] = None


def _int(value: Any, minimum: int = 1) -> bool:
    return not isinstance(value, bool) and isinstance(value, int) and minimum <= value <= INT_MAX


def _timestamp(value: Any) -> bool:
    return _sc.valid_timestamp(value)


def _instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _hex(value: str) -> str:
    return value.split(":", 1)[1]


def _lease_bytes(lease: Mapping[str, Any]) -> bytes:
    return _sc.canonical_json_bytes(lease) + b"\n"


def validate_lease(value: Any) -> Dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != _TOP:
        raise LeaseError("lease_schema")
    if value.get("schema") != LEASE_SCHEMA:
        raise LeaseError("lease_schema")
    if not isinstance(value.get("run_id"), str) or not _DIGEST32.fullmatch(value["run_id"]):
        raise LeaseError("lease_schema")
    if _sc.normalize_context_id(value.get("profile_id")) != value.get("profile_id"):
        raise LeaseError("lease_schema")
    if not isinstance(value.get("owner_instance_id"), str) or not _DIGEST32.fullmatch(
            value["owner_instance_id"]):
        raise LeaseError("lease_schema")
    if not _int(value.get("fencing_token")):
        raise LeaseError("lease_schema")
    if not _timestamp(value.get("issued_at")) or not _timestamp(value.get("expires_at")):
        raise LeaseError("lease_schema")
    if _instant(value["expires_at"]) <= _instant(value["issued_at"]):
        raise LeaseError("lease_schema")
    if value.get("status") not in _STATUSES:
        raise LeaseError("lease_schema")
    return dict(value)


def build_lease(*, run_id: Any, profile_id: Any, owner_instance_id: Any, fencing_token: Any,
                issued_at: Any, expires_at: Any, status: Any = "active") -> Dict[str, Any]:
    return validate_lease({
        "schema": LEASE_SCHEMA,
        "run_id": run_id,
        "profile_id": profile_id,
        "owner_instance_id": owner_instance_id,
        "fencing_token": fencing_token,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "status": status,
    })


def validate_owner_proof(value: Any) -> Dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != _OWNER_TOP:
        raise LeaseError("owner_proof_schema")
    if value.get("schema") != OWNER_PROOF_SCHEMA:
        raise LeaseError("owner_proof_schema")
    if not isinstance(value.get("owner_instance_id"), str) or not _DIGEST32.fullmatch(
            value["owner_instance_id"]):
        raise LeaseError("owner_proof_schema")
    if value.get("state") not in ("dead", "ended", "alive"):
        raise LeaseError("owner_proof_schema")
    if not isinstance(value.get("source_digest"), str) or not _DIGEST64.fullmatch(
            value["source_digest"]):
        raise LeaseError("owner_proof_schema")
    if not _timestamp(value.get("verified_at")):
        raise LeaseError("owner_proof_schema")
    return dict(value)


def validate_lease_proof(value: Any) -> Dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != _PROOF_TOP:
        raise LeaseError("lease_proof_schema")
    if not isinstance(value.get("run_id"), str) or not _DIGEST32.fullmatch(value["run_id"]):
        raise LeaseError("lease_proof_schema")
    if not isinstance(value.get("owner_instance_id"), str) or not _DIGEST32.fullmatch(
            value["owner_instance_id"]):
        raise LeaseError("lease_proof_schema")
    if not _int(value.get("fencing_token")):
        raise LeaseError("lease_proof_schema")
    if not _timestamp(value.get("verified_at")):
        raise LeaseError("lease_proof_schema")
    if not isinstance(value.get("host_build"), str) or not _GIT_BUILD.fullmatch(value["host_build"]):
        raise LeaseError("lease_proof_schema")
    if value.get("status_at_verification") != "active":
        raise LeaseError("lease_proof_schema")
    return dict(value)


def _base(store_root: Any) -> Path:
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        raise LeaseError("io_error")
    return root / "ctxvm-shadow" / "leases"


def _read_json_strict(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise LeaseError("io_error") from exc
    try:
        return _sc.load_json_strict(text)
    except ValueError as exc:
        raise LeaseError("lease_schema") from exc


def _audit_lines(path: Path) -> List[dict]:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise LeaseError("io_error") from exc
    entries = []
    for line in raw.splitlines():
        if not line:
            continue
        try:
            value = _sc.load_json_strict(line)
        except ValueError:
            continue  # a torn final append is not a state transition
        if not isinstance(value, dict) or value.get("schema") != LEASE_TRANSITION_SCHEMA:
            continue
        if not _int(value.get("sequence"), 0):
            continue
        try:
            lease = validate_lease(value.get("lease"))
        except LeaseError:
            continue
        entries.append({"sequence": value["sequence"], "lease": lease})
    entries.sort(key=lambda item: item["sequence"])
    return entries


def _latest(store_root: Any, run_id: str) -> Optional[dict]:
    base = _base(store_root)
    audit = _audit_lines(base / f"{_hex(run_id)}.transitions.jsonl")
    if audit:
        return audit[-1]["lease"]
    current = base / f"{_hex(run_id)}.json"
    if not current.is_file():
        return None
    try:
        return validate_lease(_read_json_strict(current))
    except LeaseError:
        return None


def get_lease(store_root: Any, run_id: Any) -> Optional[dict]:
    if not isinstance(run_id, str) or not _DIGEST32.fullmatch(run_id):
        raise LeaseError("lease_schema")
    return _latest(store_root, run_id)


def _lock_authority(base: Path):
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(base, 0o700)
    fd = os.open(str(base / ".authority.lock"), os.O_CREAT | os.O_RDWR, 0o600)
    os.fchmod(fd, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def _release(fd) -> None:
    if fd is None:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _append_audit(base: Path, run_id: str, sequence: int, lease: Mapping[str, Any],
                  transitioned_at: str) -> None:
    line = _sc.canonical_json_bytes({
        "schema": LEASE_TRANSITION_SCHEMA,
        "sequence": sequence,
        "lease": dict(lease),
        "transitioned_at": transitioned_at,
    }) + b"\n"
    fd = os.open(str(base / f"{_hex(run_id)}.transitions.jsonl"),
                 os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, line)
        os.fsync(fd)
    finally:
        os.close(fd)


def _materialize(base: Path, run_id: str, lease: Mapping[str, Any], *, create_only: bool) -> bool:
    payload = _lease_bytes(lease)
    final = base / f"{_hex(run_id)}.json"
    temp = base / f".lease-{_hex(run_id)}-{secrets.token_hex(8)}.tmp"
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
        if create_only:
            os.link(str(temp), str(final))
        else:
            os.replace(str(temp), str(final))
        _fsync_dir(base)
        return True
    except FileExistsError:
        return False
    finally:
        temp.unlink(missing_ok=True)


def _truncate(path: Path, size: int) -> None:
    os.truncate(path, size)


def _fsync_dir(path: Path) -> None:
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def issue_lease(store_root: Any, *, run_id: Any, profile_id: Any, owner_instance_id: Any,
                fencing_token: Any, issued_at: Any, expires_at: Any,
                status: Any = "active") -> LeaseResult:
    if status != "active":
        return LeaseResult("rejected", "lease_schema")
    try:
        lease = build_lease(run_id=run_id, profile_id=profile_id,
                            owner_instance_id=owner_instance_id,
                            fencing_token=fencing_token, issued_at=issued_at,
                            expires_at=expires_at, status=status)
    except LeaseError as exc:
        return LeaseResult("rejected", exc.reason)
    try:
        base = _base(store_root)
    except LeaseError as exc:
        return LeaseResult("rejected", exc.reason)
    lock = _lock_authority(base)
    if lock is None:
        return LeaseResult("rejected", "write_lock_busy")
    try:
        existing = _latest(store_root, lease["run_id"])
        if existing is not None:
            if _lease_bytes(existing) == _lease_bytes(lease):
                return LeaseResult("existing", None, existing)
            return LeaseResult("conflict", "lease_conflict", existing)
        audit_path = base / f"{_hex(lease['run_id'])}.transitions.jsonl"
        prior_size = audit_path.stat().st_size if audit_path.exists() else 0
        _append_audit(base, lease["run_id"], 0, lease, lease["issued_at"])
        try:
            materialized = _materialize(base, lease["run_id"], lease, create_only=True)
        except OSError:
            try:
                _truncate(audit_path, prior_size)
            except OSError:
                current = _latest(store_root, lease["run_id"])
                if current is not None:
                    return LeaseResult("conflict", "lease_conflict", current)
                return LeaseResult("rejected", "io_error")
            return LeaseResult("rejected", "io_error")
        if not materialized:
            try:
                _truncate(audit_path, prior_size)
            except OSError:
                current = _latest(store_root, lease["run_id"])
                if current is not None:
                    return LeaseResult("conflict", "lease_conflict", current)
                return LeaseResult("rejected", "io_error")
            raced = _latest(store_root, lease["run_id"])
            if raced is not None and _lease_bytes(raced) == _lease_bytes(lease):
                return LeaseResult("existing", None, raced)
            return LeaseResult("conflict", "lease_conflict", raced)
        return LeaseResult("created", None, lease)
    except OSError:
        return LeaseResult("rejected", "io_error")
    finally:
        _release(lock)


def transition_lease(store_root: Any, run_id: Any, status: Any, *, owner_instance_id: Any,
                     fencing_token: Any, transitioned_at: Any = None) -> LeaseResult:
    if status not in _TERMINAL or not isinstance(run_id, str) or not _DIGEST32.fullmatch(run_id):
        return LeaseResult("rejected", "lease_schema")
    if not isinstance(owner_instance_id, str) or not _DIGEST32.fullmatch(owner_instance_id):
        return LeaseResult("rejected", "lease_schema")
    if not _int(fencing_token):
        return LeaseResult("rejected", "lease_schema")
    if transitioned_at is not None and not _timestamp(transitioned_at):
        return LeaseResult("rejected", "lease_schema")
    try:
        base = _base(store_root)
    except LeaseError as exc:
        return LeaseResult("rejected", exc.reason)
    lock = _lock_authority(base)
    if lock is None:
        return LeaseResult("rejected", "write_lock_busy")
    try:
        current = _latest(store_root, run_id)
        if current is None:
            return LeaseResult("rejected", "lease_missing")
        if current["status"] != "active":
            return LeaseResult("conflict", "lease_terminal", current)
        if current["owner_instance_id"] != owner_instance_id:
            return LeaseResult("conflict", "lease_owner_mismatch", current)
        if current["fencing_token"] != fencing_token:
            return LeaseResult("conflict", "lease_stale", current)
        updated = dict(current, status=status)
        audit = _audit_lines(base / f"{_hex(run_id)}.transitions.jsonl")
        sequence = (audit[-1]["sequence"] if audit else 0) + 1
        moment = transitioned_at or datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        _append_audit(base, run_id, sequence, updated, moment)
        try:
            _materialize(base, run_id, updated, create_only=False)
        except OSError:
            pass  # the audit append is authoritative; the current record is a cache
        return LeaseResult("transitioned", None, updated)
    except OSError:
        return LeaseResult("rejected", "io_error")
    finally:
        _release(lock)


def build_lease_proof(lease: Any, *, host_build: Any, verified_at: Any) -> Dict[str, Any]:
    value = validate_lease(lease)
    proof = {
        "run_id": value["run_id"],
        "owner_instance_id": value["owner_instance_id"],
        "fencing_token": value["fencing_token"],
        "verified_at": verified_at,
        "host_build": host_build,
        "status_at_verification": "active",
    }
    return validate_lease_proof(proof)


def verify_lease_proof(proof: Any, lease: Any, session_context: Any = None,
                       manifest: Any = None) -> bool:
    """Pure binding check. Any malformed input returns False; nothing is read or written."""
    try:
        p = validate_lease_proof(proof)
        current = validate_lease(lease)
    except LeaseError:
        return False
    if p["run_id"] != current["run_id"] or p["owner_instance_id"] != current["owner_instance_id"]:
        return False
    if p["fencing_token"] != current["fencing_token"]:
        return False
    if current["status"] != "active":
        return False
    if session_context is not None:
        context = _sc.parse_session_context(session_context)
        if context is None:
            return False
        if context.run_id != p["run_id"] or context.fencing_token != p["fencing_token"]:
            return False
        if context.profile_id != current["profile_id"]:
            return False
    if manifest is not None:
        if not isinstance(manifest, Mapping) or manifest.get("lease_id") != p["run_id"]:
            return False
    return True


def acquire_attempt_lock(store_root: Any, attempt_id: Any):
    if not isinstance(attempt_id, str) or not _DIGEST64.fullmatch(attempt_id):
        return None
    root = Path(store_root)
    if not root.is_absolute() or not root.is_dir():
        return None
    attempts = root / "ctxvm-shadow" / "attempts"
    attempts.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(str(attempts / f"{_hex(attempt_id)}.lock"), os.O_CREAT | os.O_RDWR, 0o600)
    os.fchmod(fd, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def release_attempt_lock(fd) -> None:
    _release(fd)


def _validate_intent(intent: Any) -> Dict[str, Any]:
    if not isinstance(intent, Mapping):
        raise LeaseError("intent_schema")
    required = {"schema", "attempt_id", "run_id", "owner_instance_id", "attempt", "shape",
                "started_at", "profile_id", "fencing_token"}
    if set(intent.keys()) != required:
        raise LeaseError("intent_schema")
    if intent.get("schema") != "ctxvm-attempt-intent/v1":
        raise LeaseError("intent_schema")
    attempt_id = intent.get("attempt_id")
    owner = intent.get("owner_instance_id")
    run_id = intent.get("run_id")
    fencing = intent.get("fencing_token")
    profile_id = intent.get("profile_id")
    shape = intent.get("shape")
    started_at = intent.get("started_at")
    attempt = intent.get("attempt")
    if not isinstance(attempt_id, str) or not _DIGEST64.fullmatch(attempt_id):
        raise LeaseError("intent_schema")
    if not isinstance(owner, str) or not _DIGEST32.fullmatch(owner):
        raise LeaseError("intent_schema")
    if run_id is not None and (not isinstance(run_id, str) or not _DIGEST32.fullmatch(run_id)):
        raise LeaseError("intent_schema")
    if (run_id is None) != (fencing is None):
        raise LeaseError("intent_schema")
    if fencing is not None and not _int(fencing):
        raise LeaseError("intent_schema")
    norm_profile = _sc.normalize_context_id(profile_id)
    if norm_profile is None or norm_profile != profile_id:
        raise LeaseError("intent_schema")
    if not isinstance(shape, str) or not shape:
        raise LeaseError("intent_schema")
    if not _timestamp(started_at):
        raise LeaseError("intent_schema")
    if not _int(attempt, minimum=1) or attempt > 2 ** 31 - 1:
        raise LeaseError("intent_schema")
    return dict(intent)


def check_quiescence(store_root: Any, intent: Any, *, host_owner_dead: Any = None) -> QuiescenceResult:
    """Evaluate quiescence while the caller already holds the attempt lock."""
    try:
        value = _validate_intent(intent)
    except LeaseError as exc:
        return QuiescenceResult(False, exc.reason)
    owner = value["owner_instance_id"]
    run_id = value.get("run_id")
    fencing = value.get("fencing_token")
    proof = None
    if host_owner_dead is not None:
        try:
            proof = validate_owner_proof(host_owner_dead)
        except LeaseError:
            return QuiescenceResult(False, "owner_proof_invalid", owner, run_id, fencing)
        if proof["owner_instance_id"] != owner:
            return QuiescenceResult(False, "owner_proof_invalid", owner, run_id, fencing)
        if proof["state"] == "alive":
            return QuiescenceResult(False, "owner_alive", owner, run_id, fencing)
        return QuiescenceResult(True, "owner_dead", owner, run_id, fencing)
    if run_id is None:
        if proof is None:
            return QuiescenceResult(False, "owner_proof_missing", owner, None, None)
        return QuiescenceResult(True, "owner_dead", owner, None, None)
    try:
        lease = get_lease(store_root, run_id)
    except LeaseError:
        return QuiescenceResult(False, "io_error", owner, run_id, fencing)
    if lease is None:
        return QuiescenceResult(False, "lease_missing", owner, run_id, fencing)
    if lease["owner_instance_id"] != owner or lease["profile_id"] != value.get("profile_id"):
        return QuiescenceResult(False, "lease_mismatch", owner, run_id, fencing)
    if lease["fencing_token"] > fencing:
        return QuiescenceResult(False, "lease_stale", owner, run_id, fencing)
    if lease["fencing_token"] < fencing:
        return QuiescenceResult(False, "lease_mismatch", owner, run_id, fencing)
    if lease["status"] in _TERMINAL:
        return QuiescenceResult(True, "lease_" + lease["status"], owner, run_id, fencing)
    return QuiescenceResult(False, "lease_active", owner, run_id, fencing)


def prove_quiescence(store_root: Any, attempt_intent: Any, *, host_owner_dead: Any = None) -> QuiescenceResult:
    """Acquire the attempt lock non-blockingly, evaluate quiescence, then release it."""
    try:
        value = _validate_intent(attempt_intent)
    except LeaseError as exc:
        return QuiescenceResult(False, exc.reason)
    fd = acquire_attempt_lock(store_root, value["attempt_id"])
    if fd is None:
        return QuiescenceResult(False, "live_attempt", value["owner_instance_id"],
                                value.get("run_id"), value.get("fencing_token"))
    try:
        return check_quiescence(store_root, value, host_owner_dead=host_owner_dead)
    finally:
        release_attempt_lock(fd)
