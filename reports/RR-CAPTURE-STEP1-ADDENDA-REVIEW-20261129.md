# RR-CAPTURE-STEP1-ADDENDA-REVIEW-20261129 — one evidence-lifecycle blocker remains

Review lane. Date: 2026-11-29. Subject: staged
`design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md`. No live model call, session creation,
profile/gateway/config change, installed-copy sync, restart, pin activation, publish, or push.

## 1. Verdict

**NOT ACCEPTED AS NORMATIVE STEP 1 ADDENDA.** The four prior contract-review areas are resolved, but one
evidence-lifecycle ambiguity remains: the architecture requires one immutable `AttemptBundle` per attempt,
while the addenda define bundle freezing only for `outcome=written` and provide no immutable persistence,
digest, verifier, or admission path for `not_invoked`, `unbound`, or `rejected` receipts.

The staged document remains uncommitted. The 0.13.39 fix2 stack remains separately pending review.

## 2. What passed

- Addendum A makes PageKey memory-only and defines source-bound, redacted public export bundles.
- Addendum B defines digest grammars, canonical JSON bytes, nested receipt/route/config/manifest/fixture/
  host/lease schemas, and exact bundle-id preimages.
- Addendum C chooses immutable `written` receipts plus separate deterministic pass/fail admission records.
- Addendum D defines canonical record envelopes, session partitions, create-if-absent hard-link publication,
  writer locks, mirror semantics, legacy mapping, verifier output, and crash recovery.
- All three JSON examples parse.
- Privacy, CJK, and home-path/secret sweeps are clean.
- Staged and repo copies are byte-identical:
  `edb3a7056c4140655654ab5dc89562169f172a54255e28f25e6c5c15abd2f15f`.

## 3. Blocker — non-written attempts have no defined immutable evidence home

The adopted architecture says an `AttemptBundle` is the immutable evidence boundary for one attempt and
should be frozen immediately after the attempt. The base contract lists `receipt.json` as a required bundle
member.

The addenda then define terminal receipt outcomes:

- `not_invoked`: no selection callback;
- `unbound`: callback without valid SessionContext;
- `rejected`: validation/authorization failure;
- `written`: required bundle members and receipt durably frozen.

Only `written` is defined as bundle-frozen. Addendum D's store layout contains canonical records,
admissions, and `selection.jsonl`, but no receipt store for non-written outcomes. Addendum C persists an
admission only when a valid `bundle_id` exists. Therefore `not_invoked`, `unbound`, and `rejected` receipts
have no specified durable location, identity, verification path, or counter reconciliation.

This matters because the collector must account for every bounded attempt, including attempts that never
produce a canonical record or admissible bundle.

## 4. Required clarification

Choose and specify one model before the addenda become normative:

1. **Bundle every attempt.** Allow empty trace/shadow/record members where appropriate; freeze the receipt
   with its actual terminal outcome; define verifier/admission semantics for non-written bundles and their
   public-export eligibility.
2. **Separate immutable receipt store.** Keep bundles for written attempts, add a create-if-absent
   `receipts/<receipt_id_hex>.json` store (or equivalent), define its verifier/read API and aggregate
   reconciliation, and amend the architecture's “one bundle per attempt” wording.

Either model must define:

- receipt durability and idempotency for all four outcomes;
- whether non-written receipts are included in `AttemptBundle.manifest.json` when a bundle exists;
- verifier exit/status behavior for non-written evidence;
- counter reconciliation from durable receipts, records, and admissions only;
- public-export policy for non-written attempts;
- crash recovery and conflicting-duplicate handling.

## 5. Nice-to-haves

- Define the staging/temp naming convention used by recovery scans.
- State how legacy mirror readers ignore partial lines without weakening the canonical validator.
- In Step 2, define an outsider-verifiable public provenance path that does not require publishing private
  source bundles.

## 6. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. No implementation, sync, restart, live call, corpus growth, or push is authorized.

## 7. Applied

This review, one four-pipe `reports/LOG02.md` row, one `reports/RR-DAY-20261129.md` section, a focused
clarification prompt, and a separate PROJECT-STATE delta. The staged addenda were not modified or committed.
No push.
