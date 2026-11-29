MASTER PROMPT — Hermes host/plugin lanes: close SessionContext fix2-review blockers

Authority: `reports/RR-SESSION-CONTEXT-FIX2-REVIEW-20261129.md`. This is a focused fix3 pass under the
owner-routed SessionContext card. No live model call, installed-copy sync, gateway restart,
profile/config change, corpus growth, publish, or push.

1. **Fresh host context validation (A):** after `provider.ensure()`, require
   `valid_session_context(context)`, a non-null normalized cache key, and exact embedded
   `(profile_id, session_id) == cache_key` before caching/forwarding. Return no context on failure.
   Add malformed, foreign, and boolean-generation fake-provider regressions.
2. **Total plugin validation (B):** UTF-8-validate object keys as well as values in
   `_validate_json_value`; use `fullmatch` for B.5 `resolver_version`, `host_build`, and
   `plugin_version`; require `profile_id == normalize_context_id(profile_id)` instead of retaining
   NFD. Add top-level/nested surrogate-key, trailing-LF, and NFD-profile vectors.
3. **Contextual id normalization (E):** make `current_session_context`, `validate_session_context`,
   and profile-qualified `clear_session_context` use NFC normalized-id semantics. Preserve the
   existing looser grammar only for legacy no-context observer routing. Add NFD register/lookup/
   validate/clear regressions.
4. **Profile-safe live end cleanup (E):** H3 production `on_session_end` payloads omit
   `session_context`, so the plugin currently clears every profile sharing a raw id. Prefer attaching
   the same immutable context to all production end payloads and validating it before keyed cleanup.
   Until then, clear legacy entries plus only an unambiguous single context partition; ambiguous raw
   ids must fail closed, never clear all profiles. Add a two-profile/same-id end-hook regression.
5. **Host B.5 validation (F):** require `normalize_generation_id(profile_id) == profile_id` in
   `build_effective_config_values`. In `session_context_for_agent`, distinguish absent/`None` from a
   malformed fallback chain; require a list/tuple of dict entries and reject the whole value set on
   any malformed entry instead of filtering with `or []`/`isinstance`.
6. Produce clean host **H4** and proposed plugin **0.13.45** pins. Hand back exact diffs, context-hash
   vectors, the regenerated reproducible probe receipt, and results for plugin contract/focused/full
   suites, H4 and legacy archive suites, full CI, committed rehearsal, kit, hygiene, diff, compile,
   AST-duplicate, CJK, secret, home-path, and available ruff checks.

0.13.44 remains unaccepted for sync or a new live batch until independent re-review passes.
