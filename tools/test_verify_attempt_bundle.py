"""CLI receipts for tools/verify-attempt-bundle.py (no model/live calls)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_TESTS = _ROOT / "packages" / "hermes" / "test"
for _path in (str(_TESTS), str(_ROOT / "packages" / "hermes" / "live")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import test_attempt_bundle as fixtures  # noqa: E402
import attempt_bundle as ab  # noqa: E402

CLI = _ROOT / "tools" / "verify-attempt-bundle.py"


def _run(*args):
    return subprocess.run([sys.executable, str(CLI), *map(str, args)],
                          capture_output=True, text=True, check=False)


def test_bundle_cli_is_fail_closed_without_oracles(tmp_path):
    _, _, _, bundle = fixtures._setup(tmp_path)
    proc = _run(bundle, "--json")
    assert proc.returncode == 1
    result = json.loads(proc.stdout)
    assert result["schema"] == ab.VERIFICATION_SCHEMA
    assert result["status"] == "fail" and result["admissible"] is False


def test_receipt_cli_valid_and_usage(tmp_path):
    base = tmp_path / "ctxvm-shadow" / "attempts"
    base.mkdir(parents=True, exist_ok=True)
    (base / (ab._hex(fixtures.ATTEMPT) + ".json")).write_bytes(
        ab._stored({"attempt_id": fixtures.ATTEMPT}))
    receipt = fixtures._receipt("unbound")
    path = tmp_path / "unbound.json"
    path.write_bytes(ab._stored(receipt))
    proc = _run("--receipt", path, "--store-root", tmp_path, "--json")
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["status"] == "valid"
    assert _run("--receipt", path, "--json").returncode == 2


def test_quarantine_and_recovery_cli(tmp_path):
    fixtures._setup(tmp_path)
    orphan = "f" * 64
    temp = tmp_path / "ctxvm-shadow" / "receipts" / f".receipt-{orphan}-abc123def4567890.tmp"
    temp.write_bytes(b"partial")
    proc = _run("--quarantine-temp", temp, "--store-root", tmp_path,
                "--reason", "orphan_temp", "--json")
    assert proc.returncode in (0, 1)
    assert json.loads(proc.stdout)["schema"] == ab.QUARANTINE_RESULT_SCHEMA
    proc = _run("--recover", "--store-root", tmp_path, "--json")
    assert proc.returncode in (0, 3)
    assert json.loads(proc.stdout)["schema"] == ab.RECOVERY_RESULT_SCHEMA


def test_lease_verification_cli(tmp_path):
    import experiment_lease as el
    lease = el.build_lease(run_id="sha256:" + "1" * 32, profile_id="w8-shadow",
                           owner_instance_id="sha256:" + "2" * 32, fencing_token=1,
                           issued_at="2026-11-30T00:00:00.000Z",
                           expires_at="2026-11-30T01:00:00.000Z")
    proof = el.build_lease_proof(lease, host_build="git:" + "a" * 40,
                                 verified_at="2026-11-30T00:00:00.000Z")
    lease_path = tmp_path / "lease.json"
    proof_path = tmp_path / "proof.json"
    lease_path.write_text(json.dumps(lease), encoding="utf-8")
    proof_path.write_text(json.dumps(proof), encoding="utf-8")
    proc = _run("--verify-lease", lease_path, "--lease-proof", proof_path, "--json")
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["status"] == "valid"
    proof["fencing_token"] = 2
    proof_path.write_text(json.dumps(proof), encoding="utf-8")
    proc = _run("--verify-lease", lease_path, "--lease-proof", proof_path, "--json")
    assert proc.returncode == 1
    assert json.loads(proc.stdout)["status"] == "invalid"
    assert _run("--verify-lease", lease_path, "--json").returncode == 2
