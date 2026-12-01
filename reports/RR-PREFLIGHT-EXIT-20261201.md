# RR-PREFLIGHT-EXIT-20261201 — PreflightError exit-2 mapping

Status: **already satisfied; closed by evidence**. No production change.

## Evidence

`tools/collect-shadow.py::main()` wraps every lifecycle path in `try: ... except PreflightError:
... return 2`. The checked paths:

- normal collection and `--preflight-only` (Collector construction/preflight);
- `--reconcile` with missing `--store-root`;
- `--owner-proof` supplied without `--reconcile`;
- malformed/unreadable `--owner-proof`.

Representative command (missing store root):

```
python tools/collect-shadow.py --shadow s.json --trace-dir . --fixture-manifest f.json \
  --out out --reconcile
rc=2
stderr: collect-shadow: preflight failed: --reconcile requires --store-root
no "Traceback"
```

The existing owner-proof tests already assert rc=2 for `--owner-proof` without `--reconcile` and for
malformed proof. The new `PreflightExitTests.test_reconcile_without_store_root_exits_2_with_finite_message`
adds the explicit missing-store-root exit-code assertion. No exception handler was broadened;
unexpected exceptions still propagate.

## Verification

| check | result |
|---|---|
| collector CLI tests | 63 passed, 107 subtests |
| full Hermes | 450 passed, 15 subtests |
| `git diff --check` | clean |
| CI / rehearsal / hygiene / handoff | see gate record |

No live model call, sync, restart, corpus growth, publication, or push.
