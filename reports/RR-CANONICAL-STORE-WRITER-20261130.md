# RR-CANONICAL-STORE-WRITER-20261130 — implementation report

Implementation lane for `design/experiment-runs/CTXVM-CANONICAL-STORE-WRITER-CARD-20261130.md`.
Plugin **0.13.50** (ctxvm `2eea69f`, hardened in `94c8953`); host H6 `58a570080a9d142739e2a6d63273e3e24bba0f2d` unchanged.
Installed copy remains 0.13.37. No sync, restart, live call, corpus growth, publish, or push.

## 1. Module

`packages/hermes/live/canonical_store.py` (391 lines). Pure plugin lane; no host file was touched.

Public surface:

| name | role |
|---|---|
| `RECORD_SCHEMA = "ctxvm-shadow-record/v1"` | envelope schema constant |
| `build_envelope(session_context, attempt_id, record)` | validates, returns the exact nine fields |
| `record_id_for(...)` | `digest({attempt_id, session_context_hash, call_index, selection_hash})` |
| `canonical_record_bytes(envelope)` | canonical JSON + one trailing LF (stored bytes) |
| `write_record(root=..., session_id=..., session_context=..., attempt_id=..., record=..., page_keys=None)` | transactional commit |
| `WriteResult(outcome, reason, record_id, duplicate, mirror_failed)` | typed result |
| `COUNTERS`, `counters()`, `reset_counters()`, `DIAGNOSTICS`, `diagnostics()` | state seams |

`outcome ∈ {not_invoked, unbound, rejected, written}`. Reasons are finite:
`no_record`, `no_session_context`, `session_context_not_registered`, `invalid_session_context`,
`invalid_record`, `session_mismatch`, `invalid_attempt_id`, `invalid_envelope`, `record_id_mismatch`,
`page_key_unbound`, `page_key_foreign`, `invalid_root`, `writer_lock_busy`,
`canonical_record_mismatch`, `io_error` (`mirror_failed` is a warning on a written result).

## 2. Envelope (D.1)

Exactly `schema`, `record_id`, `attempt_id`, `session_key`, `session_context_hash`, `generation`,
`run_id`, `fencing_token`, `record`. The inner record is the existing
`ctxvm-shadow-selection/v1` schema unchanged (`shadow_schema.validate_record`). `session_key` is the
full contract digest; the store directory uses its hex body. Generation is an unpadded decimal.
`run_id`/`fencing_token` are both null or both present, and generation >= 1.

`record_id` is checked again from the envelope's own inputs on load/store (`record_id_mismatch`),
so an edited file cannot retain a stale identity. The inner `session_id` must equal the registered
context session (`session_mismatch`).

Record-id vector (context `sess-1`/`default`/gen 1, config hash `00…`, attempt `cc…`, call 0,
selection `aa…`):

```
sha256:624f14d32952204b6d494a110faf680ee5c757c6e48a832d97f76987d37c6b33
```

## 3. Store layout (D.2)

```
<root>/ctxvm-shadow/sessions/<session_hash_hex>/<generation>/records/<record_id_hex>.json
<root>/ctxvm-shadow/sessions/<session_hash_hex>/<generation>/.writer.lock
<root>/ctxvm-shadow/selection.jsonl
```

Directories are created mode 0700, records 0600. Paths are built from `session_key`,
`generation`, and `record_id` only; the raw session id, profile, prompt, argument, path, and raw
`logical_ref` never enter a path or filename.

## 4. Transaction

1. Validate the context against the plugin registry, the envelope, the inner record, the session
   binding, and PageKey ownership — **before any file open, mkdir, or counter change**.
2. Validate root as an absolute existing directory (resolved via `realpath`).
3. Open `.writer.lock` 0600 and `flock(LOCK_EX | LOCK_NB)`. Busy → `rejected/writer_lock_busy`,
   no record and no mirror line.
4. Write a mode-0600 temp with `O_EXCL` and a 16-hex random nonce; `fsync` it.
5. `os.link(temp → final)` for create-if-absent; `unlink` temp; `fsync` the partition directory;
   release the lock.
6. Append the compatibility mirror line after commit.

`EEXIST` compares the stored bytes: equal → `written` with `duplicate=true` (idempotent); different
→ `rejected/canonical_record_mismatch` and the stored file is untouched. Link, temp-fsync, and write
failures return `io_error` and remove the temp. A parent-directory fsync failure keeps the already
linked record (durability barrier only).

## 5. Authorization and privacy

A record with page rows is accepted only when every `page_id` is in the session's registered derived
key set (`_registered_page_keys`): no registry → `page_key_unbound`; any foreign id →
`page_key_foreign`. Explicit `page_keys=` overrides are filtered through the registry, so an
override cannot introduce a page id this session generation does not own. PageKey documents are not
stored; only their derived `page_id` hashes appear.

## 6. Mirror

The inner record is appended as one canonical line to `ctxvm-shadow/selection.jsonl` after the
canonical commit. Any `OSError` yields `mirror_failed`, increments `mirrorFailed`, and emits a
content-free diagnostic; it never rolls back or rejects the committed record.

## 7. Counters and diagnostics

`shadowPlanAttempts`, `shadowUnbound`, `shadowRejected`, `shadowSelections`, `mirrorFailed`.
Increments happen only after the terminal result (durable commit, duplicate, or rejection);
`shadowSelections` counts new canonical records only. Counters and diagnostics are guarded by one
module lock for hook-worker and cleanup concurrency. Diagnostics hold outcome/reason/record-id only,
bounded to 50 entries.

## 8. Regressions (`packages/hermes/test/test_canonical_store.py`, 13)

| card item | test |
|---|---|
| 1 envelope/record-id/byte vector | `TestEnvelope` (4 tests, literal record-id vector, no-space/one-LF bytes, lease pairing, mismatch) |
| 2 duplicate/conflict | `test_duplicate_is_idempotent_and_conflict_is_rejected` |
| 3 lock/transaction/faults | `test_lock_contention_writes_nothing`, `test_link_and_fsync_failures_clean_temp_and_write_nothing`, `test_parent_fsync_failure_keeps_the_committed_record` |
| 4 malformed/foreign leave nothing | `test_malformed_and_foreign_leave_no_files_or_counters` |
| 5 mirror | `test_mirror_failure_is_a_warning_not_a_rollback` |
| 6 privacy | `test_raw_logical_ref_never_reaches_a_file_or_result` |
| 7 session/gen isolation | `test_two_sessions_and_generations_do_not_cross_write` |
| 8 existing suites | full plugin suite |

## 9. Verification

| check | result |
|---|---|
| `test_canonical_store.py` | 13 passed |
| full `pytest packages/hermes -q` | 374 passed, 15 subtests |
| `run-ci.sh` | ALL GATES GREEN |
| rehearsal | 4/4 OK |
| handoff / hygiene / `git diff --check` | PASS / OK / clean |
| installed plugin | 0.13.37 (untouched) |

## 10. Boundaries

Step 1 canonical store/writer only. No AttemptBundle, receipt, admission, verifier, recovery,
public projection, or lease authority. No live-path integration is claimed: the writer is a tested
module, and a later card must wire it onto the named-attempt path. No causal, safety, cost,
availability, paging-quality, or redaction claim.
