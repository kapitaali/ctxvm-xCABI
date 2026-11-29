# RR-SHADOW-OBSERVER-ROUTING-FIX3-20261129 — real delivery identity, content-free failures, observer lifetime

Implementation lane. Date: 2026-11-29. Authority:
`reports/RR-SHADOW-OBSERVER-FIX2-REVIEW-20261129.md` and
`design/experiment-runs/SHADOW-OBSERVER-FIX3-PROMPT.md`.
No live model call, installed-copy sync, gateway restart, profile/config change, publish, or push.

## 1. Blocker A — real plan and eviction callbacks now receive the session id

`packages/hermes/live/context_engine.py`: both real delivery sites pass the resolved id —
the `select_context` plan emission (`_deliver(..., session_id)`) and the assembly eviction emission
(`_deliver(..., session_id)`). Control-shadow delivery was already explicit.

Red before the change, on the real paged path with the registered plugin: plan sidecar empty,
no call sizes, a `shadow_session_mismatch` line. Green after: both present, zero mismatch lines.

New regressions:
- plugin: `test_real_paged_delivery_passes_the_session_to_strict_callbacks` — strict callbacks raise
  on any origin other than `sid-a`; a real paged selection must deliver one plan and one eviction.
- host: `test_registered_plugin_strict_callbacks_accept_the_forwarded_session` — real
  `live.register()` → `on_session_start` → `pre_llm_call` → `_apply_context_engine_selection` →
  real paged selection; the plugin's own callbacks must write `plan_by_session["sess-7"]` and
  `call_sizes_by_session["sess-7"]`, with no mismatch line.

## 2. Blocker B — payload scalars validated, `_swallow` content-free

`packages/hermes/live/__init__.py`:

- `_safe_int()` accepts only non-boolean ints in a documented range; it never coerces strings.
- Every payload scalar is validated before use: page `tokens`, `budgetTokens`, `residentTokens`,
  `floorTokens`, `droppedTokens`, `policyApplied` (real bool only) and `selectionMode`
  (`fresh|stable`). A failed check raises `_PayloadFieldError("…")`, whose message is
  `shadow_record_invalid reason=<code>` — the value is never rendered.
- `evictedTokens` in the selection callback goes through `_safe_int` too.
- `_swallow()` now writes only a bounded, single-line, printable rendering, and only for diagnostics
  this module constructs (the `shadow_page_*`, `shadow_record_invalid`, `shadow_session_mismatch`
  prefixes, plus `ShadowSchemaError` field names). Any other exception degrades to its class name.

Regression: `test_numeric_payload_canaries_cannot_reach_the_log` covers budget/resident/floor/dropped
counts, booleans, policy strings and page tokens. Each case asserts the final `_swallowed.log` line
contains the allowlisted code, no canary text, and no extra newline.

## 3. Blocker C — observer lifetime

- The unused `_observer_ref` routing remnant is deleted from `__init__`, `set_observer`,
  `set_legacy_observer` and `__deepcopy__`. The per-session registry is the only holder.
- `clear_observer()` / `clear_all_observers()` therefore release the callback and everything its
  closure captured.
- Session end and plugin unload run `_flush_traces()` inside `try/finally`; observer cleanup in the
  `finally` block, so a flush exception cannot skip it.

Regressions: `ObserverLifetimeTests` proves the callback and its captured tracer become unreachable
after `clear_observer` (weakrefs), that `_observer_ref` no longer exists, and that both session end
and unload clear the registry even when `finish_all` raises.

## 4. Nice-to-haves

- Host capability detection rejects a positional-only `session_id` (calling it as a keyword would
  raise before the engine ran).
- The host integration fixture reads `CTXVM_CHECKOUT` with the usual home path as fallback.
- `test_internal_type_error_is_not_retried_without_the_kwarg` pins the no-retry rule.

## 5. Verification

| check | result |
|---|---|
| `pytest packages/hermes/test/test_shadow_mode.py -q` | 34 passed |
| `pytest packages/hermes/test/test_context_engine.py -q` | 71 passed |
| combined focused invocation | 105 passed |
| `pytest packages/hermes -q` | 281 passed, 15 subtests |
| host boundary + select-context suites | 13 passed |
| `bash tools/run-ci.sh` | ALL GATES GREEN (ts 30+62+46+35, py 281+8+66, schema 682, hub) |
| `python3 tools/ci-rehearsal.py` | OK — 4 jobs green in a pristine clone |
| `check-handoff.sh` / `git-hygiene.sh` / `git diff --check` | pass / OK / clean |
| compile, CJK, secret, home-path sweeps | clean |

Plugin commit: `9b2832f` (0.13.40). Host commit: `fec00a87f7`.

## 6. Probe receipt (no model calls)

```json
{
 "call_size_sessions": ["sess-7"],
 "canary_absent": true,
 "canary_log_line": "shadow_record: _PayloadFieldError: shadow_record_invalid reason=invalid_budget_tokens",
 "has_observer_ref": false,
 "mismatch_lines": 0,
 "plan_sidecar_sessions": ["sess-7"],
 "ref_after_clear": false,
 "tracer_after_clear": false
}
```

## 7. Boundaries

- Installed copy remains 0.13.37; no sync, no restart.
- `shadow_schema.py`, collector gates, no-perturbation tests and privacy rules untouched.
- No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability or
  redaction claim. `never_observed` remains right-censored; candidate pins stay offline-only.

## 8. Review asks

Re-run the strict integrated test with the shipped 30 s dispatcher, the numeric-canary log cases,
and the lifetime/flush-exception cases; then the focused/full suites, CI and rehearsal before
acceptance or any live batch.
