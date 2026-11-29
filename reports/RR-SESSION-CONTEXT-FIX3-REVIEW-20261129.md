# RR-SESSION-CONTEXT-FIX3-REVIEW-20261129 — H4 / 0.13.45 not accepted

Independent fix3 re-review lane. Date: 2026-11-29. Subjects:

- ctxvm plugin `3eeb186` (0.13.45), report `3e6dff8`;
- Hermes host `H4 = 72ce6543ec24637f37fc45d06994df8f898d0e81`.

Authority: `design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md`,
`design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX3-PROMPT.md`, the accepted Step 1 contracts/addenda,
and `reports/RR-SESSION-CONTEXT-FIX2-REVIEW-20261129.md`.

No live model call, session creation, profile/gateway/config change, installed-copy sync, restart,
corpus growth, publication, or push. Installed plugin manifest remains 0.13.37.

## 1. Verdict

**NOT ACCEPTED.** Host A and F close cleanly; plugin B closes; C and D remain green. The E
session-lifecycle/identity contract does not. Six blocking E defects remain:

1. the per-turn `on_session_end` hook deletes the session-lifetime `SessionContext`;
2. real shutdown/unload does not reliably delete the plugin runtime entry, and ambiguous
   context-free cleanup leaves the ending session registered;
3. end cleanup does not validate supplied context against the current core/generation;
4. live NFD binding still compares raw and normalized identities;
5. malformed profile strings fail open in `current_session_context()`;
6. resume and compression-child rotation do not register the new runtime context in the plugin.

No PageKey, canonical store, AttemptBundle, verifier, or lease authority was reviewed or added.

## 2. Independently reproduced green evidence

| check | result |
|---|---|
| plugin `test_session_context.py` | 54 passed |
| plugin focused shadow/engine | 110 passed |
| full plugin with built Rust binaries | 333 passed, 7 skipped, 15 subtests (340 outcomes) |
| clean H4 archive session + boundary + select-context | 48 passed |
| clean legacy `fec00a87` archive boundary + select-context | 13 passed |
| clean-tree `run-ci.sh` | ALL GATES GREEN |
| committed rehearsal | 4/4 jobs green |
| handoff / hygiene / diff check | pass / OK / clean |
| compile, AST-duplicate, CJK, secret, home-path sweeps | clean |

Additional passed edges:

- fresh host provider output is canonically validated and identity-checked before caching/forwarding;
- host `profile_id` and fallback-chain validation reject malformed input without filtering;
- recursive JSON key/value UTF-8 validation, B.5 `fullmatch`, and exact NFC profile validation pass;
- valid-id contextual NFC current/validate/clear behavior passes;
- the committed generator reproduces the H4 receipt exactly from the 118-byte no-LF vector;
- a second run with different timestamps preserves `probe_id` and `capability_hash`;
- generation error taxonomy, timeout conversion, older-engine compatibility, internal-`TypeError`
  no-retry, explicit hook forwarding, request neutrality, and package/flat shared state remain green.

Ruff was not installed in the review environment, so the implementer's ruff receipt was not repeated.
The authoritative CI gate was run independently and is green.

## 3. Blocker E1 — per-turn end deletes session-lifetime context

H4 `agent/turn_finalizer.py:912-926` invokes plugin `on_session_end` after every turn.
`hermes_cli/lifecycle.py:86-90` explicitly documents that hook as per-turn.

The plugin handler at `packages/hermes/live/__init__.py:1945-1985` responds by clearing the
`SessionContext`. Registration occurs only in `on_session_start` (`:1713-1724`); `pre_llm_call`
re-registers observers only (`:1815-1939`).

No-model two-turn probe:

```text
turn1_deliveries=1 generation=1
after_turn1_end_context=None
turn2_deliveries=0 validation=None
```

The host still forwards its same cached context on turn two, but the plugin registry no longer contains
it. This violates card §§2.1, 3, and 7. Per-turn observer/trace flushing must not delete the
session-lifetime identity.

## 4. Blocker E2 — real end/unload cleanup is incomplete

Unqualified cleanup now refuses to erase multiple partitions
(`packages/hermes/live/context_engine.py:420-422,1213-1216`), which prevents cross-profile deletion but
can retain the ending session's own entry.

Production context-free paths include:

- normal per-turn completion: `agent/turn_finalizer.py:912-926`;
- TUI session close: `tui_gateway/session_lifecycle.py:515-523`;
- gateway finalize: `gateway/session_viewer_close.py:357-368` →
  `gateway/run_shutdown_session_end.py:56-68` → `hermes_cli/lifecycle.py:99-115`.

The plugin registers `on_session_end`, not `on_session_finalize`
(`packages/hermes/live/__init__.py:2556`). Normal host resource shutdown
(`run_agent.py:912-924`, `agent/context_engine.py:623-638`, `gateway/run_shutdown.py:1258-1286`) resets
only host caches and calls the engine's real-boundary hook; the plugin engine does not override that
hook to clear its runtime registry.

With two profiles under one raw id, context-free end leaves both contexts and observers present,
including the ending partition. That is safer than cross-deletion but does not satisfy the card's
mandatory runtime deletion on session end/unload. A zero-turn or abrupt gateway unload can also leave
the plugin entry registered until plugin unload.

## 5. Blocker E3 — stale/malformed end payload can delete current state

`packages/hermes/live/__init__.py:1964-1983` parses the payload and compares only `session_id`. It never
calls `validate_session_context()` before deriving the generation-stable `session_key`, and it extracts
`profile_id` from the raw payload for context deletion.

```text
same_session_key=True
stale_validation_before=None
before=2 True
after=None False
```

A generation-1 end payload removed the registered generation-2 context and observer. A malformed
payload containing only `profile_id="profile-b"` also deleted profile B's context despite failing
context parsing. Card §§2.1/7 require stale/foreign/malformed input to fail closed.

## 6. Blocker E4 — live NFD binding still uses raw identity

The live adapter uses loose `_normalize_session_id()` at
`packages/hermes/live/__init__.py:1817`, then compares normalized NFC
`parsed_context.session_id` with raw `_sid` at `:1929-1931` and repeats that comparison at
`:1968-1970`.

Two profiles under raw NFD `e\u0301` produced:

```text
observer_keys=['id:e\u0301']
deliveries={'a': 0, 'b': 0}
```

Both registrations collapse into one legacy raw-id observer; ambiguous context-bearing delivery then
fails closed with zero delivery. The contextual registry normalizes correctly, but the authorized live
adapter does not bind `session_key` for NFD inputs. This is broken contextual routing, not preserved
legacy behavior.

## 7. Blocker E5 — malformed profile lookup fails open

`packages/hermes/live/context_engine.py:376-383` normalizes a supplied string profile. If normalization
fails, the value becomes `None` and the function takes the unqualified branch.

```text
registered profile-a
current_session_context('s', 'a/b')     -> profile-a
current_session_context('s', '\ud800') -> profile-a
```

A malformed/foreign profile must not return another partition's context. Track whether a profile was
supplied separately from its normalized value and return `None` on invalid input.

## 8. Blocker E6 — resume and compression-child registration are missing

The only production plugin lifecycle `on_session_start` call is inside the system-prompt rebuild path
(`agent/conversation_loop.py:960-967`). A valid stored prompt returns at `:855-922`, so resuming an
existing session skips the hook and therefore skips `register_session_context()`.

Compression-child adoption/completion resets the host cache and calls the engine's
`on_session_start` directly (`agent/conversation_compression.py:1557-1584,2409-2420`), but does not
dispatch the plugin lifecycle hook or pass `session_context`. The plugin engine does not override
`on_session_start`; plugin registration exists only in `live/__init__.py:1713-1724`.

Both paths violate the card's explicit session start/resume and compression-child re-registration
requirements. The host must deliver the validated context at those boundaries before observer use.

## 9. Closed areas

### Host A — fresh context validation: PASS

Malformed, foreign, and boolean-generation fake providers return no context and set no context cache
attributes. Cached-hit validation remains intact.

### Plugin B — total validation: PASS

Top-level/nested surrogate keys are rejected; B.5 exact grammars use `fullmatch`; NFD B.5 profiles are
rejected rather than retained.

### Host F — strict B.5 inputs: PASS

Normalized `profile_id` is required. Fallback chains reject non-list input, non-dict entries, and
missing/non-string provider/model fields instead of filtering.

### C / D — probe and generation taxonomy: PASS

H4 `probe_id=sha256:b3f14559…97dc9` and
`capability_hash=sha256:a8ee09df…1f6` reproduce exactly. Generation holder/read/write failures remain
typed with no mint/reset.

## 10. Required fix order

Routed as `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX4-PROMPT.md`:

1. separate per-turn observer/trace flushing from session-lifetime `SessionContext` cleanup;
2. register validated context at every real start/resume/compression-child boundary before observer
   use; an idempotent pre-turn registration seam may provide defense in depth;
3. clear the exact plugin partition in `finally` at real CLI/gateway/TUI end/unload, including
   zero-turn and late-flush paths;
4. validate end payloads against the current registered core/generation before any keyed cleanup;
5. normalize contextual live identity for key binding while preserving raw legacy observer routing;
6. make malformed supplied profiles return `None`, never an unqualified context;
7. add two-turn, resume, compression-child, zero-turn shutdown, stale/malformed end, NFD multi-profile,
   and malformed-profile regressions; rerun all gates against clean H5 / plugin 0.13.46 and regenerate
   the probe.

No sync, restart, or new live batch until independent re-acceptance.

## 11. Non-blocking hardening

- Interrupted CLI context retrieval occurs before the final reset and catches ordinary `Exception`.
  Only `BaseException` such as `KeyboardInterrupt`/`SystemExit` can skip reset; wrapping the whole helper
  in an outer `finally` would harden the "never raises" path.
- Validate supplied observer `session_key` grammar and ownership in `set_observer()`/`clear_observer()`.
- Reject contradictory timeout/dispatch pairs in the standalone B.5 builder.
- Let the probe generator accept a bare 40-hex host build or document the required `git:` prefix.

## 12. Claim ceiling and applied scope

No causal, safety, cost-saving, paging-quality, model-quality, broad determinism, availability, or
redaction claim. Fixed-input probe identity is the only determinism statement here.
`never_observed` remains right-censored. Candidate pins remain offline-only.

This review adds one report, one fix4 work order, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No production or test code
changed in the review lane. No push.
