# RR-EXPERIMENT-LEASE-20261130 — lease authority and quiescence proof

Implementation lane for `design/experiment-runs/CTXVM-EXPERIMENT-LEASE-CARD-20261130.md`, routed by
the owner with these decisions:

1. owner-death proof is an explicit caller-supplied object;
2. transitions are append-only records plus a materialized current state;
3. the CLI is a `--verify-lease` subcommand of `verify-attempt-bundle.py`;
4. `--host-quiescent` stays forbidden for matching intents.

Plugin **0.13.51** (ctxvm `4cd9956`, hardening commit follows); host H6
`58a570080a9d142739e2a6d63273e3e24bba0f2d` unchanged. Installed copy remains 0.13.37. No sync,
restart, live call, corpus growth, publish, or push.

## 1. Schema

`live/experiment_lease.py` (566 lines) implements exactly:

- `ctxvm-experiment-lease/v1`: `schema`, `run_id` (`sha256:<32 hex>`), `profile_id` (normalized),
  `owner_instance_id` (`sha256:<32 hex>`), `fencing_token` (1..2^63-1), `issued_at`, `expires_at`,
  `status` (`active|released|expired|revoked`); `expires_at > issued_at`.
- route-proof `lease_proof`: exactly `run_id`, `owner_instance_id`, `fencing_token`, `verified_at`,
  `host_build` (`git:<40 hex>`), `status_at_verification` (`active`).
- `ctxvm-owner-proof/v1`: `schema`, `owner_instance_id`, `state` (`dead|ended|alive`),
  `source_digest` (`sha256:<64 hex>`), `verified_at`.
- `ctxvm-experiment-lease-transition/v1` audit entry: `schema`, `sequence`, `lease`, `transitioned_at`.

Unknown fields, bad grammars, booleans-as-integers, non-NFC/invalid profile ids, and
`expires_at <= issued_at` are rejected with finite `LeaseError` reasons.

## 2. Store and publication

```
ctxvm-shadow/leases/<run_id_hex>.json                 materialized current lease
ctxvm-shadow/leases/<run_id_hex>.transitions.jsonl    append-only transition audit
ctxvm-shadow/leases/.authority.lock
```

- Canonical JSON, one trailing LF, mode 0600; directories 0700.
- Initial issue: authority lock, audit append (sequence 0) fsynced, then `os.link` create-if-absent
  for the current record. A materialization failure truncates the audit back and reports
  `rejected/io_error`, so a rejected issue leaves no lease.
- Transitions: authority lock, require `active`, exact owner and fencing token, append the next audit
  entry fsynced, then materialize the current record with an atomic replace. The audit is
  authoritative: a crash before materialization still returns the transitioned state, and a missing
  or torn current record cannot resurrect `active`.
- `get_lease()` returns the latest valid audit snapshot, falling back to the current record; torn
  final append lines are ignored.
- No transition accepts `active`; released/expired/revoked never return to active. Fencing tokens
  never decrease; mismatched owner/token is a conflict.

## 3. Proof binding

`verify_lease_proof(proof, lease, session_context=None, manifest=None)` is pure: it validates both
shapes and requires proof/lease `run_id`, `owner_instance_id`, and `fencing_token` equality, lease
`status == active`, and (when supplied) SessionContext `run_id`/`fencing_token`/`profile_id` and
manifest `lease_id` agreement. Any malformed input returns `False`; no file is read.

## 4. Quiescence

`ctxvm-owner-proof/v1` is the only owner-death source; no PID, host registry, or process inspection.
`check_quiescence(store_root, intent, host_owner_dead=...)` assumes the attempt lock is held and
returns a typed `QuiescenceResult`:

| condition | result |
|---|---|
| owner proof matches and is `dead`/`ended` | proved (`owner_dead`) |
| owner proof matches and is `alive` | refused (`owner_alive`) |
| owner proof wrong owner / malformed | refused (`owner_proof_invalid`) |
| non-experiment intent, no owner proof | refused (`owner_proof_missing`) |
| experiment lease missing | refused (`lease_missing`) |
| lease owner/profile mismatch | refused (`lease_mismatch`) |
| lease token older/newer than intent | refused (`lease_stale`/`lease_mismatch`) |
| lease `released`/`expired`/`revoked` at the matching token | proved (`lease_<status>`) |
| active lease without owner-death proof | refused (`lease_active`) |

`prove_quiescence(...)` acquires `attempts/<attempt_id_hex>.lock` with `LOCK_EX|LOCK_NB`, evaluates,
and releases. A held lock is `live_attempt`; a stale lock file after process exit carries no kernel
lock and is not authoritative.

## 5. Integration

- `quarantine_temp(..., owner_dead=...)`: a matching intent keeps `--host-quiescent` forbidden.
  It acquires the attempt lock, reads the intent, requires a proved quiescence result, and holds the
  attempt lock through the quarantine mutation. Refusal returns `failed` with the proof's finite code
  (or `live_attempt`); no evidence is deleted.
- `recover_store(..., owner_dead_proofs=...)`: temp receipt promotion and interrupted-intent
  terminalization acquire the attempt lock and require the same proof before publishing. The mapping
  is keyed by attempt id or owner id; absent proof stays `incomplete` with no receipt published.
- Existing accepted-plane checks remain; no path can bypass a held lock.

## 6. CLI

`tools/verify-attempt-bundle.py --verify-lease <lease> --lease-proof <proof> [--manifest ...]
[--session-context ...] [--json]` prints `ctxvm-lease-verification/v1`
(`valid`/`invalid`, finite reason) to stdout and exits 0/1; usage or unreadable files exit 2.
`--owner-proof` supplies the explicit owner proof for `--quarantine-temp`/`--recover`.

## 7. Tests

| suite | count |
|---|---|
| `test_experiment_lease.py` | 21: schema negatives, issue/reissue/conflict, transitions/fencing/no-resurrection, audit survival/torn line, proof binding, quiescence live-lock/released/owner-proof/stale token, materialization failures, stale lock file, privacy |
| `test_lease_integration.py` | 3: quarantine refused without proof / allowed with dead proof; recovery terminalizes only with proof; live owner and `--host-quiescent` refused |
| `tools/test_verify_attempt_bundle.py` | 4 CLI receipts (including valid/invalid lease verification) |

Full plugin: **415 passed, 15 subtests**. CI: **ALL GATES GREEN**. Rehearsal: **4/4**. Handoff,
hygiene, and `git diff --check`: pass/clean.

## 8. Boundaries

Lease authority and proof channel only. No live-path wiring, scheduler, renewal daemon, host change,
public export, or new cost/quality claim. The host remains the execution owner. AttemptBundle
conservative paths are narrowed only when the proof is present and verified; absent proof still fails
closed.

## 9. Independent review fix1 (2026-11-30)

Independent contract/store and integration/safety reviews returned BLOCKED on 30772ee. Fix1
(1487441) addressed: (1) `quarantine_temp` rechecks final intent existence after acquiring
`attempts/.publish.lock` for `.attempt-*.tmp` (addenda §0.6); (2) `issue_lease` no longer reports
clean rejection when audit rollback truncate fails — it returns conflict if an authoritative lease
exists, preserving fail-closed authority; (3) `_validate_intent` requires exact §0.1 intent fields
(`schema`, `profile_id`, `attempt`, `shape`, `started_at`, etc.) and `check_quiescence` no longer
defaults missing `profile_id`.

Regressions added: truncate-failure fail-closed issue, partial-intent quiescence rejection, and
post-publish-lock intent recheck for attempt-temp quarantine. Green: 31 targeted, full Hermes
411 pass/7 skip/15 subtests in worktree (7 release-bin skips env-only), committed rehearsal 4/4.
No live-path wiring, sync, restart, live call, corpus growth, publication, or push.
## 10. Independent rereview fix2 (2026-11-30)

Independent contract/store and integration/safety re-reviews on b95656e returned BLOCKED. Fix2
(bf6e143) addressed: (1) `experiment_lease._audit_lines` fails closed on unreadable authoritative
audit (FileNotFound => no audit, OSError on existing audit => `LeaseError("io_error")`), preventing
quiescence proof from stale/tampered materialized cache; (2) `quarantine_temp` reuses existing
pending marker `reason/quarantined_at/operator_id_hash` per D.6 and returns structured
`quarantine_conflict` when supplied reason differs; escaped `BundleError` from marker publication is
converted to structured failure; (3) source directory fsynced after quarantine move; (4) specific
quiescence refusal reason codes (`owner_proof_invalid/missing/alive`, `lease_active/mismatch/terminal`)
propagated through quarantine/recovery errors.

Regressions added for unreadable authoritative audit fail-closed and pending-marker reuse/conflict.
Green: 49 targeted, full Hermes 421 pass/15 subtests, `git diff --check` clean. CI/rehearsal not run
in dirty workspace. No live-path wiring, sync, restart, live call, corpus growth, publication, or push.
