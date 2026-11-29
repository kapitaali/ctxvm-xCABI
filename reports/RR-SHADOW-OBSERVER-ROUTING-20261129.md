# RR-SHADOW-OBSERVER-ROUTING-20261129 — per-session shadow observers (plugin 0.13.38)

Implementation lane. Date: 2026-11-29. Authority: `packages/hermes/BUG_REPORT.md`
(2026-11-28 section) and `reports/RR-SHADOW-BATCH-CONCURRENCY-REVIEW-20261128.md`.
No live model call, session creation, profile/gateway/model-config change, restart, installed-copy
sync, stub-arm or candidate-pin activation, publish, or push.

## 1. Defect

`context_engine.py` held one process-global `OBSERVER` slot; `set_observer()` overwrote it, so the
last session to register received every later plan. A foreign plan reached the wrong tracer,
`refs_for_identity_tokens()` returned zero refs, and `_write_shadow_record()` discarded the whole
record. Measured: 25 write failures inside the 836.003 s overlap of two collectors; 11 of 18
attempts excluded from the ratified batch (`RR-SHADOW-BATCH-RESULT-20261128`).

## 2. Change

- `_OBSERVERS[session_id]` registry replaces the single slot. A task-local `ContextVar` carries the
  session; `_UNSET` distinguishes "caller said nothing" from an explicit `None` (fail closed).
- `bind_session()` / `reset_session()` / `current_session()` establish the key. The plugin binds in
  `pre_llm_call` and `pre_api_request` — the same context as the host's `select_context` call when
  plugin hook timeouts are off (the shipped default).
- All three emission sites route through the registry: `_emit_shadow_plan`, the `select_context`
  plan channel, and the eviction callback. An unknown or unregistered session delivers nothing;
  there is no fallback to another session.
- `set_observer(session_id, callback, plan_callback)` is the plugin's form. The legacy unnamed form
  still serves engines driven without a session (tests, single-shot CLI) and is never served while
  a session is bound.
- `_deliver()` passes `session_id=` to callbacks that accept it; the plugin rejects a payload from a
  different session (`shadow_session_mismatch`, both ids hashed).
- `select_context(..., session_id=...)` is the explicit host integration point. The shipped host
  does not pass it (`agent.session_id` exists at `conversation_loop.py:1340-1348` but is only a log
  label), so the task-local binding carries today's routing.
- Plugin version 0.13.38 (`plugin.yaml`, `PLUGIN_VERSION`).

## 3. Diagnostics

`Tracer.resolve_identity_tokens()` returns `(refs, {reason, exact, matches})` with reason in
`no_ref`, `ambiguous_ref`, `identity_mismatch`, `empty_identity`, `no_token_list`. The record stays
fail-closed; the raise site now logs:

```text
shadow_page_unresolved reason=no_ref kind=tool_result hash=sha256:xxxxxxxx candidates=0 matches=0 session_match=false
```

No refs, ids, bodies, arguments, prompts or paths are written. `refs_for_identity_tokens()` keeps
its old signature and answer.

## 4. Regression (red before, green after)

`ShadowObserverRoutingTests` (13 tests) in `packages/hermes/test/test_shadow_mode.py`.

- On `ba2f06d` (0.13.37): 11/11 routing tests fail; probe shows the second registrar receiving the
  first session's plan `{'A': 0, 'B': 1}`; `bind_session` does not exist.
- On HEAD: `{'a': 1, 'b': 1, 'none': 0}` for two bound sessions plus unbound and explicit-`None`
  emissions. Covered: interleaved A/B isolation, session id delivered to the callback, unbound and
  unknown sessions deliver nothing, `copy_context()` isolation, legacy single-session parity,
  explicit-parameter routing, explicit-`None` clearing, foreign payload through the wrong tracer
  (no line, counter +1, content-free log), request byte-identity under a binding, and the
  content-free diagnostic fields.

## 5. Verification

| check | result |
|---|---|
| `pytest packages/hermes/test/test_shadow_mode.py -q` | 30 passed |
| `pytest packages/hermes/test/test_context_engine.py -q` | 71 passed |
| `pytest packages/hermes -q` | 277 passed, 15 subtests |
| `bash tools/run-ci.sh` | ALL GATES GREEN (ts 30+62+46+35, py 277+8+66, schema 682, hub byte-identity) |
| `python3 tools/ci-rehearsal.py` | OK — 4 jobs green in a pristine clone |
| `check-handoff.sh` / `git-hygiene.sh` / `git diff --check` | pass / OK / clean |
| CJK and home-path sweeps on changed files | no hits |

Commits: `cda7539` (routing + diagnostics + regressions + version), `56e436d` (explicit
`select_context` parameter), `fcac36d` (defect-report status), this card's commit (two further
artifact-level tests).

## 6. Boundaries and open integration requirement

- `tools/collect-shadow.py` untouched; the collector lock landed separately (`a146137`).
- Installed copy `~/.hermes/plugins/ctxvm-tracer/` remains 0.13.37. Sync only after review
  acceptance and owner authorization; the gateway restart is an operator act.
- If `plugins.hook_callback_timeout` is set above 0, `pre_llm_call` runs on a worker thread with a
  copied context and the task-local binding will not reach `select_context`. The explicit
  `session_id=` parameter is the documented host integration point for that case; the host holds
  the id at the call site today.

## 7. For independent review

Reproduce the interleaving test on `ba2f06d` (red) and HEAD (green); confirm no request mutation
under a bound session; confirm the diagnostic line carries no content; then judge whether a new
batch is admissible under the concurrency ruling.

## 8. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability or
redaction claim. `never_observed` remains right-censored. Candidate pins remain offline-only and
inactive.
