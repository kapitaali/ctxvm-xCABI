# RR-SHADOW-OBSERVER-FIX3-REVIEW-20261129 — original blockers closed; two validation blockers remain

Review lane. Date: 2026-11-29. Subjects: ctxvm `99f036c` (production `9b2832f`, plugin 0.13.40) and
Hermes host `fec00a87f73e5603a62b9cfa659c5ef45191b683`. No live model call, session creation,
profile/gateway/config change, installed-copy sync, restart, pin activation, publish, or push.

## 1. Verdict

**NOT ACCEPTED for installed-copy synchronization or a new live batch.** The three prior fix2 blockers are
closed, but two schema-fidelity/fail-closed validation blockers remain:

1. `_safe_int()` applies a diagnostic cap to real evidence fields and rejects schema-valid large token
   counts.
2. `selectionMode` uses truthiness defaulting, silently converting missing or malformed values to `fresh`.

The accepted Step 1 capture contracts remain unchanged.

## 2. Prior blockers closed

Independent clean-snapshot verification confirms:

- real ctxvm plan and eviction delivery pass the resolved `session_id`;
- the integrated default-timeout-30 host → real plugin registration → real paged selection test passes with
  strict plugin callbacks and populated `plan_by_session`/`call_sizes_by_session`;
- numeric/page/boolean/policy canaries cannot reach `_swallowed.log`; only bounded allowlisted diagnostics
  are rendered;
- `_observer_ref` is removed; weakrefs die after clear; session end/unload cleanup runs when flush raises;
- explicit `None`, missing/stale/foreign identities, older engines, internal `TypeError` no-retry, and
  request neutrality remain green.

## 3. Verification

- Plugin focused suite: **105 passed**.
- Full Hermes suite: **274 passed, 7 skipped, 15 subtests** (optional-dependency skips in this environment).
- Host boundary + select-context suites: **13 passed**.
- Dedicated blocker probes: **5 passed**.
- Full clean-tree CI: **ALL GATES GREEN**.
- Committed rehearsal: **4/4 green**.
- Plugin constant and manifest both report **0.13.40**.
- Diff, AST-duplicate, CJK, and production home-path/secret sweeps pass.

These passing suites do not cover the two validation edges below.

## 4. Blocker A — diagnostic cap rejects schema-valid evidence

`_DIAG_COUNT_LIMIT = 1_000_000` is diagnostic vocabulary, but `_safe_int()` reuses it as the default
maximum (`packages/hermes/live/__init__.py:1297-1301`). That cap is applied to actual evidence fields:

- page tokens: `:1400-1402`;
- budget/resident/floor/dropped tokens: `:1411-1419`.

This conflicts with:

- `ctxvm-shadow-selection/v1`, which accepts non-negative integers and only requires budget > 0
  (`packages/hermes/live/shadow_schema.py:28-31,68-77`);
- accepted Step 1 typing: token/count/byte values are `0..2^63-1`, booleans invalid, budget > 0
  (`design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md:506`);
- the canonical envelope requirement to preserve the existing inner shadow record.

No-model probe:

```text
LARGE_SCHEMA_VALID_RECORD_WRITTEN=False
shadow_record_invalid reason=invalid_budget_tokens
STORED_SCHEMA_ACCEPTS_LARGE_VALUE=True
```

The tested values were `budgetTokens=1,048,576`, `residentTokens=1,100,000`, and
`floorTokens=1,000,000`. The stored schema accepts them; the writer rejects them, increments failure
counters, and drops valid evidence. Large page/resident/floor/dropped values are affected.

Required fix: separate diagnostic bounds from evidence bounds. Use the Step 1 evidence maximum
`2^63-1`, retain `_DIAG_COUNT_LIMIT` only for diagnostic rendering, and let `shadow_schema` enforce
cross-field constraints. Add boundary tests for `1,000,000`, `1,048,576`, `2^63-1`, `2^63`, booleans, and
numeric strings.

## 5. Blocker B — `selectionMode` truthiness fallback is not fail-closed

`packages/hermes/live/__init__.py:1423-1425` performs:

```python
mode = payload.get("selectionMode") or "fresh"
```

Missing, `None`, `""`, `0`, `False`, `[]`, and `{}` are silently converted to the policy fact `fresh`.
No-model probes confirmed empty and missing values both write a record with `policy.mode=fresh`.

This conflicts with:

- fix3's requirement to validate policy strings and add canaries;
- the exact `fresh|stable` enum in `shadow_schema.py:66-67` and the accepted Step 1 public/private policy
  schema;
- effective-config semantics, where a mismatch rejects rather than guesses.

Supported engine payloads always emit an explicit mode: real plans use `self._selection_mode`, and
control-shadow emits `fresh`. There is no legitimate missing-mode payload in the supported path.

Required fix: require an explicit string enum before record construction. If legacy compatibility is
needed, implement an explicit versioned adapter with a documented default, not truthiness fallback inside
the strict writer. Add cases for missing, `None`, empty string, other falsy non-strings, canary/newline
strings, and both valid modes.

## 6. Required fix order

Routed as `design/experiment-runs/SHADOW-OBSERVER-FIX4-PROMPT.md`:

1. separate diagnostic and evidence integer bounds; add schema-boundary tests;
2. require explicit `selectionMode`; add falsy/malformed/valid enum tests;
3. rerun focused/full Hermes suites, host boundary/relevant host suites, dedicated blocker probes, full CI,
   committed rehearsal, kit, hygiene, diff, compile, and privacy sweeps.

No sync, restart, or new live batch until independent re-acceptance.

## 7. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` remains right-censored. Candidate pins remain offline-only.

## 8. Applied

This review, one four-pipe `reports/LOG02.md` row, one `reports/RR-DAY-20261129.md` section, a focused fix4
prompt, and a separate PROJECT-STATE delta. No production or test code changed in the review lane. No push.
