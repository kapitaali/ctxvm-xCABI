# RR-SESSION-CONTEXT-FIX5-20261129 — clean pin and runtime-registry blockers closed

Implementation lane. Date: 2026-11-29. Authority: `reports/RR-SESSION-CONTEXT-FIX4-REVIEW-20261129.md`
and `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX5-PROMPT.md`. No sync, restart, live call,
corpus growth, publish, or push.

Host build **H6 = `58a570080a9d142739e2a6d63273e3e24bba0f2d`** (was H5 `eb0bcb32…`). Plugin **0.13.47**
(was 0.13.46), ctxvm commit `f0dec83` + this report.

## 1. Clean-pin evidence (blocker 1)

The three decisive host tests (exact end-context forwarding, zero-turn engine call, finalize
attachment) are committed in H6 together with the fix5 regressions. Clean H6 reports:

- `tests/agent/test_session_context.py`: **42 passed**
- session-context + boundary + select-context: **55 passed**

The H5 gap (35/48 from the clean pin) is closed; no test is required from WIP.

## 2. Runtime registry partition (blocker 2)

`forget_runtime_context(session_id, profile_id)` now requires both normalized ids and removes exactly
one entry; it never iterates or deletes a whole raw session id. `reset_session_context()` and
`end_session_context()` derive the profile from the cached/ending context (falling back to
`host_profile_id()`), and `finalize_session()` forgets the attached context's profile. A
two-profiles/same-id regression proves only the named profile is removed.

## 3. Runtime registry concurrency (blocker 3)

`_RUNTIME_CONTEXTS` is guarded by one `RLock` for remember, forget and read. A four-thread,
200-iteration forced-concurrency regression completes without errors and leaves no inconsistent
state.

## 4. Runtime cleanup consistency (blocker 4)

`SessionContextProvider.clear()` and `clear_all()` now remove the corresponding global runtime
entries. `finalize_session()` forgets the runtime context after plugin dispatch has attached it.
Regressions cover provider clear/clear_all and finalize retention.

## 5. Stale pre-turn fail-closed (blocker 5)

When `register_session_context()` rejects a pre-LLM payload (stale/foreign/conflict), the adapter
records the rejection and skips named observer installation for that turn: no rejected payload is
parsed into a `session_key`, and no callback is installed or replaced. A stale-generation pre-LLM
regression proves no observer exists, the registered generation remains, and a subsequent valid
context installs normally. Legacy no-context routing is unchanged.

## 6. Hardening (non-blocking from the review)

- Probe generator accepts a bare 40-hex `--host-build` and normalizes it to `git:<hex>`.
- B.5 rejects contradictory timeout/dispatch pairs (0 must be `inline`; positive must be
  `bounded_worker`) in both the plugin parser and the host builder.
- The committed tests/vector remain the probe's only inputs.

## 7. Probe (clean archive of H6)

`reports/RR-SESSION-CONTEXT-PROBE-20261129.json`, generated from `git archive H6` with the committed
generator and 118-byte no-LF vector:

| field | value |
|---|---|
| `probe_id` | `sha256:c66df6da93737f2bfa739aea05ff4b47c6ac68cfa31bc6cc640fae3afb3d7243` |
| `host_build` | `git:58a570080a9d142739e2a6d63273e3e24bba0f2d` |
| `capability_hash` | `sha256:f13f82b33b8693fecef858b74e9eb2b792580753a2ff4b3dab340e21002965d7` |
| `result` | `pass` |

Two runs with different `tested_at` reproduced the same `probe_id`.

## 8. Verification

| check | result |
|---|---|
| plugin `test_session_context.py` | 61 passed |
| plugin focused shadow/engine | 110 passed |
| `pytest packages/hermes -q` | 347 passed, 15 subtests |
| host `test_session_context.py` (clean H6) | 42 passed |
| host boundary + select-context + session-context | 55 passed |
| ruff on touched host files | All checks passed |
| `run-ci.sh` / rehearsal / handoff / hygiene / diff | ALL GATES GREEN / 4-4 OK / pass / OK / clean |
| compile, CJK, home-path | clean |

## 9. Boundaries

Step 1 only. No causal, safety, cost-saving, paging-quality, model-quality, broad determinism,
availability or redaction claim. `never_observed` stays right-censored. Installed copy remains
0.13.37; independent re-review is the next gate.
