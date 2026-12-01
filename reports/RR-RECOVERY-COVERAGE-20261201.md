# RR-RECOVERY-COVERAGE-20261201 — §5.6 targeted crash/restart branches

Lane: Hermes/live/tools tests. Plugin 0.13.53. No production code changed; no recovery semantics
were modified. No live model call, sync, restart, corpus growth, publication, or push.

## Branches covered

Added seven deterministic tests to `packages/hermes/test/test_collector_lifecycle.py`:

| branch | test | asserted behavior |
|---|---|---|
| conflicting receipt temp | `test_recover_conflicting_receipt_temp_is_not_promoted` | final wins, temp retained, `receipt_conflict` |
| written receipt temp | `test_recover_written_receipt_temp_is_not_promoted` | written temp stays unresolved; any final interrupted receipt is not the written bytes |
| unrecognized temp | `test_recover_unrecognized_temp_stays_unresolved` | `unresolved_temp`, file retained |
| active lease/owner | `test_recover_active_lease_without_owner_proof_refuses` | no promotion, `live_attempt`/`lease_active` |
| promotion idempotence + later conflict | `test_recover_promotion_is_idempotent_and_refuses_second_conflict` | first promotion, clean second reconcile, different temp conflicts without overwrite |
| bundle staging temp | `test_recover_bundle_staging_temp_is_unresolved` | incomplete, temp retained |
| orphan intent temp | `test_recover_orphan_intent_temp_is_unresolved_not_deleted` | `unresolved_temp`, evidence retained |

Existing orphan non-written receipt promotion/idempotence test remains. No production bug was found;
the only adjustment was asserting the correct addenda behavior for a written temp: recovery may
publish a deterministic interrupted receipt for the intent, but it never promotes the written temp.

## Verification

| check | result |
|---|---|
| collector lifecycle tests | 25 passed (18 previous + 7 new) |
| full Hermes | 449 passed, 15 subtests |
| collector CLI | 62 passed, 107 subtests |
| `git diff --check` | clean |
| CI / rehearsal / hygiene / handoff | see gate record |

## Boundaries

Test-only change. No quarantine/recovery API, sealed spec, corpus, host, Rust, research, or
installed-copy change; no evidence deleted.
