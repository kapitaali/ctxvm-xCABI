# RR-COLLECTOR-ATTEMPT-LIFECYCLE-20261130 — seam implementation

Implementation lane for `design/experiment-runs/CTXVM-COLLECTOR-ATTEMPT-LIFECYCLE-CARD-20261130.md`,
routed as:

1. new `packages/hermes/live/collector_lifecycle.py` seam with a thin CLI;
2. `selection.jsonl` stays a compatibility mirror only;
3. existing join receipts remain available for private bundle members, with verifier/admission
   outputs added;
4. owner proof supplied by explicit `--owner-proof <json path>`.

Plugin **0.13.52** (ctxvm `a1946a8`). Host H6 unchanged. Installed copy remains 0.13.37. No live
model call, sync, restart, corpus growth, publication, or push.

## 1. What landed

`live/collector_lifecycle.py` (349 lines):

| API | behavior |
|---|---|
| `mint_attempt_id(run_id, attempt, shape)` | `digest({run_id, attempt, shape})`; rejects bad inputs |
| `publish_intent(store_root, intent)` | exact §0.1 intent validation, global `.publish.lock`, O_EXCL temp + hard-link create-if-absent; `created/already_started/busy/conflict/rejected` |
| `start_attempt(store_root, intent)` | publish then hold `attempts/<id>.lock`; only `created` returns a lock |
| `write_records(...)` | every canonical record through `canonical_store.write_record`; no side channel |
| `finish_attempt(...)` | verifies the durable intent binding; non-written publishes the immutable receipt with no bundle/admission; written writes records, freezes the bundle with caller-supplied route/config/fixture members, publishes receipt + link, verifies, and records pass/fail admission; incomplete stays recovery-only |
| `preflight(...)` | explicit store root, SessionContext, lease/run/fencing/profile, fixture shape, absolute trace dir |
| `reconcile(store_root)` | delegates to the accepted `reconcile_run` |

`tools/collect-shadow.py` gained explicit `--store-root`, `--lease`, `--owner-proof`, and
`--reconcile` inputs. `--reconcile --store-root <path>` runs the accepted reconciliation and exits
0/3. `selection.jsonl` is untouched as authority.

## 2. Tests

`packages/hermes/test/test_collector_lifecycle.py`, 12 passed:

- intent single-winner: created, idempotent `already_started`, changed-intent conflict, held publish
  lock `busy`, schema rejection; no receipts/bundles on rejection;
- deterministic attempt-id minting and input rejection;
- non-written receipt: durable receipt, no bundle, no admission;
- written: canonical record, frozen bundle, link, receipt copy, verifier pass, admission;
- missing intent fails closed; stale generation rejected by the canonical writer;
- receipt publication idempotent; mirror failure does not block admission; post-written reconcile
  reports no errors.

Full Hermes: **433 passed, 15 subtests**. CI unpiped: **ALL GATES GREEN**; rehearsal **4/4**;
hygiene/handoff/diff clean.

## 3. Explicit limitation

The seam is implemented and tested, and the CLI exposes the explicit Step 1 inputs, but the live
`Collector._attempt` loop still writes its legacy `ctxvm-shadow-attempt/v1` receipt and does not yet
call `start_attempt`/`finish_attempt`. Wiring that loop requires a host-supplied SessionContext and
route/config members at attempt start/end; that is the remaining manual seam and is **not claimed as
integrated**. No live collector run was performed.

## 4. Boundaries

No live-path wiring claim beyond the seam and reconcile CLI; no scheduler, public export, Rust/spec/
corpus change, new cost/quality claim, sync, restart, live call, corpus growth, or push.
