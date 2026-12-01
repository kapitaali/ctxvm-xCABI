# RR-INTENT-VALIDATION-UNIFY-20261201 — review 4f closure

Lane: Hermes/live. Plugin **0.13.52** (ctxvm `2630bb3`). Host H6 unchanged. Installed copy remains
0.13.37. No live model call, sync, restart, corpus growth, publication, or push.

## Canonical-validator decision

Added `packages/hermes/live/intent_contract.py` as the single intent-shape/derivation authority.
It owns the exact `ctxvm-attempt-intent/v1` field set, digest grammars, `INTENT_SHAPES`, attempt and
fencing bounds, timestamp/profile normalization, run/fencing pairing, and the leased derivation
`attempt_id == digest({run_id, attempt, shape})`.

Both existing validators delegate to it and map the neutral `IntentSchemaError` to their own finite
code:

| module | public validator | mapped error |
|---|---|---|
| `attempt_bundle.py` | `validate_intent` | `BundleError("intent_schema")` |
| `experiment_lease.py` | `validate_intent` | `LeaseError("intent_schema")` |
| `collector_lifecycle.py` | `_intent` | `LifecycleError(BundleError.reason)` |

`attempt_bundle._SHAPES` now aliases `INTENT_SHAPES`, so the shape set cannot drift. The collector no
longer runs the lease validator after the bundle validator; one call is sufficient.

Behavior preservation: intents previously valid under the stricter bundle rule are unchanged;
previously invalid unknown-shape and leased-derivation-mismatch intents remain rejected. The lease
tests that used arbitrary attempt ids with a non-null `run_id` now derive valid ids, matching the
contract rather than weakening it.

## Files changed

- `packages/hermes/live/intent_contract.py` (new; 82 lines)
- `packages/hermes/live/attempt_bundle.py` (delegates; `_SHAPES` aliases)
- `packages/hermes/live/experiment_lease.py` (delegates; public `validate_intent`)
- `packages/hermes/live/collector_lifecycle.py` (single-validator call)
- `packages/hermes/test/test_experiment_lease.py` (derived fixtures + divergence regression)
- `tools/test_collect_shadow.py` (temp plugin copy includes `intent_contract.py`)

No unrelated dirty file was staged; the private index contained only these six paths.

## Verification

| check | result |
|---|---|
| lease + integration + collector tests | 46 passed |
| full Hermes | 438 passed, 15 subtests |
| `tools/test_collect_shadow.py` + verifier CLI | 65 passed, 107 subtests |
| `git diff --check` | clean |
| CI / rehearsal / hygiene / handoff | see gate record |

## Boundaries

No spec/RFC, Rust, host, research, installed-copy, gateway, or corpus change. Decision 4c/4d remain
open and untouched.
