# RR-G3D19-DECISIONSET-20261203 — owner direction: G3/D19 errata facts + recommendations

**Status:** recorded decision/direction set (research-lane note). **B items are NOT ratified — owner decides** where marked, except G3 Q1–Q5, A1–A4, O1–O2 and D19 Q1–Q5 below. No spec/schema/codec/validator/vector/adapter/corpus/installed-copy edit, no run, no spend, no push performed by this note.
**Date recorded:** 2026-12-04. **Decision direction date:** 2026-12-03 ("go with these: A/B").
**Provenance:** user-provided A/B set in-session; errata/cards verified against disk in prior steps. D19 fold committed ctxvm `aeabc3f`; G3 fold reported pushed in umpire by owner. Q2 plan committed ctxvm `e3ff28e`. Q4 budget recommendation recorded/ratified 2026-12-04. Q5 ratification record committed umpire `deb9da1` (2026-12-04).

## A. Uncontested confirmed facts (no dispute; verified vs repo/disk)

### G3
- `RR-P5CAL-20261110.md :17-18,:54,:60`: A1 +4.7pt ECE, A2 +1.9pt; A1 7.5→12.2 ECE, A2 4.9→6.8 ECE; margin ±2 ECE. `RR-W9TRANSFER-20261101.md:136`.
- `umpire/spec/transfer_eval.py:78` applies `isotonic_apply(artifact["isotonic"]["points"], top-p)` unchanged, no refit; inherited non-inferiority ΔECE>+0.02 ∧ CI≠0; `BOOTSTRAP_N=2000`, `SEED=42`; ECE bins=10. Inherited method vs new (E4). `RR-G3APPROVE` approves G3 RR-P5CAL §Verdict2.

### D19
- Ruling `RR-OMISSIONANSWER-20261113.md` §0–§3. Measured: evictedTokens 210,856 vs 38,764; residentTokens constant; ~113B/removal ~8.5KB/20KB; CALL_LOG 200, `[-80:]`, callSizes 16/dropping-only, 25/41. Locators: `context_engine.py:570/:1125/:1114`, `__init__.py:711/:894`, `_registered_page_keys :503`, droppedPages `:844`. RFC-0.1 C1, `jsonl.rs:57`, sealed v0. RR-CARD-ERRATA 17 claims verified. 0.13.53/0.13.21 version scope.

### Shared
- Both PROPOSED; claim ceiling; no push/spend/live; owner-gated; originals auditable + errata separate/folded as audit records. research/** read-only.

## B. Uncontested recommendations (working direction; NOT ratified — owner still decides except G3 Q1–Q5, A1–A4, O1–O2 and D19 Q1–Q5)

### G3
1. Reconcile margin scale: 0.02 absolute in each metric's own units; 2 pt on ECE; §1↔§6 (E1).
2. Per-metric margin ratification: ECE 0.02 inherited-P5; Brier/log-loss 0.02 not P5-derived.
3. `isotonic_apply` apply-path pin (E2); `calibration_tools.py` sha; live `decide(calibration=…)` = separate arm.
4. **Q1 RATIFIED (owner, 2026-12-04):** equivalence-bound rule (§6.1) with per-set results primary; margin per metric: ECE 0.02 absolute inherited P5; Brier/log-loss 0.02 absolute proposed by card, not P5-derived. Non-inferiority not inherited. (earlier "keep non-inferiority" rescinded.)
   Qualifications riding with ratification:
   1. **Per-metric scale/stringency:** +0.02 absolute in each metric's own units (E1). Only ECE 0.02 (=2 ECE points) has P5 precedent (`RR-P5CAL:60`); Brier/log-loss 0.02 not P5-derived. Brier points are squared-probability units, not commensurable with ECE points; primary-Brier with ECE-secondary inverts evidence basis — labeled as proposal.
   2. **K=5 cluster bootstrap nearly degenerate:** per-set results primary; aggregate cluster interval supporting only. Cluster bootstrap external stats citation needed (UNVERIFIED in research DB).
   3. **+0.04 per-set guard not formal multiplicity correction:** anti-masking guard only; prereg must not claim Bonferroni/Holm/FDR multiplicity control (UNVERIFIED in research DB).
   4. **TOST/equivalence-vs-non-inferiority machinery UNVERIFIED in DB (0 hits):** repo evidence (P5 A1 +4.7pt outside margin) motivates rule change; statistical machinery needs external citation at ratification/use.
5. **Q3 RATIFIED (owner, 2026-12-04):** keep K≥5, per-set primary + cluster-support + K=5 caveat. Floor coupled to row budget: K sets require ≥ K×100 held-out rows; `n≈180(h/2)²` applied to total. Raising K without rows makes sets not evaluable/count against corpus. Per-set points+intervals published beside aggregate; no aggregate-only PASS. Power unmeasurable until Q2 corpus exists; cluster-bootstrap theory UNVERIFIED in DB.
6. **Q2 RATIFIED (owner, 2026-12-04):** default corpus plan accepted as `reports/RR-G3-CORPUS-PLAN-20261204.md` (`e3ff28e`) D1–D10 (author/review; blind independence; in-umpire `calibration/g3/<set_id>/` with external-import path; distinct 2–5 label vocab/disjoint rows; K=5×432 rows=2,160 decisions [144 held-out + 288 fit/set; ≈6.5–7.6 h, $0 capture]; stratified split with per-set derived seed; per-set files+manifest+checksums; compute cost measured / authoring+review time UNMEASURED; 6 acceptance gates before first decode; claim ceiling). Corpus construction rules/motivation subsumed by D1–D10. Execution (actual sets/capture/decode/spend) remains separately owner-authorized.
7. **Q4 RATIFIED (owner, 2026-12-04):** capture budget/who runs pinned server. **Cap in decisions, not minutes** (rate is machine/row-dependent). Default: **per-set cap 450 decisions; whole-run cap 2,200 decisions** at K=5 (covers Q2/D5 2:1@h=4 = 2,160; ≈5–8 h pinned-server wall-clock; $0 monetary spend, CPU-only, no rented GPU). Set the number after Q2/before first decode and record it in the corpus manifest; post-capture-start cap change = deviation (§7). **§7 wording fix:** budget by measured rate **10.8–12.6 s/decision** on pinned CPU runner (W9 run 32 min 20 s for 180 decisions, `RR-W9TRANSFER-20261101.md:3-5`; corpus-v3 6060.5 s for 480 decisions) — `W9-TRANSFER.md:44` “~18 min/arm” is an estimate, not a measurement. **Stop/resume:** stop unit is a **set capture** (not arm); per-set cap overrun => set not run and counts against corpus (§4.3); run cap overrun => run stops and corpus reported incomplete. **Who runs:** owner runs the pinned local CPU server (does not survive reboot). Resume granularity = one set (each set’s decisions+manifest+checksums committed before next set starts; reboot costs at most one set). Budget ledger measured, not estimated: each set’s `capture.meta.json` (`umpire-calibration-capture/0.1`) records wall_seconds/captured/latency/pin/host hashes; re-quote wall-clock after set 1. **Prereqs (not Q4):** freeze fit:held-out ratio in corpus plan/§3.2.4 (Q2 D5 gives 2:1) and confirm §2 machine pin (`host_sha256:1e769fcd99223f5a`) for the actual serving machine pre-run.
8. Frozen inputs + hash + `sha256sum -c` + drift/censoring abort + hash-pinned evaluator modes + deviation honesty + claim ceiling + `RR-W9G3`.
9. E3 typos; E4 wording.
10. **Q5 RATIFIED (owner, 2026-12-04):** placement confirmed (umpire `design/`). The prereg card's date stays **2026-12-02** (not rewritten); ratification date is **2026-12-04**. Object of ratification: `design/W9-G3-PREREG.md` as of 2026-12-02 (`ef9a651`) as amended by `design/W9-G3-PREREG-ERRATUM-20261203.md` (E1–E4) and Q1–Q5 answers of record in `design/W9-G3-RATIFICATION-20261204.md` (umpire) and this ctxvm decision set. Q2 corpus plan = `design/W9-G3-CORPUS-PLAN-20261204.md`. Ratification closes the governance gate only; it authorises no capture/decode/evaluator run/model call/spend (§3.4/§3.5 still bind). G3 “Done when” becomes satisfiable under the parse-code-contract reading; evaluator-code existence and corpus authoring remain open execution gates (separately owner-authorized).

### D19
1. Ruling reaffirmed; no reopening.
2. **Q2 RATIFIED (owner, 2026-12-04):** names/shape for Q1 `call.meta` omissions field. Container: **`notSentPages`** (fact-named; avoids `evicted`/`dropped` overload and avoids `omittedPages` collision with R3 “omitted when unknown”). Entry def (new, explicit, C1): **`$defs/omittedPage = { page: {$ref "#/$defs/pageId"}, tokens: {integer>=0} }`** (`additionalProperties:false`) — nested page identity reuses normative `pageId` `{logicalRef,contentHash}` (G4/redaction-friendly, no second identity encoding) + `tokens` for sum check. Per-call index: **`call`** I>=0 zero-based if added (optional additive on `call.meta`; not required for same-row join since omissions live on `call.meta`). Scoped-view export: **`scopedView`**, versioned (version+registry identity per Q4). D-number: **separate** (not folded into D18). Fields camelCase; optional = omitted-when-unknown, never null (R3).
3. OMITTED-WHEN-UNKNOWN first-class; audit/replay `before−after==Σ removed ±tol`; checksum≠attestation.
4. **Q1 RATIFIED (owner, 2026-12-04):** extend existing per-call `call.meta` verb with an optional omissions field (third option; dominates Option 1/2). Per-call grain preserved; fail-closed checks row-local (`missing entry for call with before>budget` = failure; `before-after == Σ removed` within tolerance when known). No new verb; sealed v0.1 verb set unchanged. RFC-0.1 additive field change requiring law-2 touchpoints (Rust model before `ts`, codec `FIELD_ALLOWLIST`, v0.1 schema `additionalProperties:false`, version/check gate/validator negative as applicable, conformance vector); `ts` remains last. One absence level: field omitted = unknown; present = known (empty list = known zero). Explicit omission entry `$def` required (C1). `call` index not required for same-row join (omission lives on `call.meta`) but may be added as explicit additive field if desired (Q2/Q5 scope). Rationale: same row-local grain as new-verb option without new verb/join complexity; matches R3 omitted-when-not-reported precedent.
5. **Q3 RATIFIED (owner, 2026-12-04):** per-call sum check tolerance **0** (exact integer equality), same engine + session-pinned `tokenizerId` (`session.open` required; counts tagged per session). Any nonzero residual = conformance violation. Cross-estimator comparison must not gate (telemetry at most); no invented cross-tokenizer numeric bound (UNVERIFIED). Fail-closed independent of tolerance: missing entry for a call with before>budget = failure; unknown/removals-without-list = violation; tolerance never converts missing/unknown into pass.
6. **Q4 RATIFIED (owner, 2026-12-06):** `scopedView` export carries `version` (view-definition schema) + `registryId` = sha256 of canonical view-definition JSON (content-addressed, invoke-by-handle, gated by `schemaVersion`). Derived artifact, not dump: pure function of (trace bytes, view definition); export ties to `traceFile` + `traceDigest` (sha256, W17-sidecar pattern) for byte-identical replay of the export (page-table derivation determinism only). Registry identity proves derivation, not honesty/tamper-evidence (checksum ≠ attestation).
7. **Q5 RATIFIED (owner, 2026-12-06):** placement confirmed at `design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md` (committed `f1d81ff`; E1–E3 folded `aeabc3f`). Ordering: **hermes instrument first** (uncensored per-call before/after + removed identities, record shape specified) → wire spec + 5 touchpoints + conformance vector → adapter emitters → scoped-view export/verifier. No capture before instrument lands. Route hermes instrument card in parallel with implementation planning (instrument is long pole); spec may draft in parallel only if it consumes instrument record shape.
8. Separate hermes instrument; then impl card; ts-last + 5 touchpoints + conformance; no `residentTokens` change.
9. D19 erratum E1/E2/E3; no other change.

## Artifacts / actions taken

- D19 erratum E1–E3 folded into `design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md`; erratum kept as audit record `design/CTXVM-D19-OMISSION-WIRE-CARD-ERRATUM-20261203.md`; committed ctxvm `aeabc3f`.
- G3 erratum E1–E4 folded into `~/Documents/umpire/design/W9-G3-PREREG.md`; erratum kept as audit record; reported pushed in umpire by owner.
- G3 Q1 ratified by owner (2026-12-04) (see B.4 qualifications).
- G3 Q2 ratified by owner (2026-12-04): default corpus plan accepted as `reports/RR-G3-CORPUS-PLAN-20261204.md` (`e3ff28e`) D1–D10 (see B.6 and "Recorded — Q2"). Execution (actual sets/capture/decode/spend) remains separately owner-authorized; independence/single-author cap and UNMEASURED authoring time carried by the plan.
- G3 Q3 ratified by owner (2026-12-04): keep K >= 5, per-set results primary, cluster interval supporting. Floor coupled to row budget: K sets require >= K*100 held-out rows (sizing n ≈ 180*(h/2)^2 applied to total). Higher K requires more rows or sets are not evaluable and count against corpus. Per-set points+intervals published beside aggregate; no aggregate-only PASS (all K evaluated, no set point Δ > +0.04, no set worse-than-raw beyond margin). Power remains unmeasurable until Q2 corpus exists; cluster-bootstrap theory UNVERIFIED in DB.
- G3 Q4 ratified by owner (2026-12-04): capture budget cap in decisions (not minutes). Default per-set cap 450 decisions; whole-run cap 2,200 decisions at K=5 (covers Q2/D5 2:1@h=4 = 2,160; ≈5–8 h pinned-server wall-clock; $0 CPU-only). §7 wording corrected to measured rate 10.8–12.6 s/decision (W9 32m20s/180; corpus-v3 6060.5s/480); W9-TRANSFER ~18 min/arm is estimate, not measurement. Stop unit = set capture; owner runs pinned local CPU server; resume per set with manifest/checksums committed before next set; budget ledger measured per set via `capture.meta.json`. Prereqs: freeze fit:held-out ratio (Q2 D5 gives 2:1) and confirm §2 host pin for serving machine pre-run.
- G3 Q5 ratified by owner (2026-12-04): placement confirmed (umpire `design/`); prereg date stays 2026-12-02; ratification date 2026-12-04. Ratification record `design/W9-G3-RATIFICATION-20261204.md` committed in umpire (`deb9da1`) with prereg header/§9 Q5 answer appended. Governance gate closed only; no capture/decode/evaluator run/model call/spend authorized; corpus/evaluator remain open execution gates.
- G3 Q2 plan amendments A1–A4 ratified by owner (2026-12-04) per `reports/RR-G3-CORPUS-RECOMMENDATION-20261204.md`: A1 roster freeze pre-decode (add-only), A2 policy population+limitations block, A3 selection rule written before authoring, A4 manifest author/reviewer/blind/independence/attested_on fields (A4 caveat: visible not verified; D10/D1 ceiling remains).
- G3 O1 approved as option by owner (2026-12-06): developer-lane authoring allowed only with (1) lane clearance (cross-lane/umpire-owned artefact), (2) evaluation independence (authors/reviewers did not run G3; prereg §3.2.2; non-negotiable, self-favor/selection-bias risk), (3) single-author claim ceiling when applicable (`blind-single-author`; not independent validation; A4 visible-not-verified). Default remains D1 (owner authors; independent reviewer).
- D19 Q1 ratified by owner (2026-12-04): extend existing per-call `call.meta` with optional omissions field (third option; no new verb; row-local per-call grain; R3 omitted-when-not-reported precedent; law-2 touchpoints required).
- D19 Q2 ratified by owner (2026-12-04): `notSentPages` container on `call.meta`; new `$defs/omittedPage={page:$pageId,tokens:int>=0}` (nested normative page identity); `call` I>=0 zero-based if added (optional); `scopedView` versioned; D-number separate (not D18); camelCase/omitted-when-unknown/never-null.
- D19 Q3 ratified by owner (2026-12-04): sum-check tolerance 0 (exact integer equality), same engine + session-pinned `tokenizerId`; cross-estimator must not gate; fail-closed independent of tolerance.
- D19 Q4 ratified by owner (2026-12-06): `scopedView` carries `version` + `registryId` (sha256 of canonical view-definition JSON, content-addressed/invoke-by-handle gated by `schemaVersion`); derived artifact tied to `traceFile`+`traceDigest` (W17 pattern, replay byte-identical for derivation only); registry proves derivation not honesty/tamper-evidence (checksum ≠ attestation).
- D19 Q5 ratified by owner (2026-12-06): placement confirmed at `design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md` (`f1d81ff`, E1–E3 `aeabc3f`); ordering instrument-first → wire spec+5 touchpoints+conformance → adapters → scoped-view/verifier; no capture before instrument lands.
- G3 O2 approved as option by owner (2026-12-07): size-up allowed only as pre-declared, pre-freeze contingency (never in-run). Conditions (all required): (1) pre-freeze only, (2) objective condition written before authoring and frozen in manifest with actual per-set size (imbalance/scope threshold → bounded size-up), (3) Q4 cap re-set before capture starts (post-start cap change = deviation, prereg §7). Default remains D5 fixed 432 rows/set (2,160 total) within Q4 2,200/run.

## Recorded (2026-12-04) — Q2 (corpus)

- **Ratified (2026-12-04):** the default G3 Q2 corpus plan is accepted as recorded in
  `reports/RR-G3-CORPUS-PLAN-20261204.md` (`e3ff28e`, "g3 corpus plan"), defaults D1–D10.
  This resolves Q2's process/corpus-shape questions: author/review (D1), blind independence
  rule (D2), in-umpire authoring location `calibration/g3/<set_id>/` with external-import
  path (D3), set shape/disjointness (D4), K=5 × 432 rows = 2,160 decisions (144 held-out +
  288 fit per set; ≈6.5–7.6 h, $0 capture) (D5), stratified split mechanics (D6), per-set
  files/manifest/checksums (D7), cost (compute measured; authoring/review time UNMEASURED,
  recorded per set if tracked) (D8), six acceptance gates before first decode (D9), and
  claim ceiling (D10).
- **Binding constraints carried by ratification:** independence/blindness per D2 and prereg
  §3.2.2 (no post-output edit; new set id instead); single-author case capped per D1/D10
  ("transfers to five new label sets authored by one person, blind to the artifact's output"
  — not independent validation, same limitation as `W9-TRANSFER.md`); K=5 fragility and
  `never_observed` right-censoring remain as recorded.
- **Execution still gated (not authorized by this ratification):** authoring the actual ≥5
  label sets, capture/decode, and any spend remain separate owner-authorized actions; the
  plan proposes no corpus content and starts nothing.

## Recorded (2026-12-04) — Q3 (K / row budget)

- **Ratified (2026-12-04):** keep K≥5, per-set results primary, cluster interval supporting,
  with K=5 caveat carried. Floor coupled to row budget: K sets require ≥ K×100 held-out rows;
  `n≈180(h/2)²` applied to total. Raising K without rows makes sets not evaluable and counts
  against the corpus.
- **Reporting rule:** per-set points+intervals published beside aggregate; no aggregate-only PASS
  (all K evaluated, no set point Δ > +0.04, no set worse-than-raw beyond margin).
- **Limits carried:** power remains unmeasurable until Q2 corpus exists; cluster-bootstrap
  theory UNVERIFIED in DB; +0.04 per-set guard is an anti-masking guard, not formal multiplicity
  correction.

## Recorded (2026-12-04) — Q4 (capture budget / who runs pinned server)

- **Ratified (2026-12-04):** cap is in **decisions, not minutes**. Default **per-set cap 450 decisions**; **whole-run cap 2,200 decisions** at K=5 (covers Q2/D5 2:1@h=4 = 2,160; ≈5–8 h pinned-server wall-clock; $0 monetary spend, CPU-only, no rented GPU). Set after Q2/before first decode and record in corpus manifest; post-capture-start cap change = deviation (§7).
- **Measured-rate basis / §7 wording fix:** 10.8–12.6 s/decision on pinned CPU runner (W9 run 32 min 20 s for 180 decisions, `RR-W9TRANSFER-20261101.md:3-5`; corpus-v3 6060.5 s for 480 decisions). `W9-TRANSFER.md:44` “~18 min/arm” is an estimate, not a measurement.
- **Stop/resume:** stop unit is a **set capture** (not arm). Per-set cap overrun => set not run and counts against corpus (§4.3); run cap overrun => run stops and corpus reported incomplete. Owner runs pinned local CPU server (no reboot survival). Resume granularity = one set; each set’s decisions+manifest+checksums committed before next set starts. Budget ledger measured per set via `capture.meta.json` (`umpire-calibration-capture/0.1`, wall_seconds/captured/latency/pin/host hashes); re-quote wall-clock after set 1.
- **Prereqs (not Q4):** freeze fit:held-out ratio in corpus plan/§3.2.4 (Q2 D5 gives 2:1) and confirm §2 machine pin (`host_sha256:1e769fcd99223f5a`) for the actual serving machine pre-run.

## Recorded (2026-12-04) — Q5 (placement / ratification)

- **Ratified (2026-12-04):** placement confirmed (umpire `design/`). Prereg card date stays **2026-12-02** (not rewritten); ratification date is **2026-12-04**.
- **Object:** `design/W9-G3-PREREG.md` as of 2026-12-02 (`ef9a651`) as amended by `design/W9-G3-PREREG-ERRATUM-20261203.md` (E1–E4), plus Q1–Q5 answers of record in umpire `design/W9-G3-RATIFICATION-20261204.md` and this decision set; Q2 corpus plan `design/W9-G3-CORPUS-PLAN-20261204.md`.
- **Effect/limits:** closes governance gate only. No capture/decode/evaluator run/model call/spend authorized; §3.4 corpus freeze and §3.5 hash-pinned evaluator still bind; actual sets/capture/decode remain separately owner-authorized. G3 “Done when” satisfiable under parse-code-contract reading; evaluator-code existence and corpus authoring remain open execution gates.

## Recorded (2026-12-04) — Q2 plan amendments A1–A4 (corpus construction)

- **A1 RATIFIED (owner, 2026-12-04):** freeze set roster before first decode; manifest lists K set ids/populations/vocabularies/diversity rationale; add-only, never replace (no set dropped for inconvenience; prereg §6.3 / D9 gate).
- **A2 RATIFIED (owner, 2026-12-04):** each set `policy.md` ends with population + limitations block (makes per-set rows interpretable; separates label-set vs domain result).
- **A3 RATIFIED (owner, 2026-12-04):** set-selection rule written down before authoring and stored with manifest (no selection based on artifact behavior; closes roster-level gap).
- **A4 RATIFIED WITH CAVEAT (owner, 2026-12-04):** manifest carries per-set `authored_by`, `reviewed_by`, `blind_to_artifact_output`, independence tag, `attested_on`. **Caveat:** provenance fields make independence visible, not verified (no DB attestation/TEE/trust support; self-report tamperable); single-author claim ceiling (D10/D1) remains attached; checksum≠attestation.
- **Source:** `reports/RR-G3-CORPUS-RECOMMENDATION-20261204.md` (amendments card).

## Recorded (2026-12-06) — G3 O1 (developer-lane authoring)

- **Approved as option (owner, 2026-12-06):** developer-lane authoring is allowed as an option; default remains D1 (owner authors; independent reviewer).
- **Conditions (all required):** (1) lane clearance (cross-lane task; umpire owns artefact), (2) evaluation independence — authors/reviewers did not run G3 (prereg §3.2.2; non-negotiable, self-favor/selection-bias risk), (3) single-author claim ceiling when applicable (`blind-single-author`; not independent validation; A4 visible-not-verified).
- **Note:** gain is qualified review depth (label quality), not a new population/measurement.

## Recorded (2026-12-07) — G3 O2 (size-up)

- **Approved as option (owner, 2026-12-07):** size-up allowed only as a pre-declared, pre-freeze contingency; never in-run. Default remains D5 fixed 432 rows/set (2,160 total) within Q4 2,200/run.
- **Conditions (all required):** (1) pre-freeze only, (2) objective condition written before authoring and frozen in manifest with actual per-set size (e.g. imbalance/scope threshold → bounded size-up; imbalance/scope still recorded in A2 limitations and reported per vocabulary without becoming a new selection axis per A3), (3) Q4 cap re-set before capture starts (post-start cap change = deviation, prereg §7).
- **Note:** in-run sizing is an unfrozen power knob (same hazard class as moving margin post-data). Formal power/imbalance methodology UNVERIFIED in DB; decision rests on repo laws.

## Recorded (2026-12-04) — D19 Q1 (placement / grain)

- **Ratified (owner, 2026-12-04):** extend existing per-call `call.meta` verb with an optional omissions field (**third option**, chosen over Option 1 turn-scoped container and Option 2 new per-call verb). Rationale: preserves per-call grain and makes fail-closed checks row-local without a new verb or cross-row join; aligns with R3 omitted-when-not-reported precedent; smaller additive surface than new verb.
- **Constraints:** RFC-0.1 additive only; law-2 touchpoints required (Rust model before `ts`, codec `FIELD_ALLOWLIST`, v0.1 schema `additionalProperties:false`, version/check gate/validator negative as applicable, conformance vector). `ts` last. Sealed v0 unchanged. No change to `residentTokens` / `turn.render.evictedTokens` meaning.
- **Semantics to carry into Q2–Q5:** one absence level (field omitted = unknown; present = known, empty list = known zero); explicit omission entry `$def` required (C1, no shape guessing); `call` index not required for same-row join but may be considered explicitly; D19 Q2–Q5 still open.

## Recorded (2026-12-04) — D19 Q2 (names / shape / D-number)

- **Ratified (owner, 2026-12-04), with `notSentPages`:** omissions field on `call.meta` is named **`notSentPages`** (fact-named; avoids evicted/dropped overload and omitted-vs-unknown collision).
- **Entry shape:** new `$defs/omittedPage = { page: {$ref "#/$defs/pageId"}, tokens: {type:"integer", minimum:0} }`, `additionalProperties:false` (nested normative `pageId` identity + `tokens`; no second identity encoding; G4/redaction-friendly).
- **Other names/choices:** per-call index **`call`** I>=0 zero-based if added (optional additive on `call.meta`, not required for same-row join); scoped-view export **`scopedView`** versioned (version+registry identity per Q4); D-number **separate** (not folded into D18). Fields camelCase; optional = omitted-when-unknown; never null (R3).

## Recorded (2026-12-04) — D19 Q3 (tolerance)

- **Ratified (owner, 2026-12-04):** per-call sum check is **exact (tolerance 0), integer equality**, within same engine + session-pinned `tokenizerId` (RFC-0 session tokenizer; counts tagged per session). Any nonzero residual is a conformance violation.
- **Cross-estimator:** must not gate (telemetry at most); no invented numeric cross-tokenizer bound (DB-unverified; token counts tokenizer-dependent).
- **Fail-closed:** independent of tolerance — missing entry for a call with before>budget = failure; unknown/removals-without-list = violation; no tolerance converts missing/unknown into pass.

## Recorded (2026-12-06) — D19 Q4 (scoped-view version / registry)

- **Ratified (owner, 2026-12-06):** `scopedView` export carries `version` (view-definition schema) + `registryId` = sha256 of canonical view-definition JSON (content-addressed, invoke-by-handle, gated by `schemaVersion`).
- **Derived artifact, not dump:** pure function of (trace bytes, view definition); export ties to `traceFile` + `traceDigest` (sha256, W17-sidecar pattern) so replay reproduces export byte-identically (page-table derivation determinism only; no model-output determinism claim).
- **Non-claims:** registry identity proves derivation, not honesty/tamper-evidence (checksum ≠ attestation).

## Recorded (2026-12-06) — D19 Q5 (placement / ordering)

- **Ratified (owner, 2026-12-06):** placement confirmed at `design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md` (committed `f1d81ff`; E1–E3 folded `aeabc3f`).
- **Ordering:** hermes instrument first (uncensored per-call before/after + removed identities; record shape specified) → wire spec + 5 touchpoints + conformance vector → adapter emitters → scoped-view export/verifier. No capture before instrument lands.
- **Routing note:** route hermes instrument card in parallel with implementation planning; spec may draft in parallel only if it consumes instrument record shape.

## Recorded (2026-12-13) — G4 preregistration (vocabulary-robust calibration transfer)

- **Ratified design (owner, 2026-12-13):** full preregistration card drafted and committed in umpire as `design/W9-G4-PREREG.md` (`e77fda2`). G3 stays frozen; G4 answers whether a vocabulary-robust map transfers equivalently where the support-fit artifact failed (G3 verdict FAIL, `reports/RR-W9G3-20261211.md` in umpire `a52a01c`).
- **Arms:** F raw · A support-fit reference (descriptive) · **D diverse-fit pooled isotonic (PRIMARY candidate, headline)** · S support-fit shrunk toward identity, λ pinned on a disjoint validation domain (secondary only, never headline) · T_i within-set cross-fitted ceiling. Rule unchanged from ratified G3 (equivalence bound, 0.02/metric, +0.04 guard, per-set primary, INCONCLUSIVE ≠ PASS).
- **Roster/gates:** new K=8 test roster, vocabularies disjoint from support + fit + validation corpora; near-domain stratum by frozen formula (descriptive only, never pooled claim); diverse-fit ≥4 domains + 1 validation domain, all disjoint; evaluator/builder generalization pinned before first decode (§3.4–§3.5 gates); capture budget caps set at a separate owner capture authorization (§7 gate). No capture/decode/spend authorized by the prereg itself.

## Recorded (2026-12-14) — G5 preregistration (screened shrunk-map transfer)

- **Ratified design (owner, 2026-12-14):** full preregistration committed in umpire as `design/W9-G5-PREREG.md` (`3c0ce8c`), following G3 FAIL (`a52a01c` result chain) and G4 FAIL (`bb01ff9`). G3/G4 stay frozen.
- **Design:** headline candidate **S** (support-fit shrunk toward identity, λ pinned on a non-saturated validation domain; λ=0 ⇒ raw-transfer claim wording mandatory), D secondary, A descriptive, F raw, T_i ceiling. Pre-freeze pilot degeneracy screen on separate pilot rows (F-only stats; test acc [0.55,0.98] + raw Brier [0.02,0.30]; fit (0.80,0.98); validation (0.70,0.98)); screened-regime claim scope mandatory. Rule unchanged (equivalence bound, 0.02/metric, +0.04 guard, per-set primary, INCONCLUSIVE ≠ PASS).
- **Gates remaining:** g5 evaluator/screen tooling pinned (§3.5), pilot screening fills roster, corpora freeze, separate capture authorization with caps (pilots count). No capture/decode/spend authorized by the prereg itself.

## Claim ceiling

No cost, cost-saving, paging-quality, model-quality, safety, availability, redaction, or determinism claim. Page-table derivation determinism only where stated elsewhere; model output determinism never. `never_observed` remains right-censored. External/research claims are as tiered in source cards/errata.
