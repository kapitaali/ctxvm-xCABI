MASTER PROMPT — Hermes host/plugin lanes: close SessionContext fix4-review blockers

Authority: `reports/RR-SESSION-CONTEXT-FIX4-REVIEW-20261129.md`. This is a focused fix5 pass under the
owner-routed SessionContext card. No live model call, installed-copy sync, gateway restart,
profile/config change, corpus growth, publish, or push.

1. **Clean pin (evidence):** commit the three new host tests for runtime context forwarding, zero-turn
   engine calls, and finalize attachment into a new host pin H6. Clean H6 must independently report the
   reported session-context and combined counts; uncommitted tests are not valid evidence.
2. **Runtime registry partition (host):** make `forget_runtime_context()` exact by validated
   `(profile_id, session_id)` from the ending context; never remove every profile sharing a raw id.
   Update `reset_session_context()` and `end_session_context()` callers to pass the exact profile. Add
   a two-profiles/same-ID regression.
3. **Runtime registry concurrency (host):** protect `_RUNTIME_CONTEXTS` with a lock or immutable
   replacement so concurrent `remember`/`forget` from hook/cleanup workers cannot iterate while the
   dict changes. Add a forced-concurrency regression.
4. **Runtime cleanup consistency (host):** have provider `clear()`/`clear_all()` remove the global
   runtime entry written by `ensure()`, and have `finalize_session()` forget the runtime context after
   plugin dispatch has attached it. Add provider-clear and finalize-retention regressions.
5. **Stale pre-turn fail-closed (plugin):** if `register_session_context()` rejects a pre-LLM context,
   do not parse that payload into a `session_key` or install/replace named observer callbacks. Legacy
   no-context routing may remain valid, but a rejected context must not create context-bearing state.
   Add a stale-generation pre-LLM observer regression.
6. Produce clean host **H6** and proposed plugin **0.13.47** pins. Hand back exact diffs, the H6 clean
   host suite counts, regenerated probe receipt, and results for plugin contract/focused/full suites,
   H6 and legacy archive suites, full CI, rehearsal, kit, hygiene, diff, compile, AST-duplicate, CJK,
   secret, home-path, and available ruff checks.

0.13.46 remains unaccepted for sync or a new live batch until independent re-review passes.
