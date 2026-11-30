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
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.recover:
            if not args.store_root:
                raise ab.BundleError("usage")
            result = ab.recover_store(args.store_root)
            _emit(result, args.json)
            _diagnostics(result)
            return {"complete": 0, "incomplete": 3, "failed": 1}[result["status"]]
        if args.quarantine_temp:
            if not args.store_root or not args.reason:
                raise ab.BundleError("usage")
            result = ab.quarantine_temp(
                args.store_root, args.quarantine_temp, args.reason,
                host_quiescent=args.host_quiescent)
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
