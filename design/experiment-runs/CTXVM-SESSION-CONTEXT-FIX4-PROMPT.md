MASTER PROMPT — Hermes host/plugin lanes: close SessionContext fix3-review lifecycle blockers

Authority: `reports/RR-SESSION-CONTEXT-FIX3-REVIEW-20261129.md`. This is a focused fix4 pass under the
owner-routed SessionContext card. No live model call, installed-copy sync, gateway restart,
profile/config change, corpus growth, publish, or push.

1. **Session-lifetime vs per-turn cleanup (E1):** H4 `agent/turn_finalizer.py` dispatches plugin
   `on_session_end` after every turn, while `live/__init__.py` deletes SessionContext there. Keep
   per-turn observer/trace flushing, but do not delete session-lifetime identity on the per-turn hook.
   Add a two-turn regression proving the same generation validates and delivers on turn two.
2. **Real start/resume/compression registration (E6):** deliver the validated immutable context at
   every real session start, resume with a valid stored prompt, and compression-child
   adoption/completion before observer use. The current prompt-rebuild-only `on_session_start` path
   and direct engine hooks are insufficient. An idempotent pre-turn registration seam may be used as
   defense in depth, without minting a new generation.
3. **Real end/unload cleanup (E2):** clear the exact plugin partition in `finally` at normal CLI
   shutdown, gateway cached-agent unload, TUI close/finalize, `/new`, compression rotation, interrupted
   shutdown, zero-turn sessions, and late flush failure. Host cache reset alone is not plugin cleanup.
   Ambiguous context-free cleanup must never cross-delete, but the ending partition must still be
   removed through an exact validated key/context seam.
4. **Validated end payloads (E3):** call `validate_session_context(session_id, context)` before deriving
   any cleanup key/profile. Stale, malformed, or foreign payloads must not delete the current entry;
   never extract `profile_id` from an unvalidated raw mapping for cleanup.
5. **NFC live binding (E4):** use normalized contextual identity when comparing the host session id to
   `SessionContext.session_id` and when passing `session_key` during registration/cleanup. Preserve
   the raw/loose grammar only for legacy no-context observer routing. Add two-profile NFD live
   registration/emission/keyed-cleanup tests.
6. **Malformed profile lookup (E5):** distinguish omitted profile from supplied-but-invalid profile in
   `current_session_context`; invalid strings must return `None`, not fall back to an unqualified
   lookup. Add path/surrogate/empty-profile regressions.
7. Produce clean host **H5** and proposed plugin **0.13.46** pins. Hand back exact diffs, context-hash
   vectors, the regenerated reproducible probe receipt, and results for plugin contract/focused/full
   suites, H5 and legacy archive suites, full CI, committed rehearsal, kit, hygiene, diff, compile,
   AST-duplicate, CJK, secret, home-path, and available ruff checks.

0.13.45 remains unaccepted for sync or a new live batch until independent re-review passes.
