"""AttemptBundle freeze, verifier, receipt, admission, and recovery regressions."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

_H = Path(__file__).resolve().parents[1]
for _p in (str(_H), str(_H / "src"), str(_H / "live")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Import the Step 1 suite first: it installs the standalone host ABC stub before any module
# captures context_engine's host-ABC branch.
import test_session_context  # noqa: E402,F401

import attempt_bundle as ab  # noqa: E402
import canonical_store as cs  # noqa: E402
import context_engine as ce  # noqa: E402
import session_context as sc  # noqa: E402
from shadow_schema import SCHEMA as SHADOW_SCHEMA  # noqa: E402

ATTEMPT = "sha256:" + "c" * 64
SELECTION = "sha256:" + "a" * 64
PREFIX = "sha256:" + "b" * 64
CONFIG_HASH = "sha256:" + "0" * 64
PASS_CHECKERS = {name: (lambda *args, **kwargs: True)
                 for name in ("trace_schema", "replay", "coverage", "shadow_schema")}


def _context(**over):
    value = {"schema": sc.SESSION_CONTEXT_SCHEMA, "session_id": "sess-1",
             "profile_id": "default", "run_id": None, "generation": 1,
             "fencing_token": None, "effective_config_hash": CONFIG_HASH}
    value.update(over)
    return value


def _receipt(outcome="written", **over):
    counts = {key: 0 for key in (
        "plan_attempts", "records_written", "unbound", "rejected", "selections", "dropped_records",
        "dropped_pages", "page_opportunities", "later_tool_recall_opportunities",
        "later_identifier_scan_opportunities", "never_observed_opportunities",
        "ambiguous_opportunities")}
    timings = {"preflight_ms": 1, "attempt_ms": 2, "freeze_ms": 3, "total_ms": 6}
    if outcome == "written":
        counts.update(plan_attempts=1, records_written=1, selections=1)
    elif outcome != "written":
        timings = {key: 0 for key in timings}
        if outcome in ("unbound", "rejected"):
            counts["plan_attempts"] = 1
            counts[outcome] = 1
    value = {
        "schema": ab.RECEIPT_SCHEMA, "attempt_id": ATTEMPT, "run_id": None, "attempt": 1,
        "shape": "read-once-pressure", "outcome": outcome,
        "rejection_reason": "interrupted" if outcome == "rejected" else None,
        "started_at": "2026-11-30T00:00:00.000Z", "ended_at": "2026-11-30T00:00:01.000Z",
        "rc": 0, "auth_model_failure": False, "model_provider_failure": False,
        "failed_gates": ["attempt_interrupted"] if outcome == "rejected" else [],
        "counts": counts, "timings": timings,
    }
    value.update(over)
    core = {key: item for key, item in value.items() if key != "receipt_id"}
    value["receipt_id"] = ab._digest(core)
    return value


def _shadow_record():
    return {
        "schema": SHADOW_SCHEMA, "session_id": "sess-1", "turn": 1, "call_index": 0,
        "ts": "2026-11-30T00:00:00.000Z",
        "policy": {"name": "keep-law", "version": "1.0.0", "mode": "fresh"},
        "budget_tokens": 100, "resident_tokens": 50, "floor_tokens": 0, "dropped_tokens": 10,
        "dropped_pages": [], "repositioned_pages": [], "selection_hash": SELECTION,
        "prefix_hash": PREFIX, "trigger": None, "request_unchanged": True, "policy_applied": False,
    }


def _route(context_hash):
    return {"schema": "ctxvm-route-proof/v1", "session_context_hash": context_hash,
            "requested_model": "test/model", "observed_model": "test/model",
            "requested_provider": "test", "observed_provider": "test",
            "source": "request_hook", "exact_match": True, "fallback_active": False,
            "host_build": "git:" + "a" * 40, "plugin_version": "1.0.0", "lease_proof": None}


def _config(context_hash):
    values = {
        "session_context_schema": sc.SESSION_CONTEXT_SCHEMA,
        "host_capability_schema": "ctxvm-host-capabilities/v1",
        "resolver_version": "1.0.0", "host_build": "git:" + "a" * 40,
        "plugin_version": "1.0.0", "profile_id": "default", "engine": "ctxvm",
        "budget_tokens": 100, "selection_mode": "fresh", "shadow_selection": False,
        "stub_mode": "off", "trace_dir_id": "sha256:" + "b" * 64,
        "hook_timeout_ms": 30000, "hook_dispatch_mode": "bounded_worker",
        "fallback_provider_digest": None, "fallback_model_digest": None,
    }
    names = ["session_context_schema", "host_capability_schema", "resolver_version", "host_build",
             "plugin_version", "profile_id", "engine", "budget_tokens", "selection_mode",
             "shadow_selection", "stub_mode", "trace_dir_id", "hook_timeout_ms",
             "hook_dispatch_mode", "fallback_provider_digest", "fallback_model_digest"]
    ordered = [values[name] for name in names]
    return {"schema": "ctxvm-effective-config/v1", "session_context_hash": context_hash,
            "values": values, "ordered_values": ordered,
            "effective_config_hash": sc.digest(ordered)}


def _members(context, receipt, envelope):
    context_hash = sc.session_context_hash(context)
    return {
        "trace.jsonl": b'{"type":"session.open","turn":0}\n',
        "coverage.json": b'{"schema":"coverage"}\n',
        "shadow-delta.jsonl": ab._stored(envelope["record"]),
        "route-proof.json": ab._stored(_route(context_hash)),
        "effective-config.json": ab._stored(_config(context_hash)),
        "receipt.json": ab._stored(receipt),
        "session-context.json": ab._stored(context),
        "records/" + ab._hex(envelope["record_id"]) + ".json": ab._stored(envelope),
    }


def _setup(tmp_path):
    context = _context()
    receipt = _receipt()
    envelope = cs.build_envelope(context, ATTEMPT, _shadow_record())
    frozen = ab.freeze_bundle(store_root=str(tmp_path), attempt_id=ATTEMPT,
                              receipt=receipt, session_context=context,
                              members=_members(context, receipt, envelope))
    bundle = Path(frozen["path"])
    attempt_hex = ab._hex(ATTEMPT)
    base = tmp_path / "ctxvm-shadow"
    (base / "attempts").mkdir(parents=True, exist_ok=True)
    (base / "attempts" / f"{attempt_hex}.json").write_bytes(ab._stored({"attempt_id": ATTEMPT}))
    (base / "attempt-bundles").mkdir(parents=True, exist_ok=True)
    link = {"link_id": ab._digest({"attempt_id": ATTEMPT, "bundle_id": frozen["bundle_id"],
                                   "receipt_id": receipt["receipt_id"]}),
            "attempt_id": ATTEMPT, "bundle_id": frozen["bundle_id"],
            "receipt_id": receipt["receipt_id"], "schema": "ctxvm-attempt-bundle-link/v1"}
    (base / "attempt-bundles" / f"{attempt_hex}.json").write_bytes(ab._stored(link))
    (base / "receipts").mkdir(parents=True, exist_ok=True)
    (base / "receipts" / f"{attempt_hex}.json").write_bytes(ab._stored(receipt))
    session_hex = ab._hex(envelope["session_key"])
    records = base / "sessions" / session_hex / "1" / "records"
    records.mkdir(parents=True, exist_ok=True)
    (records / (ab._hex(envelope["record_id"]) + ".json")).write_bytes(ab._stored(envelope))
    return context, receipt, frozen, bundle


class TestEnvelopeAndFreeze:
    def test_receipt_schema_digest_and_outcome_invariants(self):
        receipt = _receipt()
        assert ab.validate_receipt(receipt) == receipt
        assert ab.verify_receipt_timing(receipt)
        bad = dict(receipt, timings=dict(receipt["timings"], total_ms=99))
        assert not ab.verify_receipt_timing(bad)
        bad = dict(_receipt("not_invoked"), counts=dict(receipt["counts"]))
        with pytest.raises(ab.BundleError):
            ab.validate_receipt(bad)

    def test_manifest_bundle_id_and_no_replace(self, tmp_path):
        _, receipt, frozen, bundle = _setup(tmp_path)
        manifest = ab.validate_manifest(json.loads((bundle / "manifest.json").read_text()))
        assert manifest["bundle_id"] == frozen["bundle_id"]
        assert "manifest.json" not in [item["path"] for item in manifest["members"]]
        assert [item["path"] for item in manifest["members"]] == sorted(
            item["path"] for item in manifest["members"])

    def test_member_mutation_changes_verdict(self, tmp_path):
        _, _, _, bundle = _setup(tmp_path)
        assert ab.verify_bundle_internal(bundle, checkers=PASS_CHECKERS)["status"] == "pass"
        (bundle / "coverage.json").write_bytes(b'{"schema":"changed"}\n')
        assert ab.verify_bundle_internal(bundle, checkers=PASS_CHECKERS)["status"] == "fail"


class TestVerifier:
    def test_internal_full_and_record_set(self, tmp_path):
        _, _, frozen, bundle = _setup(tmp_path)
        internal = ab.verify_bundle_internal(bundle, checkers=PASS_CHECKERS)
        assert internal["status"] == "pass" and internal["admissible"]
        full = ab.verify_bundle(bundle, str(tmp_path), checkers=PASS_CHECKERS)
        assert full["status"] == "pass"
        assert set(full) == {"schema", "verifier_version", "contract_version", "bundle_id",
                             "status", "admissible", "checked_at", "checks", "errors",
                             "warnings", "recovery_required"}
        assert ab.verify_bundle_record_set(bundle, tmp_path)["records"]

    def test_full_verification_incomplete_without_link(self, tmp_path):
        _, _, frozen, bundle = _setup(tmp_path)
        (tmp_path / "ctxvm-shadow" / "attempt-bundles" / (ab._hex(ATTEMPT) + ".json")).unlink()
        result = ab.verify_bundle(bundle, str(tmp_path), checkers=PASS_CHECKERS)
        assert result["status"] == "incomplete" and result["recovery_required"]

    def test_unsupported_checker_is_fail_closed(self, tmp_path):
        _, _, _, bundle = _setup(tmp_path)
        assert ab.verify_bundle_internal(bundle)["status"] == "fail"

    def test_admission_idempotence_and_conflict(self, tmp_path):
        _, _, frozen, bundle = _setup(tmp_path)
        result = ab.verify_bundle(bundle, str(tmp_path), checkers=PASS_CHECKERS)
        first = ab.record_admission(result, str(tmp_path))
        second = ab.record_admission(result, str(tmp_path))
        assert first == second
        other = dict(result, status="fail", admissible=False)
        with pytest.raises(ab.BundleError):
            ab.record_admission(other, str(tmp_path))

    def test_selection_mirror_mutation_cannot_change_verdict(self, tmp_path):
        _, _, frozen, bundle = _setup(tmp_path)
        before = ab.verify_bundle(bundle, str(tmp_path), checkers=PASS_CHECKERS)
        (tmp_path / "ctxvm-shadow" / "selection.jsonl").write_text("garbage\n")
        after = ab.verify_bundle(bundle, str(tmp_path), checkers=PASS_CHECKERS)
        assert before["status"] == after["status"] == "pass"

    def test_four_receipt_outcome_vectors(self, tmp_path):
        base = tmp_path / "ctxvm-shadow" / "attempts"
        base.mkdir(parents=True, exist_ok=True)
        (base / (ab._hex(ATTEMPT) + ".json")).write_bytes(ab._stored({"attempt_id": ATTEMPT}))
        for outcome in ("not_invoked", "unbound", "rejected"):
            receipt = _receipt(outcome)
            path = tmp_path / f"{outcome}.json"
            path.write_bytes(ab._stored(receipt))
            result = ab.verify_receipt(path, tmp_path)
            assert result["schema"] == ab.RECEIPT_VERIFICATION_SCHEMA
            assert result["status"] == "valid" and result["bundle_id"] is None

    def test_reconcile_run_shape(self, tmp_path):
        _setup(tmp_path)
        result = ab.reconcile_run(tmp_path)
        assert result["schema"] == ab.RECONCILIATION_SCHEMA
        assert result["counts"]["attempts_written"] == 1
        assert result["receipt_ids"] == [ATTEMPT]

    def test_quarantine_and_recovery_result_shapes(self, tmp_path):
        _setup(tmp_path)
        orphan = "f" * 64
        temp = tmp_path / "ctxvm-shadow" / "receipts" / f".receipt-{orphan}-abc123def4567890.tmp"
        temp.write_bytes(b"partial")
        result = ab.quarantine_temp(tmp_path, temp, "orphan_temp")
        assert result["schema"] == ab.QUARANTINE_RESULT_SCHEMA
        assert result["status"] in {"quarantined", "failed"}
        recovery = ab.recover_store(tmp_path)
        assert recovery["schema"] == ab.RECOVERY_RESULT_SCHEMA
        assert recovery["recovery_id"].startswith("sha256:")

    def test_quarantine_reuses_pending_marker_and_conflicts_on_different_reason(self, tmp_path):
        _setup(tmp_path)
        orphan = "b" * 64
        base = tmp_path / "ctxvm-shadow"
        (base / "receipts").mkdir(parents=True, exist_ok=True)
        temp = base / "receipts" / f".receipt-{orphan}-1123456789abcdef.tmp"
        temp.write_bytes(b"{}")
        artifact_id = ab._digest(str(Path("ctxvm-shadow/receipts") / temp.name))
        artifact_hex = ab._hex(artifact_id)
        qdir = base / "quarantine"
        qdir.mkdir(parents=True, exist_ok=True)
        pending = {
            "schema": "ctxvm-quarantine-pending/v1",
            "artifact_id": artifact_id,
            "target_name_hash": ab._digest(temp.name),
            "reason": "orphan_temp",
            "quarantined_at": "2026-11-30T00:00:00.000Z",
            "operator_id_hash": ab._digest("ctxvm-recovery/v1"),
        }
        (qdir / f"{artifact_hex}.pending.json").write_bytes(ab._stored(pending))
        same = ab.quarantine_temp(tmp_path, temp, "orphan_temp")
        assert same["status"] == "quarantined"
        assert same["quarantined_at"] == "2026-11-30T00:00:00.000Z"
        # different reason against existing pending -> structured conflict, not BundleError
        temp2 = base / "receipts" / f".receipt-{'d'*64}-1123456789abcdef.tmp"
        temp2.write_bytes(b"{}")
        aid2 = ab._digest(str(Path("ctxvm-shadow/receipts") / temp2.name))
        ahex2 = ab._hex(aid2)
        pending2 = dict(pending, artifact_id=aid2, target_name_hash=ab._digest(temp2.name))
        (qdir / f"{ahex2}.pending.json").write_bytes(ab._stored(pending2))
        diff = ab.quarantine_temp(tmp_path, temp2, "invalid_temp")
        assert diff["status"] == "failed"
        assert any(e["code"] == "quarantine_conflict" for e in diff["errors"])


    def test_review_regressions(self, tmp_path):
        _, _, frozen, bundle = _setup(tmp_path)
        result = ab.verify_bundle_internal(bundle, checkers=PASS_CHECKERS)
        ids = [c["id"] for c in result["checks"]]
        assert "session_purity" in ids
        assert len(ids) == len(set(ids))
        manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
        assert all(m["visibility"] == "private" for m in manifest["members"])

        try:
            ab.validate_manifest(dict(manifest, verifier_version="9.9.9"))
            assert False, "expected unsupported_version"
        except ab.BundleError as exc:
            assert exc.reason == "unsupported_version"

        bad_manifest = dict(manifest)
        bad_manifest["members"] = [manifest["members"][0], manifest["members"][0]]
        bad_manifest["bundle_id"] = ab._digest({k: bad_manifest[k] for k in ab._manifest_core_fields()})
        try:
            ab.validate_manifest(bad_manifest)
            assert False, "expected duplicate rejection"
        except ab.BundleError:
            pass

        (tmp_path / "ctxvm-shadow" / "attempts" / (ab._hex(ATTEMPT) + ".json")).unlink()
        result2 = ab.verify_bundle(bundle, str(tmp_path), checkers=PASS_CHECKERS)
        assert result2["status"] == "fail"
        intent_check = [c for c in result2["checks"] if c["id"] == "attempt_intent"][0]
        assert intent_check["status"] == "fail"

    def test_written_receipt_verifies_bundle(self, tmp_path):
        _setup(tmp_path)
        receipt_path = tmp_path / "ctxvm-shadow" / "receipts" / (ab._hex(ATTEMPT) + ".json")
        bundle = tmp_path / "ctxvm-shadow" / "bundles" / ab._hex(ATTEMPT)
        shutil.rmtree(bundle)
        result = ab.verify_receipt(receipt_path, tmp_path)
        assert result["status"] == "incomplete"

    def test_record_admission_requires_link(self, tmp_path):
        _, _, _, bundle = _setup(tmp_path)
        result = ab.verify_bundle(bundle, str(tmp_path), checkers=PASS_CHECKERS)
        link = tmp_path / "ctxvm-shadow" / "attempt-bundles" / (ab._hex(ATTEMPT) + ".json")
        link.unlink()
        try:
            ab.record_admission(result, str(tmp_path))
            assert False, "expected bundle_link_missing"
        except ab.BundleError as exc:
            assert exc.reason == "bundle_link_missing"

    def test_recovery_publishes_missing_admission(self, tmp_path):
        _, _, frozen, bundle = _setup(tmp_path)
        adm = tmp_path / "ctxvm-shadow" / "admissions" / (ab._hex(frozen["bundle_id"]) + ".json")
        if adm.exists():
            adm.unlink()
        res = ab.recover_store(str(tmp_path), checkers=PASS_CHECKERS)
        assert adm.is_file()
        assert any(a.get("kind") == "admission_published" for a in res.get("actions", []))
