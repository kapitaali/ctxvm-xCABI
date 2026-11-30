# RR-COLLECTOR-LIFECYCLE-20261130 — collector attempt lifecycle wiring

Hermes lane. Implements routed card `design/experiment-runs/CTXVM-COLLECTOR-ATTEMPT-LIFECYCLE-CARD-20261130.md`.

## Scope

- `packages/hermes/live/collector_lifecycle.py`: Step 1 seam (mint/publish intent, start/finish attempt, canonical record write, reconcile).
- `packages/hermes/live/attempt_bundle.py`: added `validate_intent` and `publish_intent` exports/helpers.
- `tools/collect-shadow.py`: wired Step 1 lifecycle (store-root/lease/owner-proof/reconcile CLI, intent+lock, B.3 receipt, bundle freeze/verify/admission, legacy-receipt compat; selection.jsonl remains compatibility mirror).
- Tests: `packages/hermes/test/test_collector_lifecycle.py` (13), `tools/test_collect_shadow.py` adapted for Step 1 repo fixture.

## Verification

- `python3 -m pytest packages/hermes/test/test_collector_lifecycle.py -q` → 13 passed
- `python3 -m pytest tools/test_collect_shadow.py -q` → 61 passed, 107 subtests
- `CTXVM_RUST_BIN_DIR=... python3 -m pytest packages/hermes -q` → 434 passed, 15 subtests
- `git diff --check` clean

## Key behaviors

- Intent single-winner: `created/already_started/busy/conflict`; only `created` executes.
- Lease-bound attempt identity: `digest({run_id, attempt, shape})` when lease present.
- Non-written outcomes publish durable receipt, no bundle, no admission.
- Written outcomes: canonical records via canonical store writer, freeze/link/receipt-store, verify, admit (experiment) or verify-only (diagnostic run with no lease/run_id).
- Missing lease proof / foreign page key / stale context fail closed (covered by tests).

## Boundaries / limits

- No live-path wiring claimed beyond tested fake-runner/Step 1 seam; no live model call, sync, restart, profile/config change, corpus growth, publication, or push.
- CI/rehearsal not run in dirty workspace.
- Open card routing decisions remain explicit: legacy `selection.jsonl` kept as compatibility mirror; join receipt remains in legacy receipt (not promoted to bundle member schema); `--owner-proof` CLI flag present but not consumed by lifecycle beyond plumbing.
- Route-proof host_build/plugin fields are collector-frozen placeholders where host facts are not available; experiment lease proof bound when lease configured.
