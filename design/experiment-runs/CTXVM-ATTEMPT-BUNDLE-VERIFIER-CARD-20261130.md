MASTER PROMPT — Hermes/plugin lane: AttemptBundle freeze, verifier, and admission

Status: **PROPOSED IMPLEMENTATION CARD — owner routing required before any implementation.**
Date: 2026-11-30. Sponsor: continuation after canonical store/writer acceptance.
Authority:

- `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` §2.3 and §3.2
- `design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md` §4
- `design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §§0, A, B.3–B.7, C, D.2–D.6, E
- accepted SessionContext, PageKey, and canonical store/writer receipts

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push is authorized by this proposal.

## 0. Scope boundary

Write scope after routing: plugin-owned bundle/verifier modules, `tools/verify-attempt-bundle.py`, their
tests, and hook-free collector seams. No Rust, sealed spec, frozen corpus, host, `research/**`, or
installed-copy changes.

Implement **AttemptBundle freeze, immutable receipt validation, verifier, admission record, and explicit
recovery only**. Do not add a new live batch, collector execution, public export, or lease authority. The
verifier may validate an embedded lease proof's exact shape and binding, but the host lease minting/
enforcement card remains separate.

## 1. Authority discrepancies to resolve in favor of the addenda

- Contracts §4.1 lists receipt `bundle_id`; addendum B.3 excludes it to avoid a circular digest. Use B.3.
- Contracts §4.1 includes `admitted` as a receipt outcome; addendum B.3/C make terminal receipt outcomes
  exactly `not_invoked`, `unbound`, `rejected`, `written`, with `admitted` a verifier-only state. Use B.3/C.
- Manifest core in B.6 is authoritative for `bundle_id`; member paths sort lexicographically by Unicode
  scalar order.

## 2. Bundle and member contracts

Required written-bundle members: `trace.jsonl`, `coverage.json`, `shadow-delta.jsonl`,
`route-proof.json`, `effective-config.json`, `receipt.json`, `manifest.json`. Collector bundles also
carry `fixture-manifest.json` and frozen `fixtures/**`; `stdout.txt`/`stderr.txt` are optional private
members. Every member is validated against the accepted schema in addenda B.3–B.7 and the existing
shadow/coverage validators.

`manifest_core` has exactly `schema`, `created_at`, `attempt_id`, `receipt_id`, `session_context_hash`,
`experiment`, `verifier_version`, `lease_id`, `generation`, and `members`; `manifest.json` adds
`bundle_id`. `bundle_id = digest(canonical_json_bytes(manifest_core))`. Members have safe relative
POSIX paths, unique after NFC, no absolute/`..`/empty/backslash/control/trailing-slash segments, and
sorted lexicographically.

Freeze protocol: create private staging on the destination filesystem → write and `fsync` every member →
validate schemas, session purity, route/config/lease facts, and digests → write and `fsync` manifest core
and final manifest → atomically rename staging to the final bundle path → `fsync` parent → only then mark
`written` and advance counters. A pre-rename crash leaves non-terminal staging; a post-rename crash is
recovered by scanning final manifests idempotently.

## 3. Verifier API and CLI

Public API: `verify_bundle_internal(path)`, `verify_bundle_record_set(bundle_path, store_root)`,
`verify_bundle(path, store_root)`, `record_admission(result)`, and `verify_receipt_timing(receipt)`.

CLI:

```sh
python3 tools/verify-attempt-bundle.py BUNDLE_DIR [--store-root ROOT] [--json]
python3 tools/verify-attempt-bundle.py --recover --store-root ROOT [--json]
python3 tools/verify-attempt-bundle.py --quarantine-temp --store-root ROOT [--json]
```

`--store-root` is an explicit canonical absolute path when full verification/recovery is requested; it
is never inferred from `BUNDLE_DIR`. Without recover/quarantine flags, `--json` writes only
`ctxvm-bundle-verification/v1` to stdout; human diagnostics go to stderr. Exit codes: `0` pass/admissible,
`1` fail, `2` usage/I/O short-circuit with no admission/counter change, `3` incomplete/recovery required.

Verifier result and admission records use the exact schemas in addenda D.5/C. Checks are sorted and unique
by `id`; errors/warnings are deduplicated by exact `(code, path, message)` and sorted by byte order.
Messages are generated only from finite templates plus validated reason codes; no raw refs, bodies,
arguments, prompts, paths, or session content.

Status precedence is total: usage/I/O ⇒ exit 2; internal bundle invalid ⇒ fail/exit 1; internal bundle
valid but link or receipt-store copy missing ⇒ incomplete/exit 3 with no admission; mismatch/conflict ⇒
fail/exit 1; otherwise pass/exit 0. A skipped mandatory check is a failure.

Mandatory internal checks: manifest schema/digest, required members, member digests, trace schema, Rust
replay, coverage, shadow schema, session purity, schema-valid SessionContext binding, canonical records
(D.1 schema, record-id preimages, attempt/session binding, inner rows), route exactness and fallback
proof, effective-config hash, lease proof shape/binding, receipt schema/core/timing/digest, and counts
against bundled `records/**`. Full verification adds intent, attempt-bundle link, receipt-store copy,
and exact equality between bundled `records/**` and the canonical store records for the attempt.

`verify_bundle_record_set()` is pure; missing, extra, or mismatched records yield
`canonical_record_mismatch` and block recovery publication before any link or receipt copy is created.

## 4. Admission and counters

`ctxvm-attempt-admission/v1` has exactly the fields in addendum C. `admission_core` excludes
`admission_id` and `verified_at`; `admission_id = digest(canonical_json_bytes(admission_core))`.
`record_admission()` persists only terminal pass/fail results with a valid `bundle_id`, matching intent
and link, and durable written receipt-store copy. `incomplete` emits no admission and changes no counter.

Publication is create-if-absent: private 0600 temp → fsync → `os.link()` final → unlink temp → fsync
directory. `EEXIST` compares bytes/core; identical preserves the first `verified_at`, any conflict is
rejected. `attemptsAdmitted` counts distinct `attempt_id` values with exactly one linked bundle and one
durable passing admission; duplicate results never increment it.

For non-experiment bundles `lease_proof=null` is valid and lease checks are explicitly skipped. For
experiment bundles a non-null, active-at-capture proof is mandatory; missing, stale, mismatched, or
expired proof fails admission. A lease released after capture does not invalidate a proof that was active
at capture time.

## 5. Recovery

Recovery runs only with `--recover --store-root` and follows addendum D.6 in order: inventory temps and
finals → preflight intents/receipts/bundles/links/records/admissions → validate every final bundle and
exact record set before publishing links or receipts → publish at most one verified unlinked bundle and
its receipt → terminalize lacking intents via deterministic `rejected/interrupted` receipts after
quiescence → resolve quarantine marker temps → validate final receipts → publish missing terminal
admissions → reconcile counters → emit `ctxvm-recovery-result/v1`.

Exit `0` means complete, `3` incomplete, `1` failed, `2` usage/I/O. Recovery never rewrites frozen
intents, receipts, links, bundles, or admissions and never deletes unresolved evidence.

## 6. Required no-model regressions

1. exact manifest/receipt/admission/verification schemas, digests, canonical bytes, and one-LF storage bytes;
2. four outcome vectors (`not_invoked`, `unbound`, `rejected`, `written`) proving receipt identity,
   verifier behavior, counter reconciliation, and recovery;
3. atomic freeze with staging fsync, rename, parent fsync, and crash injection before/after rename;
4. member mutation, digest mismatch, extra/missing member, and path-safety negatives;
5. Rust replay and coverage/shadow failures surfaced with exact check ids and machine errors;
6. session/generation purity and foreign PageKey/canonical record failures;
7. route/config/lease proof positives and negatives, including non-experiment skip;
8. full verification with intent/link/receipt-store copy and record-set equality;
9. admission create-if-absent, duplicate identity, core conflict, `verified_at` preservation;
10. recovery incomplete/fail/pass paths, temp promotion/quarantine, no link publication before record-set
    equality, and no admission for incomplete results;
11. private/public canaries proving raw `logical_ref`, session content, paths, prompts, and bodies never
    enter stdout JSON, verifier diagnostics, admission records, or public projections;
12. mutating global `selection.jsonl` after freeze cannot change bundle bytes, receipt, or admission.

## 7. Verification

```sh
python3 -m pytest packages/hermes/test/test_attempt_bundle.py -q
python3 -m pytest tools/test_verify_attempt_bundle.py -q
python3 -m pytest packages/hermes -q
bash tools/run-ci.sh
python3 tools/ci-rehearsal.py --committed
bash tools/check-handoff.sh
bash tools/git-hygiene.sh
git diff --check
```

Record exact counts, clean pins, and deviations in `reports/RR-ATTEMPT-BUNDLE-VERIFIER-<date>.md`.

## 8. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` remains right-censored. No live batch, corpus growth, sync, restart, or publish.
