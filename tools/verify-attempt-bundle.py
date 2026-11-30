#!/usr/bin/env python3
"""Step 1 AttemptBundle verifier CLI.

Without --recover/--quarantine-temp, --json writes only the verification result to stdout.
Human diagnostics go to stderr and contain finite reason codes only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_PKG = _ROOT / "packages" / "hermes"
for _path in (str(_PKG), str(_PKG / "src"), str(_PKG / "live")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import attempt_bundle as ab  # noqa: E402
import experiment_lease as el  # noqa: E402


def _emit(value: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(value, sort_keys=True, separators=(",", ":")))
    else:
        print(value.get("status") or value.get("outcome") or "unknown")


def _diagnostics(value: dict) -> None:
    for entry in value.get("errors", []):
        print(f"{entry.get('code')}: {entry.get('message')}", file=sys.stderr)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", nargs="?", help="bundle directory")
    parser.add_argument("--store-root", help="canonical absolute store root")
    parser.add_argument("--receipt", help="receipt path for receipt verification")
    parser.add_argument("--recover", action="store_true")
    parser.add_argument("--quarantine-temp", help="temp artifact path to quarantine")
    parser.add_argument("--reason", help="quarantine reason enum")
    parser.add_argument("--host-quiescent", action="store_true")
    parser.add_argument("--owner-proof", help="ctxvm-owner-proof/v1 JSON file for quarantine/recovery")
    parser.add_argument("--verify-lease", help="lease JSON file for proof verification")
    parser.add_argument("--lease-proof", help="route-proof lease_proof JSON file")
    parser.add_argument("--manifest", help="optional manifest JSON for lease binding")
    parser.add_argument("--session-context", help="optional SessionContext JSON for binding")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.verify_lease:
            if not args.lease_proof:
                raise ab.BundleError("usage")
            try:
                lease = json.loads(Path(args.verify_lease).read_text(encoding="utf-8"))
                proof = json.loads(Path(args.lease_proof).read_text(encoding="utf-8"))
                manifest = (json.loads(Path(args.manifest).read_text(encoding="utf-8"))
                            if args.manifest else None)
                context = (json.loads(Path(args.session_context).read_text(encoding="utf-8"))
                           if args.session_context else None)
            except (OSError, ValueError):
                raise ab.BundleError("usage") from None
            valid = el.verify_lease_proof(proof, lease, context, manifest)
            result = {"schema": "ctxvm-lease-verification/v1",
                      "status": "valid" if valid else "invalid",
                      "reason": "ok" if valid else "lease_proof_mismatch"}
            _emit(result, args.json)
            if not valid:
                print("lease_proof_mismatch: lease_verification", file=sys.stderr)
            return 0 if valid else 1
        if args.recover:
            if not args.store_root:
                raise ab.BundleError("usage")
            owner_proofs = None
            if args.owner_proof:
                try:
                    proof = json.loads(Path(args.owner_proof).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    raise ab.BundleError("usage") from None
                owner_proofs = {proof.get("owner_instance_id"): proof}
            result = ab.recover_store(args.store_root, owner_dead_proofs=owner_proofs)
            _emit(result, args.json)
            _diagnostics(result)
            return {"complete": 0, "incomplete": 3, "failed": 1}[result["status"]]
        if args.quarantine_temp:
            if not args.store_root or not args.reason:
                raise ab.BundleError("usage")
            owner_dead = None
            if args.owner_proof:
                try:
                    owner_dead = json.loads(Path(args.owner_proof).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    raise ab.BundleError("usage") from None
            result = ab.quarantine_temp(
                args.store_root, args.quarantine_temp, args.reason,
                host_quiescent=args.host_quiescent, owner_dead=owner_dead)
            _emit(result, args.json)
            _diagnostics(result)
            return {"quarantined": 0, "failed": 1}.get(result.get("status"), 1)
        if args.receipt:
            if not args.store_root:
                raise ab.BundleError("usage")
            result = ab.verify_receipt(args.receipt, args.store_root)
            _emit(result, args.json)
            _diagnostics(result)
            return {"valid": 0, "invalid": 1, "incomplete": 3}[result["status"]]
        if not args.bundle:
            raise ab.BundleError("usage")
        if args.store_root:
            result = ab.verify_bundle(args.bundle, args.store_root)
        else:
            result = ab.verify_bundle_internal(args.bundle)
        _emit(result, args.json)
        _diagnostics(result)
        return {"pass": 0, "fail": 1, "incomplete": 3}[result["status"]]
    except ab.BundleError as exc:
        message = {"schema": "ctxvm-cli-error/v1", "reason": exc.reason}
        if args.json:
            print(json.dumps(message, sort_keys=True, separators=(",", ":")))
        print(f"{exc.reason}: invocation_error", file=sys.stderr)
        return 2
    except OSError:
        if args.json:
            print(json.dumps({"schema": "ctxvm-cli-error/v1", "reason": "io_error"},
                             sort_keys=True, separators=(",", ":")))
        print("io_error: invocation_error", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
