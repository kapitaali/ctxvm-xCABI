# RR-SESSION-CONTEXT-IMPLEMENTATION-20261129 — Step 1 identity on the accepted contracts

Implementation lane. Date: 2026-11-29. Authority:
`design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md` (owner-routed, hash
`e37281c6…93a7`). No live model call, installed-copy sync, gateway restart, profile/config change,
corpus growth, publish, or push.

## 1. What landed

**Host lane — commit `H` = `1006cfb36088097042bb35d57e3b3b419b788f64`:**

- `persistence/housekeeping/session_generation.py` (new) — the protocol, errors, normalized-id
  helper, `session_key_for`, the literal `ctxvm.session-generation.v1.<hex>` key, and canonical
  generation parsing.
- `persistence/sqlite/housekeeping/session_generation.py` (new) — the `session_generation`
  capability on `state_meta`, one `BEGIN IMMEDIATE` transaction (insert-or-ignore mints 1; read,
  parse, conditional update; exactly one row).
- `persistence/sqlite/_backend.py` — capability attribute registered.
- `agent/context_engine.py` — ABC `session_context` parameter; `SessionContextProvider`;
  `ctxvm-host-capabilities/v1` resolver; B.5 effective-config assembly and hash; `host_build_id`,
  `host_profile_id`, `host_timestamp`.
- `agent/conversation_loop.py` — `session_context_for_agent()` (one frozen context per running
  session), signature-detected forwarding on the real selection call, and the context on the
  `on_session_start` hook payload.
- `agent/turn_context.py` / `agent/turn_api_request.py` — the same immutable context on
  `pre_llm_call` and `pre_api_request`.

**Plugin lane — 0.13.42:**

- `live/session_context.py` (new) — `ctxvm-session-context/v1`, `ctxvm-host-capabilities/v1`,
  B.1 canonical bytes/digests, normalization, `session_key`, `session_context_hash`,
  `validate_generation`, the 16-value effective config, and the capability probe builder/validator.
- `live/context_engine.py` — `_SESSION_CONTEXTS` registry; explicit `register_session_context()`
  CAS (absent / idempotent / higher-generation replace / stale / conflict / malformed);
  `validate_session_context()` used by `select_context` and `_emit_shadow_plan`; `_deliver` passes
  `session_context=` only to callbacks that declare it; `ctxvm_config_facts()`.
- `live/__init__.py` — registration at session start before observer registration, context on the
  control-shadow emission, cleanup in `finally` on session end and unload; version 0.13.42.

## 2. The three review clarifications, as implemented

- **`current()`**: read-only; `None` iff no row; `ValueError` for malformed ids before storage;
  `SessionGenerationStorageError` / `SessionGenerationCorruptError` /
  `SessionGenerationConflictError`; never mints or resets. `ensure()` on an absent runtime entry
  calls `increment()` unconditionally, even when a durable row exists (owner-routed §2.1).
- **Probe shape**: `capability_object` is a builder input, not an emitted field; `result` is exactly
  `pass|fail`; all eight checks are mandatory, sorted, exactly `{id,status}`; `probe_id` is stable
  across `tested_at`.
- **Seams**: the host builds/freeze at registration and never re-reads `state_meta` per turn; the
  plugin validates against its one runtime registration and never registers or mints in
  `select_context`/`_emit_shadow_plan`; session end/unload clears only the runtime entry.

## 3. Capability probe (clean archive of `H`)

`reports/RR-SESSION-CONTEXT-PROBE-20261129.json` was emitted from `git archive H`, not the dirty
checkout:

| field | value |
|---|---|
| `probe_id` | `sha256:b93aab41b33286c84b25ed8d42e7ce5f69fbe61e93c4a1e07799fc5d539bba77` |
| `host_build` | `git:1006cfb36088097042bb35d57e3b3b419b788f64` |
| `capability_hash` | `sha256:bd573abc392b4c03dc3cc6e74b7f3dd30b194e4c76108dca0e0a018a9ce632c7` |
| `result` | `pass` |
| `tested_at` | `2026-11-29T15:23:39.298Z` |

Capability matrix: `select_context_session_id=supported`, `observer_lifecycle=supported`,
`trace_dir_binding=unknown`, `structured_status=unknown`, `experiment_lease=unsupported`;
`hook_timeout_ms=30000`, `hook_dispatch_mode=bounded_worker`. A rerun minutes later reproduced the
same `probe_id` with a different `tested_at`.

## 4. Verification

| check | result |
|---|---|
| `pytest packages/hermes/test/test_session_context.py -q` | 38 passed |
| `pytest packages/hermes -q` | 324 passed, 15 subtests |
| host `test_session_context.py` | 18 passed |
| host boundary + select-context suites | 26 passed (31 with session context) |
| `bash tools/run-ci.sh` | ALL GATES GREEN |
| ruff on every touched host file | All checks passed |
| older host `fec00a87` call shape | `session_id` only, request unchanged |
| `tools/ci-rehearsal.py` | OK — 4 jobs green in a pristine clone |
| handoff / hygiene / diff --check | pass / OK / clean |

Older-host compatibility was exercised by loading `agent/conversation_loop.py` from a clean
`fec00a87f73e5603a62b9cfa659c5ef45191b683` archive: an engine without the new parameter receives
`select_context(..., session_id=)` and the request stays byte-identical.

## 5. Claim ceiling and next gate

Step 1 only: no PageKey, canonical store, AttemptBundle, receipt/admission persistence, verifier
CLI, or lease authority. No causal, safety, cost-saving, paging-quality, model-quality,
determinism, availability or redaction claim. `never_observed` stays right-censored. Candidate pins
stay offline-only. Installed copy remains 0.13.37; sync and restart remain owner acts.
`reports/RR-CAPTURE-STEP1-*` independent review is the next gate.
