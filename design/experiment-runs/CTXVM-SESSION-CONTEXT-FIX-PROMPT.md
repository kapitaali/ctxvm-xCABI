MASTER PROMPT — Hermes host/plugin lanes: close Step 1 SessionContext review blockers

Authority: `reports/RR-SESSION-CONTEXT-IMPLEMENTATION-REVIEW-20261129.md`. No live model call,
installed-copy sync, gateway restart, profile/config change, publish, or push.

1. **Host lifecycle caches:** invalidate `agent._ctxvm_session_context` and the provider runtime entry at
   session end/unload in `finally`; key/verify the cache by normalized `(profile_id, session_id)`. Add
   provider-clear, clear-all, session-id reuse, and flush-failure regressions.
2. **Canonical contract:** recursively reject floats and non-string keys, reject duplicate keys at the raw
   parse boundary, and validate real RFC 3339 dates/times. Add nested/adversarial vectors.
3. **Probe integrity:** validate `capability_hash` against a trusted capability object/core; a forged hash
   with recomputed `probe_id` must fail. Clarify the validator API and add tamper tests.
4. **Generation errors:** map sqlite/OS failures to `SessionGenerationStorageError` without mint/reset;
   preserve corruption/conflict taxonomy. Add read/write fault injection.
5. **Registry partition/CAS:** key `_SESSION_CONTEXTS` by `session_key`, not raw session id, and synchronize
   register/validate/clear. Add cross-profile same-id and forced-concurrency CAS regressions.
6. **Host capabilities/config:** call the capability resolver at registration, retain the immutable result,
   read actual hook timeout/dispatch and fallback lists, validate all B.5 values, and include the capability
   evidence in the probe/config path. Add non-default config tests.
7. Rerun plugin contract/focused/full suites, host H and legacy suites, full CI, committed rehearsal, kit,
   hygiene, diff, compile, CJK, secret, and home-path sweeps. Hand back exact diffs and probe receipts.

0.13.42 remains unaccepted for sync or a new live batch until independent re-review passes.
