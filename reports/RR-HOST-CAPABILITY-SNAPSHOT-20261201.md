# RR-HOST-CAPABILITY-SNAPSHOT-20261201 — 4c closure

Lane: Hermes/live/tools. Plugin **0.13.53**. Host H6 unchanged. Installed copy 0.13.37. No live
model call, sync, restart, corpus growth, publication, or push.

## Routed decision

B.5 v2: add `host_capability_snapshot_schema`, `snapshot_digest`, and `source` as three ordered
fields (19 total), bump the effective-config contract version, and require v2 with
`source=snapshot` for experiment admission.

## Implementation

- `live/host_capability.py`: `ctxvm-host-capability-snapshot/v1` with exactly nine fields
  (`schema`, `collected_at`, `host_build`, `plugin_version`, `resolver_version`,
  `capability_schema`, `hook_timeout_ms`, `hook_dispatch_mode`, `trace_dir_id`), strict unknown-field
  rejection, normalized timestamp/version/build/trace-id validation, and canonical
  `snapshot_digest`.
- `live/session_context.py`: `ctxvm-effective-config/v2` with 19 ordered fields and
  `parse_effective_config_values_v2` / `effective_config_hash_v2`; v1 remains supported.
- `tools/collect-shadow.py`:
  - `--host-capability-snapshot <json>` strict-loads and validates the snapshot; malformed input
    fails preflight with `host_capability_schema`.
  - Without the flag, diagnostic runs use an explicit placeholder snapshot and `source=placeholder`.
  - Lease-bound attempts fail `host_capability_placeholder` unless `source=snapshot`.
  - Effective config is v2 with the snapshot digest/source; the validated snapshot is a private
    bundle member.
- `live/attempt_bundle.py`: accepts v1 or v2 effective config; validates the v2 snapshot schema,
  digest, and fact-field binding; experiment admission requires `source=snapshot` and the snapshot
  member (`host_capability_missing` / `host_capability_placeholder` / `host_capability_schema`).
- `design/CTXVM-HOST-CAPABILITY-SNAPSHOT-20261201.md`: exact object, digest, B.5 v2 array, binding,
  migration.

## Tests

- `test_host_capability.py`: 2 passed (snapshot exact shape/digest negatives; B.5 v2 parse/hash and
  unknown-field/source rejection).
- `test_collector_lifecycle.py`: 18 passed, including experiment placeholder rejection and missing
  snapshot member rejection.
- full Hermes: **442 passed, 15 subtests**.
- collector CLI: **62 passed, 107 subtests**.
- `git diff --check` clean.

## Boundaries

No B.5 v1 mutation; v1 remains valid for non-experiment/diagnostic bundles. No installed-copy,
host, spec/RFC, Rust, research, or corpus change. The design document records the contract extension;
the accepted-addenda erratum cites it at `design/CTXVM-CAPTURE-ADDENDA-ERRATUM-20261201.md`; live use remains unauthorized.
