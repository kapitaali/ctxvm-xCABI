# RR-CAPTURE-ARCHITECTURE-REVIEW-20261129 — accept as proposed architecture, not implementation authorization

Review lane. Date: 2026-11-29. Subject: staged `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md`.
No live model call, session creation, profile/gateway/config change, installed-copy sync, restart, pin
activation, publish, or push.

## 1. Verdict

**ACCEPT AS A PROPOSED ARCHITECTURE AND SEQUENCING CARD.** The three boundaries correctly classify the
escaped defect families and the two-step sequence puts evidence integrity before corpus growth and
portability work. This verdict does not authorize implementation, sync, restart, or a new batch.

The document should land unchanged as the proposal of record. The clarifications below are required inputs
to the first implementation cards, not reasons to weaken or postpone the architecture.

## 2. Why the architecture is right

- `SessionContext` replaces implicit host/session identity with one normalized immutable value.
- `PageKey` removes reverse identity reconstruction from lossy tokens and mutable tracer history.
- `AttemptBundle` makes evidence lifetime explicit and prevents mutable global files from becoming batch
  truth.
- The host capability contract and real timeout-30 dispatcher tests address the unit-test/host-boundary
  gap directly.
- Transactional writing, typed outcomes, content-free diagnostics, leases, and session partitioning cover
  the supporting failure modes rather than adding another parser patch.
- The non-goals and exit evidence correctly prevent corpus growth, ABI/CoW work, new verbs, paging
  expansion, and publication from outrunning evidence quality.

## 3. Required contract clarifications for Step 1 cards

### 3.1 `SessionContext` schema and lifecycle

Before implementation, specify:

- a versioned schema/serialization for the immutable value;
- the exact session/profile normalization grammar and canonical equality/hash behavior;
- `generation` minting, reuse, and stale-generation rejection rules;
- `run_id` lease binding, fencing, expiry, release, and crash recovery;
- the ordered inputs to `effective_config_hash`, including resolver/contract version and hook dispatch
  mode.

No card may use a path, display name, or mutable config object as a substitute for identity.

### 3.2 `PageKey` identity and compatibility

Specify:

- where and when the key is minted, and how declaration failure is receipted;
- a versioned canonical form and collision/duplicate policy;
- exact declared-key lookup rules for foreign tracers and session reuse;
- the distinction between the wire `contentHash` format and the derived shadow `page_id` format;
- compatibility behavior for historical traces that do not carry a first-class `PageKey`.

The carried key must remain opaque to classification, observers, writer, and join. Reverse reconstruction
from tokens or tracer indexes is not an acceptable compatibility fallback.

### 3.3 `AttemptBundle` schema, freeze protocol, and verifier

Define before the first bundle card:

- schemas for `route-proof.json`, `effective-config.json`, `receipt.json`, and `manifest.json`;
- whether stdout/stderr and fixture/prompt snapshots are required members or explicitly excluded;
- canonical JSON/newline rules, per-file digests, and the bundle-root digest;
- the atomic freeze/rename protocol and behavior on partial capture or process crash;
- the admission rule for an attempt and the verifier's CLI/API plus exit-code contract;
- which checks are mandatory versus diagnostic, and how failures map to receipts.

The bundle must be created at the evidence boundary, not reconstructed later from mutable live files.

### 3.4 Writer atomicity and failure policy

The writer card must state:

- whole-record rejection versus per-page partial rejection, including the schema/freeze ruling required
  for either;
- multi-process append atomicity, idempotency, and crash recovery;
- that counters and receipts advance only after durable successful append;
- how `not_invoked`, `unbound`, `rejected`, and `written` map to sidecar fields and attempt admission.

A global append-only `selection.jsonl` may remain a non-authoritative mirror, but it cannot be the
correctness boundary under non-cooperating overlap.

### 3.5 Host capability and lease contracts

- Version the capability/status contract and define behavior for older hosts, older engines, and unknown
  capabilities: fail closed for evidence, fail open for the model request.
- Pin the host commit/build used by CI contract tests; an installed-host test without a pinned host is not
  reproducible.
- Make the experiment lease host-enforced and fenced. The collector `flock` is defense-in-depth only.
- Include lease id and lifecycle generation in the bundle so stale writers cannot contribute evidence.

## 4. Relationship to the 0.13.39 fix2 work

The current `d9c0abe`/`f2bdee6`/`e543974` stack is a narrow host-forwarded session-identity fix. It is the
right immediate response to the observer blockers, but it does not by itself introduce the full
`SessionContext`, `PageKey`, `AttemptBundle`, transactional writer, or host lease architecture.

Fix2 still requires independent review against the real host boundary. Architecture acceptance is not
fix2 acceptance, and fix2 acceptance is not permission to skip the remaining Step 1 contracts.

## 5. Recommended Step 1 card order

1. `SessionContext` + host capability/session forwarding contract.
2. `PageKey` mint/carry/authorize contract with historical compatibility vectors.
3. Transactional writer + typed outcomes + sanitized diagnostics.
4. `AttemptBundle` freeze schema + one bundle verifier.
5. Session-partitioned evidence and host experiment lease/fencing.
6. Installed-host contract/property/concurrency/evidence tests in the main gate.

Only after independent acceptance, installed hash verification, full CI/rehearsal, and one owner-authorized
bounded batch whose admitted attempts all pass the bundle verifier should corpus volume increase.

## 6. Endorsed non-goals

No runtime ABI/CoW work, new trace verbs, RFC-0 changes, paging-policy expansion, registry publication, or
corpus growth before the evidence gate. Checksums remain integrity evidence, not tamper proof. No causal,
safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction claim.

## 7. Applied

This review, the unchanged staged architecture proposal, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No implementation code changed.
No push.
