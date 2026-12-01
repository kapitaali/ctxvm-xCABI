# RR-4C-ERRATUM-LIVE-ROUTING-20261201 — 4c follow-up decisions

## Decision 1 — publish/cite addenda erratum: YES

Published `design/CTXVM-CAPTURE-ADDENDA-ERRATUM-20261201.md`, status **ROUTED NORMATIVE ERRATUM**
(owner decision 2026-12-01). It controls over addenda §B.5 and:

- amends B.5 with the 19-field `ctxvm-effective-config/v2` array
  (`host_capability_snapshot_schema`, `snapshot_digest`, `source` after `host_capability_schema`);
- fixes the nine-field `ctxvm-host-capability-snapshot/v1` object and private member placement
  (`host-capability-snapshot.json`);
- requires v2 + `source=snapshot` + matching digest/facts for experiment admission; v1 remains valid
  for diagnostic bundles.

Cited from `design/CTXVM-HOST-CAPABILITY-SNAPSHOT-20261201.md` and
`reports/RR-HOST-CAPABILITY-SNAPSHOT-20261201.md`.

## Decision 2 — live use now: NO

Default applied: **no live use is authorized**. Tree plugin is 0.13.53; installed copy remains
0.13.37 and is not synced. No gateway restart, live model call, profile/config change, corpus growth,
publication, or push is authorized.

Any future live use requires a separate owner authorization naming: installed plugin version, sync
and restart steps, host build/rules (H6 remains current), capability snapshot source/digest, and
confirmation telemetry/capture boundaries are unchanged.

This decision step changed docs only; no live action or sync occurred.
