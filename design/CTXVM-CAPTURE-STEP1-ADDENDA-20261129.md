# CTXVM-CAPTURE-STEP1-ADDENDA-20261129 — privacy, exact schemas, admission, and canonical store

Status: **PROPOSED ADDENDA — not implementation authorization.**
Date: 2026-11-29. Authority: `design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md` and
`reports/RR-CAPTURE-STEP1-CONTRACTS-REVIEW-20261129.md`.

These addenda are normative inputs to the first Step 1 implementation cards. Where they conflict with the
base contract, these addenda control. The 0.13.39 fix2 stack remains separately pending independent review.
No implementation, sync, restart, live call, corpus growth, or push is authorized.

## 0. Outcome evidence lifecycle and architecture amendment

This section implements `design/CTXVM-CAPTURE-ARCHITECTURE-ERRATUM-20261129.md` and supersedes the base
architecture's “one AttemptBundle per attempt” wording.

Every attempt has exactly one immutable `ctxvm-attempt-receipt/v1` in the receipt store. Only `written`
attempts additionally have an `AttemptBundle`; `not_invoked`, `unbound`, and `rejected` attempts have no
bundle, no admission, and no public per-attempt export.

### 0.1 Identity and deterministic idempotency

`attempt_id` is minted before the attempt and is the durable store key. For collector attempts it is
`digest({run_id, attempt, shape})`, where `run_id` is the active experiment lease id. If `run_id` is null,
the caller must mint a globally unique `attempt_id` before execution; the verifier checks uniqueness during
reconciliation rather than deriving it.

`receipt_id` remains the content identity defined in B.3. The receipt store path is
`receipts/<attempt_id_hex>.json`. A duplicate with the same `attempt_id`, `receipt_id`, and receipt core is
an idempotent no-op. Any different receipt core for an existing `attempt_id` is `receipt_conflict` and is
never overwritten. Intent duplicates follow the same rule: identical intent core is a no-op; conflicting
intent core is `attempt_conflict`.

`publish_intent(intent)` returns exactly `created`, `already_started`, `conflict`, or `busy`. Only the
caller that receives `created` may execute the attempt. `already_started` forbids model/tool execution; a
retry must use a new `attempt_id`. `busy` means the global publish lock is held and forbids execution until
a later retry with a new `attempt_id`. `conflict` also forbids execution. This claim is made before any
model call and is the execution single-winner gate.
Intent publication holds zero-byte `attempts/.publish.lock` mode 0600 with `flock(LOCK_EX|LOCK_NB)` from
temp creation through final hard-link and directory fsync; quarantine uses the same lock to prove no
pre-intent publisher is active.

After `created`, the caller opens zero-byte `attempts/<attempt_id_hex>.lock` mode 0600 and holds
`flock(LOCK_EX|LOCK_NB)` from before model/tool execution until the terminal receipt is durable (for
`written`, through bundle/link/receipt publication). Lock contention is `already_started`. Recovery may
terminalize an intent only after acquiring the same lock non-blockingly and proving quiescence: the host
registry confirms `owner_instance_id` is dead/ended, or the experiment lease is `released`, `expired`, or
`revoked`. Non-experiment attempts use the host owner-death/ended check; no lease is required. A held lock
means the attempt is live and is never terminalized.

Before execution, publish `ctxvm-attempt-intent/v1` at `attempts/<attempt_id_hex>.json` with exactly
`schema`, `attempt_id`, `run_id`, `owner_instance_id`, `attempt`, `shape`, `started_at`, `profile_id`, and
`fencing_token`. `run_id` is null or `sha256:<32 hex>`; `owner_instance_id` is always `sha256:<32 hex>` and
matches the host execution owner (and the lease owner when `run_id` is non-null); `profile_id` is a
normalized id; `fencing_token` is null or a positive integer. A null `run_id` requires a null
`fencing_token`; a non-null `run_id` requires a positive token.
Intent publication uses the same create-if-absent protocol as receipts. The intent is the durable
proof that a bounded attempt started, even if the process crashes before any receipt exists.

Recovery requires one terminal receipt per intent. After checking final bundles and promotable temp
receipts, and only after the quiescence checks above, if an intent still has no receipt, recovery creates a
deterministic `rejected` receipt. It inherits `attempt_id`, `run_id`, `attempt`, and `shape` from the intent;
sets `rejection_reason=interrupted`, `rc=124`, `failed_gates=["attempt_interrupted"]`,
`auth_model_failure=false`, `model_provider_failure=false`, `unbound=0`, `rejected=1`, and all timings zero. `started_at=ended_at=intent.started_at`; recovery time appears only in verifier
`checked_at`, not in receipt identity. Counts come only from durable canonical records carrying that
`attempt_id`: `records_written=plan_attempts=selections=record_count`;
`dropped_records=count(records with dropped_pages)`;
`dropped_pages=page_opportunities=sum(len(dropped_pages))`; later-recall, later-scan, never-observed, and
ambiguous counts are zero because no verified bundle/join exists. Interrupted/rejected receipts are
accounting-only and excluded from metric denominators unless a written bundle exists. An intent without a
terminal receipt blocks aggregate reconciliation until recovery completes.

### 0.2 Durable publication

All receipts are private canonical JSON documents with mode 0600. Publication is create-if-absent:

1. write `attempts/.attempt-<attempt_id_hex>-<nonce>.tmp` or
   `receipts/.receipt-<attempt_id_hex>-<nonce>.tmp` with mode 0600, where `nonce` is 16 lowercase hex
   characters generated with `O_EXCL` semantics;
2. fsync the temp file;
3. atomically hard-link it to `attempts/<attempt_id_hex>.json` for an intent or
   `receipts/<attempt_id_hex>.json` for a receipt;
4. on `EEXIST`, compare the existing intent or receipt as above;
5. unlink the temp and fsync the target directory (`attempts/` or `receipts/`).

For `not_invoked`, `unbound`, and `rejected`, publish the receipt directly. For `written`:

1. stage the receipt and bundle members;
2. freeze the bundle with no-replace semantics;
3. publish `ctxvm-attempt-bundle-link/v1` at `attempt-bundles/<attempt_id_hex>.json` with exactly `schema`,
   `link_id`, `attempt_id`, `bundle_id`, and `receipt_id`, where
   `link_id = digest({attempt_id, bundle_id, receipt_id})`, using the same
   temp/fsync/hard-link/parent-fsync create-if-absent protocol as receipts;
4. publish the identical receipt bytes to the receipt store;
5. if link or receipt publication fails after bundle freeze, leave the bundle intact and recover the link
   and receipt from the immutable bundle; never create a conflicting rejected receipt.

There is at most one linked bundle per `attempt_id`. A second final bundle for the same attempt is
`bundle_conflict` and is never admitted. Link duplicates are idempotent only when `link_id` and the full
link core match; any conflict is `bundle_link_mismatch`. If a crash leaves exactly one unlinked final
bundle, recovery may create the link after verifying its manifest and embedded receipt; multiple unlinked
bundles block the attempt as `bundle_conflict`.

A `written` receipt without its bundle is incomplete/corrupt and is not admitted.

### 0.3 Receipt verifier and read API

`verify_receipt(path, store_root)` is pure and returns `ctxvm-receipt-verification/v1` with exactly
`schema`, `receipt_id`, `attempt_id`, `bundle_id`, `outcome`, `status`, `errors`, `warnings`, and
`checked_at`. `store_root` is mandatory for every outcome to verify the durable intent. `bundle_id` is null
for non-written outcomes. For `written`, the verifier also reads
`attempt-bundles/<attempt_id_hex>.json`, validates `link_id=digest({attempt_id,bundle_id,receipt_id})`, checks
its `receipt_id`, locates
`bundles/<attempt_id_hex>/<bundle_id_hex>/`, verifies that bundle with `verify_bundle(path, store_root)`,
and compares the embedded receipt bytes. A missing link/bundle is `incomplete`; mismatch or multiple
bundles is `invalid`. `status` is `valid`, `invalid`, or `incomplete`; `errors`/`warnings` use the D.5 entry
shapes and code enums. `read_receipt(store_root, attempt_id)` resolves the receipt and, for `written`, also
verifies its linked bundle; it never reads a live sidecar.

Exit codes: 0 valid; 1 invalid/conflict; 2 usage/I/O; 3 incomplete temp/recovery required.

Mandatory checks: exact schema/types/enums, canonical document bytes, `receipt_id` preimage, `attempt_id`
grammar, matching durable intent, canonical-record count reconciliation, outcome invariants,
`verify_receipt_timing()`, and duplicate-key reconciliation. `verify_receipt_timing(receipt)` requires
`started_at <= ended_at` and `total_ms = preflight_ms + attempt_ms + freeze_ms`; it is called during
existing-receipt preflight and temp-receipt promotion before any final publication. A skipped mandatory
check is invalid.

Outcome invariants:

- `not_invoked`: `plan_attempts=0`, `records_written=0`, `unbound=0`, `rejected=0`, all selection/drop counts
  zero, `freeze_ms=0`;
- `unbound`: `plan_attempts>=1`, `records_written=0`, `unbound>=1`, all selection/drop counts zero,
  `freeze_ms=0`;
- `rejected`: `rejection_reason` non-null and at least one of `rejected>=1`, non-empty `failed_gates`, or a
  terminal auth/model/route stop flag; `records_written` may be non-zero if failure followed durable
  records; `freeze_ms=0` when no bundle was frozen;
- `written`: `records_written>=1`, `rejection_reason=null`, and exactly one linked bundle containing
  byte-identical receipt bytes exists.

### 0.4 Admission, counters, and public policy

Non-written receipts are terminal accounted outcomes, not admissions. They never enter
`AttemptBundle.manifest.json`, because no bundle exists. Written receipts are included in their one linked
bundle and mirrored to the receipt store. `verify_bundle(path, store_root)` requires `store_root`, validates
the durable intent, attempt-bundle link, and receipt-store copy, and compares the embedded receipt bytes
and `receipt_id`. Recovery fills missing link/receipt copies from the verified bundle before admission.

Counters are reconciled only from durable intents, receipts, bundle links, canonical records, and admissions:

- `attemptsStarted`: distinct durable `attempt_id` values from intents;
- `attemptsNotInvoked`, `attemptsUnbound`, `attemptsRejected`, `attemptsWritten`: receipt outcomes;
- `attemptsAdmitted`: distinct `attempt_id` values with one linked bundle and a durable passing admission;
- selection/record/drop counts: canonical records reconciled against receipt counts.

No counter is read from `selection.jsonl` or a live sidecar. Non-written attempts contribute only aggregate
counts to public reporting; their receipts are never public-exported. Public per-attempt export remains
limited to `written` attempts with a passing admission.

`reconcile_run(store_root, run_id=None)` is pure and returns `ctxvm-run-reconciliation/v1` with exactly
`schema`, `reconciliation_id`, `run_id` (null or `sha256:<32 hex>`), `checked_at`, `counts`, `intent_ids`,
`receipt_ids`, `bundle_link_ids`, `record_ids`, `bundle_ids`, `admission_ids`, `errors`, and `warnings`.
`reconciliation_core` is the result without `reconciliation_id` and `checked_at`;
`reconciliation_id=digest(reconciliation_core)`. A non-null `run_id` selects that exact experiment; null
selects all non-experiment intents/receipts. `counts` has exactly `attempts_started`, `attempts_not_invoked`,
`attempts_unbound`, `attempts_rejected`, `attempts_written`, `attempts_admitted`,
`plan_attempts`, `records_written`, `selections`, `dropped_records`, `dropped_pages`, `page_opportunities`,
`later_tool_recall_opportunities`, `later_identifier_scan_opportunities`, `never_observed_opportunities`,
and `ambiguous_opportunities`; all are non-negative integers. Id arrays are sorted unique contract digests;
errors/warnings use D.5 shapes. Any intent without a terminal receipt, any receipt/bundle without a matching
intent, any attempt with multiple bundles, or any mismatch between receipts, links, canonical records,
bundles, and admissions is an error and blocks aggregate publication.

### 0.5 Recovery and conflicts

Recovery scans `attempts/.attempt-*.tmp`, `receipts/.receipt-*.tmp`, `bundles/.staging-*`,
`attempt-bundles/.attempt-bundle-*.tmp`, `records/.record-*.tmp`, `admissions/.admission-*.tmp`,
`quarantine/.pending-*.tmp`, `quarantine/.marker-*.tmp`, `quarantine/conflicts/.conflict-*.tmp`,
`quarantine/conflicts/unresolved/.unresolved-*.tmp`, `quarantine/conflicts/meta/.meta-*.tmp`,
`quarantine/conflicts/meta-invalid/*/`, final intents, final receipts, final bundles, bundle links,
canonical records, admissions, and quarantine markers. Temp artifacts are never terminal. Recovery order is:

1. inventory and preflight all final intents, receipts, bundles, links, canonical records, and admissions
   before publishing anything: every receipt/bundle/record/admission must have a matching durable intent;
   for collector intents, recompute `attempt_id=digest({run_id,attempt,shape})`; validate every canonical
   record's D.1 schema, inner-row schema, record-id preimage, attempt/session-context binding, and duplicate
   cores; every admission must match its one linked bundle and written receipt; an existing receipt must
   match any bundle's embedded `receipt_id` and core;
2. validate final intents, every existing receipt's schema/core/outcome, `verify_receipt_timing()`, and counts
   against canonical records, every admission, and final bundles with `verify_bundle_internal()` (including embedded-receipt
   counts versus bundled `records/**`); compare each bundle's bundled record-id/digest set with the canonical
   store record set for that `attempt_id` using `verify_bundle_record_set(path, store_root)`; any failure
   blocks all publication;

**PRE-PUBLICATION RECORD-SET GATE:** no link or receipt may be written unless
`verify_bundle_record_set(path, store_root)` returns exact bundled/store equality for every final bundle.

3. for each written final bundle, create the missing attempt-bundle link only when exactly one unlinked
   final bundle exists and the preflight found no intent/receipt/link conflict; multiple unlinked bundles are
   `bundle_conflict`;
4. extract and publish written receipts from linked bundles before considering interrupted terminalization;
5. for a complete temp non-written receipt, first acquire the attempt lock non-blockingly, prove
   owner/lease quiescence, validate its schema, `receipt_id`, intent match, outcome invariants,
   `verify_receipt_timing()`, and counts against durable canonical records for that `attempt_id`; any mismatch is `receipt_mismatch` and recovery
   quarantines the temp with `reason=invalid_temp` and
   `operator_id_hash=digest("ctxvm-recovery/v1")`, recording action `temp_quarantined`; a valid temp may
   instead be hard-linked to the final receipt path and fsynced, after which it may be unlinked; a temp
   `written` receipt is never promoted without its already-final linked bundle;
6. for intents still lacking receipts, acquire the attempt lock non-blockingly and prove lease/owner
   quiescence, then create the deterministic `rejected/interrupted` receipt from §0.1; a held lock leaves
   the attempt live and unresolved;
7. validate final receipts and reconcile records/admissions.

Recovery publishes nothing for an orphan or conflicting artifact. Conflicting duplicates are rejected
without overwrite. Recovery never deletes raw evidence and never mutates a frozen intent, receipt, link, or
bundle.

### 0.6 Temp quarantine and recovery result

A temp artifact is resolved either by successful durable promotion (an identical final artifact exists and
is fsynced before the staging temp is unlinked) or by explicit operator quarantine. Recovery never deletes
evidence; normal commit cleanup may unlink only a temp whose identical final artifact is already durable.

```bash
python3 tools/verify-attempt-bundle.py --quarantine-temp TEMP_PATH \
  --store-root STORE_ROOT --reason REASON [--host-quiescent] [--json]
```

`TEMP_PATH` must resolve inside `STORE_ROOT`, match an allowed temp pattern containing `attempt_id`, and
contain no symlink. If a matching intent exists, the tool parses `attempt_id`, acquires
`attempts/<attempt_id_hex>.lock` non-blockingly, and proves the same owner/lease quiescence as §0.1 before
touching the temp; a held lock returns `live_attempt` and moves nothing. If no intent exists, only
`reason=orphan_temp` may proceed without an attempt lock. For `.attempt-*.tmp`, the tool must acquire
`attempts/.publish.lock` non-blockingly and verify no final intent exists; a held publish lock returns
`live_attempt` and moves nothing. For pre-intent quarantine, `.publish.lock` is held through final-marker
durability, so no final intent can appear between the orphan check and quarantine completion. Lock order is
`.publish.lock` then `quarantine/.lock`; for existing intents it is the attempt lock then `quarantine/.lock`.
Other orphan temp types are `quarantine_conflict` until the operator stops the host and passes
`--host-quiescent`; the flag is forbidden when a matching intent exists. `REASON` is one of
`operator_resolved`, `invalid_temp`, `orphan_temp`, or `conflict_temp`.
`artifact_id=digest(original_relative_path)`. Quarantine is crash-atomic:

1. write `quarantine/.pending-<artifact_id_hex>-<nonce>.tmp`, fsync it, and hard-link it create-if-absent to
   `quarantine/<artifact_id_hex>.pending.json`; compare on `EEXIST`, unlink the temp, and fsync `quarantine/`;
   the pending marker has `ctxvm-quarantine-pending/v1` with exactly `schema`, `artifact_id`,
   `target_name_hash`, `reason`, `quarantined_at`, and `operator_id_hash`;
2. create `quarantine/<artifact_id_hex>/` mode 0700 if absent and fsync `quarantine/`;
3. move the temp with no-replace semantics to `quarantine/<artifact_id_hex>/<basename>` and fsync the source
   directory, target directory, and `quarantine/`;
4. write `quarantine/.marker-<artifact_id_hex>-<nonce>.tmp`, fsync it, and hard-link it create-if-absent to
   `quarantine/<artifact_id_hex>.json`; compare on `EEXIST`, unlink the temp, and fsync `quarantine/`; the
   final marker has `ctxvm-quarantine-marker/v1` with exactly `schema`, `artifact_id`,
   `original_name_hash`, `reason`, `quarantined_at`, and `operator_id_hash`;
5. retain the pending marker as audit state and hold the attempt lock through final-marker durability.

If a pending marker already exists, retries reuse its `reason`, `quarantined_at`, and `operator_id_hash`;
different supplied values are `quarantine_conflict`, not an overwrite. The final marker copies those same
values. Marker publication and recovery hold zero-byte `quarantine/.lock` with `flock(LOCK_EX|LOCK_NB)`.
Recovery scans `.pending-*.tmp` and `.marker-*.tmp`: a valid marker temp is hard-linked create-if-absent to
its corresponding final pending/final marker, fsynced, and then unlinked; an identical existing marker is a
no-op. An invalid/conflicting marker temp has `temp_name_hash=digest(temp_basename)` and is moved to
`quarantine/conflicts/<artifact_id_hex>/<temp_name_hash>/<basename>`. Its conflict marker is published at
`quarantine/conflicts/<artifact_id_hex>/<temp_name_hash>.json` using a
`.conflict-<artifact_id_hex>-<temp_name_hash>-<nonce>.tmp` file, fsync, create-if-absent hard-link,
`EEXIST` comparison, temp unlink, and parent-directory fsync. The marker has
`ctxvm-quarantine-conflict/v1` with exactly `schema`, `artifact_id`, `temp_name_hash`, `reason` (const
`marker_conflict`), `quarantined_at`, and `recovery_run_id`. Each conflicting temp therefore has a unique
durable marker path. Recovery also scans `quarantine/conflicts/.conflict-*.tmp` and moved conflict targets.
A valid conflict-marker temp is published to its unique final conflict marker with the same
create-if-absent/fsync/unlink protocol; a moved target without a marker gets its deterministic conflict
marker. An invalid conflict-marker temp enters the unresolved protocol:

1. move it to `quarantine/conflicts/unresolved/<unresolved_id>/<basename>`, where
   `unresolved_id=digest(original_relative_temp_path)`;
2. write `.unresolved-<unresolved_id>-<nonce>.tmp`, fsync, hard-link create-if-absent to
   `quarantine/conflicts/unresolved/<unresolved_id>.json`, compare on `EEXIST`, unlink temp, and fsync the
   parent; the marker is `ctxvm-quarantine-unresolved/v1` with exactly `schema`, `unresolved_id`,
   `temp_name_hash`, `reason` (const `invalid_conflict_temp`), `quarantined_at`, and `recovery_run_id`;
3. recovery scans `.unresolved-*.tmp` and moved unresolved targets; a valid temp is promoted, and a target
   without a marker gets that marker.

An invalid unresolved-marker temp enters the meta protocol:

1. move it to `quarantine/conflicts/meta/<meta_id>/<basename>`, where
   `meta_id=digest(original_relative_temp_path)`;
2. generate `ctxvm-quarantine-meta/v1` solely from the path, with exactly `schema`, `meta_id`,
   `temp_name_hash`, `reason` (`invalid_unresolved_temp` or `invalid_meta_temp`), `quarantined_at`, and
   `recovery_run_id`; publish it at `quarantine/conflicts/meta/<meta_id>.json` through a
   `.meta-<meta_id>-<nonce>.tmp` create-if-absent/fsync/hard-link protocol;
3. recovery scans `.meta-*.tmp` and moved meta targets; a valid temp is promoted, and a target without a
   marker gets the deterministic marker generated from its path;
4. an invalid meta-marker temp is moved to `quarantine/conflicts/meta-invalid/<meta_id>/<basename>` and
   receives the same deterministic meta marker with `reason=invalid_meta_temp`; because marker content is
   generated from the path rather than parsed from the temp, recovery can always finish publication.

Conflict-quarantine crash artifacts therefore always have a terminal resolution path.
`target_name_hash=digest(basename)`; `original_name_hash=digest(original_basename)`; hashes are contract
digests; timestamps use B.1. Identical repeated markers are no-ops; conflicting markers are
`quarantine_conflict`. Recovery finalizes an interrupted quarantine: pending+temp retries the move;
pending+target writes the final marker; final marker+target means resolved. A target conflict fails without
overwrite. `--quarantine-temp --json` emits `ctxvm-quarantine-result/v1` with exactly `schema`,
`artifact_id`, `status` (`quarantined` or `failed`), `quarantined_at`, `errors`, and `warnings`; exit 0/1/2.

`--recover --json` writes `ctxvm-recovery-result/v1` with exactly `schema`, `recovery_run_id`,
`recovery_nonce`, `recovery_id`, `status`, `started_at`, `finished_at`, `actions`, `quarantined`,
`reconciled_run_ids`, `errors`, and `warnings`. `recovery_nonce` is 16 lowercase hex characters generated
at recovery start. `recovery_run_id=digest({started_at,store_root_id,recovery_nonce})`, where
`store_root_id=digest(canonical_absolute_store_root)`; it is available before recovery actions, cannot
collide across same-millisecond recoveries, and is used in quarantine-conflict markers.
`status` is `complete`, `incomplete`, or `failed`. `actions` entries have exactly `kind` and `id`; kind is
`bundle_linked`, `receipt_published`, `temp_promoted`, `temp_quarantined`, `intent_terminalized`,
`admission_published`, or `counter_reconciled`, and id is a contract digest. Actions are deduplicated and sorted by `(kind,id)`.
`bundle_linked`, `receipt_published`, `temp_promoted`, and `temp_quarantined` use their respective
link/receipt/artifact ids; `admission_published` uses its admission id; `intent_terminalized` uses the new
receipt id; `counter_reconciled` uses `reconciliation_id`. `quarantined` contains artifact-id contract
digests; `reconciled_run_ids` contains sorted unique elements that are either null (non-experiment scope) or
`sha256:<32 hex>` run ids, with null first. `errors`/`warnings` use D.5 shapes.
`recovery_id=digest({recovery_run_id,started_at,finished_at,status,actions,quarantined,
reconciled_run_ids,errors,warnings})`.

Recovery exits 0 only for `complete`; 3 for `incomplete` (live attempt, unresolved temp, or recoverable
missing evidence); 1 for `failed` (orphan, conflict, or mandatory validation failure); 2 for usage/I/O.

## A. Raw identity and public-export privacy

### A.1 PageKey persistence

`ctxvm-page-key/v1` is **memory-only** in Step 1. It is never written to:

- canonical shadow records;
- `selection.jsonl`;
- private or public bundle members;
- receipts;
- verifier output;
- admission records.

The exact `logical_ref` may exist in the private xCABI trace as required by the wire. Public trace projections
replace it with `page_id` and `logical_ref_hash`. The private bundle may retain the raw trace; the public
bundle is a separate redacted projection.

If private PageKey persistence is later required for crash recovery, it needs a new schema and privacy ruling.
Step 1 recovery uses the immutable trace declaration, not a persisted raw-ref index.

### A.2 Private bundle versus public export bundle

The immutable private `AttemptBundle` plus its bound durable intent, attempt-bundle link, and receipt-store
copy are the verification inputs. Mutable live files are never inputs. A public export is a **new bundle**,
created only after a passing admission record exists. It never mutates or reuses the private bundle id.

`ctxvm-public-export/v1` has a `public_manifest_core` with exactly `schema`, `source_bundle_id`,
`source_admission_id`, `session_key`, `projection_version`, `created_at`, and `members`. The final public
manifest adds `public_bundle_id`. `source_bundle_id`, `source_admission_id`, and `session_key` are contract
digests; `projection_version` is a semantic version pinned by the export projector.
`source_admission_id` identifies the private admission; the public member carries that id as
`source_admission_id` and never copies private warning/error paths. Members are sorted by path and use the
same `{path, bytes, sha256, required, visibility}` shape as private manifests, with visibility const
`public`. The public manifest excludes itself from `members`.

```text
public_bundle_id = sha256(canonical_json_bytes(public_manifest_core))
```

The public manifest core omits `public_bundle_id`; the final public manifest adds it. Public and private
bundle ids are independent; the source links provide provenance.

`verify_public_export(public_path, private_bundle_path, private_admission_path, store_root)` is mandatory
before publication. It checks:

- the private bundle passes `verify_bundle(path, store_root)` and its recomputed id equals
  `source_bundle_id`;
- the private admission is durable, passing/admissible, and its recomputed `admission_id` equals
  `source_admission_id`;
- `private_admission.bundle_id == source_bundle_id == public_admission.bundle_id`;
- `private_admission.admission_id == source_admission_id == public_admission.source_admission_id`;
- every public projection is regenerated deterministically by the pinned `projection_version` from the
  verified private members and matches the public member bytes/digests exactly;
- the included public admission has `status=pass`, `admissible=true`, no errors, and all mandatory checks
  passing;
- every public member validates against its declared public schema;
- `public_manifest_core.session_key`, `coverage.public.json.session_key`, every
  `shadow-delta.public.jsonl.session_key`, and the private `session-context.json` session key used to build
  the export are identical;
- no forbidden raw field or path appears in any public member;
- public member digests and the public bundle digest match.

Public export exits 0 only when all checks pass; otherwise exit 1. Usage/I/O errors exit 2. A public bundle
without a passing source admission is invalid and must not be published. `verify_public_bundle()` alone
checks internal public integrity only; provenance requires `verify_public_export()` with both private source
artifacts. Public export finalization uses the same create-if-absent/no-replace rule as private bundles.

Required public members are:

- `trace.public.jsonl` — `ctxvm-trace-public/v1`;
- `coverage.public.json` — `ctxvm-coverage-public/v1`;
- `shadow-delta.public.jsonl` — `ctxvm-shadow-selection-public/v1`;
- `route-proof.json` — already content-free under B.4;
- `effective-config.json` — already content-free under B.5;
- `receipt.json` — already content-free under B.3;
- `fixture-manifest.public.json` — `ctxvm-fixture-manifest-public/v1` (collector bundles only);
- `admission.public.json` — `ctxvm-attempt-admission-public/v1`, a redacted projection of the passing private
  admission;
- `manifest.json` — `ctxvm-public-export/v1`.

Raw trace, coverage, shadow delta, fixture files, prompt, stdout, stderr, and `session-context.json` are never
public members.

Every private bundle additionally requires `session-context.json` containing the exact
`ctxvm-session-context/v1` object and `records/<record_id_hex>.json` members containing the exact canonical
record envelopes for that attempt. The verifier parses the context, recomputes `session_context_hash`, and
compares it with the manifest, route proof, bundled canonical records, and effective config. It never reads
the mutable external session store. Collector bundles also require private `prompt.txt` and raw `fixtures/**`; raw
`fixture-manifest.json` remains private.

Bundle finalization is create-if-absent: the staging directory is atomically renamed to a final path only
if that path does not already exist. Implementations must use a no-replace rename primitive or an
equivalent lock-plus-existence protocol; a plain overwriting rename is forbidden. An existing final bundle
is compared by `bundle_id` and member digests, never replaced.

### A.3 Public trace projection

`ctxvm-trace-public/v1` is JSONL. Every row has exactly `schema`, `type`, `ts`, and `turn`, plus the
type-specific fields below. Unknown event types are omitted, never passed through.

| event type | additional exact fields |
|---|---|
| `session.open` | `agent_id_hash` digest, `model` public model id, `provider` public provider id, `budget_tokens` positive integer, `tokenizer_id` public tokenizer id, `environment_id_hash` digest |
| `page.declare` | `page_id` digest, `logical_ref_hash` digest, `content_hash` 8-hex wire hash, `kind` enum, `tokens` non-negative integer |
| `page.render` | `page_id` digest, `mode` enum, `tokens` non-negative integer |
| `page.evict` | `page_id` digest, `stub_hash` digest |
| `call.start` | `call_id_hash` digest, `tool` enum, `call_index` non-negative integer |
| `call.end` | `call_id_hash` digest, `status` enum, `latency_ms` non-negative integer, `input_tokens` non-negative integer, `output_tokens` non-negative integer |
| `page.fault` | `page_id` digest, `source` enum |

`kind` is `file`, `tool_result`, `summary`, `image_ref`, or `unknown`; `mode` is `full`, `stub`, or `unknown`;
`status` is `ok`, `error`, or `unknown`; `source` is `tool_recall`, `identifier_scan`, or `unknown`.

`page_id` uses the historical derived-id rule. `logical_ref_hash = sha256(canonical_json_bytes(logical_ref))`.
`*_id_hash = sha256(canonical_json_bytes(exact_source_id))`;
`stub_hash = sha256(canonical_json_bytes(stub_text))`. `tool` is allowlisted to `read_file`, `search_files`,
`write_file`, `run_command`, or `unknown`. `kind`, `mode`, `status`, and `source` use finite allowlists;
unknown values become `unknown`. No args, bodies, prompts, answers, paths, raw refs, raw ids, or stub text
are exported. This projection is an audit view, not a replay source.

### A.4 Public coverage and fixture projections

`ctxvm-coverage-public/v1` has exactly `schema`, `session_key`, `plugin_version`, `host_build`,
`trace_digest`, `shadow_records`, `shadow_selections`, `shadow_write_failures`, `schema_errors`,
`replay_divergences`, `checker_errors`, `route_exact`, `fallback_active`, and `request_unchanged`. All counts
are non-negative integers; flags are booleans; digests use B.1 grammar.

Raw `fixture-manifest.json` is private. `ctxvm-fixture-manifest-public/v1` has exactly `schema`, `shape`,
`prompt_sha256`, and `files`; each file has exactly `file_id` (contract digest), `sha256` (bare 64-hex fixture
digest), and `bytes` (non-negative integer). `file_id = sha256(canonical_json_bytes(path))`. Raw fixture
paths, workspace paths, prompt bytes, and file bytes are never public.

### A.5 Public shadow projection

`ctxvm-shadow-selection-public/v1` has exactly `schema`, `session_key`, `turn`, `call_index`, `ts`,
`policy`, `budget_tokens`, `resident_tokens`, `floor_tokens`, `dropped_tokens`, `dropped_pages`,
`repositioned_pages`, `selection_hash`, `prefix_hash`, `trigger`, `request_unchanged`, and `policy_applied`.
`policy` has exactly `name` (const `keep-law`), `version_hash` (contract digest of the private policy
version), and `mode` (`fresh` or `stable`). Page entries have exactly `page_id`, `tokens`, and allowlisted
`kind`. All other types match the private schema. No raw logical ref or PageKey document is present. The
projection is generated from the verified private delta and is never used as a verification input.

### A.6 Prompt snapshot

Collector bundles require a private `prompt.txt` member containing the exact UTF-8 prompt bytes, with no
added newline or other transformation. `prompt_sha256` is a contract digest over exactly those bytes. The
prompt is never public; the public fixture manifest contains only its hash.

### A.7 Public admission projection

`ctxvm-attempt-admission-public/v1` has exactly `schema`, `source_admission_id`, `bundle_id`,
`verifier_version`, `contract_version`, `verified_at`, `status`, `admissible`, `checks`, `error_codes`,
`warning_codes`, and `recovery_required`.

- `source_admission_id`, `bundle_id`, and all digests use B.1;
- `status` is const `pass`; `admissible` is const true; `recovery_required` is const false;
- `checks` contains only `{id, status, mandatory}` with status const `pass` for mandatory checks;
- `error_codes` is an empty sorted unique array;
- `warning_codes` is a sorted unique array drawn from `mirror_failed`, `optional_stdout_missing`,
  `optional_stderr_missing`, `timing_skew`, or `legacy_projection`, and contains no paths or messages.

Private admission error/warning paths and messages are never copied into the public projection.

## B. Exact nested schema typing

### B.1 Digest and identifier grammars

| field | grammar |
|---|---|
| contract digest (`bundle_id`, `public_bundle_id`, `receipt_id`, `admission_id`, `record_id`, `session_key`, `session_context_hash`, `file_id`, `logical_ref_hash`, all `*_id_hash`, config/policy/selection/prefix/trace/stub hashes) | `^sha256:[0-9a-f]{64}$` |
| wire PageId `content_hash` | `^sha256:[0-9a-f]{8}$` |
| `run_id`, `owner_instance_id` | `^sha256:[0-9a-f]{32}$` |
| fixture file `sha256` | `^[0-9a-f]{64}$` (inherited collector format, no prefix) |
| `prompt_sha256` | contract digest `^sha256:[0-9a-f]{64}$` |
| normalized string | Unicode NFC, 1–256 UTF-8 bytes, no Unicode control characters (category Cc), no leading/trailing whitespace; not used for public model/provider/tokenizer fields |
| public model id | `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}(?::[A-Za-z0-9._-]{1,64})?(?:/[A-Za-z0-9][A-Za-z0-9._-]{0,127}(?::[A-Za-z0-9._-]{1,64})?)?$`; at most one slash, no URL/credential/path syntax |
| public provider id | `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`; no path separators or URL/credential characters |
| public tokenizer id | `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`; no path separators or URL/credential characters |
| normalized id | normalized string plus no `/`, `\\`, and not `.` or `..` |
| `host_build` | `^git:[0-9a-f]{40}$` |
| semantic version | `^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$`; prerelease/build omitted in Step 1 |
| timestamp | RFC 3339 UTC, exactly millisecond precision, `Z` suffix |
| generation/fencing token | integer 1..2^63-1; booleans invalid |
| token/count/byte values | integer 0..2^63-1; booleans invalid; budget must be >0 |

`canonical_json_bytes(value)` is a C3-equivalent canonical form with these exact rules:

- UTF-8, no BOM, no insignificant whitespace, separators `,` and `:`, no trailing LF;
- object keys sorted by Unicode scalar-value code-point order, not locale or UTF-16 order;
- duplicate object keys are rejected before serialization;
- strings use JSON escapes only for `"` (`\"`), `\` (`\\`), backspace (`\b`), form feed (`\f`), newline
  (`\n`), carriage return (`\r`), tab (`\t`), and other U+0000–U+001F controls as lowercase `\u00xx`;
- all other Unicode characters are emitted directly as UTF-8, never `\u`-escaped; `/` is not escaped;
- unpaired surrogates and any string that cannot encode as strict UTF-8 are rejected;
- numbers are integers only in Step 1: decimal ASCII, no leading zeros, no `-0`, no fraction or exponent;
- arrays preserve order; booleans and null use lowercase JSON literals.

Persisted canonical JSON documents append one LF after these bytes. Hash preimages omit that LF.
`digest(value) = "sha256:" + sha256(canonical_json_bytes(value)).hexdigest()`.
`digest_bytes(value) = "sha256:" + sha256(value).hexdigest()` for exact byte artifacts such as prompts.

### B.2 SessionContext and PageKey exact fields

`ctxvm-session-context/v1` has exactly `schema`, `session_id`, `profile_id`, `run_id`, `generation`,
`fencing_token`, and `effective_config_hash`. `schema` is const; ids use the normalized-id grammar;
`run_id` is null or `sha256:<32 hex>`; generation/fencing use the bounds above; the config hash is a contract
digest.

`ctxvm-page-key/v1` has exactly `schema`, `logical_ref`, and `content_hash`. `schema` is const;
`logical_ref` is a non-empty UTF-8 string of at most 64 KiB with no NUL; `content_hash` uses the 8-hex wire
grammar. The document is memory-only under addendum A.

### B.3 Receipt counts, timings, and outcomes

`ctxvm-attempt-receipt/v1` has exactly these fields:

| field | type |
|---|---|
| `schema` | const `ctxvm-attempt-receipt/v1` |
| `receipt_id` | contract digest |
| `attempt_id` | contract digest; durable store key defined in §0.1 |
| `run_id` | null or `sha256:<32 hex>` experiment lease id |
| `attempt` | integer 1..2^31-1 |
| `shape` | enum `read-once-pressure`, `deliberate-later-reread`, `dependency-chain` |
| `outcome` | enum `not_invoked`, `unbound`, `rejected`, `written` |
| `rejection_reason` | null or enum `writer_lock_busy`, `invalid_session_context`, `stale_generation`, `lease_missing`, `lease_stale`, `page_key_missing`, `page_id_collision`, `shadow_schema`, `bundle_freeze`, `preflight`, `auth_model`, `model_provider`, `route_mismatch`, `io_error`, `interrupted` |
| `started_at`, `ended_at` | timestamp |
| `rc` | integer 0..255 |
| `auth_model_failure`, `model_provider_failure` | boolean |
| `failed_gates` | sorted unique array of gate codes defined below |
| `counts` | object defined below |
| `timings` | object defined below |

`counts` has exactly:

| key | type |
|---|---|
| `plan_attempts` | non-negative integer |
| `records_written` | non-negative integer |
| `unbound` | non-negative integer |
| `rejected` | non-negative integer |
| `selections` | non-negative integer |
| `dropped_records` | non-negative integer |
| `dropped_pages` | non-negative integer |
| `page_opportunities` | non-negative integer |
| `later_tool_recall_opportunities` | non-negative integer |
| `later_identifier_scan_opportunities` | non-negative integer |
| `never_observed_opportunities` | non-negative integer |
| `ambiguous_opportunities` | non-negative integer |

`timings` has exactly `preflight_ms`, `attempt_ms`, `freeze_ms`, and `total_ms`, all non-negative integers.
`freeze_ms` covers member staging and validation before the final no-replace rename; final rename/parent-fsync
duration is diagnostic only. `total_ms = preflight_ms + attempt_ms + freeze_ms`. `started_at <= ended_at`;
for interrupted receipts both equal the intent timestamp and all timings are zero. Verifier time is not in
the immutable receipt.

`failed_gates` values are exactly `trace_schema`, `replay`, `coverage`, `shadow_schema`, `session_purity`,
`route`, `fallback`, `config`, `lease`, `fixture`, `writer`, `bundle_freeze`, and `attempt_interrupted`. Auth/model and route-provider
stop flags remain separate booleans and are not duplicated in this array.

`receipt_id = digest(receipt_core)`, where `receipt_core` is the receipt object without `receipt_id`.
The receipt does not contain `bundle_id`; this avoids a circular digest because the manifest hashes the
receipt member. The separate admission record links the final bundle id.

Outcome semantics are terminal and apply to the durable receipt:

- `not_invoked`: no selection callback occurred;
- `unbound`: callback occurred but no valid SessionContext;
- `rejected`: validation/authorization failed; `rejection_reason` is non-null;
- `written`: required bundle members and receipt were durably frozen; `rejection_reason` is null.

For `not_invoked` and `unbound`, `rejection_reason` is null. `rejection_reason` is never a free-form string.
Every outcome is persisted under §0; only `written` also has a bundle/admission path.

`admitted` is not a receipt outcome; see addendum C.

### B.4 Route proof and lease proof

`ctxvm-route-proof/v1` has exactly:

| field | type |
|---|---|
| `schema` | const `ctxvm-route-proof/v1` |
| `session_context_hash` | contract digest |
| `requested_model`, `observed_model` | public model id |
| `requested_provider`, `observed_provider` | public provider id |
| `source` | enum `session_store`, `gateway_status`, `request_hook`, `runner_receipt` |
| `exact_match` | boolean |
| `fallback_active` | boolean |
| `host_build` | `git:<40 hex>` |
| `plugin_version` | semantic version |
| `lease_proof` | null or object below |

`lease_proof` has exactly `run_id` (`sha256:<32 hex>`), `owner_instance_id` (`sha256:<32 hex>`),
`fencing_token` (integer 1..2^63-1), `verified_at` (timestamp), `host_build` (`git:<40 hex>`), and
`status_at_verification` (const `active`). For experiment bundles it is mandatory and must match the
manifest lease id and SessionContext token. For non-experiment bundles it must be null.

### B.5 Effective configuration values

`effective-config.json` has exactly `schema`, `session_context_hash`, `values`, `ordered_values`, and
`effective_config_hash`. `values` has exactly these 16 named fields; `ordered_values` is the array of their
values in this order:

| index | name | type |
|---:|---|---|
| 1 | `session_context_schema` | const `ctxvm-session-context/v1` |
| 2 | `host_capability_schema` | const `ctxvm-host-capabilities/v1` |
| 3 | `resolver_version` | semantic version |
| 4 | `host_build` | `git:<40 hex>` |
| 5 | `plugin_version` | semantic version |
| 6 | `profile_id` | normalized id |
| 7 | `engine` | enum `compressor`, `ctxvm` |
| 8 | `budget_tokens` | integer 1..2^31-1 |
| 9 | `selection_mode` | enum `fresh`, `stable` |
| 10 | `shadow_selection` | boolean |
| 11 | `stub_mode` | enum `off`, `recoverable` |
| 12 | `trace_dir_id` | contract digest of canonical absolute trace path |
| 13 | `hook_timeout_ms` | integer 0..2^31-1 |
| 14 | `hook_dispatch_mode` | enum `inline`, `bounded_worker` |
| 15 | `fallback_provider_digest` | null or contract digest |
| 16 | `fallback_model_digest` | null or contract digest |

`trace_dir_id = sha256(canonical_json_bytes(canonical_absolute_trace_path))`; the raw path is not exported.
Empty fallback lists map to null. `fallback_provider_digest` hashes the sorted unique array of public
provider ids. `fallback_model_digest` hashes the sorted unique array of public model ids, including
namespaced ids with one `/`; normalized-id grammar is not used for model fallback values.
Timeout conversion uses decimal arithmetic: parse seconds exactly, multiply by 1000, and require an integral
result; binary-float rounding is not accepted.

### B.6 Manifest core and bundle-id preimage

`manifest_core` has exactly:

```json
{
  "schema": "ctxvm-attempt-bundle/v1",
  "created_at": "<timestamp>",
  "attempt_id": "sha256:<64 hex>",
  "receipt_id": "sha256:<64 hex>",
  "session_context_hash": "sha256:<64 hex>",
  "experiment": false,
  "verifier_version": "1.0.0",
  "lease_id": null,
  "generation": 1,
  "members": [
    {
      "path": "trace.jsonl",
      "bytes": 123,
      "sha256": "sha256:<64 hex>",
      "required": true,
      "visibility": "private"
    }
  ]
}
```

Member `path` is a unique safe relative POSIX path: no absolute path, `..`, `.` or empty segments,
backslash, control characters, or trailing slash. Paths are Unicode NFC and unique after normalization.
Members are sorted lexicographically by path. In a private bundle, `visibility` is const
`private`; public projections do not appear in the private bundle. `attempt_id` and `receipt_id` are
contract digests matching the embedded receipt. `experiment` is a boolean discriminator.
`verifier_version` is the semantic version pinned by the bundle; a different verifier returns
`unsupported_version` and cannot admit it. `lease_id` is null when `experiment=false`; otherwise it is a
`sha256:<32 hex>` run id and must equal the SessionContext/route-proof lease id. `generation` is an integer
1..2^63-1. `members` lists every bundle member
**except `manifest.json` itself**; the manifest is self-describing and cannot hash its own bytes.
`receipt.json` is included normally because it carries `receipt_id`, not `bundle_id`.

```text
bundle_id = sha256(canonical_json_bytes(manifest_core))
manifest.json = canonical_json(manifest_core + {"bundle_id": bundle_id}) + LF
```

The bundle-id preimage excludes `bundle_id` and excludes the trailing LF.

### B.7 Fixture manifest

`ctxvm-fixture-manifest/v1` has exactly `schema`, `shape`, `prompt_sha256`, and `files`.

- `shape` uses the receipt shape enum;
- `prompt_sha256` hashes the exact UTF-8 prompt bytes with no added newline;
- `files` is a lexicographically sorted array of `{path, sha256, bytes}`;
- `path` is validated **before any copy** with the safe-relative-path grammar in B.6: non-empty relative
  POSIX path, no absolute path, `..`, `.` or empty segments, backslash, control characters, or trailing
  slash; paths are Unicode NFC and unique after normalization; symlinks that escape the workspace are
  rejected;
- fixture `sha256` uses the bare 64-hex collector grammar;
- `bytes` is the exact snapshot byte count.

Mapping from `ctxvm-shadow-fixtures/v1`:

1. select the attempt's shape object and validate `workspace` and every `files[].path` before reading or
   copying;
2. copy the exact prompt bytes to `prompt.txt` and compute `prompt_sha256` over those bytes;
3. copy each validated `files[].path` and `sha256`;
4. add `bytes` from the frozen snapshot;
5. store raw files under `fixtures/<path>` and never export them publicly.

### B.8 Host capabilities and lease enums

`ctxvm-host-capabilities/v1` has exactly the fields below:

| field | type |
|---|---|
| `schema` | const `ctxvm-host-capabilities/v1` |
| `host_build` | `git:<40 hex>` |
| `contract_version` | semantic version |
| `resolved_at` | timestamp |
| `select_context_session_id` | capability enum |
| `hook_timeout_ms` | integer 0..2^31-1 |
| `hook_dispatch_mode` | enum `inline`, `bounded_worker` |
| `trace_dir_binding` | capability enum |
| `observer_lifecycle` | capability enum |
| `structured_status` | capability enum |
| `experiment_lease` | capability enum |

Capability enum values are exactly `supported`, `unsupported`, or `unknown`. Unknown capabilities fail
closed for evidence.

`ctxvm-experiment-lease/v1` has exactly `schema`, `run_id`, `profile_id`, `owner_instance_id`,
`fencing_token`, `issued_at`, `expires_at`, and `status`. `status` is one of `active`, `released`, `expired`,
or `revoked`. Example:

```json
{
  "schema": "ctxvm-experiment-lease/v1",
  "run_id": "sha256:0123456789abcdef0123456789abcdef",
  "profile_id": "w8-shadow",
  "owner_instance_id": "sha256:fedcba9876543210fedcba9876543210",
  "fencing_token": 1,
  "issued_at": "2026-11-29T09:00:00.000Z",
  "expires_at": "2026-11-29T10:00:00.000Z",
  "status": "active"
}
```

## C. Immutable receipt and separate admission record

Step 1 uses an immutable receipt for every attempt and a separate immutable admission for written bundles:

1. every terminal outcome is persisted under §0;
2. only `written` attempts freeze an `AttemptBundle` containing the identical receipt bytes;
3. the verifier emits a separate immutable pass/fail admission linked by `bundle_id`;
4. bundle and receipt digests never change after finalization.

`verify_bundle_internal(path)` validates only the immutable bundle: manifest, members, digests, embedded
receipt exact schema/core, `outcome=written`, `rejection_reason=null`, timings, manifest `attempt_id`/
`receipt_id` binding, and counts against bundled `records/**`; canonical-record D.1 schema, record-id
preimages, attempt/session binding, and inner-row schema; trace/replay/coverage/shadow; route/config/lease
facts; and byte identity. It does not require external store state and is the only verifier recovery may
use before a link or receipt-store copy exists. `verify_bundle(path, store_root)` performs internal
validation plus durable intent, attempt-bundle link, receipt-store checks, and exact comparison of bundled
`records/**` with the canonical store records for that `attempt_id`; only this full verifier can produce an
admission.

`verify_bundle_record_set(bundle_path, store_root)` is pure and compares the bundle's `records/**`
`record_id → sha256` map with the canonical store map for the bundle's `attempt_id`. Missing, extra, or
mismatched records return `canonical_record_mismatch`; it requires no link or receipt-store copy and is
mandatory before recovery publishes either.

`ctxvm-attempt-admission/v1` has exactly:

| field | type |
|---|---|
| `schema` | const `ctxvm-attempt-admission/v1` |
| `admission_id` | contract digest |
| `bundle_id` | contract digest |
| `verifier_version` | semantic version |
| `contract_version` | const `ctxvm-attempt-bundle/v1` |
| `verified_at` | timestamp |
| `status` | enum `pass`, `fail`; incomplete is verifier-only and never persisted as an admission |
| `admissible` | boolean |
| `checks` | verifier check array |
| `errors` | verifier error array |
| `warnings` | verifier warning array |
| `recovery_required` | boolean |

There is at most one admission per `bundle_id`, stored at `admissions/<bundle_id_hex>.json`. The
`admission_id` remains the deterministic content identity used by public provenance. Checks are unique by
`id` and sorted lexicographically by `id`; duplicate ids are invalid. Errors and warnings are deduplicated
by exact `(code, path, message)` and sorted by `code`, then path with `null` before all strings, then
message; strings use UTF-8 byte order.

Publication uses create-if-absent semantics: write a private temp file, fsync it, then atomically hard-link
the temp to the final path with `os.link()`; `EEXIST` means compare the existing record rather than
overwrite. Unlink the temp and fsync the directory. A concurrent writer can therefore never replace
`verified_at`.

`admission_core` is the admission object without `admission_id` and `verified_at`.
`admission_id = sha256(canonical_json_bytes(admission_core))`. `verified_at` is the first durable verifier
timestamp and is excluded from identity. A duplicate with the same `admission_id` and identical
`admission_core` is a no-op that preserves the original `verified_at`; any core conflict is rejected.

Verifier persistence is explicit: `verify_bundle(path, store_root)` is pure and returns a result;
`record_admission(result)` atomically persists only terminal `pass` or `fail` results when a valid
`bundle_id`, matching intent/link, and durable written receipt-store copy all exist. `incomplete` is recovery
state only: it emits no admission record and changes no counter. The collector freezes the bundle, publishes
the link and receipt, then calls verify/admission. Recovery may persist a missing terminal result but never
rewrites an existing admission.

Verifier status precedence is total:

1. invocation `usage`/`io_error` ⇒ exit 2, no verification/admission result and no counter change;
2. internal bundle invalid ⇒ `status=fail`, `admissible=false`, exit 1;
3. internal bundle valid but a recoverable link or receipt-store copy is missing ⇒ `status=incomplete`,
   `admissible=false`, exit 3, no admission;
4. missing/mismatched intent, link conflict, multiple bundles, receipt mismatch, or any other mandatory
   failure ⇒ `status=fail`, `admissible=false`, exit 1;
5. otherwise `status=pass`, `admissible=true`, exit 0.

A skipped mandatory check is a failure. `attemptsAdmitted` counts distinct `attempt_id` values with exactly
one linked bundle and a durable passing admission; duplicate results never increment it. Because the bundle
pins `verifier_version`, a different verifier version is rejected as `unsupported_version`, not superseded.

For non-experiment bundles, `lease_proof=null` is valid and lease checks are skipped explicitly. For experiment
bundles, a non-null active lease proof is mandatory; missing, stale, mismatched, or expired proof fails
admission. A lease released after capture does not invalidate a proof that was active at capture time.

## D. Canonical record, store, lock, mirror, legacy mapping, and verifier output

### D.1 Canonical record envelope

`ctxvm-shadow-record/v1` has exactly:

| field | type |
|---|---|
| `schema` | const `ctxvm-shadow-record/v1` |
| `record_id` | contract digest |
| `attempt_id` | contract digest |
| `session_key` | contract digest |
| `session_context_hash` | contract digest |
| `generation` | integer 1..2^63-1 |
| `run_id` | null or `sha256:<32 hex>` |
| `fencing_token` | null or integer 1..2^63-1 |
| `record` | existing `ctxvm-shadow-selection/v1` object |

The inner `record` remains byte-compatible with the existing validator. The envelope adds session/generation/
lease provenance without changing the historical row schema.

### D.2 Store paths and lock protocol

```text
ctxvm-shadow/
  attempts/<attempt_id_hex>.json
  attempts/<attempt_id_hex>.lock
  attempts/.publish.lock
  attempts/.attempt-<attempt_id_hex>-<nonce>.tmp
  receipts/<attempt_id_hex>.json
  receipts/.receipt-<attempt_id_hex>-<nonce>.tmp
  bundles/<attempt_id_hex>/<bundle_id_hex>/
  bundles/.staging-<attempt_id_hex>-<bundle_id_hex>-<nonce>/
  attempt-bundles/<attempt_id_hex>.json
  attempt-bundles/.attempt-bundle-<attempt_id_hex>-<nonce>.tmp
  sessions/<session_hash_hex>/<generation>/records/<record_id_hex>.json
  sessions/<session_hash_hex>/<generation>/records/.record-<attempt_id_hex>-<record_id_hex>-<nonce>.tmp
  sessions/<session_hash_hex>/<generation>/.writer.lock
  admissions/<bundle_id_hex>.json
  admissions/.admission-<attempt_id_hex>-<bundle_id_hex>-<nonce>.tmp
  quarantine/.lock
  quarantine/<artifact_id_hex>.pending.json
  quarantine/<artifact_id_hex>.json
  quarantine/<artifact_id_hex>/<basename>
  quarantine/.pending-<artifact_id_hex>-<nonce>.tmp
  quarantine/.marker-<artifact_id_hex>-<nonce>.tmp
  quarantine/conflicts/<artifact_id_hex>/<temp_name_hash>/<basename>
  quarantine/conflicts/<artifact_id_hex>/<temp_name_hash>.json
  quarantine/conflicts/.conflict-<artifact_id_hex>-<temp_name_hash>-<nonce>.tmp
  quarantine/conflicts/unresolved/<unresolved_id>/<basename>
  quarantine/conflicts/unresolved/<unresolved_id>.json
  quarantine/conflicts/unresolved/.unresolved-<unresolved_id>-<nonce>.tmp
  quarantine/conflicts/meta/<meta_id>/<basename>
  quarantine/conflicts/meta/<meta_id>.json
  quarantine/conflicts/meta/.meta-<meta_id>-<nonce>.tmp
  quarantine/conflicts/meta-invalid/<meta_id>/<basename>
  selection.jsonl
```

- `session_hash_hex` is the 64-hex body of `session_key`, without `sha256:`;
- generation is unpadded decimal;
- receipt filenames use the 64-hex `attempt_id` body; bundle/admission filenames use the 64-hex bundle-id
  body; record filenames use the 64-hex record-id body, all without `sha256:`;
- intent/receipt temp names are `.attempt-<attempt_id_hex>-<nonce>.tmp` and
  `.receipt-<attempt_id_hex>-<nonce>.tmp`; bundle staging names are
  `.staging-<attempt_id_hex>-<bundle_id_hex>-<nonce>`; attempt-bundle link temp names are
  `.attempt-bundle-<attempt_id_hex>-<nonce>.tmp`; record temp names are
  `.record-<attempt_id_hex>-<record_id_hex>-<nonce>.tmp`; admission temp names are
  `.admission-<attempt_id_hex>-<bundle_id_hex>-<nonce>.tmp`; `nonce` is 16 lowercase hex characters
  created with `O_EXCL` semantics, and all temp paths are never terminal;
- `.writer.lock` is a zero-byte regular file opened `O_CREAT|O_RDWR` mode 0600 and held with
  `flock(LOCK_EX|LOCK_NB)` for the session/generation writer lifetime;
- lock contention yields `rejected/writer_lock_busy`; no canonical record or mirror append occurs;
- the lock file is not authoritative state; process exit releases the kernel lock;
- the host lease/fencing token remains the cross-process authority.

Canonical record commit order: validate envelope and inner record → write temp in the record directory →
fsync → atomically hard-link temp to the final record path with create-if-absent semantics → unlink temp →
fsync directory. `EEXIST` triggers byte/core comparison: identical is an idempotent no-op; conflict is
rejected. `record_id = digest({attempt_id, session_context_hash, call_index, selection_hash})`.

### D.3 Mirror failure semantics

`selection.jsonl` is a non-authoritative compatibility mirror.

- Mirror append happens only after canonical record commit.
- Mirror failure never rolls back the canonical record and never rejects the attempt.
- The outcome remains `written`; a diagnostic warning `mirror_failed` and a mirror-failure counter are
  recorded in the private coverage sidecar, not in the immutable receipt or canonical record.
- Partial mirror lines are ignored by readers; the mirror is never used to reconstruct canonical evidence.
- Bundle `shadow-delta.jsonl` is generated from canonical records only.

### D.4 Legacy and dual-read mapping

- New bundles use canonical records to produce private `shadow-delta.jsonl` rows in the existing
  `ctxvm-shadow-selection/v1` format.
- Historical raw shadow rows remain readable as legacy evidence.
- A historical row may be promoted to a canonical envelope only when exact `attempt_id`, SessionContext, and
  PageKey can be recovered from immutable intent/receipt/bundle metadata and trace declarations. If no exact
  `attempt_id` exists, the row remains legacy and is excluded from canonical record/admission accounting.
- Historical traces without first-class PageKey remain valid for structural replay only.
- No legacy path reconstructs PageKey from tokens, stems, latest-by-ref maps, or mutable tracer indexes.

### D.5 Verifier JSON output and error taxonomy

Full verification and recovery require an explicit canonical absolute `--store-root`; it is never inferred
from `BUNDLE_DIR`.

```bash
python3 tools/verify-attempt-bundle.py BUNDLE_DIR --store-root STORE_ROOT [--json]
python3 tools/verify-attempt-bundle.py --recover --store-root STORE_ROOT [--json]
```

Without `--recover` or `--quarantine-temp`, `--json` writes only `ctxvm-bundle-verification/v1` to stdout.
With `--recover`, it writes `ctxvm-recovery-result/v1`; with `--quarantine-temp`, it writes
`ctxvm-quarantine-result/v1`. Human diagnostics go to stderr.

```json
{
  "schema": "ctxvm-bundle-verification/v1",
  "verifier_version": "1.0.0",
  "contract_version": "ctxvm-attempt-bundle/v1",
  "bundle_id": null,
  "status": "incomplete",
  "admissible": false,
  "checked_at": "<timestamp>",
  "checks": [],
  "errors": [],
  "warnings": [],
  "recovery_required": true
}
```

Check entries have exactly `id`, `status`, `mandatory`, and `error_code`. `id` is one of `manifest_schema`,
`bundle_digest`, `required_members`, `member_digests`, `trace_schema`, `replay`, `coverage`, `shadow_schema`,
`session_purity`, `session_context`, `canonical_records`, `attempt_intent`, `bundle_link`, `receipt_store`,
`route`, `fallback`, `config`, `lease`, `receipt`, `fixture`, or `prompt`. `status` is `pass`, `fail`, or `skip`; `mandatory` is boolean;
`error_code` is null or one of the error codes below. A skipped mandatory check is invalid.
`receipt_store` is mandatory for written-bundle admission; `canonical_records` is mandatory and reconciles
the embedded receipt counts with bundled `records/**` before any link/receipt publication. A missing store
copy yields `receipt_missing` and `incomplete`/exit 3 until recovery completes it, while a mismatched copy
yields `receipt_mismatch` and `fail`/exit 1. `attempt_intent` missing/mismatched is terminal `fail`; `bundle_link` missing with exactly one
internal-valid bundle is recoverable `incomplete`, while link mismatch or multiple bundles is terminal
`fail`. Error entries have exactly `code`, `path`, and `message`; `code` uses the error enum. Warning entries
have the same shape but `code` uses the warning enum.
`path` is null or a safe relative member path; `message` is at most 512 UTF-8 bytes, contains no control
characters, and is generated only from finite templates plus validated reason codes.

Error codes are:

- `usage`, `io_error`, `unsupported_version`;
- `incomplete_staging`, `manifest_schema`, `manifest_digest`, `member_missing`, `member_digest`;
- `trace_schema`, `replay_divergence`, `coverage_mismatch`, `shadow_schema`, `session_purity`,
  `session_context_schema`, `session_context_hash`, `canonical_record_schema`,
  `canonical_record_mismatch`;
- `route_mismatch`, `fallback_active`, `config_hash`, `lease_missing`, `lease_stale`, `receipt_mismatch`;
- `fixture_schema`, `fixture_path`, `fixture_digest`, `prompt_hash`;
- `receipt_schema`, `receipt_digest`, `receipt_conflict`, `receipt_outcome`, `attempt_id`,
  `intent_schema`, `intent_missing`, `intent_mismatch`, `attempt_conflict`, `bundle_link_schema`,
  `bundle_link_missing`, `bundle_link_mismatch`, `bundle_conflict`, `receipt_missing`, `receipt_mismatch`,
  `reconciliation_mismatch`;
- `public_source_mismatch`, `public_projection_mismatch`, `public_schema`, `public_forbidden_field`,
  `public_digest`;
- `live_attempt`, `unresolved_temp`, `quarantine_path`, `quarantine_pending`, `quarantine_conflict`,
  `quarantine_io`.

Warning codes are exactly `mirror_failed`, `optional_stdout_missing`, `optional_stderr_missing`,
`timing_skew`, and `legacy_projection`.

Invocation errors `usage` and `io_error` short-circuit before verification and admission: exit 2, no
admission record, no counter change. `unsupported_version` is a verification failure (exit 1) when a valid
bundle id exists. For actual verification results, exit codes are 0 pass/admissible; 1 fail; 3
incomplete/recovery required.

### D.6 Incomplete recovery

Recovery is explicit and idempotent:

1. scan all temp/final artifacts, including conflict/unresolved/meta quarantine temps and targets; unresolved
   temps remain `incomplete`;
2. preflight all final intents, receipts, bundles, links, canonical records, and admissions before publishing
   anything: validate canonical-record D.1/inner schema, record-id preimage, attempt/session binding, and
   duplicates; validate existing receipt schema/core/outcome, `verify_receipt_timing()`, counts, and intent
   binding; validate every admission; reject orphans and conflicts;
3. validate final bundles with `verify_bundle_internal()` and call `verify_bundle_record_set()` for every
   bundle; **no link or receipt publication is permitted unless every record set is exactly equal**;
4. only after step 3 passes, create a missing link for exactly one verified unlinked written bundle with a
   matching intent and no existing receipt/link conflict;
5. extract and publish written receipts from linked bundles before interrupted terminalization;
6. for a temp non-written receipt, acquire the attempt lock non-blockingly, prove owner/lease quiescence,
   validate schema/core/intent/outcome, `verify_receipt_timing()`, and canonical-record counts; a mismatch is
   automatically quarantined with `reason=invalid_temp`,
   `operator_id_hash=digest("ctxvm-recovery/v1")`, and action `temp_quarantined`; a valid temp may then be
   hard-linked to the final receipt and fsynced before unlinking; never promote a temp `written` receipt
   without its final linked bundle;
7. for intents still lacking receipts, acquire the attempt lock non-blockingly and prove owner/lease
   quiescence, then publish the deterministic `rejected/interrupted` receipt; a held lock remains live and
   unresolved;
8. finalize quarantine marker temps/targets through the §0.6 pending/final/conflict/unresolved/meta
   protocols;
9. validate final receipts, including intent/link/bundle binding, then reconcile canonical records;
10. if a linked bundle has a valid id, a durable written receipt, and a terminal pass/fail result with no
    admission, compute and atomically persist that deterministic admission; incomplete results remain
    unpublished;
11. if an admission exists, compare `admission_id` and `admission_core`; identical is a no-op, conflict is
    rejected;
12. reconcile counters from durable intents, receipts, links, canonical records, and admissions only;
13. emit `ctxvm-recovery-result/v1` and leave unresolved evidence quarantined; recovery never deletes it and
    never rewrites a frozen intent, receipt, link, or bundle.

Recovery runs only with `--recover --store-root`. Exit 0 means `complete`; 3 means `incomplete`; 1 means
`failed`; 2 means usage/I/O. Temp artifacts are resolved by durable promotion or the §0.6 operator
quarantine protocol; unresolved temps keep recovery incomplete.

## E. Acceptance conditions for implementation cards

The first implementation cards must include:

- JSON Schema or equivalent executable validators for every object above;
- public/private projection tests with raw-ref and raw-session canaries;
- immutable receipt/admission digest tests;
- canonical record/store/lock/mirror fault-injection tests;
- legacy mapping vectors;
- verifier JSON/exit-code and recovery tests;
- four no-model outcome vectors: `not_invoked`, `unbound`, `rejected`, and `written`, each proving durable
  receipt identity/idempotency, verifier behavior, counter reconciliation, public policy, and crash recovery;
- proof that global `selection.jsonl` mutation cannot change admission or bundle contents.
