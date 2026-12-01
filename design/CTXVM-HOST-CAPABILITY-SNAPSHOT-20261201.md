# Host capability snapshot schema and placeholder guard

Status: **IMPLEMENTED DESIGN — routed 2026-12-01** (review 4c). Normative contract text is in
`design/CTXVM-CAPTURE-ADDENDA-ERRATUM-20261201.md`; that erratum controls over addenda B.5. No live
use is authorized.

## Object

`ctxvm-host-capability-snapshot/v1` has exactly:

| field | rule |
|---|---|
| `schema` | `ctxvm-host-capability-snapshot/v1` |
| `source` | `snapshot` or `placeholder` |
| `collected_at` | real UTC timestamp, same grammar as Step 1 timestamps |
| `host_build` | `git:<40 lowercase hex>` |
| `plugin_version` | semantic version |
| `resolver_version` | semantic version |
| `capability_schema` | `ctxvm-host-capabilities/v1` |
| `hook_timeout_ms` | integer 0..2^31-1 |
| `hook_dispatch_mode` | `inline` or `bounded_worker` |
| `trace_dir_id` | `sha256:<64 hex>` |
| `snapshot_digest` | `digest` over the nine fields above, excluding `snapshot_digest` |

Canonical bytes are the same RFC-0 canonical JSON used by SessionContext, with one trailing LF in
files. `snapshot_digest` is contract lowercase-hex with the `sha256:` prefix.

## B.5 v2 effective-config array

`ctxvm-effective-config/v2` has 19 ordered fields; the three additions sit after
`host_capability_schema`:

1. `host_capability_snapshot_schema` = `ctxvm-host-capability-snapshot/v1`
2. `snapshot_digest` = `sha256:<64 hex>`
3. `source` = `snapshot|placeholder`

The remaining 16 fields keep their v1 order. `ordered_values` is the 19 values in this order and
`effective_config_hash = digest(ordered_values)`. v1 remains valid for non-experiment/diagnostic
bundles; experiment admission requires v2 with `source=snapshot` and a matching snapshot member.

## Binding and verification

- Preflight validates the snapshot, recomputes `snapshot_digest`, and binds it into the B.5 v2
  array. The validated snapshot is a private bundle member
  (`host-capability-snapshot.json`) and must match the array digest and fact fields.
- Experiment/lease-bound admission requires `source == snapshot` and a valid digest. Missing or
  placeholder capability fails with `host_capability_missing` or `host_capability_placeholder`.
- Diagnostic/non-experiment runs may use `source == placeholder`; the report and effective-config
  material must say `source=placeholder`. A placeholder is never silently promoted.
- The verifier rejects placeholder source for experiment admission and validates the digest against
  the snapshot bytes.

## Migration

1. `--host-capability-snapshot <json>` is implemented; the file is strict-parsed and validated
   before use. Absent input uses the explicit placeholder source for diagnostic runs only.
2. Placeholder remains the default only for diagnostic runs; experiment runs fail closed while the
   placeholder is in force (implemented now).
3. The v2 array is defined above; verifier vectors and the accepted-addenda erratum record it.
   Bundle member layout and admission logic stay unchanged.
