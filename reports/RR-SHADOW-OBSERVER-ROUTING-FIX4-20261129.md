# RR-SHADOW-OBSERVER-ROUTING-FIX4-20261129 — evidence bounds split from diagnostic bounds

Implementation lane. Date: 2026-11-29. Authority: the fix4 work order.
No live model call, installed-copy sync, gateway restart, profile/config change, publish, or push.

## 1. Evidence bound ≠ diagnostic bound

`packages/hermes/live/__init__.py` now separates the two:

- `_EVIDENCE_INT_MAX = 2**63 - 1` is the default `maximum` for `_safe_int()`. Page `tokens` and
  `budgetTokens` / `residentTokens` / `floorTokens` / `droppedTokens` therefore accept the full wire
  range `0..2**63-1`.
- `_diag_count()` keeps `_DIAG_COUNT_LIMIT = 1_000_000`; it only renders log fields.
- The explicit `evictedTokens` cap (`maximum=10**9`) is unchanged.

`shadow_schema.py` is untouched and still enforces `budget_tokens > 0`, `floor_tokens <=
resident_tokens` and `dropped_tokens <= resident_tokens`.

## 2. No truthiness default for `selectionMode`

```python
mode = payload.get("selectionMode")
if not isinstance(mode, str) or mode not in ("fresh", "stable"):
    raise _PayloadFieldError("invalid_selection_mode")
```

A missing, `None`, empty, `0`, `False`, `[]` or `{}` mode now fails closed instead of becoming
`"fresh"`. Engine payloads already emit an explicit mode, so no adapter is needed.

## 3. Regressions (writer level)

`ShadowWriterBoundsTests`:

- accepts `0`, `1_000_000`, `1_048_576`, `2**63-1`; rejects `-1`, `2**63`, `True`, `False`,
  `"1048576"` and `None`;
- `_diag_count(1_048_576)` still renders `invalid_count` (and `1_000_000` renders `1000000`);
- a complete schema-valid record with `budget=resident=2**63-1`, `floor=dropped=2**63-2` and a page
  of `2**63-1` tokens is written and passes `validate_record()`;
- `selectionMode` missing / `None` / `""` / `0` / `False` / `[]` / `{}` / `"FRESH"` /
  `"fresh\nCANARY"`: no record, failure counter `+1`, one log line carrying only
  `shadow_record_invalid reason=invalid_selection_mode`, no canary text;
- `"fresh"` and `"stable"` both write a validated record;
- cross-field failures stay with the schema: `budget=0`, `floor>resident`, `dropped>resident` write
  no record, increment the counter, and log the `ShadowSchemaError` field message.

## 4. Verification

| check | result |
|---|---|
| `pytest test_shadow_mode.py -q` | 39 passed |
| `pytest test_context_engine.py -q` | 71 passed |
| combined focused invocation | 110 passed |
| `pytest packages/hermes -q` | 286 passed, 15 subtests |
| host boundary suite | 8 passed |
| `bash tools/run-ci.sh` | ALL GATES GREEN (ts 30+62+46+35, py 286+8+66, schema 682, hub) |
| `tools/ci-rehearsal.py` | OK — 4 jobs green in a pristine clone |
| hygiene / diff-check / compile / CJK / secret / home-path | clean |

Plugin commit: `e9dac67`, version **0.13.41**.

## 5. Boundaries and review asks

Installed copy remains 0.13.37; no sync, restart, or live batch. `shadow_schema.py`, the collector
gates, the no-perturbation tests and the privacy rules are untouched. Re-run the writer bounds suite,
the focused/full suites, CI and rehearsal before re-acceptance.

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability or redaction
claim. `never_observed` remains right-censored; candidate pins stay offline-only.
