"""Lease proof integration into AttemptBundle recovery/quarantine paths."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

_HERMES = Path(__file__).resolve().parents[1]
for _path in (str(_HERMES), str(_HERMES / "src"), str(_HERMES / "live")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import attempt_bundle as ab  # noqa: E402
import experiment_lease as el  # noqa: E402

ATTEMPT = "sha256:" + "3" * 64
OWNER = "sha256:" + "2" * 32
ISSUED = "2026-11-30T00:00:00.000Z"


def _owner_proof(state="dead"):
    return {
        "schema": el.OWNER_PROOF_SCHEMA,
        "owner_instance_id": OWNER,
        "state": state,
        "source_digest": "sha256:" + "4" * 64,
        "verified_at": ISSUED,
    }


def _intent(run_id=None, fencing=None):
    return {
        "schema": "ctxvm-attempt-intent/v1",
        "attempt_id": ATTEMPT,
        "run_id": run_id,
        "owner_instance_id": OWNER,
        "attempt": 1,
        "shape": "read-once-pressure",
        "started_at": ISSUED,
        "profile_id": "w8-shadow",
        "fencing_token": fencing,
    }


def _store(intent):
    root = Path(tempfile.mkdtemp())
    base = root / "ctxvm-shadow"
    (base / "attempts").mkdir(parents=True)
    (base / "attempts" / (ATTEMPT.split(":")[1] + ".json")).write_text(
        json.dumps(intent), encoding="utf-8")
    return root


def test_quarantine_requires_quiescence_proof():
    root = _store(_intent())
    temp = root / "ctxvm-shadow" / "receipts" / (".receipt-" + ATTEMPT.split(":")[1] + "-0123456789abcdef.tmp")
    temp.parent.mkdir()
    temp.write_text("{}", encoding="utf-8")

    refused = ab.quarantine_temp(root, temp, "orphan_temp")
    assert refused["status"] == "failed"
    assert temp.exists()

    proved = ab.quarantine_temp(root, temp, "orphan_temp", owner_dead=_owner_proof())
    assert proved["status"] == "quarantined"
    assert not temp.exists()


def test_recover_terminalizes_only_with_proof():
    root = _store(_intent())
    refused = ab.recover_store(root)
    assert refused["status"] == "incomplete"
    assert not (root / "ctxvm-shadow" / "receipts" / (ATTEMPT.split(":")[1] + ".json")).exists()

    proved = ab.recover_store(root, owner_dead_proofs={ATTEMPT: _owner_proof()})
    receipt = root / "ctxvm-shadow" / "receipts" / (ATTEMPT.split(":")[1] + ".json")
    assert receipt.exists()
    assert any(action["kind"] == "intent_terminalized" for action in proved["actions"])


def test_quarantine_rejects_live_owner_and_host_quiescent():
    root = _store(_intent())
    temp = root / "ctxvm-shadow" / "receipts" / (".receipt-" + ATTEMPT.split(":")[1] + "-0123456789abcdef.tmp")
    temp.parent.mkdir()
    temp.write_text("{}", encoding="utf-8")
    alive = ab.quarantine_temp(root, temp, "orphan_temp", owner_dead=_owner_proof("alive"))
    assert alive["status"] == "failed"
    assert any(error["code"] in {"live_attempt", "owner_alive"} for error in alive["errors"])
    forbidden = ab.quarantine_temp(root, temp, "orphan_temp", host_quiescent=True)
    assert forbidden["status"] == "failed"


def test_quarantine_attempt_temp_rechecks_intent_after_publish_lock(tmp_path):
    import json
    import attempt_bundle as ab
    attempt = "sha256:" + "c" * 64
    owner = "sha256:" + "d" * 32
    base = tmp_path / "ctxvm-shadow"
    (base / "attempts").mkdir(parents=True, exist_ok=True)
    (base / "receipts").mkdir(parents=True, exist_ok=True)
    temp = base / "attempts" / f".attempt-{ab._hex(attempt)}-0123456789abcdef.tmp"
    temp.write_text("{}")
    intent_path = base / "attempts" / f"{ab._hex(attempt)}.json"
    real_try = ab._try_lock_nb

    def patched_try(path):
        fd = real_try(path)
        if str(path).endswith(".publish.lock") and fd is not None:
            intent_path.write_text(json.dumps({
                "schema": "ctxvm-attempt-intent/v1",
                "attempt_id": attempt,
                "run_id": None,
                "owner_instance_id": owner,
                "attempt": 1,
                "shape": "read-once-pressure",
                "started_at": "2026-11-30T00:00:00.000Z",
                "profile_id": "w8-shadow",
                "fencing_token": None,
            }))
        return fd

    ab._try_lock_nb = patched_try
    try:
        r = ab.quarantine_temp(tmp_path, temp, "orphan_temp")
        assert r["status"] == "failed"
        assert temp.exists()
        assert intent_path.exists()
    finally:
        ab._try_lock_nb = real_try
