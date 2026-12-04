# RR-G3D19-DECISIONSET-20261203 — owner direction: G3/D19 errata facts + recommendations

**Status:** recorded decision/direction set (research-lane note). **B items are NOT ratified — owner decides** where marked, except Q1/Q2/Q3 below. No spec/schema/codec/validator/vector/adapter/corpus/installed-copy edit, no run, no spend, no push performed by this note.
**Date recorded:** 2026-12-04. **Decision direction date:** 2026-12-03 ("go with these: A/B").
**Provenance:** user-provided A/B set in-session; errata/cards verified against disk in prior steps. D19 fold committed ctxvm `aeabc3f`; G3 fold reported pushed in umpire by owner. Q2 plan committed ctxvm `e3ff28e`.

## A. Uncontested confirmed facts (no dispute; verified vs repo/disk)

### G3
- `RR-P5CAL-20261110.md :17-18,:54,:60`: A1 +4.7pt ECE, A2 +1.9pt; A1 7.5→12.2 ECE, A2 4.9→6.8 ECE; margin ±2 ECE. `RR-W9TRANSFER-20261101.md:136`.
- `umpire/spec/transfer_eval.py:78` applies `isotonic_apply(artifact["isotonic"]["points"], top-p)` unchanged, no refit; inherited non-inferiority ΔECE>+0.02 ∧ CI≠0; `BOOTSTRAP_N=2000`, `SEED=42`; ECE bins=10. Inherited method vs new (E4). `RR-G3APPROVE` approves G3 RR-P5CAL §Verdict2.

### D19
- Ruling `RR-OMISSIONANSWER-20261113.md` §0–§3. Measured: evictedTokens 210,856 vs 38,764; residentTokens constant; ~113B/removal ~8.5KB/20KB; CALL_LOG 200, `[-80:]`, callSizes 16/dropping-only, 25/41. Locators: `context_engine.py:570/:1125/:1114`, `__init__.py:711/:894`, `_registered_page_keys :503`, droppedPages `:844`. RFC-0.1 C1, `jsonl.rs:57`, sealed v0. RR-CARD-ERRATA 17 claims verified. 0.13.53/0.13.21 version scope.

### Shared
- Both PROPOSED; claim ceiling; no push/spend/live; owner-gated; originals auditable + errata separate/folded as audit records. research/** read-only.

## B. Uncontested recommendations (working direction; NOT ratified — owner still decides except Q1/Q2/Q3)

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
7. Frozen inputs + hash + `sha256sum -c` + drift/censoring abort + hash-pinned evaluator modes + deviation honesty + claim ceiling + `RR-W9G3`.
8. E3 typos; E4 wording.

### D19
1. Ruling reaffirmed; no reopening.
2. Naming advice: fact-named; `omittedPages` (not evicted/dropped), `scopedView`+version/registry, call zero-based, nested-vs-flat chosen; G4 redaction; `schemaVersion`.
3. OMITTED-WHEN-UNKNOWN first-class; audit/replay `before−after==Σ removed ±tol`; checksum≠attestation.
4. Research leaning Option 1 grain / Option 2 fact — no decision.
5. Tolerance recommendation: 0 same engine+tokenizer. (Q3 owner)
6. Ordering: hermes instrument → wire → adapter → scoped-view. (Q5 owner)
7. Separate hermes instrument; then impl card; ts-last + 5 touchpoints + conformance; no `residentTokens` change.
8. D19 erratum E1/E2/E3; no other change.

## Artifacts / actions taken

- D19 erratum E1–E3 folded into `design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md`; erratum kept as audit record `design/CTXVM-D19-OMISSION-WIRE-CARD-ERRATUM-20261203.md`; committed ctxvm `aeabc3f`.
- G3 erratum E1–E4 folded into `~/Documents/umpire/design/W9-G3-PREREG.md`; erratum kept as audit record; reported pushed in umpire by owner.
- G3 Q1 ratified by owner (2026-12-04) (see B.4 qualifications).
- G3 Q2 ratified by owner (2026-12-04): default corpus plan accepted as `reports/RR-G3-CORPUS-PLAN-20261204.md` (`e3ff28e`) D1–D10 (see B.6 and "Recorded — Q2"). Execution (actual sets/capture/decode/spend) remains separately owner-authorized; independence/single-author cap and UNMEASURED authoring time carried by the plan.
- G3 Q3 ratified by owner (2026-12-04): keep K >= 5, per-set results primary, cluster interval supporting. Floor coupled to row budget: K sets require >= K*100 held-out rows (sizing n ≈ 180*(h/2)^2 applied to total). Higher K requires more rows or sets are not evaluable and count against corpus. Per-set points+intervals published beside aggregate; no aggregate-only PASS (all K evaluated, no set point Δ > +0.04, no set worse-than-raw beyond margin). Power remains unmeasurable until Q2 corpus exists; cluster-bootstrap theory UNVERIFIED in DB.
- G3 Q4–Q5 and D19 Q1–Q5 remain open.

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

## Claim ceiling

No cost, cost-saving, paging-quality, model-quality, safety, availability, redaction, or determinism claim. Page-table derivation determinism only where stated elsewhere; model output determinism never. `never_observed` remains right-censored. External/research claims are as tiered in source cards/errata.
