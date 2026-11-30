# RR-CANONICAL-STORE-WRITER-ACCEPTED-20261130 — canonical store/writer accepted

Independent acceptance lane. Date: 2026-11-30. Subject: ctxvm plugin **0.13.50**, final fix HEAD
`287efdc`; host **H6 `58a570080…`** unchanged.

Authority: `design/experiment-runs/CTXVM-CANONICAL-STORE-WRITER-CARD-20261130.md`,
`design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` §§3.2, I6, I7,
`design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md` §5, and addenda §§A, B.1, B.2, D.1–D.4.
Process authority: `experiments/REVIEWER-ASSURANCE-PLAN-20261129.md`.

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push. Installed plugin remains **0.13.37**.

## 1. Verdict

**ACCEPTED.** The canonical record store and transactional writer are accepted for the Step 1 module
scope. Two clean-context reviewers found one blocker and one import-order fragility; both were fixed and
independently re-reviewed at `287efdc`.

This is **implementation acceptance only**, not live-path wiring, bundle/receipt/verifier/lease
acceptance, or authorization for sync, restart, a live batch, corpus growth, publication, or push.

## 2. Assurance compliance

- Load-bearing claims are Tier A/B: committed tests, exact vectors, and no-model probes.
- The original failing probes are committed regressions; both reviewers re-ran them against the fix.
- Reviewers worked from exact commits without prior verdicts or implementation reports.
- Verdict is bound to `287efdc` and H6; later tree changes require a new review obligation.

## 3. Closures reviewed

- A B.1-invalid inner record string now yields typed `rejected/invalid_record`, with no files or counters.
- `SessionContext` and `PageKey` values duck-type through `as_dict()` across package/flat imports;
  `canonical_store` prefers package imports and shares the adapter's registries.
- `reset_counters()` is lock-guarded, temp files are explicitly mode 0600, and `unbound` no longer
  increments `shadowPlanAttempts` (contract §5.4).

The original contract areas remain green: exact nine-field envelope, D.2 record-id vector
`sha256:624f14d3…c6b33`, canonical bytes plus one LF, 0700/0600 modes, per-partition non-blocking lock,
O_EXCL 16-hex temp, hard-link create-if-absent, EEXIST byte comparison, temp/dir fsync, fault cleanup,
PageKey ownership, and raw-ref privacy.

## 4. Verification

| check | result |
|---|---|
| `test_canonical_store.py` | 15 passed |
| combined canonical + PageKey + SessionContext | 90 passed |
| full plugin with built Rust binaries | 376 passed, 7 skipped, 15 subtests |
| `run-ci.sh` | ALL GATES GREEN |
| committed rehearsal | 4/4 |
| handoff / hygiene / diff / static sweeps | clean |

Reviewers without `CTXVM_RUST_BIN_DIR` observed the same environment-only UC1/UC2/golden failures on the
parent; with built binaries they pass and CI is green.

## 5. Nice-to-haves and limitations

- A narrow cross-import gap remains where a package-imported writer is handed a flat-imported
  `SessionContext` dataclass directly; the adapter path and committed tests use package/dict inputs, so
  it is non-blocking.
- `page_id_collision` enforcement remains in the PageKey path, not duplicated in the writer.
- No AttemptBundle, receipt/admission, verifier, recovery, public projection, or lease authority was
  added. No live-path wiring is claimed.
- No causal, safety, cost, paging-quality, model-quality, determinism, availability, or redaction claim.
  `never_observed` stays right-censored.

This acceptance adds one report, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261130.md` section, and a separate PROJECT-STATE delta.
