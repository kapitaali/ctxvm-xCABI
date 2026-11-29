MASTER PROMPT — Hermes host/plugin lanes: close observer-routing review blockers

Authority: `reports/RR-SHADOW-OBSERVER-REVIEW-20261129.md`. Subjects: `fcac36d` and current `609b440`.
No live model call, installed-copy sync, gateway restart, profile/config change, publish, or push.

1. **Host context integration:** the shipped `plugins.hook_callback_timeout=30` runs `pre_llm_call` and
   `pre_api_request` on copied-context worker threads. A binding made there does not reach the caller's
   `select_context()`, and `pre_api_request` happens after selection. Pass `session_id=` from
   `agent/conversation_loop.py:1344-1355` and update the host ABC, or establish an equivalent caller-context
   binding. Do not rely on setting the timeout to zero.
2. **Fail-closed identity:** named plugin observation must not fall back to the legacy process-global
   observer for missing or explicit-`None` session identity. Reset binding tokens, clear missing IDs,
   normalize registration/binding/emission IDs, and prevent stale bindings from reaching later calls.
3. **Diagnostic sanitization:** allowlist reason and page kind; require a full `sha256:` plus 64 lowercase
   hex characters before logging a prefix; bound counts to non-negative integers; reject control chars.
   No raw kind, hash payload, refs, ids, bodies, arguments, prompts, answers, or paths.
4. **Regressions:** use the installed default dispatcher; prove real ctxvm `select_context()` delivers both
   plan and eviction callbacks to the right session; cover stale binding, explicit `None` with a legacy
   observer installed, overlapping threads/tasks, foreign payloads, request byte identity, and malicious
   diagnostic fields. Keep control-shadow explicit-session routing green.
5. Rerun shadow/context-engine/full Hermes suites, full CI, committed rehearsal, kit, hygiene, diff,
   compile, CJK, secret, and home-path sweeps. Record exact counts and hand back for independent review.

Plugin 0.13.38 remains unaccepted for sync or a new live batch until these blockers close.
