# CTXVM-CAPTURE-ARCHITECTURE-20261129 — make evidence boundaries explicit

Status: **PROPOSED — architecture and sequencing card, not implementation authorization.**
Date: 2026-11-29. Current production observer routing remains unaccepted; plugin 0.13.39 is WIP and must
not be synced or used for a new live batch before independent acceptance.

## 1. Strategic diagnosis

The project vision is correct: real data first, then cross-harness equivalence, falsifiable measurement,
and only then packaging (`08.1-UPDATE-PROMPT.md` §1). The Rust replay core is not the current constraint.
The constraint is that **host/session identity, page identity, and evidence lifetime are still implicit**.

Recent defects are not independent:

- global observer slots delivered one session's plans to another session;
- hook-worker `ContextVar` bindings disappeared before the host's real `select_context()` call;
- PageIds were reconstructed from lossy tokens and mutable tracer indexes;
- live sidecars and global shadow files were read after their snapshot boundary;
- diagnostics interpolated unvalidated payload fields;
- unit tests passed while the installed host's default threaded path failed.

Local fixes recur because each layer re-derives facts that should have been explicit values. The answer is
not more parser patches. It is a small set of architectural boundaries with executable invariants.

## 2. Three first-class values

### 2.1 `SessionContext`

An immutable value created by the host and passed explicitly through:

```text
host turn → context engine → observer → evidence writer
```

Minimum fields:

- `session_id`: normalized non-empty opaque string;
- `profile_id`: validated profile identity;
- `run_id`: optional experiment lease id;
- `generation`: lifecycle generation for reuse/unload safety;
- `effective_config_hash`: hash of the resolved configuration snapshot.

Rules:

- missing, empty, malformed, or explicit-`None` identity is a no-delivery outcome for named observation;
- no process-global “current session” and no implicit legacy fallback;
- observer registration and emission use the same `SessionContext`;
- session end/unload removes the registry entry;
- the host passes `session_id` into `select_context()`; hook-worker context is not a correctness mechanism.

### 2.2 `PageKey`

An opaque immutable identity minted once when a page is declared:

```text
PageKey(logical_ref, content_hash)
  content_hash = sha256:<8 hex>       # wire PageId identity
  page_id       = sha256:<64 hex>     # derived shadow-sidecar id
```

Rules:

- carry `PageKey` unchanged through classification, plan payloads, observers, writer, and join;
- never reconstruct it from display tokens, stems, latest-by-ref maps, or tracer history;
- same ref with v1/v2 content remains two distinct pages;
- dotted names, empty token sets, duplicate hashes, and foreign tracers cannot change identity;
- the writer requires an exact declared `PageKey` and `session_match is true` before writing;
- raw `logical_ref` stays in memory only; the sidecar stores the derived hash.

### 2.3 `AttemptBundle`

The immutable evidence boundary for one attempt:

```text
AttemptBundle
  trace.jsonl
  coverage.json
  shadow-delta.jsonl
  route-proof.json
  effective-config.json
  receipt.json
  manifest.json + per-file digests
```

Rules:

- freeze the bundle immediately after the attempt;
- every gate and join reads only the bundle;
- mutable global `selection.jsonl`, live sidecars, and whole-directory joins are never batch evidence;
- appending to or mutating live files after snapshot cannot change the receipt or join;
- public exports are a separate redacted projection; private bundles retain raw traces locally.

## 3. Supporting boundaries

### 3.1 Structured host capability contract

Replace duplicated path/env rules and human-text status parsing with a versioned structured contract:

- supported `select_context` parameters;
- hook timeout/dispatch mode;
- active trace directory;
- plugin/build identity;
- effective profile/config hash;
- gateway pid/lifecycle generation.

The collector and plugin must consume the same resolver. Unknown capability means fail closed, not guess.

### 3.2 Transactional evidence writer

The writer pipeline is:

```text
parse → validate → authorize session/PageKey → serialize → validate record → atomic append
```

Requirements:

- no counter increment or file open before validation and authorization succeed;
- one malformed page cannot silently discard unrelated valid evidence without a reason-coded receipt;
- typed outcomes: `not_invoked`, `unbound`, `rejected`, `written`;
- request handling remains fail-open; evidence integrity remains fail-closed and visible;
- counters, receipts, and persisted rows must reconcile exactly.

### 3.3 Concurrency and experiment leases

- Per-session state and evidence are partitioned by `SessionContext`.
- Atomic append and immutable bundles protect correctness under overlap.
- A host-enforced experiment lease provides exclusivity for live batches.
- The collector `flock` remains defense-in-depth, not the correctness boundary.

## 4. Executable invariants

| id | invariant | required proof |
|---|---|---|
| I1 | Named observation never executes without a valid `SessionContext` | missing/`None`/malformed identity tests |
| I2 | A plan/eviction/write can only reach its own session | two-session interleaving through real host selection |
| I3 | `PageKey` is minted once and never reconstructed | v1/v2, dotted, empty-token, duplicate-hash, foreign-tracer property tests |
| I4 | No implicit legacy fallback exists in named plugin routing | legacy-installed negative tests |
| I5 | Evidence gates consume only immutable bundles | mutate live files during gate/join and assert unchanged receipt |
| I6 | Validation precedes side effects and counters | fault injection at every writer stage |
| I7 | Diagnostics are allowlisted and content-free | final-log-line canary tests |
| I8 | Effective config is resolved once and stamped | repo/installed/runtime mismatch and client/gateway path tests |
| I9 | Observation never changes request bytes or live page/pin state | byte-identity and state-snapshot tests |
| I10 | Real host dispatch and true concurrency are exercised in CI | timeout-30 dispatcher plus barrier-synchronized threads/tasks |

## 5. Test architecture

### Contract tests

Run against the installed host, not only structural stubs:

- default `plugins.hook_callback_timeout=30`;
- host caller forwards `session_id`;
- real ctxvm plan and eviction callbacks reach the correct writer;
- control-shadow explicit-session path remains green;
- older engines without the parameter retain legacy behavior without masking internal `TypeError`.

### Property tests

- page identity across version changes, punctuation, empty tokens, duplicate content, and foreign tracers;
- session routing under arbitrary registration/emission interleavings;
- record validation under malformed types, booleans-as-integers, negative counts, and partial pages;
- diagnostic sanitization under adversarial strings and control characters.

### Concurrency tests

- two threads/tasks synchronized by a barrier, not serial `copy_context()`;
- collector-vs-collector and collector-vs-ordinary-session overlap;
- session end/unload during late flush;
- session-id reuse with a new generation.

### Evidence tests

- bundle immutability under concurrent live appends;
- bundle verifier reproduces schema, replay, coverage, route, count, and digest checks;
- committed-tree rehearsal and clean-checkout documentation smoke tests remain authoritative.

## 6. Two-step development sequence

### Step 1 — make the capture plane evidence-grade

1. Close the current observer review blockers at the real host boundary.
2. Introduce explicit `SessionContext` through host, engine, observer, and writer.
3. Replace reverse PageId resolution with carried `PageKey`.
4. Make `AttemptBundle` the sole input to gates and joins.
5. Add one bundle verifier and structured host-capability/status contract.
6. Add the contract/property/concurrency/evidence tests above to the main gate.

**Exit evidence:** independent acceptance, installed-copy/hash verification, full CI and committed-tree
rehearsal, then one fresh owner-authorized bounded batch whose admitted attempts all pass the bundle
verifier. Do not increase corpus volume before this gate.

### Step 2 — prove portability and outsider usability on frozen evidence

1. Implement versioned consumer-side normalization; unknown profiles fail closed.
2. Produce a third-party conformance kit with vectors, validators, replay/diff commands, and expected
   failures.
3. Produce a redacted, verifiable export bundle with provenance and checksums; do not overstate checksums
   as tamper proof.
4. Make measurement views pure, named, versioned functions of immutable traces with explicit
   denominators, tokenizer/price versions, provider-usage provenance, and confidence intervals.
5. Run an adoption pilot: one scripted task through OpenCode and Hermes, classify every normalized
   divergence, and have an outside consumer reproduce verification and metrics from a clean checkout.

**Exit evidence:** both traces validate and replay; normalization explains every divergence; provider-usage
gaps remain explicit; an outsider reproduces the result; the quickstart works from a fresh checkout.

## 7. Explicit non-goals for these two steps

- no runtime ABI or copy-on-write implementation before zero-copy benefit is measured;
- no new trace verbs or RFC-0 changes;
- no paging-policy expansion while capture integrity is unresolved;
- no registry/package publication before an outside consumer exists;
- no growth in live corpus volume before the evidence gate passes.

## 8. Development-process correction

Every new feature card must include:

- the invariants it touches;
- a failure matrix for missing, malformed, stale, foreign, and concurrent inputs;
- the real host-boundary test, not only unit tests;
- the evidence artifact and its verifier;
- the exact claim ceiling.

Review findings become committed regressions before acceptance. Track escaped defects by class—identity,
host boundary, evidence lifetime, validation, privacy, concurrency—not by commit count. The goal is a
falling bug-class rate, not a rising test count.
