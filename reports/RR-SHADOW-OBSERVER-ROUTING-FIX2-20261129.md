# RR-SHADOW-OBSERVER-ROUTING-FIX2-20261129 — host-forwarded session identity, fail-closed routing

Implementation lane. Date: 2026-11-29. Authority: `reports/RR-SHADOW-OBSERVER-REVIEW-20261129.md`
(blockers A–D) and `design/experiment-runs/SHADOW-OBSERVER-FIX2-PROMPT.md`.
No live model call, session creation, profile/gateway/model-config change, restart, installed-copy
sync, stub-arm or candidate-pin activation, publish, or push.

## 1. Blocker A — the host now forwards the session id

The review proved the shipped dispatcher runs `pre_llm_call`/`pre_api_request` on copied-context
worker threads (`plugins.hook_callback_timeout` default **30 s**), so no hook-side binding can reach
`select_context`. Routing no longer depends on one.

- `agent/context_engine.py`: the `ContextEngine.select_context` ABC gains `session_id: str | None = None`
  (documented as the host's key).
- `agent/conversation_loop.py`: `_apply_context_engine_selection` forwards
  `session_id=getattr(agent, "session_id", None)` when the engine declares the parameter.
  Capability detection is `inspect.signature` (`_select_context_accepts_session`), **not** a
  `try/except TypeError` retry — an internal `TypeError` is never mistaken for an old signature.
  Engines without the parameter are called exactly as before.
- Host commit: `1bdf6ddcc8`. Dirty files elsewhere in that checkout were not staged.

## 2. Blocker B — explicit identity, no legacy fallback, no stale binding

`packages/hermes/live/context_engine.py`:

- One normalizer, `normalize_session_id()`: a non-empty `str` with no control characters, else `None`.
  No `str()` coercion.
- `_OBSERVERS[session_id]` is the only named path. `set_observer(session_id, cb, plan_cb)` registers
  under the normalized id and returns `False` on an unusable id (nothing registered). Registration is
  gated by the `supports_named_observers` capability marker.
- The unnamed slot is now the **explicit** `set_legacy_observer()` API, opted in per engine; it
  answers only calls that pass no session argument at all. An explicit `None` delivers nothing.
- The `ContextVar` binding is gone. `select_context` mutates no global/task state; it resolves the id
  locally and passes it to `_emit_shadow_plan`, the plan channel, and `_assemble`/evictions.
- `clear_observer(sid)` runs on `on_session_end`; `clear_all_observers()` on plugin unload.
- Plugin callbacks (`_record_selection`, `_record_plan`) require a non-null origin id equal to the
  target. Anything else is a `shadow_session_mismatch` (both ids SHA-256 hashed) and writes nothing;
  `session_match` is computed from the comparison, never hard-coded.

## 3. Blocker C — allowlisted, bounded, content-free diagnostics

`packages/hermes/live/__init__.py` rebuilds every field of the unresolved-page line from a validated
token: `reason` (finite allowlist → `invalid_reason`), `kind` (`file|tool_result|summary|image_ref|unknown`
→ `invalid_kind`), `contentHash` (`^sha256:[0-9a-f]{8}$` → `invalid_hash`), `candidates`/`matches`
(non-boolean ints, 0..1,000,000 → `invalid_count`), `session_match` (`true|false|unknown`). No payload
text is interpolated, so newlines and arbitrary strings cannot forge a log line.

## 4. Required regressions

`packages/hermes/test/test_shadow_mode.py` (15 routing tests): interleaved A/B isolation, session id
delivered to the callback, explicit `None` with a legacy observer installed (zero deliveries), no
inheritance after a prior session call, missing registration id registers nothing, **true concurrent
overlap** (two threads, barrier inside the callbacks), control-shadow routing, explicit legacy API,
`clear_observer`, foreign payload through the wrong tracer, malicious diagnostic canaries captured
from the final `_swallowed.log` line, and request/pages/pins integrity.

Combined focused run is green: `test_shadow_mode.py` + `test_context_engine.py` in one invocation.
Two order-dependent leaks were removed: the two test modules' stub `get_status` shapes now agree, and
the routing fixture installs its policy by assignment with a `tearDown` restore instead of
`mock.patch.object` (two threads entering one patch object corrupted its undo stack and left the stub
policy installed for the engine suite).

Host regression `tests/agent/test_context_engine_session_boundary.py` (6 tests): default 30 s
dispatcher proves a hook-set `ContextVar` does not reach the caller; the caller forwards
`sess-7`; an old-style engine is called without the kwarg; a real ctxvm paged selection emits **plan
and eviction** callbacks to the forwarded session; control-shadow emits its plan.

## 5. Verification

| check | result |
|---|---|
| `pytest packages/hermes/test/test_shadow_mode.py -q` | 29 passed |
| `pytest packages/hermes/test/test_context_engine.py -q` | 71 passed |
| combined focused invocation | 100 passed |
| `pytest packages/hermes -q` | 276 passed, 15 subtests |
| host boundary suite | 6 passed |
| `bash tools/run-ci.sh` | ALL GATES GREEN (ts 30+62+46+35, py 276+8+66, schema 682, hub) |
| `python3 tools/ci-rehearsal.py` | OK — 4 jobs green in a pristine clone |
| `check-handoff.sh` / `git-hygiene.sh` / `git diff --check` | pass / OK / clean |
| compile, AST-duplicate, CJK, home-path sweeps | clean (only fake-engine ABC stubs duplicate in tests) |

Plugin commits: `d9c0abe` (routing + diagnostics + tests + 0.13.39), this card's commit.
Host commit: `1bdf6ddcc8`.

## 6. Handoff probe (no model calls)

```json
{
 "caller_session_after_worker_bind": null,
 "default_timeout": 30.0,
 "explicit_none_legacy_deliveries": 0,
 "host_forwarded_evictions": 1,
 "host_forwarded_plans": 1,
 "host_selected_is_list": true,
 "named_plans_after_explicit_none": 1,
 "named_plans_after_explicit_session": 1,
 "named_plans_after_missing_id": 0,
 "named_plans_after_no_id_after_prior": 1,
 "pre_api_bounded": true,
 "pre_llm_bounded": true
}
```

`named_plans_*` are cumulative: 0 after a missing id, 1 after the explicit session, unchanged after
an explicit `None` and after a later no-id call.

## 7. Boundaries

- Installed copy remains 0.13.37 until independent acceptance; no restart, no sync.
- The host change is committed in the local checkout only; it takes effect the next time the gateway
  or CLI process starts (operator act).
- `shadow_schema.py`, collector gates, no-perturbation tests and privacy rules were not weakened.

## 8. Review asks

Reproduce the host boundary suite with the shipped 30 s dispatcher; confirm explicit-`None` and
missing-id fail closed; confirm the malicious-diagnostic log line; rerun the focused/full suites, CI
and rehearsal before acceptance or any live batch.

## 9. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability or redaction
claim. `never_observed` remains right-censored. Candidate pins remain offline-only and inactive.
