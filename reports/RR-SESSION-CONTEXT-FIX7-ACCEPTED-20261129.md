# RR-SESSION-CONTEXT-FIX7-ACCEPTED-20261129 — residual cleanup gaps closed

Independent acceptance lane. Date: 2026-11-30. Subject: ctxvm plugin **0.13.49** (`21b8cf6`), with
accepted host **H6** unchanged.

Authority: the owner-routed SessionContext card, Step 1 contracts/addenda, and
`experiments/REVIEWER-ASSURANCE-PLAN-20261129.md`.

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push. Installed plugin remains **0.13.37**.

## 1. Verdict

**ACCEPTED.** Late results from superseded H5 / 0.13.46 review sessions were checked against the accepted
stack. Most findings were already closed by H6 / 0.13.47. Two residual gaps were found, fixed, and
independently re-reviewed:

1. `on_session_finalize` was registered at runtime but not declared in `plugin.yaml`.
2. validated cleanup was not atomic and returned early when no engine object was registered.

## 2. Closures

- `packages/hermes/live/plugin.yaml` declares `on_session_finalize`; version is `0.13.49`.
- `clear_validated_session_partition()` validates the exact registered core/generation and, under one
  lock, removes the context, PageKey map, and keyed observer. Stale generation-1 cleanup cannot remove a
  generation-2 entry.
- `_cleanup_session_partition()` uses that helper and no longer requires `engine_obj`.
- `CtxvmFaultPinEngine.on_session_end()` uses the same helper.
- Regressions pin the manifest declaration, engine-free finalization cleanup, and stale-generation
  rejection.

No earlier H5 finding is reopened: the uncommitted-test, runtime-registry, provider-clear, finalize,
forwarding, `/new`, interrupted, compression, gateway-unload, NFD, omitted-profile, and stale-pre-turn
issues were closed by the accepted H6 / 0.13.47 fix5 receipt.

## 3. Verification

| check | result |
|---|---|
| `test_session_context.py` | 62 passed |
| `test_plugin.py` | 89 passed |
| full plugin with built Rust binaries | 361 passed, 15 subtests |
| `run-ci.sh` | ALL GATES GREEN |
| committed rehearsal | 4/4 |
| handoff / hygiene / diff / static sweeps | clean |

H6 probe identity is unaffected because the capability object has no plugin-version field.

## 4. Scope and claim ceiling

Implementation-only acceptance. No PageKey, store, bundle, verifier, or lease authority changes in this
lane. No causal, safety, cost, paging-quality, model-quality, determinism, availability, or redaction
claim. No sync, restart, live batch, corpus growth, publication, or push.

This acceptance adds one report, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta.
