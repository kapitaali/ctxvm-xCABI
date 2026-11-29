MASTER PROMPT — Hermes host/plugin lanes: close SessionContext fix-review blockers

Authority: `reports/RR-SESSION-CONTEXT-FIX-REVIEW-20261129.md`. This is a focused fix2 pass under the
owner-routed SessionContext card. No live model call, installed-copy sync, gateway restart,
profile/config change, corpus growth, publish, or push.

1. **Host lifecycle and identity (A):** call `reset_session_context(agent)` from the real normal
   shutdown/unload path in `finally`, including when end/flush raises. Move interrupted cleanup after
   the end hook or wrap the hook in `finally`. Before reusing `agent._ctxvm_session_context`, validate
   its canonical fields and embedded normalized `(profile_id, session_id)` against the cache key.
   Regress normal CLI shutdown, gateway unload, late flush failure, foreign cache, provider clear,
   clear-all, and session-id reuse.
2. **Total context/grammar validation (B):** never let a `SessionContext` instance bypass canonical
   validation; either revalidate `as_dict()` or make construction validating. Replace every exact
   `^...$` `.match()` grammar with `fullmatch()`/`\Z`, including run/config/probe digests, host build,
   and semver. Add trusted-instance and trailing-LF regressions.
3. **Canonical, reproducible probe (C):** reject unsorted emitted checks instead of sorting them in the
   parser; keep builder canonicalization separate. Commit a content-free generator plus its fixed
   synthetic request bytes, or regenerate the receipt from the documented host test vector, so an
   independent clean-H3 run reproduces the exact `probe_id`. Add noncanonical-check, trailing-LF,
   tamper, and exact-rerun tests.
4. **Typed generation errors (D):** acquire the SQLite holder inside the `SessionGenerationStorageError`
   mapping in `increment()`. Preserve corrupt/conflict errors and no mint/reset. Add holder-acquisition
   fault injection for both read and write paths.
5. **Profile-safe observer delivery (E):** retain the partitioned registry and atomic CAS, but bind
   context-bearing plan/eviction delivery to `session_key` (or fail closed when raw `session_id` is
   ambiguous). Legacy no-context routing stays unchanged. Add the two-profile/same-id cross-delivery
   reproduction as a regression at both shadow and live seams.
6. **Exact effective config (F):** require `Decimal(str(seconds)) * 1000` to equal its integral value
   before `int()`; reject fractional milliseconds and derive dispatch from the validated value.
   Validate semver, exact trace digest, and every fallback public provider/model id; reject the whole
   value set rather than filtering malformed entries. Add non-default, fractional-timeout, and
   malformed-fallback regressions.
7. Produce clean host **H3** and proposed plugin **0.13.44** pins. Hand back exact diffs, context-hash
   vectors, the reproducible probe receipt, and results for plugin contract/focused/full suites, H3 and
   legacy archive suites, full CI, committed rehearsal, kit, hygiene, diff, compile, AST-duplicate,
   CJK, secret, home-path, and available ruff checks.

0.13.43 remains unaccepted for sync or a new live batch until independent re-review passes.
