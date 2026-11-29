# RR-SESSION-CONTEXT-FIX4-20261129 — six E lifecycle blockers closed

Implementation lane. Date: 2026-11-29. Authority: `reports/RR-SESSION-CONTEXT-FIX3-REVIEW-20261129.md`
and `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX4-PROMPT.md`. No sync, restart, live call, corpus
growth, publish, or push.

Host build **H5 = `eb0bcb3249a575bf188879760ee6c3ace5f0bec6`** (was H4 `72ce6543…`). Plugin **0.13.46**
(was 0.13.45), ctxvm commit `65d9862` + this report.

## 1. Per-turn flush vs session lifetime (E1)

`on_session_end` is documented as per-turn. The plugin handler now only stamps, calls the tracer's
per-turn end and flushes; it no longer deletes the `SessionContext` or its observers. Regressions
prove the same generation still validates and delivers on turn two.

## 2. Start/resume/compression registration (E6)

`on_pre_llm_call` performs an idempotent `register_session_context()` of the host's already-minted
context before observer work. This covers a valid-stored-prompt resume and compression-child
rotation (both bypass the prompt-rebuild `on_session_start` path) without minting a generation.
`on_session_start` keeps its normal registration.

## 3. Real end/unload cleanup (E2)

- New plugin hook `on_session_finalize` (a real boundary per `hermes_cli/lifecycle.py`) validates the
  payload context against the registered core/generation and then clears exactly that
  `session_key` partition and observer entry.
- The plugin engine overrides the real-boundary `on_session_end(session_id, messages,
  session_context=...)`; the host passes the exact live context via runtime lookup, so normal CLI
  shutdown, gateway cached-agent unload, TUI finalize, `/new`, compression rotation, interrupted
  shutdown, zero-turn sessions and late-flush paths all remove the ending partition.
- `hermes_cli.lifecycle.finalize_session()` attaches the live context automatically from the host's
  runtime registry, so callers without an agent (CLI/TUI/gateway finalize) still identify the exact
  partition.
- Context-free cleanup stays fail-closed for ambiguous raw ids; the ending partition is removed
  through the validated key once the host supplies it.

## 4. Validated end payloads (E3)

Before any keyed cleanup the plugin calls `validate_session_context(session_id, context)`; a stale,
malformed or foreign payload returns `None` and deletes nothing. `profile_id` is taken only from the
validated `SessionContext`, never from an unvalidated raw mapping. Regressions cover a generation-1
payload against a generation-2 entry and a profile-only malformed payload.

## 5. NFC live binding (E4)

The live adapter compares the host session id to `SessionContext.session_id` through
`normalize_context_id` and passes the derived `session_key` at registration and cleanup. Two profiles
under a raw NFD id now bind distinct observer keys and receive only their own deliveries; legacy
no-context routing keeps the loose grammar.

## 6. Malformed profile lookup (E5)

`current_session_context()` now uses an omitted-profile sentinel: omitted means unqualified lookup;
a supplied but invalid profile (path, surrogate, empty, non-string, NFD-invalid) returns `None` and
never another partition. `clear_session_context()` follows the same fail-closed rule.

## 7. Probe (clean archive of H5, committed generator + vector)

`reports/RR-SESSION-CONTEXT-PROBE-20261129.json`:

| field | value |
|---|---|
| `probe_id` | `sha256:040e5b949d0ea3a78d4129e1a94666c809788a0609631fbf92d619fe3c136a4a` |
| `host_build` | `git:eb0bcb3249a575bf188879760ee6c3ace5f0bec6` |
| `capability_hash` | `sha256:a83f0682237bed1b2a71f8c0b84000ef03735bcfa6d000e86b44db91bfcaed21` |
| `result` | `pass` |

Two runs with different `tested_at` reproduced the same `probe_id` from the committed 118-byte
no-LF vector.

## 8. Verification

| check | result |
|---|---|
| plugin `test_session_context.py` | 60 passed |
| plugin `test_plugin.py` (hook registration shape) | updated to 8 hooks + 3 commands + unload |
| plugin focused shadow/engine | 110 passed |
| `pytest packages/hermes -q` | 346 passed, 15 subtests |
| host `test_session_context.py` | 38 passed |
| host boundary + select-context + session-context | 51 passed |
| ruff on every touched host file | All checks passed |
| `run-ci.sh` / rehearsal / handoff / hygiene / diff | ALL GATES GREEN / 4-4 OK / pass / OK / clean |
| compile, CJK, home-path | clean |

## 9. Boundaries

Step 1 only. No causal, safety, cost-saving, paging-quality, model-quality, determinism (beyond
fixed-input probe identity), availability or redaction claim. `never_observed` stays right-censored.
Installed copy remains 0.13.37; independent re-review is the next gate.
