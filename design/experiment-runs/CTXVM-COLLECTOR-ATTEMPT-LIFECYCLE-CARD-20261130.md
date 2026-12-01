# MASTER PROMPT — Tools/plugin lane: collector attempt lifecycle wiring

Status: **ROUTED — Hermes lane, implementation authorized under card boundaries.**
Date: 2026-11-30. Routed: 2026-11-30 Hermes lane. Sponsor: continuation after experiment lease/quiescence implementation.
Authority:

- `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` §§2.3, 3.2, 3.3
- `design/CTXVM-CAPTURE-ARCHITECTURE-ERRATUM-20261129.md`
- `design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md` §§2–7
- `design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §§0, A–E
- accepted SessionContext, PageKey, canonical store/writer, AttemptBundle/verifier/admission, and
  experiment lease/quiescence implementations

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push is authorized by this proposal.

## 0. Scope boundary

Write scope after routing: `tools/collect-shadow.py`, hook-free collector/attempt-lifecycle seams in
`packages/hermes/live/` as needed, tests, and report/log/handoff updates. No Rust, sealed spec, frozen
corpus, host, `research/**`, or installed-copy changes.

Implement **collector attempt lifecycle wiring** only: intent publication, lease-bound attempt identity,
SessionContext/PageKey binding, canonical record writes, receipt publication, AttemptBundle freeze,
verification, admission, and reconciliation using the accepted Step 1 primitives. Do not add public
export, live batch automation, host scheduler, or new cost/quality claims.

## 1. Problem statement

Step 1 primitives are landed but not wired into the collector execution path. `tools/collect-shadow.py`
still uses legacy shadow/receipt/join behavior and does not publish `ctxvm-attempt-intent/v1`, bind
collector attempts to `ctxvm-experiment-lease/v1`, write `ctxvm-shadow-record/v1` canonical records, or
freeze/verify/admit `ctxvm-attempt-bundle/v1` evidence. The result is that the accepted evidence plane
cannot be produced by the collector without ad-hoc manual steps.

## 2. Normative lifecycle

For each collector attempt, the wired path must follow addenda §0:

1. **Preflight**: validate host capability snapshot, lease, SessionContext resolver, fixture manifest,
   trace dir, and store root. Fail closed before any model call.
2. **Mint identity**: derive or mint `attempt_id` per §0.1. Collector attempts use
   `digest({run_id, attempt, shape})` when an active experiment lease is present; otherwise caller mints
   globally unique id and reconciliation checks uniqueness.
3. **Publish intent**: `publish_intent` with create-if-absent semantics before any model/tool execution.
   Only `created` may execute. `already_started`, `busy`, or `conflict` forbids execution.
4. **Acquire attempt lock**: hold `attempts/<attempt_id_hex>.lock` with `LOCK_EX|LOCK_NB` from before
   execution until terminal receipt publication (and through bundle/link/receipt for written).
5. **Execute**: run the bounded collector attempt. No profile/gateway/model config mutation.
6. **Observe/write**: resolve SessionContext/PageKey; write canonical records through canonical store
   writer only. No mutable tracer index as authority.
7. **Terminalize**:
   - `not_invoked` / `unbound` / `rejected`: publish immutable receipt directly (no bundle, no admission).
   - `written`: freeze AttemptBundle, publish link, publish receipt-store copy, verify, then
     `record_admission` for terminal pass/fail. Incomplete is recovery-only.
8. **Reconcile**: run `reconcile_run` over durable store; report counters/errors; do not treat mirror as
   authority.

Recovery/quarantine use the existing explicit tools/APIs and lease quiescence proof channel. No
evidence deletion.

## 3. Required integrations

- **Lease**: collector requires an active experiment lease for experiment runs; lease proof binds
  SessionContext/route proof/manifest. Non-experiment/local diagnostic runs must be explicitly marked
  and cannot produce experiment admissions.
- **SessionContext/PageKey**: every callback/record/bundle carries validated SessionContext and
  authorized PageKey; stale generation or foreign page is rejected.
- **Canonical store**: `write_record` is the only canonical record publication path; mirror failure is
  non-fatal and never rolls back canonical records.
- **AttemptBundle/verifier**: written bundles use exact freeze protocol, D.5 check ids/status
  precedence, and C admission rules.
- **Privacy**: no raw logical ref, prompt/body, tool args/results, or absolute paths in public/CLI
  diagnostics; fixture raw files remain private bundle members.

## 4. CLI/reporting

Collector CLI must expose explicit store root / lease / owner-proof inputs as needed; never infer store
root from bundle dir. JSON outputs must be schema-bound and finite. `selection.jsonl` may remain as a
non-authoritative compatibility mirror; bundle/admission truth comes from canonical store/verifier.

## 5. Required tests

1. Intent publication single-winner: `created/already_started/busy/conflict` with no model execution on
   non-created outcomes.
2. Lease-bound attempt id derivation and uniqueness/reconciliation behavior.
3. Non-written outcomes: durable receipt, no bundle, no admission, correct counts.
4. Written outcome: canonical records, frozen bundle, link, receipt-store copy, verify, admit.
5. Stale generation / foreign PageKey / missing lease proof fail closed before or during capture.
6. Crash/restart recovery: temp intent/receipt/bundle quarantine/promotion/reconciliation idempotent.
7. Mirror failure does not block canonical record or admission.
8. CLI/JSON finite diagnostics; privacy canaries for raw refs/prompts/bodies/paths.
9. Full existing Hermes/CI/rehearsal gates remain green.

## 6. Acceptance criteria

- Collector can produce Step 1 evidence using only accepted primitives; no legacy shadow-only authority.
- No live-path wiring is claimed beyond what is actually integrated and tested; any remaining manual seam
  is explicit.
- No sync, restart, live model call, corpus growth, publication, or push during implementation unless
  separately owner-authorized.
- `git diff --check`, focused tests, full Hermes, CI, and committed rehearsal green before review.

## 7. Open routing decisions

1. **Collector seam shape**: refactor `tools/collect-shadow.py` in place vs introduce a small
   `packages/hermes/live/collector_lifecycle.py` seam and keep the CLI thin.
2. **Legacy `selection.jsonl`**: keep as compatibility mirror only, or deprecate after dual-read period.
3. **Join/reporting**: whether existing join receipts are embedded as private bundle members or
   replaced by verifier/admission outputs.
4. **Owner-proof supply**: CLI flag, env-injected object path, or per-run manifest input.

### 7a. Owner decisions (2026-12-01)

1. **Collector seam shape — SEAM ADOPTED.** Keep `tools/collect-shadow.py` thin and use
   `packages/hermes/live/collector_lifecycle.py` for the durable lifecycle. No in-place refactor.
   Implemented and accepted in the collector lifecycle lane.
2. **Legacy `selection.jsonl` — COMPAT MIRROR KEPT.** It remains a compatibility mirror only and is
   never authority. No deprecation timeline is set in this card; removal requires a separate routing
   after all readers migrate.
3. **Join/reporting — EMBED THE JOIN RESULT, NOT THE RAW LOGS.** The existing
   `join/result.json` is copied into the private AttemptBundle as `legacy/join-result.json`.
   Raw join stdout/stderr stay in the legacy attempt directory and are not bundle members.
   Verifier/admission outputs remain authoritative for admission decisions.
4. **Owner-proof supply — CLI FLAG.** `--owner-proof <json path>` is consumed only by the
   recovery/quiescence paths, never by normal start/finish; malformed proof fails closed.

Follow-up implementation card for decision 3:
`design/experiment-runs/CTXVM-COLLECTOR-JOIN-MEMBER-FOLLOWUP-20261201.md`.

## 8. Out of scope

- Host scheduler/daemon and live unattended batch automation.
- Public evidence export/redaction beyond existing addenda A policy.
- New cost/quality claims or W8 reruns.
- Rust/spec/corpus changes unless separately routed.
