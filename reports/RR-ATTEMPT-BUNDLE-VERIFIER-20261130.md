# RR-ATTEMPT-BUNDLE-VERIFIER-20261130 — AttemptBundle/verifier implementation

Implementation lane for `design/experiment-runs/CTXVM-ATTEMPT-BUNDLE-VERIFIER-CARD-20261130.md` (card SHA
`810e3967…037f1aa`). Plugin **0.13.50**; host **H6** unchanged. No live model call, installed-copy sync,
gateway restart, profile/config change, corpus growth, publication, or push. Installed plugin remains
**0.13.37**.

## 1. Landed

- `packages/hermes/live/attempt_bundle.py`: exact receipt/manifest/route-proof/effective-config/
  fixture-manifest validators; D.2 bundle-id preimage; canonical stored bytes with one LF; atomic
  no-replace freeze; internal, record-set, and full verification; receipt verification; admission
  publication; run reconciliation; quarantine and recovery result contracts.
- `tools/verify-attempt-bundle.py`: JSON-only stdout for bundle, receipt, recover, and quarantine modes;
  finite stderr diagnostics; exact exit-code mapping (`0/1/2/3`).
- `packages/hermes/test/test_attempt_bundle.py` (11 tests) and
  `tools/test_verify_attempt_bundle.py` (3 tests).

## 2. Authority application

- Receipt excludes `bundle_id`; `admitted` is an accounting counter, not a receipt outcome or verifier
  status; manifest core follows B.6.
- Every private bundle includes `session-context.json` and `records/<record_id>.json`; collector bundles
  include exact `prompt.txt` and private fixtures; `manifest.json` is excluded from its own members.
- Finalization uses a `.publish.lock` plus existence preflight and no overwriting rename; an existing
  final bundle is compared by bundle id and member digests.
- Check ids are exactly the D.5 set, including `bundle_digest`, `fixture`, `prompt`, and the
  full-verification ids `attempt_intent`, `bundle_link`, `receipt_store`.
- Errors and warnings are deduplicated by `(code, path, message)` and sorted by code, then `null`-first
  path, then UTF-8 message bytes.
- `manifest_digest` is kept only as an error code.

## 3. Verifier behavior

- `verify_bundle_internal()` validates only immutable bundle content. External trace/replay/coverage/
  shadow oracles are injected; absent or failing oracles fail closed.
- `verify_bundle()` adds durable intent, link, receipt-store, and exact bundled/store record-set checks.
  Missing link/receipt-store copy yields `incomplete`/exit 3; mismatch yields `fail`/exit 1.
- `verify_receipt()` covers all four terminal outcomes, including non-written attempts with no bundle.
- `record_admission()` persists only terminal pass/fail full results with create-if-absent semantics and
  preserves the first `verified_at` on identical duplicates.
- `reconcile_run()` counts only durable intents, receipts, links, canonical records, bundles, and
  admissions.
- `quarantine_temp()` and `recover_store()` emit exact result schemas with no evidence deletion;
  unresolved temps remain incomplete.

## 4. Verification

| check | result |
|---|---|
| `test_attempt_bundle.py` | 11 passed |
| `tools/test_verify_attempt_bundle.py` | 3 passed |
| full plugin with built Rust binaries | 380 passed, 7 skipped, 15 subtests |
| `git diff --check`, compile, AST-duplicate, CJK, secret, home-path sweeps | clean |

Full CI and committed rehearsal were run on the resulting tree.

## 5. Boundaries and limitations

- No live-path wiring is claimed. The collector/verifier caller will be a later integration card.
- Public projection generation is not implemented; the card tests canaries only for emitted verifier
  stdout, diagnostics, admissions, and bundle members.
- No AttemptBundle is created for non-written outcomes; their receipts are still verifiable.
- No causal, safety, cost, paging-quality, model-quality, determinism, availability, or redaction claim.
  `never_observed` remains right-censored.

## 6. Review fix pass (2026-11-30)

Independent contract/privacy/state review returned BLOCKED on the initial landing. Fix pass addressed
cited blockers: mandatory `session_purity` check; no duplicate `canonical_records`; intent missing is
terminal fail; record-set comparison is attempt-scoped and mismatches map to `canonical_records`; written
receipt verification checks intent/link/link_id/bundle/receipt-store copy; `record_admission` requires
durable intent, link, and receipt-store copy; freeze fsyncs manifest/staging dirs and enforces private
member visibility; quarantine honors intent matching, lock contention, `--host-quiescent`, and CLI exit
codes 0/1/2; reconciliation filters by `run_id`, counts distinct started intents, and computes admitted
attempts from linked bundles with passing admissions; recovery acquires locks, derives terminal receipt
counts from canonical records, and does not emit top-level receipt fields; duplicate JSON keys/member
paths rejected; `unsupported_version` surfaced for verifier-version mismatch; lease proof binding checked.

Verification after fix: 17 targeted tests pass; full Hermes plugin 383 passed, 7 skipped, 15 subtests.
No live-path wiring, sync, restart, live call, corpus growth, publication, or push.

## 7. Re-review fix pass (2026-11-30)

Independent re-review on 9252e29 returned BLOCKED. Fix2 addressed cited blockers: `verify_receipt`
returns `incomplete` for missing written link/bundle/receipt-store copy and verifies the bundle via
`verify_bundle(..., checkers=...)`; `reconcile_run` emits exact 0.4 schema (no extra field);
`recovery_id` uses the 0.6 preimage (excludes `schema`/`recovery_nonce`); recovery uses `bundle_linked`
and preflights all final bundles/record sets before any link/receipt publication (optional checkers);
`freeze_bundle` validates member schemas/session purity/route-config-lease facts/digests/record counts
before finalization; `quarantine_temp` forbids `--host-quiescent` with matching intent, fails closed
without quiescence proof, enforces orphan/attempt-temp rules, and uses NB quarantine lock.

Conservative notes: quarantine with a matching intent currently fails closed because owner/lease
quiescence proof is not wired in this module; recovery requires injected oracles to make internal checks
pass. Fixture/prompt checks remain explicit non-failure skips when no fixture-manifest is present.

Verification after fix2: 17 targeted tests pass; full Hermes plugin 383 passed, 7 skipped, 15 subtests.
No live-path wiring, sync, restart, live call, corpus growth, publication, or push.

## 8. Re-review2 fix pass (2026-11-30)

Independent re-review2 on dbde226 returned BLOCKED. Fix3 addressed cited blockers: `verify_receipt`
marks missing-link + multiple-bundle as invalid `bundle_conflict` and performs canonical-record count
reconciliation; internal verification fails on extra on-disk members; fixture checks verify declared
fixture file presence/digest/bytes and freeze preflight enforces them; `quarantine_temp` enforces allowed
temp patterns, holds `.attempt-*.tmp` publish lock through marker durability, uses NB quarantine lock,
and publishes markers with spec temp names/no-replace link+unlink; recovery reports FileExistsError
conflicts and validates temp non-written receipt count reconciliation.

Remaining conservative gaps: no owner/lease quiescence proof channel (matching-intent quarantine/recovery
terminalization fail closed or proceed with lock only where allowed); recovery is not full D.6; absent
fixture-manifest/prompt remain explicit non-failure skips for non-collector bundles.

Verification after fix3: 17 targeted tests pass; full Hermes plugin 383 passed, 7 skipped, 15 subtests.
No live-path wiring, sync, restart, live call, corpus growth, publication, or push.

## 9. Fix4 - D.6 admission recovery (2026-11-30)

External review on dbde226/fbbcc33 found recovery missing D.6 steps 10-11. Fix4 adds recovery admission
publication/comparison: for linked bundles with durable written receipt and no admission, recovery computes
`verify_bundle(..., checkers=...)`; terminal pass/fail results are persisted via `record_admission`; existing
admissions are validated for `admission_id`/core consistency. Added regression
`test_recovery_publishes_missing_admission`.

Verification after fix4: 18 targeted tests pass; full Hermes plugin 391 passed, 15 subtests. No live-path
wiring, sync, restart, live call, corpus growth, publication, or push.

## 10. Independent re-review acceptance (2026-11-30)

Independent re-review accepted the AttemptBundle/verifier plane at `757bf6c`. Blocking D.6 10-11 gap
resolved; no new blocking defects found in reviewed scope. Evidence: 18 targeted pass; 391 full Hermes
pass / 15 subtests.

Non-blocking carry-forward: recovery/CLI oracle checks fail-closed without injected checkers; matching-intent
quarantine conservative fail-closed; recovery places D.6 10-11 before intent terminalization (low-risk spec-order
deviation); CI/rehearsal/handoff-hygiene not run in dirty workspace. No live-path wiring, sync, restart, live
call, corpus growth, publication, or push.
