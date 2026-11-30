"""Collector attempt lifecycle seam regressions."""

from __future__ import annotations

import fcntl
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

_H = Path(__file__).resolve().parents[1]
for _p in (str(_H), str(_H / "src"), str(_H / "live")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Install the standalone host ABC stub before context_engine is captured anywhere.
import test_attempt_bundle as fixtures  # noqa: E402,F401
import attempt_bundle as ab  # noqa: E402
import collector_lifecycle as cl  # noqa: E402
import session_context as sc  # noqa: E402

ATTEMPT = fixtures.ATTEMPT
OWNER = "sha256:" + "2" * 32
CONTEXT = fixtures._context()
INTENT = {
    "schema": "ctxvm-attempt-intent/v1",
    "attempt_id": ATTEMPT,
    "run_id": None,
    "owner_instance_id": OWNER,
    "attempt": 1,
    "shape": "read-once-pressure",
    "started_at": "2026-11-30T00:00:00.000Z",
    "profile_id": "default",
    "fencing_token": None,
}


class TestIntent:
    def test_single_winner_and_conflict(self, tmp_path):
        first = cl.publish_intent(tmp_path, INTENT)
        assert first.outcome == "created"
        same = cl.publish_intent(tmp_path, INTENT)
        assert same.outcome == "already_started"
        changed = cl.publish_intent(tmp_path, dict(INTENT, started_at="2026-11-30T00:00:01.000Z"))
        assert changed.outcome == "conflict" and changed.reason == "attempt_conflict"
        assert not (tmp_path / "ctxvm-shadow" / "receipts").exists()

    def test_busy_publish_lock(self, tmp_path):
        attempts = tmp_path / "ctxvm-shadow" / "attempts"
        attempts.mkdir(parents=True)
        fd = os.open(str(attempts / ".publish.lock"), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = cl.publish_intent(tmp_path, INTENT)
            assert result.outcome == "busy" and result.reason == "publish_lock_busy"
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def test_intent_schema_rejected(self, tmp_path):
        assert cl.publish_intent(tmp_path, dict(INTENT, extra=1)).outcome == "rejected"
        assert cl.publish_intent(tmp_path, dict(INTENT, profile_id="bad/id")).outcome == "rejected"


class TestIdentity:
    def test_mint_is_deterministic(self):
        one = cl.mint_attempt_id(run_id="sha256:" + "1" * 32, attempt=1, shape="read-once-pressure")
        two = cl.mint_attempt_id(run_id="sha256:" + "1" * 32, attempt=1, shape="read-once-pressure")
        three = cl.mint_attempt_id(run_id="sha256:" + "1" * 32, attempt=2, shape="read-once-pressure")
        assert one == two and one != three
        assert one.startswith("sha256:") and len(one) == 71

    def test_mint_rejects_bad_inputs(self):
        with pytest.raises(cl.LifecycleError):
            cl.mint_attempt_id(run_id="bad", attempt=1, shape="x")
        with pytest.raises(cl.LifecycleError):
            cl.mint_attempt_id(run_id="sha256:" + "1" * 32, attempt=0, shape="x")


class TestTerminal:
    def test_non_written_receipt_has_no_bundle_or_admission(self, tmp_path):
        start = cl.start_attempt(tmp_path, INTENT)
        assert start.outcome == "created" and start.lock_fd is not None
        receipt = fixtures._receipt("not_invoked")
        result = cl.finish_attempt(tmp_path, receipt=receipt, session_context=CONTEXT,
                                   lock_fd=start.lock_fd)
        assert result.outcome == "receipt_published"
        assert (tmp_path / "ctxvm-shadow" / "receipts" / (ab._hex(ATTEMPT) + ".json")).exists()
        assert not (tmp_path / "ctxvm-shadow" / "bundles").exists()
        assert not (tmp_path / "ctxvm-shadow" / "admissions").exists()

    def test_written_freezes_links_verifies_and_admits(self, tmp_path):
        start = cl.start_attempt(tmp_path, INTENT)
        assert start.outcome == "created"
        receipt = fixtures._receipt()
        envelope = fixtures.cs.build_envelope(CONTEXT, ATTEMPT, fixtures._shadow_record())
        members = fixtures._members(CONTEXT, receipt, envelope)
        result = cl.finish_attempt(tmp_path, receipt=receipt, session_context=CONTEXT,
                                   lock_fd=start.lock_fd, members=members,
                                   checkers=fixtures.PASS_CHECKERS)
        assert result.outcome == "bundle_admitted", result
        base = tmp_path / "ctxvm-shadow"
        assert (base / "receipts" / (ab._hex(ATTEMPT) + ".json")).exists()
        assert (base / "attempt-bundles" / (ab._hex(ATTEMPT) + ".json")).exists()
        assert list((base / "admissions").glob("*.json"))

    def test_missing_intent_fails_closed(self, tmp_path):
        result = cl.finish_attempt(tmp_path, receipt=fixtures._receipt("not_invoked"),
                                   session_context=CONTEXT, lock_fd=None)
        assert result.outcome == "rejected" and result.reason == "intent_missing"

    def test_stale_generation_record_is_rejected(self, tmp_path):
        start = cl.start_attempt(tmp_path, INTENT)
        stale = dict(CONTEXT, generation=2)
        with pytest.raises(cl.LifecycleError):
            cl.write_records(tmp_path, session_id="sess-1", session_context=stale,
                             attempt_id=ATTEMPT, records=[fixtures._shadow_record()])
        cl.finish_attempt(tmp_path, receipt=fixtures._receipt("not_invoked"),
                          session_context=CONTEXT, lock_fd=start.lock_fd)


    def test_receipt_publication_is_idempotent(self, tmp_path):
        start = cl.start_attempt(tmp_path, INTENT)
        receipt = fixtures._receipt("not_invoked")
        first = cl.finish_attempt(tmp_path, receipt=receipt, session_context=CONTEXT,
                                  lock_fd=start.lock_fd)
        second = cl.finish_attempt(tmp_path, receipt=receipt, session_context=CONTEXT, lock_fd=None)
        assert first.outcome == second.outcome == "receipt_published"

    def test_mirror_failure_does_not_block_admission(self, tmp_path, monkeypatch):
        start = cl.start_attempt(tmp_path, INTENT)
        receipt = fixtures._receipt()
        envelope = fixtures.cs.build_envelope(CONTEXT, ATTEMPT, fixtures._shadow_record())
        members = fixtures._members(CONTEXT, receipt, envelope)
        monkeypatch.setattr(cl._cs, "_append_mirror", lambda root, record: False)
        result = cl.finish_attempt(tmp_path, receipt=receipt, session_context=CONTEXT,
                                   lock_fd=start.lock_fd, members=members,
                                   checkers=fixtures.PASS_CHECKERS)
        assert result.outcome == "bundle_admitted"

    def test_reconcile_after_written_is_clean(self, tmp_path):
        start = cl.start_attempt(tmp_path, INTENT)
        receipt = fixtures._receipt()
        envelope = fixtures.cs.build_envelope(CONTEXT, ATTEMPT, fixtures._shadow_record())
        cl.finish_attempt(tmp_path, receipt=receipt, session_context=CONTEXT,
                          lock_fd=start.lock_fd, members=fixtures._members(CONTEXT, receipt, envelope),
                          checkers=fixtures.PASS_CHECKERS)
        result = cl.reconcile(tmp_path)
        assert result.get("errors") == []
