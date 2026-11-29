# RR-SHADOW-OBSERVER-REVIEW-20261129 — observer routing not accepted

Review lane. Date: 2026-11-29. Primary subject: `fcac36d`; current HEAD `609b440` was also checked and
changes only tests/reporting, not production routing. No live model call, session creation,
profile/gateway/config change, installed-copy sync, restart, pin activation, publish, or push.

## 1. Verdict

**NOT ACCEPTED for installed-copy synchronization or a new live batch.** Four blocking defect areas remain:
default host dispatch prevents real ctxvm observer routing; stale/legacy fallback is not fail-closed;
unresolved-page diagnostics can leak payload fields; and committed regressions do not cover the failing
host boundary or sanitization cases.

The single-run collector lock remains valid and is not a substitute for the per-session observer fix.

## 2. What passed

- Plugin code and manifest both report 0.13.38.
- Fresh, explicitly bound A/B routing works. The requested red/green probe was reproduced on isolated
  snapshots: `ba2f06d` returned `{'A': 0, 'B': 1}`; current `f1e40e4` returned `{'A': 1, 'B': 1}`.
- Control-shadow emission passes `session_id` explicitly and works under the threaded dispatcher.
- No observer-induced request mutation was found.
- Current HEAD tests: shadow **30 passed**, context engine **71 passed**, full Hermes **277 passed + 15
  subtests**.
- Clean `fcac36d` full CI: **ALL GATES GREEN**; committed rehearsal: **4/4 green**.
- Diff, AST-duplicate, CJK, and production home-path/secret sweeps pass.

These passing suites do not exercise the installed host's default threaded hook boundary.

## 3. Blocker A — default host dispatch loses the binding before real selection

The implementation card and code comment say hook timeouts are off by default. The installed host says the
opposite:

- `hermes_cli/config_defaults.py:1661-1663`: `hook_callback_timeout: 30`;
- `hermes_cli/plugins_dispatch.py:42-45`: `pre_llm_call` and `pre_api_request` are timeout-bounded;
- `hermes_cli/plugins_dispatch.py:388-405`: the bounded path copies context into a worker thread;
- `agent/conversation_loop.py:1344-1355`: `select_context()` is called without `session_id=`;
- `agent/turn_request_assembly.py:173-175` and `agent/turn_api_request.py:204-210`: `pre_api_request`
  runs after request assembly/selection, so it cannot bind the selection that already happened.

The plugin discards binding tokens at `packages/hermes/live/__init__.py:1680-1684` and `:2337-2341`.
A `ContextVar.set()` in the hook worker does not propagate back to the agent task.

No-model probe:

```text
default_timeout=30.0
pre_llm_bounded=True
pre_api_bounded=True
caller_session_after_worker_bind=None
named_plans_after_unbound_caller=0
named_plans_after_explicit_session=1
```

Impact: real ctxvm treatment selection still runs, but named plan/eviction callbacks receive nothing.
Plan/tally/eviction sidecar facts and observer-driven eviction trace events are lost. This violates the
work-order requirement to cover real `select_context()` plans.

## 4. Blocker B — stale bindings and legacy fallback violate fail-closed isolation

Committed behavior:

- `_observer_for()` maps `None` to the process-global legacy observer
  (`packages/hermes/live/context_engine.py:329-338`).
- Explicit `select_context(session_id=...)` sets the ContextVar without resetting it (`:590-591`).
- Missing hook `session_id` registers the legacy observer
  (`packages/hermes/live/__init__.py:1785-1788`).
- Callback mismatch checks ignore `session_id=None` (`:1758-1760`, `:1692-1694`).
- Shadow writes hard-code `session_match=True` (`:1762-1764`).

No-model probes:

```text
explicit_none_legacy_deliveries=1 current_session=None
after_explicit_session_current=sid-a named_deliveries=1
after_no_id_current=sid-a named_deliveries=2
```

An explicit `None` therefore delivers to the legacy observer despite the fail-closed docstring, and an
explicit session remains current for later no-ID calls. A stale/inherited binding can recreate foreign
payload delivery; the callback mismatch check cannot detect it because the stale ID is attached to the
payload. The committed explicit-parameter test also leaves the ContextVar set, making legacy tests
order-dependent.

## 5. Blocker C — unresolved-page diagnostics are not reliably content-free

At `packages/hermes/live/__init__.py:1285-1304`:

- `contentHash` is checked only with `startswith("sha256:")`, then 15 characters are logged;
- `kind` is interpolated directly without an allowlist;
- newlines or arbitrary text in `kind` can forge log lines.

Synthetic no-content probe:

```text
shadow_page_unresolved reason=no_ref kind=KINDLEAK hash=sha256:PATHLEAK candidates=0 matches=0 session_match=false
```

The record remained unwritten, but the diagnostic leaked raw payload fields. The committed resolver test
checks only the diagnostic dictionary, not the final log line.

## 6. Blocker D — required committed regressions are incomplete

At `fcac36d`:

- foreign-payload wrong-tracer regression: missing;
- actual concurrent task/thread overlap: missing; `copy_context().run` calls are serial;
- missing-session fail-closed with a legacy observer installed: missing;
- final unresolved-diagnostic sanitization: missing;
- default host dispatcher → real `select_context` plan/eviction routing: missing.

`609b440` adds foreign-payload and bound-request-byte-identity tests, but no production change and no
host-boundary, stale-binding, legacy-fallback, concurrency-overlap, or malicious-diagnostic regression.
The blockers therefore remain at current HEAD.

## 7. Required fix order

Routed as `design/experiment-runs/SHADOW-OBSERVER-FIX2-PROMPT.md`:

1. Establish the session in the caller context that invokes `select_context`, or pass `session_id=` from
   the host call site and update the host ABC. Do not rely on disabling hook timeouts.
2. Make missing/explicit-`None` identity fail closed for named plugin observation; remove legacy fallback
   from that path; reset binding tokens; normalize session IDs.
3. Sanitize diagnostics with allowlisted reason/kind, full `sha256:` hex validation, bounded integer
   counts, and control-character rejection.
4. Add regressions using the installed default dispatcher, real ctxvm plan + eviction routing, stale and
   explicit-`None` cases, overlapping threads/tasks, foreign payloads, and malicious diagnostic fields.
5. Rerun focused/full Hermes suites, full CI, committed rehearsal, kit/hygiene/diff/compile/privacy.

## 8. Nice-to-haves

- Remove registry entries on session end/unload to avoid retaining callbacks/tracers.
- Avoid the broad `except TypeError` fallback in `set_observer`; an internal `TypeError` could silently
  reinstall the legacy global observer.
- Update stale `_observer_ref` commentary.

## 9. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` remains right-censored. Candidate pins remain offline-only. No sync, restart, or
new live batch is authorized by this review.

## 10. Applied

This report, one four-pipe `reports/LOG02.md` row, one `reports/RR-DAY-20261129.md` section, the focused
fix prompt, and a separate PROJECT-STATE delta. No production or test code changed in the review lane.
No push.
