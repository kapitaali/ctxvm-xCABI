# RR-CAPTURE-STEP1-CONTRACTS-REVIEW-20261129 — accept as proposed contract spec with required addenda

Review lane. Date: 2026-11-29. Subject: staged
`design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md`. No live model call, session creation,
profile/gateway/config change, installed-copy sync, restart, pin activation, publish, or push.

## 1. Verdict

**ACCEPT AS A PROPOSED CONTRACT SPECIFICATION, not implementation authorization.** The document resolves
all six architecture-review clarifications: versioned session identity and lifecycle, canonical PageKey,
exact bundle/freeze/verifier mechanics, whole-record transactional writing, pinned host capabilities, and
session-partitioned canonical evidence.

The proposal should land unchanged. The four addenda below are mandatory inputs to the first implementation
cards; they do not authorize code, sync, restart, corpus growth, or a new batch.

## 2. What the contract gets right

- Canonical JSON/JSONL, digest, and timestamp rules are explicit.
- `SessionContext` defines normalization, stable session keys, context hashes, generations, lease fencing,
  and a 16-value effective-config hash.
- `PageKey` is minted once, carried opaquely, collision-checked, and bounded to exact historical identity.
- `AttemptBundle` defines members, visibility, atomic freeze/fsync/rename, verifier API, exit codes, and
  mandatory versus diagnostic checks.
- Step 1 chooses whole-record rejection and makes global `selection.jsonl` non-authoritative.
- Record idempotency, durable-record counters, admission counters, and host-enforced leases are separated.
- The host capability matrix pins a clean host commit and fails closed for evidence while keeping the model
  request fail-open.

Validation reproduced: all three JSON examples parse; CJK and home-path/secret sweeps are clean; staged and
repo copies are byte-identical (`c41f2e2da8eb0084a6fb7fa3648118cb2bb7f3937cfebc42cb39da15197a9748`).

## 3. Required addendum A — raw identity and public-export privacy

The architecture says raw `logical_ref` stays in memory only, but `ctxvm-page-key/v1` contains it and the
contract does not state whether that document is ever persisted. The bundle table also marks raw
`shadow-delta.jsonl` as public, while the current `ctxvm-shadow-selection/v1` rows contain raw `session_id`.

Before implementation:

- state explicitly whether `PageKey` documents are memory-only; if persisted privately, define their
  visibility and redaction rule;
- define public exports as separate redacted projections, replacing raw session ids with session keys and
  never exporting raw logical refs or payload fields;
- update the bundle visibility table so “public” means the redacted projection, not the raw private member.

## 4. Required addendum B — exact nested schema typing

The contract lists required fields but does not yet define exact types/enums for several nested objects.
Before cards are cut, add JSON Schema or equivalent field-type tables for:

- `receipt.counts`, `receipt.timings`, `bundle_id`, and outcome transitions;
- `route-proof.lease_proof`, `source`, and exact-match/fallback booleans;
- all 16 effective-config values, including unset/empty fallback digest grammar and timeout
  seconds-to-milliseconds conversion;
- manifest core/member entries and the exact bundle-id preimage;
- `ctxvm-fixture-manifest/v1`, host capabilities, and experiment lease fields;
- `run_id` and `owner_instance_id` grammar, generation/fencing bounds, and enum examples.

The lease example should use a real enum value such as `"active"` and list allowed values separately rather
than encoding `"active|released|expired|revoked"` as a sample value.

## 5. Required addendum C — immutable receipt versus `admitted` outcome

The receipt is frozen inside the bundle before the verifier runs, but `outcome` includes `admitted` and
counters advance only after verifier pass. Mutating the receipt after freeze would change the bundle digest
and violate immutability.

Choose and specify one model:

1. immutable receipt freezes as `written`; verifier emits a separate admission record linked by `bundle_id`;
2. two-phase bundle finalization produces a new immutable admission bundle/manifest; or
3. receipt outcome is an immutable event sequence and admission is derived without mutation.

Also define verifier behavior for non-experiment bundles where `lease_proof=null` and for experiment bundles
where an active lease proof is mandatory.

## 6. Required addendum D — record/store and legacy mapping

Define before writer and bundle cards:

- the canonical per-record JSON schema and its relation to existing `ctxvm-shadow-selection/v1`;
- exact `session_hash`, generation path encoding, record-id preimage, and lock-file/lock-scope protocol;
- mirror-append failure semantics when the canonical record commits but `selection.jsonl` fails;
- mapping between the collector input schema `ctxvm-shadow-fixtures/v1` and bundle member
  `ctxvm-fixture-manifest/v1`;
- dual-read/upgrade behavior for historical shadow rows and traces that lack first-class PageKey or bundle
  metadata.

The verifier's JSON output schema, error taxonomy, version pin, and incomplete-recovery procedure should be
specified in the same addendum.

## 7. Relationship to 0.13.39 fix2

The `d9c0abe`/`f2bdee6`/`e543974` stack remains a separate pending independent review. Accepting this
contract spec does not accept fix2, and fix2 acceptance does not implement the full SessionContext/PageKey/
AttemptBundle/writer/lease plane.

## 8. Recommended card order after addenda

1. `SessionContext` + pinned host capability/forwarding contract.
2. `PageKey` mint/carry/authorize + historical vectors.
3. Transactional writer, typed outcomes, sanitized diagnostics, and canonical record schema.
4. `AttemptBundle` freeze + verifier + immutable admission model.
5. Session-partitioned store, mirror semantics, and host lease/fencing.
6. Installed-host contract/property/concurrency/evidence tests in the main gate.

No corpus growth, ABI/CoW work, new trace verbs, paging expansion, registry publication, sync, restart, or
new live batch before the evidence gate.

## 9. Applied

This review, the unchanged staged Step 1 contract proposal, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No implementation code changed.
No push.
