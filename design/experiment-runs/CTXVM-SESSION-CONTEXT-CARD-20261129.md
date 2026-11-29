MASTER PROMPT — Hermes host/plugin lanes: implement `SessionContext` and host capability forwarding

Status: **OWNER-ROUTED IMPLEMENTATION CARD — implementation authorized; independent acceptance required.**
Date: 2026-11-29. Owner routing: 2026-11-29 — runtime-absent generation increment and explicit plugin
`register_session_context()` CAS are mandatory. Authority:

- `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md`
- `design/CTXVM-CAPTURE-ARCHITECTURE-ERRATUM-20261129.md`
- `design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md`
- `design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §§0.1, B.2, B.5, B.8
- `reports/RR-CAPTURE-STEP1-ADDENDA-ACCEPTED-20261129.md`

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth, publish, or
push. The accepted 0.13.41 observer-routing behavior must remain green.

## 0. Scope boundary

Write scopes:

- **Hermes host lane:** `agent/context_engine.py`, `agent/conversation_loop.py`, hook-payload assembly,
  `persistence/housekeeping/session_generation.py` (new),
  `persistence/sqlite/housekeeping/session_generation.py` (new), `persistence/sqlite/_backend.py`,
  `persistence/sqlite/_holder.py`, package registration/import files, and host tests for the pinned build.
- **Hermes plugin lane:** `packages/hermes/live/session_context.py` (new), `context_engine.py`,
  `live/__init__.py`, `live/plugin.yaml`, and plugin tests.
- **Do not touch:** `tools/collect-shadow.py`, `research/**`, `spec/rfc-0/**`, frozen fixtures, corpus,
  collector gates, or the accepted Step 1 design documents.

Implement the first Step 1 contract only:

1. immutable `ctxvm-session-context/v1`;
2. deterministic normalization, hashing, generation, and lease binding;
3. versioned `ctxvm-host-capabilities/v1` resolution;
4. explicit host → engine → plugin forwarding at real selection and control-shadow seams.

Do **not** implement PageKey carriage, canonical record store, AttemptBundle, receipt/admission persistence,
verifier CLI, or host-enforced experiment lease in this card. Those are later cards. This card may consume a
lease token supplied by a host provider, but it does not create the lease authority.

## 1. Current seam to preserve

- Hermes host `agent/context_engine.py` already accepts optional `session_id`.
- `agent/conversation_loop.py` forwards `agent.session_id` only when the engine signature supports it and
  never retries an internal `TypeError`.
- Plugin `context_engine.py` routes plan/eviction callbacks through `_OBSERVERS[session_id]`.
- Plugin `live/__init__.py` stamps policy and trace state by session id.

The new `session_context` path is additive. Existing `session_id` observer routing remains compatible and
unchanged in this card; later evidence cards may make `SessionContext` mandatory for named evidence.

## 2. `SessionContext` value and schema

Add a small dependency-light module, preferably `packages/hermes/live/session_context.py`, exposing:

```python
parse_session_context(value) -> SessionContext | None
canonical_session_context(context) -> dict
session_key(context) -> str
session_context_hash(context) -> str
normalize_context_id(value) -> str | None
validate_generation(context, current_generation) -> bool
```

`ctxvm-session-context/v1` has exactly:

- `schema`: const `ctxvm-session-context/v1`;
- `session_id`: normalized id;
- `profile_id`: normalized id;
- `run_id`: null or `sha256:<32 hex>`;
- `generation`: integer 1..2^63-1;
- `fencing_token`: null or integer 1..2^63-1;
- `effective_config_hash`: `sha256:<64 hex>`.

Rules:

- use the accepted canonical JSON byte form from addendum B.1;
- normalize ids to Unicode NFC and require 1–256 UTF-8 bytes after normalization;
- no `str()` coercion of arbitrary objects;
- reject control characters, path separators, leading/trailing whitespace, `.`/`..`, invalid UTF-8,
  surrogates, duplicate keys, booleans-as-integers, and out-of-range values;
- `run_id=null` requires `fencing_token=null`; non-null `run_id` requires a positive token;
- `session_key = digest({profile_id, session_id})`;
- `session_context_hash = digest(canonical_session_context(context))`;
- equality is exact on the canonical object; hash mismatch is invalid, never repaired.

### 2.1 Owner-routed registration semantics

- `SessionContextProvider.ensure(session_id)` returns the existing frozen runtime entry when present. If
  the runtime entry is absent, it calls `increment()` unconditionally, then builds, freezes, and stores the
  new context. `current()` remains read-only and is never used to decide reuse after restart.
- The host verifies the context's `session_id` and `profile_id` against the session being registered before
  forwarding it. A missing/malformed provider or entry forwards no context and disables Step 1 named
  evidence without changing the request.
- The plugin exposes an explicit `register_session_context(context)` seam called at session start/resume
  before observer registration. It performs the runtime compare-and-swap:
  - absent `session_key` entry: accept the validated context;
  - same `session_key` and identical canonical core: idempotent no-op;
  - same `session_key`, matching `session_id`/`profile_id`, and higher generation: replace the runtime entry;
  - lower generation: `stale_session_context`, fail closed;
  - same generation with a different core, or any foreign identity at validation/emission: fail closed.
- `select_context()` and `_emit_shadow_plan()` validate against the registered runtime entry; they never
  register or mint a context. Callback closures are not a context source.
- Session end/unload deletes the runtime entry in `finally` and never deletes the durable high-water key.
  Cross-process staleness remains deferred to the owner/quiescence card.

## 3. Generation and lifecycle

The host session registry owns generation through a new core-owned `SessionGenerationRepository`:

- `current(profile_id, session_id)` is strictly read-only and returns `None` iff no high-water row exists;
  otherwise it returns the parsed generation. Malformed ids raise `ValueError` before storage access.
  Storage errors raise `SessionGenerationStorageError`; malformed/out-of-range rows raise
  `SessionGenerationCorruptError`; neither error mints or resets a generation. A conditional-update
  `rowcount != 1` raises `SessionGenerationConflictError` with no retry loop.
- protocol: `persistence/housekeeping/session_generation.py` with `current(profile_id, session_id)` and
  `increment(profile_id, session_id)`;
- SQLite adapter: `persistence/sqlite/housekeeping/session_generation.py`, registered as the
  `session_generation` capability;
- storage: existing `state_meta` table, key `ctxvm.session-generation.v1.<session_key_hex>`, value a
  decimal generation string; no new table or schema migration;
- atomicity: one `BEGIN IMMEDIATE` transaction through `StoreHolder._execute_write`:
  1. `INSERT OR IGNORE INTO state_meta(key,value) VALUES (?, '1')`; if a row was inserted, return 1;
  2. otherwise `SELECT value FROM state_meta WHERE key=?` and require canonical ASCII decimal
     `^[1-9][0-9]*$`, at most 19 digits, and value <= `2^63-2`;
  3. compute `next=value+1` in Python and `UPDATE state_meta SET value=? WHERE key=? AND value=?`;
  4. require exactly one updated row and return `next`;
  the plugin never calls `StateMetaRepository.set` and the repository is not a generic plugin escape hatch;
- mint `generation=1` only when no high-water mark exists;
- `ensure()` reuses a frozen context only while its runtime entry exists; an absent runtime entry always
  calls `increment()`, including after process restart;
- persist the increment before observer registration; a crash after commit may leave a gap, never a reuse;
- re-registration after end, unload, or restart increments the durable high-water mark and replaces the
  runtime entry;
- reject stale callbacks/writes whose generation differs from the current registry generation;
- clear only the runtime callback/context entry on session end/unload, including flush-failure paths; never
  delete the `state_meta` high-water key;
- retain `owner_instance_id` in the runtime host registry for later quiescence/lease cards; it is not a
  `SessionContext` field.

Malformed/out-of-range stored values are permanent store errors, not reset to zero. The plugin stores the
validated context by `session_key` and generation. It must not keep a process-global “current session” or
infer generation from timestamps.

## 4. Host capability contract

Add `ctxvm-host-capabilities/v1` with exactly the accepted B.8 fields:

- `schema`, `host_build`, `contract_version`, `resolved_at`;
- `select_context_session_id`, `trace_dir_binding`, `observer_lifecycle`, `structured_status`,
  `experiment_lease`: `supported|unsupported|unknown`;
- `hook_timeout_ms`: integer 0..2^31-1;
- `hook_dispatch_mode`: `inline|bounded_worker`.

Requirements:

- resolve once at session start and retain the immutable result;
- `host_build` is `git:<40 hex>` for the **post-change host commit produced by this card**, built from a
  clean worktree/archive; it is never the legacy baseline hash;
- `contract_version` is semantic version, initially `1.0.0`;
- use the installed default timeout value, currently 30,000 ms and `bounded_worker`;
- do not mark structured status, trace binding, or lease enforcement `supported` unless executable probes
  prove them; otherwise use `unknown` and fail closed for Step 1 evidence;
- include capability schema/version in the effective-config hash.

Legacy compatibility baseline: `fec00a87f73e5603a62b9cfa659c5ef45191b683`. Post-change host build: the new
40-hex commit `H` created by this card's host diff. The implementation report and capability probe must
record `H`; forwarding/capability tests run against a clean `H` archive, while older-host compatibility
tests run against clean `fec00a87`. The current host checkout is dirty and is not a valid pin for either.

The handoff must include `ctxvm-host-capability-probe/v1` with exactly `schema`, `probe_id`, `host_build`,
`contract_version`, `tested_at`, `capability_hash`, `checks`, `request_before_sha256`,
`request_after_sha256`, and `result`. `capability_object` is a builder input, not an emitted field; it is
the validated `ctxvm-host-capabilities/v1` object. `capability_core` is that object without `resolved_at`;
`capability_hash=digest(capability_core)`. `tested_at` is a B.1 timestamp. Request digests are
`digest_bytes(exact_request_bytes)` and use `sha256:<64 hex>` grammar.
`checks` contains all eight ids below exactly once, sorted lexicographically by `id`; each entry has exactly
`id` and `status`, with status `pass` or `fail`. The ids are `select_context_session_id`,
`hook_timeout_dispatch`, `trace_dir_binding`, `observer_lifecycle`, `structured_status`,
`experiment_lease`, `older_engine_compatibility`, and `request_neutrality`. All eight checks are mandatory. `result` is exactly `pass|fail`; it is `pass` iff every
check passes and the request digests match. A probe that cannot execute is `fail` with the offending checks
marked `fail`. A declared `unsupported` or `unknown` capability passes only when
its corresponding fail-closed behavior is proven. `probe_core` is the object without `probe_id` and
`tested_at`; `probe_id=digest(probe_core)`, so reruns reproduce the same identity. The probe contains no raw
request or session content.

## 5. Effective configuration hash

Implement the exact 16-value ordered array from addendum B.5:

1. session-context schema;
2. host-capability schema;
3. resolver version;
4. host build;
5. plugin version;
6. profile id;
7. engine;
8. budget tokens;
9. selection mode;
10. shadow-selection flag;
11. stub mode;
12. trace-dir id;
13. hook timeout ms;
14. hook dispatch mode;
15. fallback-provider digest;
16. fallback-model digest.

`trace_dir_id = digest(canonical_absolute_trace_path)`; raw paths are not exported. Empty fallback lists map
to null. Timeout conversion uses exact decimal arithmetic. Store both named values and the ordered array in
the internal effective-config snapshot; hash the array with the accepted canonical JSON bytes.

## 6. Host forwarding

Extend the host `ContextEngine.select_context()` ABC with optional `session_context` while retaining
`session_id`.

At `agent/conversation_loop.py`:

- build/retrieve the immutable context for `agent.session_id` before selection;
- pass both `session_id` and `session_context` when the engine signature supports them;
- use signature detection, not broad `except TypeError`;
- older engines receive the legacy call unchanged;
- missing/malformed context never changes the model request; it disables Step 1 named evidence only.

For hook-based control-shadow emission, the host must attach the same immutable context to
`pre_llm_call`/`pre_api_request` payloads when supported. If the host cannot do that, mark the capability
`unsupported`; do not reconstruct context from ambient globals inside the plugin.

## 7. Plugin validation and routing

In `context_engine.py` and `live/__init__.py`:

- expose `register_session_context(context)` and call it at session start/resume before observer
  registration, using the §2.1 runtime CAS; `select_context()` and `_emit_shadow_plan()` never register;
- accept optional `session_context` on `select_context()` and `_emit_shadow_plan()`;
- validate schema, hashes, generation, and `session_id` match before use;
- reject missing, `None`, malformed, stale, or foreign context for Step 1 named state without affecting the
  request;
- pass the validated context to observer callbacks that accept `session_context=`;
- retain existing one-argument callbacks and `session_id` routing for compatibility;
- do not hard-code `session_match=true` or trust a context supplied only by a callback closure;
- stamp validated context into internal per-session state for later PageKey/writer cards, but do not persist
  new evidence formats yet.

## 8. Required no-model regressions

Add contract tests for:

1. exact field set, types, enums, canonical bytes, and digest preimages;
2. normalization: NFC canonicalization, 1–256 UTF-8-byte boundary, path/control/whitespace/Unicode/
   surrogate/duplicate-key rejection;
3. durable generation high-water mark: mint, atomic increment, restart, crash between persist/register,
   concurrent registration, runtime-absent `ensure()` increment despite an existing row, registration CAS
   (absent/equal/higher/lower/conflict/foreign), stale rejection, and runtime cleanup after flush failure;
4. lease binding: null/non-null consistency, fencing bounds, stale token rejection;
5. all 16 effective-config values, ordering, null fallback grammar, timeout conversion, and hash stability;
6. capability matrix: supported/unsupported/unknown and fail-closed evidence behavior;
7. post-change host `H` at default timeout 30 → real
   `select_context(session_id=, session_context=)` forwarding;
8. control-shadow explicit-context forwarding;
9. two threads/tasks synchronized by a barrier with distinct contexts and no cross-delivery;
10. session end/unload during late flush and session-id reuse with a new generation;
11. failure matrix: missing, `None`, malformed, stale, foreign, and concurrent context inputs;
12. older host/engine compatibility and internal-`TypeError` no-retry;
13. missing/`None`/malformed context leaves request bytes, page table, and pin order unchanged;
14. existing 0.13.41 observer-routing and writer-bound suites remain green;
15. `ctxvm-host-capability-probe/v1` is emitted, validates, reproduces the same `probe_id` from a clean
    pinned host, and proves request-digest equality.

## 9. Verification

Run with `CTXVM_*` cleared:

```bash
python3 -m pytest packages/hermes/test/test_session_context.py -q
python3 -m pytest packages/hermes/test/test_shadow_mode.py packages/hermes/test/test_context_engine.py -q
python3 -m pytest packages/hermes -q
bash tools/run-ci.sh
python3 tools/ci-rehearsal.py
bash tools/check-handoff.sh
bash tools/git-hygiene.sh
git diff --check
```

Run the post-change host boundary/select-context suites against a clean `H` archive and the older-host
compatibility suite against a clean `fec00a87` archive. Also run compile, AST-duplicate, CJK, secret, and
home-path sweeps. Record red-before/green-after evidence and exact counts.

## 10. Landing and review

- Bump the plugin through the normal card process, proposed 0.13.42.
- Do not sync the installed copy or restart the gateway; those remain owner acts.
- Hand back the exact host/plugin diffs, capability probe receipt, context hash vectors, and full verification
  results for independent review.
- Review must reproduce the default-timeout host path and verify no request mutation before acceptance.

## 11. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction claim.
`never_observed` remains right-censored. Candidate pins remain offline-only. No new live batch or corpus
growth is authorized.
