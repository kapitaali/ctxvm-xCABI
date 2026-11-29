MASTER PROMPT — Hermes plugin lane: make fix3 scalar validation schema-faithful

Authority: `reports/RR-SHADOW-OBSERVER-FIX3-REVIEW-20261129.md`. No live model call, installed-copy sync,
gateway restart, profile/config change, publish, or push.

1. **Evidence bounds:** do not reuse `_DIAG_COUNT_LIMIT` as the data maximum. Validate page tokens and
   budget/resident/floor/dropped values as non-boolean integers in `0..2^63-1`, with budget > 0, and let
   `shadow_schema` enforce cross-field constraints. Keep the 1,000,000 cap only for diagnostic rendering.
   Add tests for 1,000,000; 1,048,576; 2^63-1; 2^63; booleans; numeric strings; and a schema-valid large
   record that must be written.
2. **Selection mode:** remove `payload.get("selectionMode") or "fresh"`. Require an explicit string in
   `fresh|stable` before record construction. Add cases for missing, None, empty string, 0, False, [], {},
   canary/newline strings, and both valid modes. If legacy defaulting is required, use an explicit versioned
   adapter outside the strict writer.
3. Preserve the closed fix3 behavior: strict real delivery identity, content-free `_swallow`, observer
   weakref release, and flush-exception cleanup.
4. Rerun focused/full Hermes suites, host boundary/relevant host suites, dedicated blocker probes, full CI,
   committed rehearsal, kit, hygiene, diff, compile, CJK, secret, and home-path sweeps. Hand back exact
   counts and probe receipts.

0.13.40 remains unaccepted for sync or a new live batch until independent re-review passes.
