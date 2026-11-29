# RR-SESSION-CONTEXT-CARD-ROUTED-20261129 — owner routing incorporated

Review lane. Date: 2026-11-29. Subject: owner-routed amendment of
`design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md`. No implementation, live model call,
installed-copy sync, gateway restart, profile/config change, corpus growth, publish, or push.

## 1. Routing decision

Owner routing confirmed two mandatory registration semantics:

1. `SessionContextProvider.ensure()` reuses a frozen context only while its runtime entry exists. An absent
   runtime entry calls `increment()` unconditionally, including after restart. `current()` remains read-only
   and never decides reuse.
2. The plugin exposes `register_session_context(context)` at session start/resume before observer
   registration. `select_context()` and `_emit_shadow_plan()` validate only; they never register or mint.

The plugin CAS accepts absent entries, treats identical cores as idempotent, replaces a matching identity
with a higher generation, rejects lower generations as stale, and fails closed on same-generation core
conflicts or foreign identities.

## 2. Clarifications incorporated

- `current()` returns `None` only for a missing high-water row; storage/corruption/conflict errors are
  fail-closed and non-minting.
- The capability object is a builder input, not an emitted probe field; probe `result` is exactly
  `pass|fail`, with all eight checks mandatory and request digests required to match.
- Host forwarding reads the frozen runtime entry without per-turn durable reads. Cross-process staleness
  remains deferred to the owner/quiescence card.
- Clean post-change host `H` and legacy `fec00a87` remain separate test pins.

## 3. Updated artifact

- Card SHA-256: `e37281c67f8f5e1e2634a858393b55b18284d1e99ec2737fc3d9acd383fe93a7`
- Status: **OWNER-ROUTED IMPLEMENTATION CARD — implementation authorized; independent acceptance
  required.**
- CJK, home-path, secret, and diff checks are clean.

The earlier accepted review remains valid; this amendment makes the routing semantics explicit and
supersedes any conflicting pre-routing prose.

## 4. Next gate

Implementation against a clean post-change host build `H`, preserving accepted 0.13.41 behavior, followed
by independent review of exact diffs, capability-probe receipts, context hash vectors, and full gate
evidence. Installed copy remains 0.13.37; sync/restart are separate owner acts. No new batch or corpus
growth is authorized.

## 5. Applied

This routing record, the amended card, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No implementation code changed.
No push.
