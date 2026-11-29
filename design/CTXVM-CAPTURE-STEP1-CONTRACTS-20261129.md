# CTXVM-CAPTURE-STEP1-CONTRACTS-20261129 — clarification of the adopted capture architecture

Status: **PROPOSED CONTRACT SPECIFICATION — not implementation authorization.**
Date: 2026-11-29. Authority: `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` and
`reports/RR-CAPTURE-ARCHITECTURE-REVIEW-20261129.md`. The 0.13.39 fix2 stack remains separately pending
independent review. No sync, restart, live call, corpus growth, or push is authorized.

## 1. Canonical serialization

All new contract documents use:

- UTF-8;
- JSON object with lexicographically sorted keys;
- separators `,` and `:` with no insignificant whitespace;
- one trailing LF;
- SHA-256 lowercase hex for digests;
- timestamps as RFC 3339 UTC with millisecond precision.

JSONL uses the same canonical object encoding, one object per line. Equality is defined on parsed values,
not textual whitespace.

## 2. `ctxvm-session-context/v1`

```json
{
  "schema": "ctxvm-session-context/v1",
  "session_id": "local-…",
  "profile_id": "w8-shadow",
  "run_id": null,
  "generation": 1,
  "fencing_token": null,
  "effective_config_hash": "sha256:<64 hex>"
}
```

### 2.1 Normalization

`session_id`, `profile_id`, and non-null `run_id`:

- are Unicode NFC strings of 1–256 UTF-8 bytes;
- contain no control characters, `/`, or `\\`;
- are not `.` or `..`;
- have no leading or trailing whitespace;
- compare exactly after normalization.

Paths, display names, and mutable config objects are never identity substitutes.

Two hashes are defined:

- `session_key = sha256(canonical_json({profile_id, session_id}))` — stable across generations and leases;
- `session_context_hash = sha256(canonical_json(SessionContext))` — binds the exact generation, lease,
  fencing token, and effective configuration.

`generation` is a positive integer. `fencing_token` is a positive integer or null. A null `run_id` requires
a null `fencing_token`; a non-null `run_id` requires a positive fencing token.

### 2.2 Generation lifecycle

- The host session registry mints `generation=1` for a new `(profile_id, session_id)`.
- Re-registration after end, unload, or process restart increments the previous generation.
- The current generation is persisted before observer registration.
- Every callback, record, and bundle carries the generation.
- A callback or writer whose generation differs from the current registry generation is rejected as
  `stale_generation`; it never falls back to another generation.

### 2.3 Experiment lease and fencing

`ctxvm-experiment-lease/v1` contains:

```json
{
  "schema": "ctxvm-experiment-lease/v1",
  "run_id": "sha256:<32 hex>",
  "profile_id": "w8-shadow",
  "owner_instance_id": "<opaque host instance>",
  "fencing_token": 1,
  "issued_at": "<RFC3339>",
  "expires_at": "<RFC3339>",
  "status": "active|released|expired|revoked"
}
```

- The host, not the collector, enforces the lease.
- Every write checks active status, exact `run_id`, `profile_id`, and current fencing token.
- Renewal or reissuance increments the fencing token.
- Expiry or revocation fences all older tokens immediately.
- Crash recovery permits a new lease only after expiry/revocation and with a higher token.
- Normal completion releases the lease; release does not delete evidence.
- The bundle includes a lease-proof snapshot with the token and host instance id.

### 2.4 Effective configuration hash

`effective_config_hash` is SHA-256 over a canonical JSON **array** of these 16 values, in this exact order:

1. session-context schema version;
2. host capability contract version;
3. resolver version;
4. pinned host build id;
5. plugin version;
6. profile id;
7. engine;
8. budget tokens;
9. selection mode;
10. shadow-selection flag;
11. stub mode;
12. canonical active trace directory;
13. hook callback timeout in milliseconds;
14. hook dispatch mode (`inline` or `bounded_worker`);
15. fallback-provider digest;
16. fallback-model digest.

Using an array avoids object-key reordering changing the hash. `effective-config.json` stores both the named
values and the ordered array. The hash is stamped into every attempt bundle. A mismatch is a rejected
attempt, not a warning.

## 3. `ctxvm-page-key/v1`

```json
{
  "schema": "ctxvm-page-key/v1",
  "logical_ref": "tool:example({\"key\":\"value\"})",
  "content_hash": "sha256:deadbeef"
}
```

### 3.1 Minting and carriage

- The host/tracer mints the key at successful page declaration from the exact logical ref and exact
  `content_hash`.
- The engine receives the key through the call-id → PageKey map supplied by the host.
- Classification, plan payloads, observers, writer, and join carry the same immutable key.
- Declaration failure produces a reason-coded receipt and no evidence write.
- No layer reconstructs the key from identity tokens, stems, mutable tracer indexes, or latest-by-ref state.

### 3.2 Canonical identity and derived ids

- PageKey equality is exact equality of `(logical_ref, content_hash)`.
- Wire `content_hash` remains `sha256:<8 lowercase hex>`.
- The historical shadow `page_id` remains `sha256:<64 hex>` derived from
  `logical_ref + "|" + content_hash` for compatibility.
- The canonical PageKey document, not the derived id, is authoritative.
- If two distinct PageKeys derive the same `page_id`, the writer rejects with `page_id_collision`; it never
  merges them.

### 3.3 Historical compatibility

- Historical traces with `page.declare` identity may be adapted offline by minting PageKey from those exact
  fields.
- Historical artifacts without enough identity remain valid for structural replay only and are excluded from
  PageKey-dependent metrics.
- Reverse reconstruction from tokens or tracer history is not a compatibility fallback.
- A PageKey from another session or generation is always foreign, even if its derived id matches.

## 4. `ctxvm-attempt-bundle/v1`

### 4.1 Required members

| member | schema | required | public export |
|---|---|---|---|
| `trace.jsonl` | xCABI v0.1 | yes | redacted projection only |
| `coverage.json` | existing coverage schema | yes | yes, after redaction review |
| `shadow-delta.jsonl` | `ctxvm-shadow-selection/v1` | yes | yes |
| `route-proof.json` | `ctxvm-route-proof/v1` | yes | yes |
| `effective-config.json` | `ctxvm-effective-config/v1` | yes | yes |
| `receipt.json` | `ctxvm-attempt-receipt/v1` | yes | yes |
| `manifest.json` | `ctxvm-attempt-bundle/v1` | yes | yes |
| `fixture-manifest.json` | `ctxvm-fixture-manifest/v1` | collector bundles | yes |
| `fixtures/**` | exact frozen bytes | collector bundles | no |
| `stdout.txt`, `stderr.txt` | private text | optional | no |

`route-proof.json` has required fields `schema`, `session_context_hash`, `requested_model`,
`requested_provider`, `observed_model`, `observed_provider`, `source`, `exact_match`, `fallback_active`,
`host_build`, `plugin_version`, and `lease_proof`. `lease_proof` is null for non-experiment sessions;
otherwise it contains `run_id`, `owner_instance_id`, `fencing_token`, `verified_at`, and `host_build`.
It contains no raw configuration or credentials.

`effective-config.json` has required fields `schema`, `session_context_hash`, `values` (the 16 named values
from §2.4), `ordered_values` (the 16-element array), and `effective_config_hash`.

`receipt.json` has required fields `schema`, `bundle_id`, `attempt`, `shape`, `outcome`, `started_at`,
`ended_at`, `rc`, `auth_model_failure`, `model_provider_failure`, `failed_gates`, `counts`, and `timings`.
`outcome` is one of `not_invoked`, `unbound`, `rejected`, `written`, `admitted`. It contains no raw refs,
bodies, arguments, prompts, answers, session ids, or paths.

`fixture-manifest.json` has required fields `schema`, `shape`, `prompt_sha256`, and `files`; each file entry
has `path`, `sha256`, and `bytes`. Raw fixture and prompt snapshots are required for collector bundles and
remain private.

### 4.2 Manifest and bundle digest

`manifest.json` contains:

- schema;
- `bundle_id`;
- creation timestamp;
- session-context hash;
- lease id or null;
- generation;
- ordered member entries with path, byte count, SHA-256, required flag, and visibility.

`bundle_id` is SHA-256 over the canonical manifest core with the `bundle_id` field omitted. The verifier
recomputes it. Member order is lexicographic by path.

### 4.3 Atomic freeze protocol

1. Create a private staging directory on the destination filesystem.
2. Write and `fsync` every required member.
3. Validate member schemas, session purity, route proof, config hash, and digests.
4. Write and `fsync` the manifest core and final manifest.
5. Atomically rename the staging directory to its final bundle path.
6. `fsync` the parent directory.
7. Only then mark the attempt `written` and advance counters.

A crash before rename leaves an incomplete staging directory that is never admitted. A crash after rename
but before counter update is recovered by scanning final manifests and reconciling idempotently.

### 4.4 Verifier contract

CLI:

```bash
python3 tools/verify-attempt-bundle.py BUNDLE_DIR [--json]
```

API:

```python
result = verify_bundle(path)
# result.status = pass|fail|incomplete
# result.checks, result.errors, result.warnings, result.bundle_id
```

Exit codes:

- `0`: pass and admissible;
- `1`: fail, with machine-readable errors;
- `2`: usage or I/O error;
- `3`: incomplete/crash-recovery required.

Mandatory checks: manifest schema/digest, required members, member digests, trace schema, Rust replay,
coverage consistency, shadow schema, session/generation purity, route exactness and fallback-disabled proof,
effective-config hash, lease proof, and receipt reconciliation.

Diagnostic checks: optional stdout/stderr presence and timing sanity. Diagnostics never convert a failed
mandatory check into admission.

## 5. Transactional writer contract

### 5.1 Rejection policy

Step 1 uses **whole-record rejection**. Any invalid page, identity, count, hash, or session binding rejects
the entire record with a reason-coded receipt. Per-page partial rejection requires a new schema version and
an explicit owner ruling; it is not permitted here.

### 5.2 Canonical session-partitioned store

```text
ctxvm-shadow/
  sessions/<session_hash>/<generation>/records/<record_id>.json
  selection.jsonl
```

- Per-record JSON files in the session partition are canonical evidence.
- Each record is written to a temporary file, `fsync`ed, validated, atomically renamed, and parent-`fsync`ed.
- `selection.jsonl` is a **non-authoritative compatibility mirror**. It is never the correctness boundary.
- Bundle `shadow-delta.jsonl` is built from canonical session records, not the global mirror.

### 5.3 Multi-process atomicity and idempotency

- A per-session/generation lock plus the host lease serializes canonical writers.
- `record_id = sha256(canonical_json({session_context_hash, call_index, selection_hash}))`.
- An identical duplicate is an idempotent no-op; a conflicting duplicate is rejected.
- A writer without the active lease/fencing token cannot produce an admissible record, even if it can write
  bytes to the filesystem; the verifier rejects unleased records.
- Process-global counters are diagnostic only and never gate an unrelated session.

### 5.4 Outcomes and counters

| outcome | record | counters |
|---|---|---|
| `not_invoked` | none | no attempt increment |
| `unbound` | none | unbound diagnostic only |
| `rejected` | none | rejection/failure increment |
| `written` | durable canonical record | selections/records increment after durable commit |
| `admitted` | frozen bundle passes verifier | attempt-admission increment only after verifier pass |

Record durability and attempt admission are separate: a durable record can exist while its bundle is
incomplete, but the attempt is not admitted until the bundle verifier passes.

`shadowSelections` means durable written records for compatibility. Add separate `shadowPlanAttempts`,
`shadowUnbound`, `shadowRejected`, and `attemptsAdmitted` fields; never equate attempted callbacks with
persisted rows or durable records with admitted attempts.

## 6. Host capability matrix and older-host behavior

`ctxvm-host-capabilities/v1` is resolved at session start and includes:

- `select_context.session_id`;
- hook timeout and dispatch mode;
- active trace-directory binding;
- observer lifecycle support;
- structured status support;
- experiment-lease enforcement;
- host build id and contract version.

CI contract tests pin a **clean worktree/archive** of Hermes host commit
`1bdf6ddcc88fa8bc19c1ffe3ae19bfb9775e335f`. The current host checkout is dirty and is not a valid pin.

| host condition | model request | named evidence |
|---|---|---|
| supports explicit `session_id` | normal | enabled |
| older host omits `session_id` | normal, fail-open | disabled with `unsupported_host`; no fallback |
| older engine rejects parameter | normal, fail-open | disabled with `unsupported_engine` |
| missing/malformed `SessionContext` | normal, fail-open | no delivery |
| structured status unavailable | normal | collector preflight fails |
| lease absent/expired/stale | normal | live-batch admission blocked |
| unknown capability | normal | fail closed for evidence |

Do not disable hook timeouts to make routing work. Do not infer missing capabilities from presentation text.

## 7. Acceptance gates for Step 1 cards

1. `SessionContext` and host forwarding contract accepted at the real timeout-30 boundary.
2. PageKey mint/carry/authorize contract accepted with historical compatibility vectors.
3. Transactional writer and sanitized diagnostics accepted with fault injection and final-log canaries.
4. AttemptBundle freeze and verifier accepted with crash/partial/mutation tests.
5. Session partitioning and host lease/fencing accepted under non-cooperating overlap.
6. Installed-host contract, property, concurrency, and evidence tests are part of the main gate.

Only after independent acceptance, installed hash verification, full CI/rehearsal, and one owner-authorized
bounded batch whose admitted attempts all pass the verifier may corpus volume increase.
