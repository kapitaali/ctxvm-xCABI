# RR-OWNER-PROOF-CONSUMPTION-20261201 — 4d minimal wiring + 4c placeholder guard

Date: 2026-12-01. Lane: Hermes/live/tools. Plugin 0.13.52. Host H6 unchanged. Installed copy 0.13.37.
No live model call, sync, restart, corpus growth, publication, or push.

## 4d owner-proof decision and wiring

Routed decision: **minimal wiring** — consume the explicit CLI proof only where quiescence is
required (recovery/quarantine), never on the normal start/finish success path.

- `tools/collect-shadow.py` reads `--owner-proof` only with `--reconcile`; supplying it without
  `--reconcile` fails closed with `owner_proof_requires_reconcile`.
- The file is read with the strict JSON loader and validated with
  `experiment_lease.validate_owner_proof`; malformed or unreadable proof exits 2 with
  `owner_proof_invalid`, never echoing path or contents.
- With a valid proof, the reconcile path calls `collector_lifecycle.recover(...)` with the proof
  mapped by `owner_instance_id`; without a proof it remains the read-only `reconcile`.
- `collector_lifecycle.recover` delegates to the accepted `attempt_bundle.recover_store`.
- Normal collection and preflight do not read or require the proof.

Tests: `tools/test_collect_shadow.py::OwnerProofCliTests` proves unconsumed-without-reconcile,
malformed-proof fail-closed, no path leakage, and valid-proof recovery output. Collector suite:
62 passed, 107 subtests.

## 4c placeholder guard and schema design

- `tools/collect-shadow.py` now has an explicit `PLACEHOLDER_HOST_BUILD` and rejects lease-bound
  experiment attempts with `host_capability_placeholder` while the placeholder is in force.
  Diagnostic/non-lease runs are unchanged and remain explicitly placeholder, not promoted.
- `design/CTXVM-HOST-CAPABILITY-SNAPSHOT-20261201.md` defines the typed
  `ctxvm-host-capability-snapshot/v1` object: source, collected_at, host build, plugin/resolver
  versions, capability schema, timeout/dispatch, trace-dir id, and digest over the nine fields.
  It specifies digest binding, experiment rejection for placeholder/missing, diagnostic placeholder
  visibility, and the later B.5 array extension without changing bundle semantics.
- No B.5 array change was made in this step; that remains a routed contract extension.

## Verification

| check | result |
|---|---|
| collector CLI tests | 62 passed, 107 subtests |
| full Hermes | 438 passed, 15 subtests |
| `git diff --check` | clean |
| CI / rehearsal / hygiene / handoff | see gate record |

No unrelated dirty file was staged.
