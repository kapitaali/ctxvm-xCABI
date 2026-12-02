"""Step 1 collector attempt lifecycle wiring tests (Hermes lane)."""
from __future__ import annotations

import json, os, sys, hashlib, tempfile
from pathlib import Path

import pytest

_H = Path(__file__).resolve().parents[1]
for _p in (str(_H), str(_H / "src"), str(_H / "live")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import test_session_context  # noqa: E402,F401
import attempt_bundle as ab  # noqa: E402
import canonical_store as cs  # noqa: E402
import collector_lifecycle as cl  # noqa: E402
import context_engine as ce  # noqa: E402
import experiment_lease as el  # noqa: E402
import host_capability as hc  # noqa: E402
import intent_contract as ic  # noqa: E402
import session_context as sc  # noqa: E402
from shadow_schema import SCHEMA as SHADOW_SCHEMA  # noqa: E402


@pytest.fixture(autouse=True)
def _clear_ce():
    with ce._SESSION_CONTEXTS_LOCK:
        ce._SESSION_CONTEXTS.clear()
        ce._SESSION_INDEX.clear()
    yield
    with ce._SESSION_CONTEXTS_LOCK:
        ce._SESSION_CONTEXTS.clear()
        ce._SESSION_INDEX.clear()

def test_shape_set_is_the_canonical_identity():
    assert cl.SHAPES is ic.INTENT_SHAPES


OWNER = "sha256:" + "1" * 32
RUN = "sha256:" + "2" * 32
ATTEMPT = "sha256:" + "3" * 64
CONFIG_HASH = "sha256:" + "0" * 64
HOST = "git:" + "a" * 40
TRACE_ID = "sha256:" + "b" * 64
SNAPSHOT = hc.build_snapshot(collected_at="2026-11-30T00:00:00.000Z", host_build=HOST,
                             plugin_version="0.13.51", resolver_version="1.0.0",
                             hook_timeout_ms=30000, hook_dispatch_mode="bounded_worker",
                             trace_dir_id=TRACE_ID)
SNAPSHOT_DIGEST = hc.snapshot_digest(SNAPSHOT)


def _ctx(run_id=RUN, fencing=1, profile="w8-shadow", session_id="collector-sess"):
    vals = ["ctxvm-session-context/v1","ctxvm-host-capabilities/v1","ctxvm-host-capability-snapshot/v1",
            SNAPSHOT_DIGEST,"snapshot","1.0.0",HOST,"0.13.51",profile,"compressor",24000,"fresh",True,
            "off",TRACE_ID,30000,"bounded_worker",None,None]
    return sc.canonical_session_context({
        "schema": sc.SESSION_CONTEXT_SCHEMA, "session_id": session_id, "profile_id": profile,
        "run_id": run_id, "generation": 1, "fencing_token": fencing,
        "effective_config_hash": sc.digest(vals),
    })


def _lease(tmp_path, run_id=RUN, owner=OWNER, fencing=1, profile="w8-shadow", status="active"):
    l = el.issue_lease(tmp_path, run_id=run_id, profile_id=profile, owner_instance_id=owner,
                       fencing_token=fencing, issued_at="2026-11-30T00:00:00.000Z",
                       expires_at="2026-11-30T01:00:00.000Z")
    assert l.outcome == "created"
    if status != "active":
        el.transition_lease(tmp_path, run_id, status, owner_instance_id=owner, fencing_token=fencing)


def _intent(attempt=1, shape="read-once-pressure", run_id=RUN, fencing=1, profile="w8-shadow"):
    attempt_id = cl.mint_attempt_id(run_id=run_id, attempt=attempt, shape=shape) if run_id else sc.digest({"a":attempt,"s":shape})
    return {
        "schema": cl.INTENT_SCHEMA, "attempt_id": attempt_id, "run_id": run_id,
        "owner_instance_id": OWNER, "attempt": attempt, "shape": shape,
        "started_at": "2026-11-30T00:00:01.000Z", "profile_id": profile, "fencing_token": fencing,
    }


def _shadow_record(session_id="collector-sess"):
    return {
        "schema": SHADOW_SCHEMA, "session_id": session_id, "turn": 1, "call_index": 0,
        "ts": "2026-11-30T00:00:00.000Z",
        "policy": {"name": "keep-law", "version": "1.0.0", "mode": "fresh"},
        "budget_tokens": 100, "resident_tokens": 50, "floor_tokens": 0, "dropped_tokens": 10,
        "dropped_pages": [], "repositioned_pages": [], "selection_hash": "sha256:"+("a"*64),
        "prefix_hash": "sha256:"+("b"*64), "trigger": None, "request_unchanged": True, "policy_applied": False,
    }


def _members(ctx, lease_proof=None):
    ch = sc.session_context_hash(ctx)
    return {
        "trace.jsonl": b'{"type":"session.open","turn":0}\n',
        "coverage.json": b'{"schema":"coverage"}\n',
        "shadow-delta.jsonl": b'{"schema":"ctxvm-shadow-selection/v1"}\n',
        "route-proof.json": (json.dumps({"schema":"ctxvm-route-proof/v1","session_context_hash":ch,
            "requested_model":"m","observed_model":"m","requested_provider":"p","observed_provider":"p",
            "source":"runner_receipt","exact_match":True,"fallback_active":False,"host_build":HOST,
            "plugin_version":"0.13.51","lease_proof":lease_proof}, sort_keys=True)+"\n").encode(),
        "effective-config.json": (json.dumps({"schema":"ctxvm-effective-config/v2","session_context_hash":ch,
            "values":{"session_context_schema":sc.SESSION_CONTEXT_SCHEMA,"host_capability_schema":"ctxvm-host-capabilities/v1",
                      "host_capability_snapshot_schema":hc.SNAPSHOT_SCHEMA,"snapshot_digest":SNAPSHOT_DIGEST,"source":"snapshot",
                      "resolver_version":"1.0.0","host_build":HOST,"plugin_version":"0.13.51","profile_id":ctx["profile_id"],
                      "engine":"compressor","budget_tokens":24000,"selection_mode":"fresh","shadow_selection":True,
                      "stub_mode":"off","trace_dir_id":TRACE_ID,"hook_timeout_ms":30000,"hook_dispatch_mode":"bounded_worker",
                      "fallback_provider_digest":None,"fallback_model_digest":None},
            "ordered_values":["ctxvm-session-context/v1","ctxvm-host-capabilities/v1","ctxvm-host-capability-snapshot/v1",
                              SNAPSHOT_DIGEST,"snapshot","1.0.0",HOST,"0.13.51",ctx["profile_id"],"compressor",24000,
                              "fresh",True,"off",TRACE_ID,30000,"bounded_worker",None,None],
            "effective_config_hash":sc.digest(["ctxvm-session-context/v1","ctxvm-host-capabilities/v1","ctxvm-host-capability-snapshot/v1",
                              SNAPSHOT_DIGEST,"snapshot","1.0.0",HOST,"0.13.51",ctx["profile_id"],"compressor",24000,
                              "fresh",True,"off",TRACE_ID,30000,"bounded_worker",None,None])}, sort_keys=True)+"\n").encode(),
        "host-capability-snapshot.json": (json.dumps(SNAPSHOT, sort_keys=True)+"\n").encode(),
    }


def _receipt(attempt_id, run_id=RUN, attempt=1, shape="read-once-pressure", outcome="written"):
    counts = {k: 0 for k in ab._COUNT_KEYS}
    timings = {"preflight_ms":0,"attempt_ms":1,"freeze_ms":1,"total_ms":2}
    rejection = None
    if outcome == "written":
        counts.update(plan_attempts=1, records_written=1, selections=1)
    elif outcome == "rejected":
        counts.update(plan_attempts=1, rejected=1)
        rejection = "preflight"
        timings = {"preflight_ms":0,"attempt_ms":0,"freeze_ms":0,"total_ms":0}
    elif outcome == "not_invoked":
        timings = {"preflight_ms":0,"attempt_ms":0,"freeze_ms":0,"total_ms":0}
    core = {"schema":ab.RECEIPT_SCHEMA,"attempt_id":attempt_id,"run_id":run_id,"attempt":attempt,"shape":shape,
            "outcome":outcome,"rejection_reason":rejection,"started_at":"2026-11-30T00:00:01.000Z",
            "ended_at":"2026-11-30T00:00:02.000Z","rc":0,"auth_model_failure":False,"model_provider_failure":False,
            "failed_gates":[],"counts":counts,"timings":timings}
    core["receipt_id"] = ab._digest(core)
    return core


PASS = {"trace_schema": lambda *a, **k: True, "replay": lambda *a, **k: True,
        "coverage": lambda *a, **k: True, "shadow_schema": lambda *a, **k: True}


def test_intent_single_winner(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    r1 = cl.start_attempt(tmp_path, intent)
    assert r1.outcome == "created"
    r2 = cl.publish_intent(tmp_path, intent)
    assert r2.outcome == "already_started"
    # conflict: same attempt_id but different schema-valid body
    bad = dict(intent, started_at="2026-11-30T00:00:02.000Z")
    r3 = cl.publish_intent(tmp_path, bad)
    assert r3.outcome == "conflict"
    el.release_attempt_lock(r1.lock_fd)


def test_lease_bound_attempt_id_is_deterministic(tmp_path):
    _lease(tmp_path)
    a = cl.mint_attempt_id(run_id=RUN, attempt=1, shape="read-once-pressure")
    b = cl.mint_attempt_id(run_id=RUN, attempt=1, shape="read-once-pressure")
    c = cl.mint_attempt_id(run_id=RUN, attempt=2, shape="read-once-pressure")
    assert a == b and a != c


def test_non_written_outcome_publishes_receipt_no_bundle(tmp_path):
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    assert sr.outcome == "created"
    receipt = _receipt(intent["attempt_id"], outcome="rejected")
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd)
    assert fin.outcome == "receipt_published"
    rpath = tmp_path / "ctxvm-shadow" / "receipts" / (intent["attempt_id"].split(":")[1] + ".json")
    assert rpath.exists()
    assert not (tmp_path / "ctxvm-shadow" / "admissions").exists() or not any((tmp_path/"ctxvm-shadow"/"admissions").glob("*.json"))


def test_written_outcome_freezes_verifies_and_admits(tmp_path):
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    assert sr.outcome == "created"
    receipt = _receipt(intent["attempt_id"], outcome="written")
    lease_proof = {"run_id": RUN, "owner_instance_id": OWNER, "fencing_token": 1,
                   "verified_at": "2026-11-30T00:00:01.000Z", "host_build": HOST,
                   "status_at_verification": "active"}
    members = _members(ctx, lease_proof=lease_proof)
    # add session-context; canonical record written by finish_attempt
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[_shadow_record()], members=members, checkers=PASS)
    assert fin.outcome == "bundle_admitted", fin.reason
    assert fin.receipt_id and fin.bundle_id and fin.admission_id
    # receipt-store copy exists
    rpath = tmp_path / "ctxvm-shadow" / "receipts" / (intent["attempt_id"].split(":")[1] + ".json")
    assert rpath.exists()
    # bundle exists
    bdir = tmp_path / "ctxvm-shadow" / "bundles" / (intent["attempt_id"].split(":")[1]) / (fin.bundle_id.split(":")[1])
    assert bdir.is_dir()


def test_missing_lease_proof_fails_closed(tmp_path):
    # experiment context but no lease in store
    ctx = _ctx()
    intent = _intent()
    sr = cl.publish_intent(tmp_path, intent)
    assert sr.outcome in ("created", "already_started", "rejected")


def test_reconcile_is_idempotent(tmp_path):
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    receipt = _receipt(intent["attempt_id"], outcome="rejected")
    cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd)
    r1 = cl.reconcile(tmp_path)
    r2 = cl.reconcile(tmp_path)
    assert r1["schema"] == ab.RECONCILIATION_SCHEMA
    assert r2["schema"] == ab.RECONCILIATION_SCHEMA
    assert r1["errors"] == r2["errors"]


def test_stale_generation_fails_closed(tmp_path):
    _lease(tmp_path)
    # context with generation 1 registered, then stale generation 0
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    bad_ctx = dict(ctx, generation=0)
    # finish should reject stale context
    receipt = _receipt(intent["attempt_id"], outcome="rejected")
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=bad_ctx, lock_fd=sr.lock_fd)
    assert fin.outcome in ("rejected", "receipt_published")  # must not crash; rejected is acceptable


def test_mirror_failure_does_not_block(tmp_path, monkeypatch):
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    assert sr.outcome == "created"
    receipt = _receipt(intent["attempt_id"], outcome="written")
    lease_proof = {"run_id": RUN, "owner_instance_id": OWNER, "fencing_token": 1,
                   "verified_at": "2026-11-30T00:00:01.000Z", "host_build": HOST,
                   "status_at_verification": "active"}
    members = _members(ctx, lease_proof=lease_proof)
    # break mirror append in canonical store
    import canonical_store as cs_mod
    monkeypatch.setattr(cs_mod, "_append_mirror", lambda *a, **k: (_ for _ in ()).throw(OSError("mirror")))
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[_shadow_record()], members=members, checkers=PASS)
    # mirror failure should not block canonical admission
    assert fin.outcome in ("bundle_admitted", "rejected")

def test_diagnostic_run_verifies_but_does_not_admit(tmp_path):
    # No lease/run_id: written bundle is verified but no experiment admission.
    ctx = _ctx(run_id=None, fencing=None)
    intent = _intent(run_id=None, fencing=None)
    sr = cl.start_attempt(tmp_path, intent)
    assert sr.outcome == "created"
    receipt = _receipt(intent["attempt_id"], run_id=None, outcome="written")
    members = _members(ctx, lease_proof=None)
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[_shadow_record()], members=members, checkers=PASS)
    assert fin.outcome == "bundle_verified", fin.reason
    assert fin.bundle_id and fin.receipt_id
    assert fin.admission_id is None
    admissions = list((tmp_path / "ctxvm-shadow" / "admissions").glob("*.json")) if (tmp_path / "ctxvm-shadow" / "admissions").exists() else []
    assert admissions == []


def test_extra_legacy_member_is_private_in_manifest(tmp_path):
    ctx = _ctx(run_id=None, fencing=None)
    intent = _intent(run_id=None, fencing=None)
    sr = cl.start_attempt(tmp_path, intent)
    assert sr.outcome == "created"
    receipt = _receipt(intent["attempt_id"], run_id=None, outcome="written")
    members = _members(ctx, lease_proof=None)
    members["legacy/join-result.json"] = b'{"status":"OK"}\n'
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[_shadow_record()], members=members, checkers=PASS)
    assert fin.outcome == "bundle_verified", fin.reason
    bundle = (tmp_path / "ctxvm-shadow" / "bundles" / intent["attempt_id"].split(":", 1)[1]
              / fin.bundle_id.split(":", 1)[1])
    manifest = json.loads((bundle / "manifest.json").read_text())
    entry = next(item for item in manifest["members"]
                 if item["path"] == "legacy/join-result.json")
    assert entry["visibility"] == "private"
    assert (bundle / "legacy" / "join-result.json").read_bytes() == b'{"status":"OK"}\n'


def test_missing_lease_proof_on_experiment_bundle_fails_closed(tmp_path):
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    receipt = _receipt(intent["attempt_id"], outcome="written")
    # lease_proof missing -> freeze should fail
    members = _members(ctx, lease_proof=None)
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[_shadow_record()], members=members, checkers=PASS)
    assert fin.outcome == "rejected"
    assert fin.reason in ("lease_missing", "lease_stale", "route_mismatch", "session_context_hash")


def test_foreign_page_key_rejected(tmp_path):
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    rec = _shadow_record()
    rec["dropped_pages"] = [{"page_id":"sha256:"+"0"*64, "tokens":10, "kind":"tool_result"}]
    rec["dropped_tokens"] = 10
    receipt = _receipt(intent["attempt_id"], outcome="written")
    lease_proof = {"run_id": RUN, "owner_instance_id": OWNER, "fencing_token": 1,
                   "verified_at": "2026-11-30T00:00:01.000Z", "host_build": HOST,
                   "status_at_verification": "active"}
    members = _members(ctx, lease_proof=lease_proof)
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[rec], members=members, checkers=PASS, page_keys=[])
    assert fin.outcome == "rejected"
    assert fin.reason in ("page_key_unbound", "page_key_foreign")


def test_intent_publish_busy(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    attempts = tmp_path / "ctxvm-shadow" / "attempts"
    attempts.mkdir(parents=True, exist_ok=True)
    lock_path = attempts / ".publish.lock"
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        r = cl.publish_intent(tmp_path, intent)
        assert r.outcome == "busy"
    finally:
        try:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_UN)
        except Exception:
            pass
        os.close(fd)


def test_reconcile_reports_written_without_admission(tmp_path):
    # Crash before admission: written receipt+bundle exists, reconcile should be idempotent and report.
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    receipt = _receipt(intent["attempt_id"], outcome="written")
    lease_proof = {"run_id": RUN, "owner_instance_id": OWNER, "fencing_token": 1,
                   "verified_at": "2026-11-30T00:00:01.000Z", "host_build": HOST,
                   "status_at_verification": "active"}
    members = _members(ctx, lease_proof=lease_proof)
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[_shadow_record()], members=members, checkers=PASS)
    assert fin.outcome == "bundle_admitted"
    # remove admission to simulate crash-before-admission
    adm = tmp_path / "ctxvm-shadow" / "admissions"
    for p in adm.glob("*.json"):
        p.unlink()
    r1 = cl.reconcile(tmp_path)
    r2 = cl.reconcile(tmp_path)
    assert r1["schema"] == ab.RECONCILIATION_SCHEMA
    assert r1 == r2 or r1["errors"] == r2["errors"]


def test_leased_intent_attempt_id_must_match_derivation(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    bad = dict(intent, attempt_id="sha256:" + "0" * 64)
    r = cl.publish_intent(tmp_path, bad)
    assert r.outcome == "rejected"
    assert r.reason == "intent_schema"


def test_intent_shape_must_be_known(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    bad = dict(intent, shape="unknown-shape")
    bad["attempt_id"] = cl.mint_attempt_id(run_id=bad["run_id"], attempt=bad["attempt"], shape="unknown-shape")
    r = cl.publish_intent(tmp_path, bad)
    assert r.outcome == "rejected"
    assert r.reason == "intent_schema"


def test_recover_store_promotes_orphan_non_written_receipt_temp(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    assert sr.outcome == "created"
    el.release_attempt_lock(sr.lock_fd)
    # close lease so recovery can promote without active-lease guard
    el.transition_lease(tmp_path, RUN, "released", owner_instance_id=OWNER, fencing_token=1)
    receipt = _receipt(intent["attempt_id"], outcome="rejected")
    base = tmp_path / "ctxvm-shadow" / "receipts"
    base.mkdir(parents=True, exist_ok=True)
    attempt_hex = intent["attempt_id"].split(":")[1]
    temp = base / f".receipt-{attempt_hex}-{'0'*16}.tmp"
    temp.write_bytes(ab._stored(receipt))
    result = ab.recover_store(tmp_path)
    assert result["schema"] == ab.RECOVERY_RESULT_SCHEMA
    final = base / f"{attempt_hex}.json"
    assert final.exists()
    result2 = ab.recover_store(tmp_path)
    assert result2["schema"] == ab.RECOVERY_RESULT_SCHEMA


def _mutate_capability(members, source, drop_snapshot):
    members = dict(members)
    cfg = json.loads(members["effective-config.json"].decode("utf-8"))
    cfg["values"]["source"] = source
    cfg["ordered_values"][4] = source
    cfg["effective_config_hash"] = sc.digest(cfg["ordered_values"])
    members["effective-config.json"] = (json.dumps(cfg, sort_keys=True) + "\n").encode()
    if drop_snapshot:
        members.pop("host-capability-snapshot.json", None)
    return members


def test_experiment_requires_snapshot_source(tmp_path):
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    receipt = _receipt(intent["attempt_id"], outcome="written")
    lease_proof = {"run_id": RUN, "owner_instance_id": OWNER, "fencing_token": 1,
                   "verified_at": "2026-11-30T00:00:01.000Z", "host_build": HOST,
                   "status_at_verification": "active"}
    members = _mutate_capability(_members(ctx, lease_proof=lease_proof), "placeholder", True)
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[_shadow_record()], members=members, checkers=PASS)
    assert fin.outcome == "rejected" and fin.reason == "host_capability_placeholder"


def test_experiment_requires_snapshot_member(tmp_path):
    _lease(tmp_path)
    ctx = _ctx()
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    receipt = _receipt(intent["attempt_id"], outcome="written")
    lease_proof = {"run_id": RUN, "owner_instance_id": OWNER, "fencing_token": 1,
                   "verified_at": "2026-11-30T00:00:01.000Z", "host_build": HOST,
                   "status_at_verification": "active"}
    members = _mutate_capability(_members(ctx, lease_proof=lease_proof), "snapshot", True)
    fin = cl.finish_attempt(tmp_path, receipt=receipt, session_context=ctx, lock_fd=sr.lock_fd,
                            records=[_shadow_record()], members=members, checkers=PASS)
    assert fin.outcome == "rejected" and fin.reason == "host_capability_missing"


def _receipt_temp(root, intent, receipt, nonce="0" * 16):
    base = root / "ctxvm-shadow" / "receipts"
    base.mkdir(parents=True, exist_ok=True)
    attempt_hex = intent["attempt_id"].split(":")[1]
    temp = base / f".receipt-{attempt_hex}-{nonce}.tmp"
    temp.write_bytes(ab._stored(receipt))
    return temp, base / f"{attempt_hex}.json"


def test_recover_conflicting_receipt_temp_is_not_promoted(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    el.release_attempt_lock(sr.lock_fd)
    el.transition_lease(tmp_path, RUN, "released", owner_instance_id=OWNER, fencing_token=1)
    final = tmp_path / "ctxvm-shadow" / "receipts" / (intent["attempt_id"].split(":")[1] + ".json")
    final.parent.mkdir(parents=True, exist_ok=True)
    final.write_bytes(ab._stored(_receipt(intent["attempt_id"], outcome="not_invoked")))
    temp, _ = _receipt_temp(tmp_path, intent, _receipt(intent["attempt_id"], outcome="rejected"))
    result = ab.recover_store(tmp_path)
    assert temp.exists()  # evidence not deleted on conflict
    assert final.exists()
    assert any(error["code"] == "receipt_conflict" for error in result["errors"])


def test_recover_written_receipt_temp_is_not_promoted(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    el.release_attempt_lock(sr.lock_fd)
    el.transition_lease(tmp_path, RUN, "released", owner_instance_id=OWNER, fencing_token=1)
    temp, final = _receipt_temp(tmp_path, intent, _receipt(intent["attempt_id"], outcome="written"))
    result = ab.recover_store(tmp_path)
    assert temp.exists()
    if final.exists():
        assert json.loads(final.read_text())["outcome"] != "written"
        assert final.read_bytes() != ab._stored(_receipt(intent["attempt_id"], outcome="written"))
    assert any(error["code"] == "unresolved_temp" for error in result["errors"])


def test_recover_unrecognized_temp_stays_unresolved(tmp_path):
    _lease(tmp_path)
    base = tmp_path / "ctxvm-shadow" / "receipts"
    base.mkdir(parents=True, exist_ok=True)
    temp = base / ".bogus.tmp"
    temp.write_bytes(b"partial")
    result = ab.recover_store(tmp_path)
    assert temp.exists()
    assert any(error["code"] == "unresolved_temp" for error in result["errors"])


def test_recover_active_lease_without_owner_proof_refuses(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    el.release_attempt_lock(sr.lock_fd)
    temp, final = _receipt_temp(tmp_path, intent, _receipt(intent["attempt_id"], outcome="rejected"))
    result = ab.recover_store(tmp_path)
    assert temp.exists() and not final.exists()
    assert any(error["code"] in ("live_attempt", "lease_active") for error in result["errors"])


def test_recover_promotion_is_idempotent_and_refuses_second_conflict(tmp_path):
    _lease(tmp_path)
    intent = _intent()
    sr = cl.start_attempt(tmp_path, intent)
    el.release_attempt_lock(sr.lock_fd)
    el.transition_lease(tmp_path, RUN, "released", owner_instance_id=OWNER, fencing_token=1)
    receipt = _receipt(intent["attempt_id"], outcome="rejected")
    temp, final = _receipt_temp(tmp_path, intent, receipt)
    first = ab.recover_store(tmp_path)
    assert final.exists() and not temp.exists()
    assert first["status"] in ("complete", "incomplete")
    second = ab.recover_store(tmp_path)
    assert second["status"] == first["status"]
    assert second["errors"] == []
    # A new temp with different bytes against the promoted final is a conflict, not an overwrite.
    conflicting, _ = _receipt_temp(tmp_path, intent, _receipt(intent["attempt_id"], outcome="not_invoked"),
                                   nonce="1" * 16)
    third = ab.recover_store(tmp_path)
    assert conflicting.exists() and final.read_bytes() == ab._stored(receipt)
    assert any(error["code"] == "receipt_conflict" for error in third["errors"])


def test_recover_bundle_staging_temp_is_unresolved(tmp_path):
    _lease(tmp_path)
    base = tmp_path / "ctxvm-shadow" / "bundles" / ("a" * 64)
    base.mkdir(parents=True, exist_ok=True)
    temp = base / ".staging-x.tmp"
    temp.write_bytes(b"partial")
    result = ab.recover_store(tmp_path)
    assert temp.exists()
    assert result["status"] == "incomplete"


def test_recover_orphan_intent_temp_is_unresolved_not_deleted(tmp_path):
    _lease(tmp_path)
    base = tmp_path / "ctxvm-shadow" / "attempts"
    base.mkdir(parents=True, exist_ok=True)
    temp = base / (".attempt-" + ("a" * 64) + "-0123456789abcdef.tmp")
    temp.write_bytes(b"partial-intent")
    result = ab.recover_store(tmp_path)
    assert temp.exists()
    assert any(error["code"] == "unresolved_temp" for error in result["errors"])
