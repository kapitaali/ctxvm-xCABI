"""Experiment lease authority and quiescence proof regressions (`ctxvm-experiment-lease/v1`)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

_HERMES = Path(__file__).resolve().parents[1]
for _path in (str(_HERMES), str(_HERMES / "src"), str(_HERMES / "live")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from shadow_schema import SCHEMA as INNER_SCHEMA  # noqa: E402

el = None
sc = None


def _load():
    global el, sc
    if el is None:
        import experiment_lease as _el
        import session_context as _sc
        el, sc = _el, _sc


RUN = "sha256:" + "1" * 32
OWNER = "sha256:" + "2" * 32
ATTEMPT = "sha256:" + "3" * 64
ISSUED = "2026-11-30T00:00:00.000Z"
EXPIRES = "2026-11-30T01:00:00.000Z"
HOST = "git:" + "a" * 40


def _lease(**over):
    _load()
    value = {
        "schema": el.LEASE_SCHEMA,
        "run_id": RUN,
        "profile_id": "w8-shadow",
        "owner_instance_id": OWNER,
        "fencing_token": 1,
        "issued_at": ISSUED,
        "expires_at": EXPIRES,
        "status": "active",
    }
    value.update(over)
    return value


def _proof(**over):
    _load()
    value = {
        "run_id": RUN,
        "owner_instance_id": OWNER,
        "fencing_token": 1,
        "verified_at": ISSUED,
        "host_build": HOST,
        "status_at_verification": "active",
    }
    value.update(over)
    return value


def _owner_proof(state="dead", **over):
    _load()
    value = {
        "schema": el.OWNER_PROOF_SCHEMA,
        "owner_instance_id": OWNER,
        "state": state,
        "source_digest": "sha256:" + "4" * 64,
        "verified_at": ISSUED,
    }
    value.update(over)
    return value


def _intent(**over):
    _load()
    run_id = over.get("run_id", RUN)
    shape = over.get("shape", "read-once-pressure")
    attempt = over.get("attempt", 1)
    attempt_id = (sc.digest({"run_id": run_id, "attempt": attempt, "shape": shape})
                  if run_id is not None else ATTEMPT)
    value = {
        "schema": "ctxvm-attempt-intent/v1",
        "attempt_id": attempt_id,
        "run_id": RUN,
        "owner_instance_id": OWNER,
        "attempt": 1,
        "shape": "read-once-pressure",
        "started_at": ISSUED,
        "profile_id": "w8-shadow",
        "fencing_token": 1,
    }
    value.update(over)
    return value


def _context(run_id=RUN, fencing=1, profile="w8-shadow"):
    _load()
    return {
        "schema": sc.SESSION_CONTEXT_SCHEMA,
        "session_id": "sess-1",
        "profile_id": profile,
        "run_id": run_id,
        "generation": 1,
        "fencing_token": fencing,
        "effective_config_hash": "sha256:" + "0" * 64,
    }


class TestSchema:
    def test_exact_fields_and_bounds(self):
        _load()
        lease = el.build_lease(run_id=RUN, profile_id="w8-shadow", owner_instance_id=OWNER,
                               fencing_token=1, issued_at=ISSUED, expires_at=EXPIRES)
        assert el.validate_lease(lease) == lease
        for bad in (_lease(extra=1), _lease(run_id="sha256:short"), _lease(owner_instance_id="x"),
                    _lease(fencing_token=0), _lease(fencing_token=True), _lease(status="open"),
                    _lease(issued_at="yesterday"), _lease(expires_at=ISSUED),
                    _lease(profile_id="bad/id")):
            with pytest.raises(el.LeaseError):
                el.validate_lease(bad)

    def test_proof_and_owner_proof_shapes(self):
        _load()
        assert el.validate_lease_proof(_proof()) == _proof()
        assert el.validate_owner_proof(_owner_proof()) == _owner_proof()
        for bad in (_proof(extra=1), _proof(status_at_verification="released"),
                    _proof(host_build="deadbeef"), _proof(fencing_token=0)):
            with pytest.raises(el.LeaseError):
                el.validate_lease_proof(bad)
        for bad in (_owner_proof(extra=1), _owner_proof(state="zombie"),
                    _owner_proof(source_digest="sha256:short")):
            with pytest.raises(el.LeaseError):
                el.validate_owner_proof(bad)


class TestIssue:
    def setup_method(self):
        _load()
        self.root = tempfile.mkdtemp()

    def issue(self, **over):
        kwargs = dict(run_id=RUN, profile_id="w8-shadow", owner_instance_id=OWNER,
                      fencing_token=1, issued_at=ISSUED, expires_at=EXPIRES)
        kwargs.update(over)
        return el.issue_lease(self.root, **kwargs)

    def test_create_reissue_and_conflict(self, tmp_path):
        first = self.issue()
        assert first.outcome == "created" and first.lease == _lease()
        again = self.issue()
        assert again.outcome == "existing" and again.lease == _lease()
        changed = self.issue(owner_instance_id="sha256:" + "5" * 32)
        assert changed.outcome == "conflict" and changed.reason == "lease_conflict"
        assert el.get_lease(self.root, RUN)["status"] == "active"

    def test_issue_rejects_terminal_and_bad_inputs(self, tmp_path):
        assert self.issue(status="released").outcome == "rejected"
        assert self.issue(run_id="bad").outcome == "rejected"
        assert self.issue(expires_at=ISSUED).outcome == "rejected"

    def test_missing_store_is_rejected(self):
        assert el.issue_lease("/nonexistent-store", run_id=RUN, profile_id="p",
                              owner_instance_id=OWNER, fencing_token=1, issued_at=ISSUED,
                              expires_at=EXPIRES).outcome == "rejected"


class TestTransitions:
    def setup_method(self):
        _load()
        self.root = tempfile.mkdtemp()
        assert el.issue_lease(self.root, run_id=RUN, profile_id="w8-shadow",
                              owner_instance_id=OWNER, fencing_token=1,
                              issued_at=ISSUED, expires_at=EXPIRES).outcome == "created"

    def test_release_then_no_resurrection(self):
        result = el.transition_lease(self.root, RUN, "released", owner_instance_id=OWNER,
                                     fencing_token=1, transitioned_at=EXPIRES)
        assert result.outcome == "transitioned" and result.lease["status"] == "released"
        assert el.get_lease(self.root, RUN)["status"] == "released"
        again = el.transition_lease(self.root, RUN, "revoked", owner_instance_id=OWNER,
                                    fencing_token=1, transitioned_at=EXPIRES)
        assert again.outcome == "conflict" and again.reason == "lease_terminal"
        resurrect = el.issue_lease(self.root, run_id=RUN, profile_id="w8-shadow",
                                   owner_instance_id=OWNER, fencing_token=1,
                                   issued_at=ISSUED, expires_at=EXPIRES)
        assert resurrect.outcome == "conflict"

    def test_fencing_and_owner_are_fenced(self):
        stale = el.transition_lease(self.root, RUN, "released", owner_instance_id=OWNER,
                                    fencing_token=2)
        assert stale.outcome == "conflict" and stale.reason == "lease_stale"
        owner = el.transition_lease(self.root, RUN, "released",
                                    owner_instance_id="sha256:" + "6" * 32, fencing_token=1)
        assert owner.outcome == "conflict" and owner.reason == "lease_owner_mismatch"
        missing = el.transition_lease(self.root, "sha256:" + "7" * 32, "released",
                                      owner_instance_id=OWNER, fencing_token=1)
        assert missing.outcome == "rejected" and missing.reason == "lease_missing"

    def test_audit_survives_missing_materialized_record(self):
        el.transition_lease(self.root, RUN, "expired", owner_instance_id=OWNER, fencing_token=1)
        (Path(self.root) / "ctxvm-shadow" / "leases" / (RUN.split(":")[1] + ".json")).unlink()
        assert el.get_lease(self.root, RUN)["status"] == "expired"

    def test_torn_audit_line_is_ignored(self):
        path = Path(self.root) / "ctxvm-shadow" / "leases" / (RUN.split(":")[1] + ".transitions.jsonl")
        with path.open("a", encoding="utf-8") as handle:
            handle.write('{"schema":"ctxvm-experiment-lease-transition/v1"')
        assert el.get_lease(self.root, RUN)["status"] == "active"


class TestProofBinding:
    def setup_method(self):
        _load()
        self.lease = _lease()

    def test_matching_bindings(self):
        assert el.verify_lease_proof(_proof(), self.lease, _context(),
                                     {"lease_id": RUN}) is True

    def test_mismatches_fail_closed(self):
        assert el.verify_lease_proof(_proof(fencing_token=2), self.lease, _context()) is False
        assert el.verify_lease_proof(_proof(owner_instance_id="sha256:" + "8" * 32),
                                     self.lease) is False
        assert el.verify_lease_proof(_proof(run_id="sha256:" + "9" * 32), self.lease) is False
        assert el.verify_lease_proof(_proof(), dict(self.lease, status="released")) is False
        assert el.verify_lease_proof(_proof(), self.lease, _context(fencing=2)) is False
        assert el.verify_lease_proof(_proof(), self.lease, _context(profile="other")) is False
        assert el.verify_lease_proof(_proof(), self.lease, manifest={"lease_id": None}) is False
        assert el.verify_lease_proof({}, self.lease) is False


class TestQuiescence:
    def setup_method(self):
        _load()
        self.root = tempfile.mkdtemp()
        self.lease = el.issue_lease(self.root, run_id=RUN, profile_id="w8-shadow",
                                    owner_instance_id=OWNER, fencing_token=1,
                                    issued_at=ISSUED, expires_at=EXPIRES).lease

    def test_lease_missing_and_active(self):
        other = _intent(run_id="sha256:" + "a" * 32, fencing_token=1)
        assert el.prove_quiescence(self.root, other).reason == "lease_missing"
        assert el.prove_quiescence(self.root, _intent()).reason == "lease_active"
        assert el.prove_quiescence(self.root, _intent(), host_owner_dead=_owner_proof()).proved

    def test_released_lease_proves(self):
        el.transition_lease(self.root, RUN, "released", owner_instance_id=OWNER, fencing_token=1)
        result = el.prove_quiescence(self.root, _intent())
        assert result.proved and result.reason == "lease_released"

    def test_live_lock_refuses(self):
        fd = el.acquire_attempt_lock(self.root, _intent()["attempt_id"])
        assert fd is not None
        try:
            result = el.prove_quiescence(self.root, _intent(), host_owner_dead=_owner_proof())
            assert not result.proved and result.reason == "live_attempt"
        finally:
            el.release_attempt_lock(fd)

    def test_owner_proof_required_for_non_experiment(self):
        intent = _intent(run_id=None, fencing_token=None)
        assert el.prove_quiescence(self.root, intent).reason == "owner_proof_missing"
        assert el.prove_quiescence(self.root, intent, host_owner_dead=_owner_proof()).proved
        assert el.prove_quiescence(self.root, intent,
                                   host_owner_dead=_owner_proof(state="alive")).reason == "owner_alive"
        assert el.prove_quiescence(self.root, intent,
                                   host_owner_dead=_owner_proof(owner_instance_id="sha256:" + "b" * 32)
                                   ).reason == "owner_proof_invalid"

    def test_intent_schema_is_exact(self):
        extra = _intent(extra=1)
        assert el.prove_quiescence(self.root, extra).reason == "intent_schema"
        missing = _intent()
        missing.pop("profile_id")
        assert el.prove_quiescence(self.root, missing).reason == "intent_schema"
        nfd = _intent(profile_id="w8-shadow")
        nfd["profile_id"] = "w8-shadow".replace("s", "s\u0301")
        assert el.prove_quiescence(self.root, nfd).reason == "intent_schema"

    def test_canonical_intent_validator_rejects_divergence(self):
        _load()
        import attempt_bundle as ab
        valid = _intent()
        assert el.validate_intent(valid) == ab.validate_intent(valid)
        for bad in (_intent(shape="unknown-shape"),
                    _intent(attempt_id="sha256:" + "9" * 64)):
            with pytest.raises(el.LeaseError) as lease_error:
                el.validate_intent(bad)
            assert lease_error.value.reason == "intent_schema"
            with pytest.raises(ab.BundleError) as bundle_error:
                ab.validate_intent(bad)
            assert bundle_error.value.reason == "intent_schema"

    def test_stale_token_refuses(self):
        intent = _intent(fencing_token=2)
        assert el.prove_quiescence(self.root, intent).reason == "lease_mismatch"


class TestPrivacy:
    def test_no_raw_refs_or_paths_in_lease_store(self, tmp_path):
        _load()
        sentinel = "secret-logical-ref"
        result = el.issue_lease(tmp_path, run_id=RUN, profile_id="w8-shadow",
                                owner_instance_id=OWNER, fencing_token=1,
                                issued_at=ISSUED, expires_at=EXPIRES)
        assert result.outcome == "created"
        blobs = [path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()]
        blobs.append(repr(result).encode())
        assert all(sentinel.encode() not in blob for blob in blobs)
        assert all(str(tmp_path).encode() not in blob for blob in blobs)


class TestFaults:
    def setup_method(self):
        _load()
        self.root = tempfile.mkdtemp()

    def issue(self):
        return el.issue_lease(self.root, run_id=RUN, profile_id="w8-shadow",
                              owner_instance_id=OWNER, fencing_token=1,
                              issued_at=ISSUED, expires_at=EXPIRES)

    def test_materialization_failure_leaves_no_lease(self, monkeypatch):
        def boom(*args, **kwargs):
            raise OSError("fsync")
        monkeypatch.setattr(el, "_materialize", boom)
        result = self.issue()
        assert result.outcome == "rejected" and result.reason == "io_error"
        assert el.get_lease(self.root, RUN) is None
        assert not list((Path(self.root) / "ctxvm-shadow" / "leases").glob("*.tmp"))

    def test_transition_audit_wins_over_materialization_failure(self, monkeypatch):
        assert self.issue().outcome == "created"
        monkeypatch.setattr(el, "_materialize", lambda *a, **k: (_ for _ in ()).throw(OSError("fsync")))
        result = el.transition_lease(self.root, RUN, "revoked", owner_instance_id=OWNER,
                                     fencing_token=1)
        assert result.outcome == "transitioned"
        assert el.get_lease(self.root, RUN)["status"] == "revoked"

    def test_stale_lock_file_is_not_authoritative(self):
        assert self.issue().outcome == "created"
        lock = (Path(self.root) / "ctxvm-shadow" / "attempts"
                / (_intent()["attempt_id"].split(":")[1] + ".lock"))
        lock.parent.mkdir(parents=True)
        lock.write_bytes(b"")
        result = el.prove_quiescence(self.root, _intent(), host_owner_dead=_owner_proof())
        assert result.proved

    def test_link_failure_removes_temp_and_audit(self, monkeypatch):
        def boom(*args, **kwargs):
            raise OSError("link")
        monkeypatch.setattr(el.os, "link", boom)
        result = self.issue()
        assert result.outcome == "rejected" and result.reason == "io_error"
        assert el.get_lease(self.root, RUN) is None
        assert not list((Path(self.root) / "ctxvm-shadow" / "leases").glob("*.tmp"))


def test_issue_materialization_truncate_failure_is_fail_closed(tmp_path):
    """A rejected issue must not leave an active authoritative lease if rollback truncate fails."""
    from live import experiment_lease as el
    orig_mat, orig_trunc = el._materialize, el._truncate
    el._materialize = lambda *a, **k: (_ for _ in ()).throw(OSError("fsync"))
    el._truncate = lambda *a, **k: (_ for _ in ()).throw(OSError("truncate"))
    try:
        r = el.issue_lease(tmp_path, run_id=RUN, profile_id="w8-shadow",
                           owner_instance_id=OWNER, fencing_token=1,
                           issued_at=ISSUED, expires_at=EXPIRES)
        assert r.outcome != "created"
        lease = el.get_lease(tmp_path, RUN)
        assert lease is None or r.outcome == "conflict"
    finally:
        el._materialize, el._truncate = orig_mat, orig_trunc


def test_quiescence_rejects_partial_intent(tmp_path):
    from live import experiment_lease as el
    el.issue_lease(tmp_path, run_id=RUN, profile_id="w8-shadow",
                   owner_instance_id=OWNER, fencing_token=1,
                   issued_at=ISSUED, expires_at=EXPIRES)
    el.transition_lease(tmp_path, RUN, "released", owner_instance_id=OWNER, fencing_token=1)
    partial = {"attempt_id": ATTEMPT, "run_id": RUN, "owner_instance_id": OWNER, "fencing_token": 1}
    q = el.prove_quiescence(tmp_path, partial)
    assert not q.proved
    assert q.reason == "intent_schema"


def test_unreadable_authoritative_audit_fails_closed(tmp_path):
    """Authoritative audit unreadable must not allow quiescence from materialized cache."""
    import os, stat
    from live import experiment_lease as el
    if os.geteuid() == 0:
        pytest.skip("chmod 000 does not block root reads")
    el.issue_lease(tmp_path, run_id=RUN, profile_id="w8-shadow",
                   owner_instance_id=OWNER, fencing_token=1,
                   issued_at=ISSUED, expires_at=EXPIRES)
    base = tmp_path / "ctxvm-shadow" / "leases"
    audit = base / (RUN.split(":")[1] + ".transitions.jsonl")
    current = base / (RUN.split(":")[1] + ".json")
    current.write_text(current.read_text().replace('"active"', '"released"'))
    audit.chmod(0o000)
    try:
        with pytest.raises(el.LeaseError):
            el.get_lease(tmp_path, RUN)
        intent = {
            "schema": "ctxvm-attempt-intent/v1", "attempt_id": _intent()["attempt_id"],
            "run_id": RUN, "owner_instance_id": OWNER, "attempt": 1,
            "shape": "read-once-pressure", "started_at": ISSUED,
            "profile_id": "w8-shadow", "fencing_token": 1,
        }
        q = el.prove_quiescence(tmp_path, intent)
        assert not q.proved
        assert q.reason == "io_error"
    finally:
        audit.chmod(stat.S_IRUSR | stat.S_IWUSR)
