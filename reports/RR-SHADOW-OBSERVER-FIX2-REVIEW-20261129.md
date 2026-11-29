# RR-SHADOW-OBSERVER-FIX2-REVIEW-20261129 — 0.13.39 not accepted; three blockers remain

Review lane. Date: 2026-11-29. Subjects: ctxvm `53a21c5` (production `d9c0abe`, tests/card
`f2bdee6`/`e543974`) and Hermes host `1bdf6ddcc88fa8bc19c1ffe3ae19bfb9775e335f`.
No live model call, session creation, profile/gateway/config change, installed-copy sync, restart, pin
activation, publish, or push.

## 1. Verdict

**NOT ACCEPTED for installed-copy synchronization or a new live batch.** Host forwarding is fixed, but
three plugin defects remain: real paged plan/eviction delivery omits the session id; payload conversion
errors can leak raw text into diagnostics; and observer cleanup retains callback/tracer references and can
be skipped by flush failure.

The accepted Step 1 capture contracts are unaffected.

## 2. What passed

- Host default timeout is 30 seconds and uses the copied-context worker path.
- The host forwards `agent.session_id` to engines declaring `session_id`; older engines are called without
  the kwarg; internal `TypeError` is not retried.
- Explicit `None`, missing ids, stale prior calls, unknown ids, and foreign identities fail closed.
- No ContextVar current-session state or implicit legacy fallback remains.
- Named observation leaves real paged selection output, page table, and pin order unchanged.
- Plugin constant and manifest both report 0.13.38→0.13.39 correctly.
- Clean plugin focused suite: **100 passed**.
- Clean full Hermes suite: **269 passed, 7 skipped, 15 subtests** (optional-dependency skips in this
  environment).
- Host boundary suite: **6/6 passed**, including real selection through the caller.
- Full clean-tree CI: **ALL GATES GREEN**; committed rehearsal: **4/4 green**.
- Diff, AST-duplicate, CJK, and production home-path/secret sweeps pass.

## 3. Blocker A — real plan and eviction callbacks receive `session_id=None`

The engine resolves the correct named callback, but both real delivery sites omit the third argument:

- plan: `packages/hermes/live/context_engine.py:733-768`;
- eviction: `packages/hermes/live/context_engine.py:848-863`.

`_deliver()` defaults `session_id` to `None` (`:323-335`). The plugin's strict callbacks reject that origin
(`packages/hermes/live/__init__.py:1739-1741`, `:1805-1808`).

No-model real paged-selection probe:

```text
selected_is_list=True
plans=[(None, True)]
evictions=[(None, 30036)]
```

The host boundary test uses one-argument `list.append` callbacks, which intentionally receive no session
id, so it does not expose the strict plugin-callback failure. Control-shadow delivery is correct because
it passes `session_id` explicitly at `context_engine.py:559`.

Required fix: pass the resolved session id at both real `_deliver` sites and add an integrated
default-dispatcher → plugin registration → real paged selection test using strict callbacks.

## 4. Blocker B — payload conversion errors leak raw text into `_swallowed.log`

The unresolved-page sanitizer is bounded, but other payload-derived conversions are not:

- page tokens: `packages/hermes/live/__init__.py:1362`;
- budget/resident/floor/dropped counts: `:1380-1383`;
- exception forwarding: `:1404-1409`;
- verbatim exception rendering: `_swallow()` at `:437-438`.

No-model malicious payload probe:

```text
shadow_record: ValueError: invalid literal for int() with base 10: 'BUDGETCANARY\nFORGED-LINE'
canary_present=True
```

The committed malicious-diagnostic test fails earlier in the sanitized unresolved-page branch, so it does
not cover numeric conversion errors.

Required fix: validate every payload-derived scalar before conversion and make `_swallow` emit only bounded,
single-line, content-free diagnostics. Add final-log canaries for all numeric fields, page tokens, booleans,
and policy strings.

## 5. Blocker C — cleanup retains callback/tracer references and can be skipped

`set_observer()` still stores the callback in `self._observer_ref[0]`
(`packages/hermes/live/context_engine.py:1005`), shared with per-agent clones at `:1372`.
`clear_observer()` and `clear_all_observers()` remove registry entries but do not clear that reference
(`:1008-1019`).

No-model probe:

```text
ref_after_set=True
ref_after_clear=True
ref_after_clear_all=True
```

The ended session's callback closure and `_vm` reference remain reachable. In addition, session end and
unload call `_flush_traces()` before observer cleanup
(`packages/hermes/live/__init__.py:1849-1858`, `:2502-2509`), so a flush exception prevents cleanup.

Required fix: remove the unused `_observer_ref` routing remnant or clear it correctly, and run observer
cleanup in `finally` on session end/unload. Add reference-lifetime and flush-exception regressions.

## 6. Nice-to-haves

- Reject positional-only `session_id` parameters in host capability detection.
- Make the host integration fixture portable instead of hardcoding `Path.home()/Documents/ctxvm`.
- Add a committed internal-`TypeError` regression even though current behavior is correct.

## 7. Required fix order

Routed as `design/experiment-runs/SHADOW-OBSERVER-FIX3-PROMPT.md`:

1. pass session id at real plan/eviction delivery and add the strict integrated host-boundary test;
2. validate all payload scalars and sanitize `_swallow` final output;
3. remove/clear retained observer references and make cleanup exception-safe;
4. rerun focused/full Hermes suites, host boundary/relevant host suites, full CI, committed rehearsal, kit,
   hygiene, diff, compile, and privacy sweeps.

No sync, restart, or new live batch until independent re-acceptance.

## 8. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` remains right-censored. Candidate pins remain offline-only.

## 9. Applied

This review, one four-pipe `reports/LOG02.md` row, one `reports/RR-DAY-20261129.md` section, a focused fix3
prompt, and a separate PROJECT-STATE delta. No production or test code changed in the review lane. No push.
