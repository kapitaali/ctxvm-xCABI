# RR-SESSION-CONTEXT-FIX-20261129 — six Step 1 blocker areas closed

Implementation lane. Date: 2026-11-29. Authority: `reports/RR-SESSION-CONTEXT-IMPLEMENTATION-REVIEW-20261129.md`
and `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX-PROMPT.md`. No sync, restart, live call, corpus
growth, publish, or push.

Host build **H2 = `0aa3c6260a38626ab47f1b3fa4e00b93cd7b5ae5`** (was `1006cfb3…`). Plugin **0.13.43**
(was 0.13.42), ctxvm commits `6010f0f` + this report.

## 1. Host lifecycle caches (blocker A)

- `conversation_loop.reset_session_context(agent)` clears the agent cache and the provider runtime entry in
  `finally`, even when a provider `clear()` raises.
- The cache is keyed by normalized `(profile_id, session_id)`; a changed identity invalidates before reuse.
- Wired at the real lifecycle seams: session start (`agent_init` before the engine's `on_session_start`),
  compression-child adoption and compression completion (`conversation_compression`), the `/new` boundary
  (`cli_session_mixin`, in `finally` after `on_session_end`), and interrupted shutdown (`cli_shutdown`).
- Regressions: cache reset → generation increments; session-id change → new session's generation 1; provider
  `clear`/`clear_all`; reset while `clear()` raises still removes every cache attribute.

## 2. Canonical contract (blocker B)

- `_validate_json_value()` recurses: no floats at any depth, string keys at every mapping level.
- `load_json_strict()` rejects duplicate keys at the raw parse boundary via `object_pairs_hook`; all three
  parsers accept strict JSON strings.
- `valid_timestamp()` parses the calendar date and clock time (`datetime.strptime`), not just the shape.
- Vectors: `{"a":[1.5]}`, `{"a":[{1:"x"}]}`, duplicate keys, `2026-99-99T99:99:99.999Z`, `2026-02-30…`,
  `24:00`, `12:60`, and a missing millisecond all rejected.

## 3. Probe integrity (blocker C)

- `parse_capability_probe(value, capability_object)` now requires the trusted `ctxvm-host-capabilities/v1`
  object, recomputes `capability_hash` over `capability_core`, and requires `host_build`/`contract_version`
  agreement. A forged hash with a recomputed `probe_id` fails; omitting the trusted object fails closed.
- Regression builds exactly that forgery and asserts rejection against the true capability object.

## 4. Generation storage errors (blocker D)

- The SQLite adapter maps every non-contract failure (persistence errors, `sqlite3.Error`, `OSError`) to
  `SessionGenerationStorageError`; corruption/conflict errors pass through unchanged. No mint, no reset.
- Fault injection: `get_meta` raising `OperationalError` → `SessionGenerationStorageError`; `_execute_write`
  raising → `SessionGenerationStorageError` and no `state_meta` row; a `007` row still raises
  `SessionGenerationCorruptError` on read and increment.

## 5. Registry partition and CAS (blocker E)

- `_SESSION_CONTEXTS` is keyed by `session_key = digest({profile_id, session_id})`; a session-id index serves
  runtime cleanup. Registration/validate/clear run under one `threading.RLock`.
- Cross-profile same-id regression: both profiles register and stay independent; one-argument lookup is
  `None` when ambiguous.
- Forced concurrency: 200 iterations of a two-thread barrier; exactly one `registered`, the other
  `replaced` or `stale_session_context`, final generation 2.

## 6. Host capabilities and effective config (blocker F)

- `resolve_host_capabilities()` is called once at registration; the provider retains the immutable object
  (`provider.capabilities()`).
- `build_effective_config_values()` reads `hook_timeout_ms`/`hook_dispatch_mode` from that object (no
  literals) and hashes the live fallback chain's sorted unique provider/model ids (empty → null).
- Timeout comes from `_resolve_hook_callback_timeout()` with exact decimal conversion; dispatch is
  `bounded_worker` when the timeout is positive, `inline` otherwise.
- Regression: 45 s / `inline` / fallback lists produce the corresponding values and a different
  `effective_config_hash`.

## 7. Probe (clean archive of H2)

`reports/RR-SESSION-CONTEXT-PROBE-20261129.json`:

| field | value |
|---|---|
| `probe_id` | `sha256:de5af3d7ba9e0ab0956f7bb9338acde9c4798b307ac3c69c97d47f7038468df6` |
| `host_build` | `git:0aa3c6260a38626ab47f1b3fa4e00b93cd7b5ae5` |
| `capability_hash` | `sha256:578445a35fddc7ce351623586ef350450eb2d8777f86c9f9f6521078b092f938` |
| `result` | `pass` |

## 8. Verification

| check | result |
|---|---|
| plugin `test_session_context.py` | 44 passed |
| plugin focused shadow/engine | 110 passed |
| `pytest packages/hermes -q` | 330 passed, 15 subtests |
| host `test_session_context.py` | 25 passed |
| host boundary + select-context + session-context | 38 passed |
| ruff on every touched host file | All checks passed |
| `run-ci.sh` / rehearsal / handoff / hygiene / diff | ALL GATES GREEN / 4-4 OK / pass / OK / clean |

## 9. Boundaries

Step 1 only. No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability or
redaction claim. `never_observed` stays right-censored. Installed copy remains 0.13.37; independent
re-review is the next gate.
