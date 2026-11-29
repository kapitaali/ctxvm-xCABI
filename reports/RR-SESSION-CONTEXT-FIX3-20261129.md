# RR-SESSION-CONTEXT-FIX3-20261129 — A, B, E and F residuals closed

Implementation lane. Date: 2026-11-29. Authority: `reports/RR-SESSION-CONTEXT-FIX2-REVIEW-20261129.md`
and `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX3-PROMPT.md`. No sync, restart, live call, corpus
growth, publish, or push.

Host build **H4 = `72ce6543ec24637f37fc45d06994df8f898d0e81`** (was H3 `ec16cb60…`). Plugin **0.13.45**
(was 0.13.44), ctxvm commit `3eeb186` + this report.

## 1. Fresh host context validation (A)

`session_context_for_agent()` now validates the provider's fresh output before caching or forwarding:
`valid_session_context(context)`, a non-null normalized cache key, and exact embedded
`(profile_id, session_id) == cache_key`. A malformed mapping, a canonical foreign context, and a
boolean generation all yield no context and leave both cache attributes unset. Regressions cover the
three fake-provider cases; the foreign-cache assertion now uses `host_profile_id()` instead of a
sandbox-dependent literal.

## 2. Total plugin validation (B)

- `_validate_json_value` UTF-8-validates mapping **keys** as well as values; lone-surrogate keys are
  rejected at the raw boundary, top-level and nested.
- The B.5 parser uses `fullmatch` for `resolver_version`, `host_build`, and `plugin_version`; trailing
  LF is rejected in all three.
- `profile_id` must equal `normalize_context_id(profile_id)`: an NFD id is rejected, never retained or
  repaired.

## 3. Contextual ids and profile-safe cleanup (E)

- `current_session_context`, `validate_session_context`, and profile-qualified
  `clear_session_context` use normalized-id (NFC) semantics. An NFD input registers, looks up,
  validates, and clears through its NFC form. The looser legacy grammar remains only for no-context
  observer routing.
- Unqualified `clear_session_context`/`clear_observer` clear only an **unambiguous single partition**.
  With two profiles under one raw session id they clear nothing (fail closed) instead of erasing both;
  legacy id-keyed entries are still removed.
- The interrupted CLI `on_session_end` payload now carries the same immutable context, and the plugin
  validates it before keyed cleanup.

Regressions: NFD register/lookup/validate/clear; two profiles under one raw id, context-free end
leaves both contexts and both observer sets; keyed clear removes exactly one profile.

## 4. Host B.5 input validation (F)

- `build_effective_config_values` requires `normalize_generation_id(profile_id) == profile_id`; empty,
  whitespace, `.`/`..`, path, NFD, overlong, non-string values reject the whole value set.
- `session_context_for_agent` distinguishes absent/`None` from a malformed fallback chain: a non-list,
  a non-dict entry, or an entry without string `provider`/`model` yields no context. No entry is
  filtered; a valid chain is hashed as sorted unique ids.

## 5. Probe (clean archive of H4, committed generator + vector)

`reports/RR-SESSION-CONTEXT-PROBE-20261129.json`:

| field | value |
|---|---|
| `probe_id` | `sha256:b3f145596ac6226c2b61305ce1d98933cc10394095d7bbda18926b4a2a197dc9` |
| `host_build` | `git:72ce6543ec24637f37fc45d06994df8f898d0e81` |
| `capability_hash` | `sha256:a8ee09df1bc119a3307077f8b24be2335a411cf3fec6320e36d76d5cf9ac41f6` |
| `result` | `pass` |

Two runs with different `tested_at` reproduced the same `probe_id` from `git archive H4` and the
118-byte no-LF vector.

## 6. Verification

| check | result |
|---|---|
| plugin `test_session_context.py` | 54 passed |
| plugin focused shadow/engine | 110 passed |
| `pytest packages/hermes -q` | 340 passed, 15 subtests |
| host `test_session_context.py` | 35 passed |
| host boundary + select-context + session-context | 48 passed |
| ruff on every touched host file | All checks passed |
| `run-ci.sh` / rehearsal / handoff / hygiene / diff | ALL GATES GREEN / 4-4 OK / pass / OK / clean |
| compile, CJK, home-path | clean |

## 7. Boundaries

Step 1 only. No causal, safety, cost-saving, paging-quality, model-quality, determinism (beyond
fixed-input probe identity), availability or redaction claim. `never_observed` stays right-censored.
Installed copy remains 0.13.37; independent re-review is the next gate.
