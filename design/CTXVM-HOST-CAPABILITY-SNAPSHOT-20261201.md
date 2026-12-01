# Host capability snapshot schema and placeholder guard

Status: **DESIGN — routed 2026-12-01** (review 4c). No bundle-semantic change is made by this
document; the placeholder guard is implemented separately.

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

## Binding and verification

- Preflight validates the snapshot, recomputes `snapshot_digest`, and binds it into the effective
  config. Until the B.5 array is extended (owner-routed contract change), the digest is carried as a
  separate private member and in the report, not the 16-value array.
- Experiment/lease-bound admission requires `source == snapshot` and a valid digest. Missing or
  placeholder capability fails with `host_capability_missing` or `host_capability_placeholder`.
- Diagnostic/non-experiment runs may use `source == placeholder`; the report and effective-config
  material must say `source=placeholder`. A placeholder is never silently promoted.
- The verifier rejects placeholder source for experiment admission and validates the digest against
  the snapshot bytes.

## Migration

1. Collector accepts an explicit `--host-capability-snapshot <json>` path; validates before use.
2. Placeholder remains the default only for diagnostic runs; experiment runs fail closed while the
   placeholder is in force (implemented now).
3. A later contract addendum extends the effective-config array with
   `host_capability_snapshot_schema`, `snapshot_digest`, and `source`, and updates verifier vectors.
   Bundle member layout and admission logic stay unchanged.
