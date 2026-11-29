# RR-SESSION-CONTEXT-CARD-REVIEW-20261129 — SessionContext card accepted as proposed

Review lane. Date: 2026-11-29. Subject: staged
`design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md`. No live model call, session creation,
profile/gateway/config change, installed-copy sync, restart, pin activation, publish, or push.

## 1. Verdict

**ACCEPTED AS A PROPOSED IMPLEMENTATION CARD.** No blocking defect was found. Owner routing is still
required before implementation; this review does not authorize code, sync, restart, a new live batch,
corpus growth, or publication.

The card correctly implements only the first Step 1 contract and preserves the accepted 0.13.41
observer-routing behavior.

## 2. What the card gets right

- `ctxvm-session-context/v1` has the exact accepted field set, normalization, digest, generation, and lease
  binding rules.
- `SessionGenerationRepository` is core-owned, uses the existing `state_meta` table, and specifies an
  atomic `BEGIN IMMEDIATE` high-water algorithm with no generation reuse.
- Runtime observer/context cleanup is separated from durable generation state and includes flush-failure
  paths.
- `ctxvm-host-capabilities/v1` uses the accepted B.8 fields, a post-change clean host pin `H`, and the
  legacy `fec00a87` compatibility baseline.
- The capability-probe receipt has deterministic identity, all eight mandatory checks, request-byte
  digests, and fail-closed behavior for unsupported/unknown capabilities.
- Host forwarding carries both `session_id` and `session_context` through real selection and
  control-shadow seams; older engines keep the legacy call and internal `TypeError` is not retried.
- Effective-config hashing uses the exact ordered 16-value array and exact decimal timeout conversion.
- Required tests cover normalization, high-water lifecycle, barrier concurrency, late flush, failure
  matrix, request neutrality, host pins, and existing 0.13.41 suites.
- Scope explicitly excludes PageKey, canonical store, AttemptBundle, verifier CLI, lease authority,
  collector, research, specs, corpus, and frozen fixtures.

## 3. Validation

- Card SHA-256: `163618a6fbcf6195c60b135731243b2f87d451a07fe8b0e7955c5bb0e911b03e`
- Staged and repo copies are byte-identical.
- All authority references resolve in the repo.
- Legacy host pin `fec00a87f73e5603a62b9cfa659c5ef45191b683` exists.
- CJK, home-path, and secret sweeps are clean.

## 4. Non-blocking implementation clarifications

Before coding, the implementation report should make these explicit:

- `SessionGenerationRepository.current()` missing-row return value and error types;
- whether `capability_object` is an input to the probe or an embedded field, and the exact `result` enum;
- the host-side current-generation validation seam and the plugin's current-context registry semantics.

These details do not change the card's architecture or acceptance verdict.

## 5. Next gate

Owner routing, then implementation against a clean post-change host build `H`, followed by independent
review of the exact host/plugin diffs, capability-probe receipt, context hash vectors, and full test/gate
evidence. Installed copy remains 0.13.37; sync and restart remain owner acts.

## 6. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` remains right-censored. Candidate pins remain offline-only. No new live batch or
corpus growth is authorized.

## 7. Applied

This review, the unchanged staged card, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No implementation code changed.
No push.
