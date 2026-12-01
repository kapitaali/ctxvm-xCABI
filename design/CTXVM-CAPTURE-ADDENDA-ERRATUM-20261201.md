# CTXVM-CAPTURE-ADDENDA-ERRATUM-20261201 — B.5 v2 and host-capability snapshot placement

Status: **ROUTED NORMATIVE ERRATUM — owner decision 2026-12-01.** This erratum controls over
`design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §B.5 where they conflict.

Authority:
`design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §B.5/B.8;
`design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md`;
`design/CTXVM-HOST-CAPABILITY-SNAPSHOT-20261201.md`;
`reports/RR-HOST-CAPABILITY-SNAPSHOT-20261201.md`.

## 1. B.5 amendment

B.5's 16-field `effective-config.json` remains valid for diagnostic/non-experiment bundles only.
`ctxvm-effective-config/v2` adds three ordered fields after `host_capability_schema`:

1. `host_capability_snapshot_schema` = `ctxvm-host-capability-snapshot/v1`
2. `snapshot_digest` = `sha256:<64 hex>`
3. `source` = `snapshot|placeholder`

The remaining 16 fields keep their order; `ordered_values` is the 19 values in this order and
`effective_config_hash = digest(ordered_values)`.

## 2. Snapshot object and placement

`ctxvm-host-capability-snapshot/v1` has exactly nine fields: `schema`, `collected_at`, `host_build`,
`plugin_version`, `resolver_version`, `capability_schema`, `hook_timeout_ms`,
`hook_dispatch_mode`, `trace_dir_id`. `snapshot_digest` is the canonical digest over those nine
fields.

The validated snapshot is a private bundle member `host-capability-snapshot.json`. It is optional
for diagnostic bundles and required for experiment admission, where `source` must be `snapshot`,
the member must exist, its digest must equal `snapshot_digest`, and its fact fields must match the
effective-config values. Placeholder source is never admitted for an experiment.

## 3. Live-use decision

**No live use is authorized by this erratum.** The tree plugin is 0.13.53; the installed copy remains
0.13.37 and is not synced. No gateway restart, live model call, profile/config change, corpus growth,
publication, or push is authorized.

Any future live use requires a separate owner authorization that specifies, at minimum: installed
plugin version, sync and restart steps, host build/rules (H6 remains the current accepted host),
capability-snapshot source and digest, and confirmation that telemetry/capture boundaries are
unchanged. This erratum only fixes the contract text and placement.
