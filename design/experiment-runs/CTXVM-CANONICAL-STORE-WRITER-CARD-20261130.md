MASTER PROMPT — Hermes plugin lane: canonical session record store and transactional writer

Status: **OWNER-ROUTED IMPLEMENTATION CARD — implementation authorized; independent acceptance required.**
Date: 2026-11-30. Owner routing: user continuation after PageKey acceptance.
Authority:

- `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` §§3.2, 3.3, I6, I7
- `design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md` §5
- `design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §§A, B.1, B.2, D.1–D.4
- accepted SessionContext and PageKey receipts

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push.

## 0. Scope boundary

Write scope: a new plugin module for the canonical store/writer, existing plugin diagnostics/state seams,
and plugin tests. No Rust, spec, corpus, host, `tools/`, `research/**`, or installed-copy changes.

Implement only canonical record validation, session-partitioned durable commit, lock/idempotency,
mirror failure behavior, sanitized diagnostics, and typed outcomes. Do **not** implement AttemptBundle,
receipt/admission persistence, verifier CLI, recovery, public projection, or lease authority. The writer
may carry `run_id`/`fencing_token` from a validated `SessionContext` into the record envelope, but it
does not mint or enforce a lease.

## 1. Record contract

`ctxvm-shadow-record/v1` has exactly `schema`, `record_id`, `attempt_id`, `session_key`,
`session_context_hash`, `generation`, `run_id`, `fencing_token`, and `record`. The inner `record` is an
existing `ctxvm-shadow-selection/v1` object validated by `live/shadow_schema.py` without schema change.

- `record_id = digest({attempt_id, session_context_hash, call_index, selection_hash})` per addendum D.2.
  Contract §5.3 omits `attempt_id`; D.2 is the later, more specific authority. Record the discrepancy.
- `session_hash_hex` is the 64-hex body of `session_key`; generation is unpadded decimal.
- `run_id=null` requires `fencing_token=null`; non-null `run_id` requires a positive bounded token.
- A PageKey from another session/generation is foreign. The writer carries only derived `page_id`
  hashes; raw `logical_ref` never enters a file, diagnostic, or counter.

## 2. Store and commit protocol

Store root is an explicit canonical absolute directory supplied by the caller; it is never inferred from
`BUNDLE_DIR`. Layout:

```text
<root>/ctxvm-shadow/sessions/<session_hash_hex>/<generation>/records/<record_id_hex>.json
<root>/ctxvm-shadow/sessions/<session_hash_hex>/<generation>/.writer.lock
<root>/ctxvm-shadow/selection.jsonl
```

Commit order: validate envelope + inner record + SessionContext + PageKey authorization → acquire
`flock(LOCK_EX|LOCK_NB)` on a mode-0600 zero-byte lock → write a mode-0600 temp file named with a
16-lowercase-hex `O_EXCL` nonce → fsync → atomically hard-link create-if-absent to the final path →
unlink temp → fsync directory → release lock. No file open or counter increment before validation and
authorization succeed.

`EEXIST` requires byte/core comparison: identical is an idempotent no-op; any conflict is rejected with
`canonical_record_mismatch`. Lock contention yields `writer_lock_busy` with no record and no mirror append.

`selection.jsonl` is a non-authoritative compatibility mirror appended only after canonical commit.
Mirror failure never rolls back or rejects the attempt; it yields a private diagnostic warning
`mirror_failed` and a mirror-failure counter, never a receipt or record field.

## 3. Outcomes and diagnostics

Return a typed, content-free result with outcome `not_invoked`, `unbound`, `rejected`, or `written`,
plus a finite reason code for rejection. Counters distinguish `shadowPlanAttempts`, `shadowUnbound`,
`shadowRejected`, durable `shadowSelections`, and `mirrorFailed`; `attemptsAdmitted` stays owned by the
later verifier card. Counter increments happen only after the durable commit or the corresponding
terminal rejection, never before validation.

Diagnostics and logs use reason codes and digests only. Final-log canary tests must prove no ref, body,
path, argument, prompt, or raw PageKey appears in any writer log or emitted wire event.

## 4. Required no-model regressions

1. exact envelope fields, canonical bytes/digest, record-id vector, inner schema compatibility;
2. same `record_id` duplicate idempotence and conflicting duplicate rejection;
3. lock contention, temp cleanup, partial write, fsync/hard-link failure, and parent-fsync fault injection;
4. no file open/counter increment on malformed or foreign input;
5. mirror append after commit, mirror failure warning only, no rollback;
6. raw `logical_ref` absent from records, mirror, diagnostics, and wire output;
7. two sessions/generations in parallel with no cross-partition write or lock collision;
8. SessionContext, PageKey, and canonical-byte suites remain green.

## 5. Verification

```sh
python3 -m pytest packages/hermes/test/test_canonical_store.py -q
python3 -m pytest packages/hermes -q
bash tools/run-ci.sh
python3 tools/ci-rehearsal.py --committed
bash tools/check-handoff.sh
bash tools/git-hygiene.sh
git diff --check
```

Record exact counts and deviations in `reports/RR-CANONICAL-STORE-WRITER-20261130.md`.

## 6. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` stays right-censored. No live batch or corpus growth.
