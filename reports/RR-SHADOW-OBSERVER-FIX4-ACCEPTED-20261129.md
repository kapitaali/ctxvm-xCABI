# RR-SHADOW-OBSERVER-FIX4-ACCEPTED-20261129 — observer routing accepted at 0.13.41

Review lane. Date: 2026-11-29. Subjects: ctxvm `58b3e29` (production `e9dac67`, plugin 0.13.41) and
Hermes host `fec00a87f73e5603a62b9cfa659c5ef45191b683`. No live model call, session creation,
profile/gateway/config change, installed-copy sync, restart, pin activation, publish, or push.

## 1. Verdict

**ACCEPTED for the observer-routing plane.** Both fix3 review blockers are closed and no blocking defect or
regression was found. This verdict does not authorize installed-copy synchronization, gateway restart, a new
live batch, corpus growth, or publication.

The accepted Step 1 capture contracts remain the plan of record for subsequent implementation cards.

## 2. Blocker closure

### Evidence bounds

- `_EVIDENCE_INT_MAX = 2**63-1` is the default evidence bound for `_safe_int()`.
- Page tokens and budget/resident/floor/dropped values accept non-boolean integers in `0..2^63-1`.
- `shadow_schema.py` still enforces budget positivity and cross-field constraints.
- `_diag_count()` retains the 1,000,000 diagnostic-rendering cap.
- `evictedTokens` retains its explicit `10**9` cap.

Independent probe:

```text
_safe_int(2**63-1)=9223372036854775807
_safe_int(2**63)=None
_diag_count(1_048_576)=invalid_count
large_record_written=True
large_record_valid=True
```

### Selection mode

`selectionMode` now requires an explicit string exactly equal to `fresh` or `stable`. Missing, `None`, empty,
other falsy non-strings, uppercase, and newline/canary values fail closed with
`reason=invalid_selection_mode`; no record is written and no canary reaches the log.

Independent probes for empty, missing, false, and canary modes all returned:

```text
written=False reason_ok=True canary_absent=True one_line=True
```

### Prior fix3 behavior

Strict real plan/eviction identity, content-free `_swallow`, weakref release, flush-exception cleanup,
explicit-`None`/missing/stale/foreign isolation, older-engine compatibility, internal-`TypeError` no-retry,
and request neutrality remain green.

## 3. Verification

- Writer bounds class: **5 passed**.
- Plugin focused suite: **110 passed**.
- Full Hermes suite: **279 passed, 7 skipped, 15 subtests** (optional-dependency skips in this environment;
  286 total outcomes).
- Host boundary + select-context suites: **13 passed**.
- Full clean-tree CI: **ALL GATES GREEN**.
- Committed rehearsal: **4/4 green**.
- Plugin constant and manifest both report **0.13.41**.
- Diff, AST-duplicate, CJK, production home-path/secret sweeps, handoff, and hygiene pass.

## 4. Non-blocking improvements

- Add full-writer rejection cases for `2**63`, booleans, and numeric strings on every evidence field, not
  only direct `_safe_int()` tests.
- Pin the explicit `evictedTokens` cap in a regression.
- Make the large test record's `droppedTokens` equal the sum of its dropped-page tokens.

These do not affect the acceptance verdict.

## 5. Next gate

Observer-routing acceptance is complete. The next implementation work is the Step 1 card sequence against
the accepted `SessionContext`, `PageKey`, `AttemptBundle`, writer/verifier, and lease contracts. Installed
copy remains 0.13.37; synchronization and restart are separate operator acts. No new live batch or corpus
growth is authorized.

## 6. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` remains right-censored. Candidate pins remain offline-only.

## 7. Applied

This acceptance, one four-pipe `reports/LOG02.md` row, one `reports/RR-DAY-20261129.md` section, and a
separate PROJECT-STATE delta. No production or test code changed in the review lane. No push.
