# CTXVM-CAPTURE-ARCHITECTURE-ERRATUM-20261129 — every attempt has a receipt; written attempts also have bundles

Status: **PROPOSED NORMATIVE CLARIFICATION — not implementation authorization.**
Date: 2026-11-29. Authority: `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` and
`reports/RR-CAPTURE-STEP1-ADDENDA-REVIEW-20261129.md`.

## 1. Amendment

The architecture's §2.3 wording “The immutable evidence boundary for one attempt” is replaced by:

> Every attempt has one immutable `AttemptReceipt`. An attempt with outcome `written` additionally has one
> immutable `AttemptBundle` containing the identical receipt bytes. Attempts with outcome `not_invoked`,
> `unbound`, or `rejected` have no bundle and no admission record.

The architecture's §2.3 rule “freeze the bundle immediately after the attempt” is replaced by:

> Freeze the receipt durably for every attempt. For `written`, freeze the bundle immediately after the
> attempt and then mirror the identical receipt into the receipt store; recovery may reconstruct the store
> copy from the immutable bundle.

Invariant I5 is replaced by:

> Evidence gates consume immutable receipts and, for `written` attempts, immutable bundles. Mutable global
> `selection.jsonl`, live sidecars, and whole-directory joins are never attempt evidence.

Architecture Step 1 items 4–5 are replaced by:

> 4. Make immutable attempt intents/receipts and written-attempt bundles the sole inputs to accounting,
>    gates, and joins.
> 5. Add one receipt verifier/read/reconciliation API, one bundle verifier, and a structured
>    host-capability/status contract.

The Step 1 exit sentence is replaced by:

> One fresh owner-authorized bounded batch whose every started attempt reconciles to a terminal receipt and
> whose every admitted attempt passes the bundle verifier. Do not increase corpus volume before this gate.

## 2. Outcome model

Every receipt carries a pre-minted `attempt_id` store key and a deterministic `receipt_id` content digest.
Collector attempts derive `attempt_id` from the active lease id, attempt number, and shape. A durable intent
is published before execution; only the caller that creates it may execute, so retries cannot duplicate a
bounded attempt.

| outcome | receipt store | AttemptBundle | admission | public export |
|---|---|---|---|---|
| `not_invoked` | required | none | none | aggregate counts only |
| `unbound` | required | none | none | aggregate counts only |
| `rejected` | required | none | none | aggregate counts only |
| `written` | required, identical to bundle receipt | exactly one linked bundle | pass/fail | only after passing admission |

A create-if-absent `attempt-bundles/<attempt_id_hex>.json` link binds each written attempt to one bundle.
The link carries `link_id=digest({attempt_id,bundle_id,receipt_id})`. Multiple bundles for one attempt are
`bundle_conflict` and cannot inflate admission counts.

## 3. Reconciliation

Attempt counters are derived only from durable intents, receipts, canonical records, and admissions:

- `attemptsStarted`: distinct durable `attempt_id` values from intents;
- `attemptsNotInvoked`, `attemptsUnbound`, `attemptsRejected`, `attemptsWritten`: receipt outcomes;
- `attemptsAdmitted`: distinct attempt ids with exactly one linked bundle and a durable passing admission;
- record/selection/drop counts: canonical records reconciled against receipt counts.

No counter is read from the global mirror or a live sidecar.

## 4. Recovery

Receipt and bundle publication is create-if-absent and idempotent. Intents live at
`attempts/<attempt_id_hex>.json`; receipts live at `receipts/<attempt_id_hex>.json`; bundles live at
`bundles/<attempt_id_hex>/<bundle_id_hex>/`. A create-if-absent link at
`attempt-bundles/<attempt_id_hex>.json` enforces one bundle per written attempt. Temp intents
(`.attempt-*.tmp`), temp receipts (`.receipt-*.tmp`), staging bundles (`.staging-*`), temp records
(`.record-*.tmp`), and temp admissions (`.admission-*.tmp`) use unique nonces and are never terminal
evidence. A crash after intent publication but before receipt publication is recovered as
`rejected/interrupted` only after final bundles and promotable temp receipts are checked, the attempt lock
is free, and the lease/owner is quiescent; a live attempt is never terminalized. Temp artifacts are resolved
by durable promotion or explicit operator quarantine with a durable pending/final marker, never by
unsignalled deletion. Recovery emits a structured
result and exits 0/complete, 3/incomplete, 1/failed, or 2/usage-I/O. A bundle without its receipt-store copy
is completed by extracting and verifying the embedded receipt. A `written` receipt without its bundle is incomplete/corrupt and is not admitted. Conflicting
duplicates for one `attempt_id` or `bundle_id` are rejected, never overwritten.
