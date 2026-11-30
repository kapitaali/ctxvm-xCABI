# RR-SESSION-CONTEXT-FIX7-20261129 — stale review findings closed in accepted stack

Implementation lane. Date: 2026-11-30. Subject: plugin **0.13.49**, host **H6** unchanged.

Late-arriving results from the superseded H5 / 0.13.46 review sessions were checked against the accepted
stack. Most findings were already closed by H6 / 0.13.47, but two residual gaps remained and are fixed
here. No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push. Installed plugin remains **0.13.37**.

## 1. Residual gaps

1. `on_session_finalize` was registered at runtime but absent from `packages/hermes/live/plugin.yaml`
   `provides_hooks`, so host advertisement disagreed with behavior.
2. `_cleanup_session_partition()` returned early when no engine object was registered, and its
   validate-then-clear sequence was not atomic against a newer generation registering between the two
   operations.

## 2. Fixes

- `live/plugin.yaml`: declares `on_session_finalize`; version bumped to `0.13.49`.
- `live/__init__.py`: plugin version `0.13.49`; `_cleanup_session_partition()` now delegates to a single
  atomic module helper and no longer requires an engine object.
- `live/context_engine.py`: version `0.13.49`; new
  `clear_validated_session_partition(session_id, context)` validates the exact core/generation and, under
  one lock, removes the context, its PageKey map, and its keyed observer. A stale payload cannot remove a
  newer generation. `CtxvmFaultPinEngine.on_session_end()` uses the same helper.
- Committed regressions: manifest declares the hook; finalize clears a validated partition with
  `engine_obj=None`; a generation-1 cleanup cannot remove a registered generation-2 entry.

## 3. Verification

With `CTXVM_*` cleared:

| check | result |
|---|---|
| `test_session_context.py` | 62 passed |
| `test_plugin.py` | 89 passed |
| full `pytest packages/hermes` with built Rust binaries | 361 passed, 15 subtests |
| `git diff --check`, compile, CJK, secret, home-path sweeps | clean |

Full CI and committed rehearsal were run on the resulting tree. H6 probe identity is unaffected because
the capability object has no plugin-version field.

## 4. Historical findings already closed

The stale H5/0.13.46 findings about uncommitted test evidence, unqualified runtime forget, unsynchronized
registry, provider-clear retention, finalize retention, stale exact forwarding, `/new`, interrupted
shutdown, compression rotation, gateway unload, NFD live binding, omitted-profile sentinel, and stale
pre-turn observer overwrite were closed by the accepted H6 / 0.13.47 fix5 stack (`RR-SESSION-CONTEXT-FIX5-ACCEPTED`).
They are not reopened by the late results.

## 5. Claim ceiling

Implementation fix only. No causal, safety, cost, paging-quality, model-quality, determinism,
availability, or redaction claim. Independent re-review is the next gate. No sync, restart, live batch,
corpus growth, or push.
