# MASTER PROMPT — Hermes/plugin lane: experiment lease authority and quiescence proof

Status: **PROPOSED IMPLEMENTATION CARD — owner routing required before any implementation.**
Date: 2026-11-30. Sponsor: continuation after AttemptBundle/verifier plane acceptance.
Authority:

- `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` §3.3
- `design/CTXVM-CAPTURE-ARCHITECTURE-ERRATUM-20261129.md`
- `design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md` §4
- `design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §§0, B.4, B.8, C, D.2, D.6, E
- accepted SessionContext, PageKey, canonical store/writer, and AttemptBundle/verifier plane

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push is authorized by this proposal.

## 0. Scope boundary

Write scope after routing: plugin-owned lease/quiescence modules, `tools/verify-experiment-lease.py`
or an equivalent explicit CLI only if required by the accepted card, their tests, and hook-free
collector/verifier seams. No Rust, sealed spec, frozen corpus, host, `research/**`, or installed-copy
changes.

Implement **experiment lease schema, lease authority/store, owner/lease quiescence proof, and verifier
integration only**. Do not add a new live batch, collector execution, public export, host scheduler, or
background lease daemon. The host remains the execution owner; this card defines the durable lease
record and the proof channel the verifier/recovery/quarantine paths require.

## 1. Problem statement

AttemptBundle/verifier is accepted for this plane with conservative fail-closed behavior: matching-intent
quarantine and some recovery paths cannot prove owner/lease quiescence because no lease/quiescence proof
channel is wired. Addenda §0.1, §0.6, and D.6 require attempt lock acquisition plus owner/lease quiescence
proof before terminalizing or quarantining matching-intent artifacts. B.4/B.8 define the lease and lease
proof schemas; the verifier already validates embedded lease-proof shape and binding. The missing piece
is the authoritative lease lifecycle and a proof interface that is durable, auditable, and fail-closed.

## 2. Normative contracts

### 2.1 Experiment lease object

`ctxvm-experiment-lease/v1` has exactly the fields in addendum B.8:

| field | type |
|---|---|
| `schema` | const `ctxvm-experiment-lease/v1` |
| `run_id` | contract digest `sha256:<32 hex>` (lease id) |
| `profile_id` | normalized id |
| `owner_instance_id` | contract digest `sha256:<32 hex>` |
| `fencing_token` | integer 1..2^63-1 |
| `issued_at` | timestamp |
| `expires_at` | timestamp |
| `status` | enum `active`, `released`, `expired`, `revoked` |

`run_id` is the lease id and equals the SessionContext/manifest/route-proof lease id for experiment
bundles. `owner_instance_id` is the host execution owner identity; for an active experiment attempt it
must equal the attempt-intent owner. `fencing_token` is monotonic per `run_id` owner lineage as defined
by the authority store; stale tokens are never accepted as active proof.

### 2.2 Lease proof object

Route proof `lease_proof` has exactly the fields in addendum B.4: `run_id`, `owner_instance_id`,
`fencing_token`, `verified_at`, `host_build`, `status_at_verification` (const `active`). For experiment
bundles it is mandatory and must match the manifest lease id and SessionContext token. For
non-experiment bundles it must be null.

### 2.3 Quiescence proof

Quiescence is the condition required before recovery terminalization or matching-intent quarantine may
mutate durable attempt state. Proof is satisfied only when:

1. the attempt lock is acquired non-blockingly (`LOCK_EX|LOCK_NB`), and
2. either the host registry confirms `owner_instance_id` is dead/ended, **or** the experiment lease is
   `released`, `expired`, or `revoked` for the matching `run_id` and the active fencing token is not
   newer than the proof.

A held attempt lock means the attempt is live and is never terminalized/quarantined as quiesced.
Non-experiment attempts use the host owner-death/ended check; no experiment lease is required.
`--host-quiescent` remains forbidden when a matching intent exists unless the authority proof path
explicitly accepts an operator-supplied quiescence attestation shape defined by this card; otherwise
the tool fails closed.

## 3. Store and publication

The lease authority is a private, durable store under the canonical store root. Candidate layout
(owner-routed card may refine, but must remain deterministic and auditable):

```text
ctxvm-shadow/
  leases/<run_id_hex>.json
  leases/.lease-<run_id_hex>-<nonce>.tmp
  leases/.authority.lock
```

Rules:

- Lease records are canonical JSON mode 0600 with one trailing LF.
- Publication is create-if-absent for initial issue; state transitions (`active -> released|expired|revoked`)
  are append-only transition records or a single current record with immutable transition audit, as the
  routed card chooses, but the resulting current state must be deterministic and verifiable.
- No transition may resurrect a released/expired/revoked lease to active. Fencing tokens never decrease.
- `os.link`/rename semantics must be no-replace where the addenda require no-replace publication.
- Lease files never contain raw prompt, raw logical ref, message bodies, tool args/results, or absolute
  user paths.

## 4. API and CLI

Public API (exact names may be refined at routing, but capabilities are required):

- `issue_lease(...)` / `mint_experiment_lease(...)` — create active lease; fails closed on conflict.
- `get_lease(store_root, run_id)` — read current lease record.
- `transition_lease(store_root, run_id, status, ...)` — `released|expired|revoked` only, fenced.
- `verify_lease_proof(proof, lease, session_context, manifest=None)` — pure binding check.
- `prove_quiescence(store_root, attempt_intent, *, host_owner_dead=None, host_quiescent_attestation=None)`
  — returns typed proof or typed refusal; no side effects before validation.

CLI (if routed): explicit `--store-root`, JSON stdout, finite stderr diagnostics, exit codes aligned
with verifier/quarantine conventions (0 success, 1 invalid/conflict, 2 usage/I/O, 3 incomplete/live).

## 5. Integration points

- **AttemptBundle/verifier**: replace conservative fail-closed matching-intent quarantine/recovery gaps
  with proof-channel checks where addenda permit; keep fail-closed when proof is absent.
- **SessionContext/intent**: `run_id`, `fencing_token`, `owner_instance_id`, `generation` bindings must be
  verified against lease proof and current lease state.
- **Route proof/manifest**: experiment bundles require non-null lease proof matching manifest lease id
  and SessionContext token; non-experiment bundles require null.
- **Recovery/quarantine**: D.6/§0.6 paths acquire attempt lock then prove quiescence before terminalizing
  or quarantining matching-intent artifacts. Temp quarantine keeps `--host-quiescent` forbidden when a
  matching intent exists unless a routed attestation shape is supplied and verified.

## 6. Required tests

1. Lease schema validation: exact fields, enums, bounds, digest formats, no unknown fields.
2. Issue/create-if-absent/conflict/idempotent reissue semantics.
3. State transitions: active->released/expired/revoked allowed; no resurrection; fencing monotonicity.
4. Lease proof binding: manifest/session/route agreement; stale token/mismatched owner/run rejected.
5. Quiescence proof: live lock => no terminalization/quarantine; owner dead/ended or lease
   released/expired/revoked => allowed path; missing proof => fail closed.
6. Recovery/quarantine integration: matching-intent temp quarantine and interrupted terminalization use
   proof channel; no evidence deletion.
7. Non-experiment path: no lease required, host owner-death/ended check only.
8. Privacy canaries: no raw logical refs, prompt/body, tool args/results, or absolute paths in lease
   files, CLI output, diagnostics, or errors.
9. Fault injection: crash between temp write/fsync/link/fsync; conflicting duplicate; stale lock file
   after process exit (kernel lock not authoritative).

## 7. Acceptance criteria

- All new schemas have executable validators and exact negative cases.
- No live-path wiring, collector execution, sync, restart, live call, corpus growth, or push.
- Quiescence proof is typed, auditable, and fail-closed; no implicit "host quiescent" bypass for
  matching intents without a routed attestation.
- Existing AttemptBundle/verifier accepted-plane behavior remains green; conservative fail-closed paths
  may be narrowed only where proof is present and verified.
- `git diff --check`, focused tests, full Hermes, CI, and committed rehearsal green before review.

## 8. Open routing decisions

1. **Host owner-death proof source**: host registry API, pid/liveness file, or explicit attestation
   object. The card must not guess; route a minimal proof source.
2. **Lease transition audit**: single current record + immutable audit log, or append-only transition
   records with current-state materialization.
3. **CLI surface**: dedicated `verify-experiment-lease.py` vs extending `verify-attempt-bundle.py`
   with a subcommand. Keep stdout/stderr contract explicit.
4. **Operator quiescence attestation**: whether `--host-quiescent` can be replaced by a signed/hashed
   attestation file for matching-intent cases, or remains forbidden.

## 9. Out of scope

- Live batch scheduling, runner, or automatic lease renewal daemon.
- Host implementation changes.
- Public export/redaction beyond existing canaries.
- Any new cost/quality claim.
