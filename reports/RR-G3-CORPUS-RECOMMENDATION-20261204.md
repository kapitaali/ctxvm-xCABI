# RR-G3-CORPUS-RECOMMENDATION-20261204 — **amendments to the ratified G3 corpus plan (D1–D10)**

**Status: A1–A4 RATIFIED (owner, 2026-12-04); O1–O2 approved as options with conditions (2026-12-06/07).** G3 **Q1–Q5 are ratified** (2026-12-04) against
`reports/RR-G3-CORPUS-PLAN-20261204.md` (D1–D10, committed `e3ff28e`) and recorded in
`reports/RR-G3D19-DECISIONSET-20261203.md`. **This card reopens nothing.** It proposed **four
amendments (A1–A4)** and **two owner decisions (O1–O2)**, and records which of its earlier sections were
already covered by the ratified plan. No run, no capture, no decode, no model call, no spend, no spec or
code change, no push.

**Date:** 2026-12-04. **Lane:** research. **Owner clears placement and decides.**

## 1. Why this card changed shape

An earlier draft of this card was titled *"research-lane recommendation for G3 corpus authoring"* and
presented a parallel answer to Q2/Q3. That was wrong on two counts and is corrected here:

1. **Q2 and Q3 are closed.** The ratified answer is D1–D10; a second card proposing "suggested owner
   decisions to close Q2/Q3" reads as a live question that is already answered, and two cards for one
   decision is how a ledger ends up carrying competing answers.
2. **Its premise is not in the repo record.** The earlier draft's §1 stated *"Q2 partial direction
   (2026-12-04): developer lanes may author label sets too"*. **No repo file contains that direction**:
   `reports/RR-G3D19-DECISIONSET-20261203.md` §B.6 records Q2 as *"default corpus plan accepted …
   D1–D10 (author/review; blind independence; in-umpire `calibration/g3/<set_id>/` …)"*, and the plan's
   **D1** is *"owner authors; a second person who has not run the evaluation reviews"*. If lanes may
   author, that is a **change to a ratified answer** and it needs an explicit ruling — it is carried below
   as **O1**, marked *owner-supplied in session, not repo-verified*.

## 2. Section-by-section classification of the earlier draft

| earlier § | content | disposition |
|---|---|---|
| 2.1 | K ≥ 5; distinct 2–5 label vocab over a distinct population; avoid trivial renames; "do not optimize for artifact performance" | K ≥ 5 and the floor coupling **ratified (Q3)**; vocabulary/population **covered (D4)**; the *selection* prohibition is real but **incomplete** in the plan → **A3** (write the selection rule down) + **A1** (freeze the roster) |
| 2.2 | blind to artifact output; role separation; "developer lanes may author; research lane reviews the protocol/manifest"; freeze before decode | blind independence and freeze-before-decode **covered (D2, D9)**; the **role allocation is new and unratified → O1**; the reviewer/attestation fields → **A4** |
| 2.3 | written gold policy independent of model predictions; policy stored beside the set; record ambiguous/excluded cases; `decoded / attempted / excluded`, >2 % ⇒ inconclusive | **covered** — D2/D7 (`policy.md`) and prereg §4.2 (`umpire/design/W9-G3-PREREG.md:177-180`) |
| 2.4 | ≥100 held-out rows per set; deterministic fit/held-out split by recorded seed; fit part never scored; immutable after freeze; "size up if labels are imbalanced or many scopes" | the floor, the split and the immutability are **covered (D5, D6, Q3)**; **"size up" contradicts the ratified budget → O2** |
| 2.5 | per-set files, checksums, top-level manifest with the evaluator hash; abort on drift; censoring ⇒ not run | **covered** — D7, D9 and prereg §7 |
| 2.6 | diversity across sets; avoid benchmark-lottery construction; document each set's population, vocabulary and known limitations | diversity is **covered (D4)**; the roster freeze and the written selection rule → **A1/A3**; the per-set *limitations* note is **new → A2** |
| 2.7 | every set reported; verdict JSON per set + aggregate; report `RR-W9G3-<date>.md` | **covered** — prereg §6.3, §3.5, §10 |
| 3.1 | "Confirm K floor (≥5) and whether higher K is affordable" | **closed** — Q3 ratified 2026-12-04 (K ≥ 5, coupled to ≥ K × 100 held-out rows) |
| 3.2 | name authoring lane/persons and an independent reviewer; independence attestation in the manifest | → **O1** (who authors) + **A4** (the attestation fields) |
| 3.3 | choose where the corpus lives (umpire `calibration/g3/` recommended) | **closed** — Q2 ratified: in-umpire, with the external-import path (D3) |
| 3.4 | approve cost / wall-clock cap before capture | **closed** — Q4 ratified 2026-12-04 (450 decisions per set, 2,200 per run, measured 10.8–12.6 s/decision, $0) |

## 3. The four amendments (each is small, and each closes a real hole)

### A1 — freeze the **roster** before the first decode

**Proposal.** The corpus-level `calibration/g3/manifest.json` must list, **before the first decode of any
set**: the K set ids, each set's population and label vocabulary, and the diversity rationale. The roster
may not be changed afterwards; a set may only be **added**, never **replaced** — a replacement is a new
set id, and the absence of the replaced set is reported (prereg §6.3: no set is dropped for being
inconvenient).

**Why.** The prereg already forbids selecting a set *after* seeing the artifact's output on it
(`umpire/design/W9-G3-PREREG.md:121-124`: *"A set may not be authored, edited, or selected after looking
at the artifact's calibrated output on it"*). But nothing requires the **roster** — which five sets, which
populations — to be fixed before the first decode, so a later set could still be chosen in reaction to an
earlier set's result. Freezing the roster closes that gap at the cost of one manifest field and one
pre-decode step (which D9's freeze gate already schedules).

### A2 — a **"population and limitations"** block in each set's `policy.md`

**Proposal.** Each set's `policy.md` ends with: the population (real de-identified / synthetic, and how
it was sampled), the label vocabulary and why it was chosen, and the set's **known limitations** (single
domain, single author, label ambiguity, class imbalance, any scope not represented).

**Why.** D4 requires a distinct population and a population *tag*; the plan does not ask for the
limitations to be written down. A per-set limitations note is what makes the per-set rows interpretable
after the fact — and it is the difference between a label-set result and a domain result, which prereg §8
requires the report to distinguish.

### A3 — the **set-selection rule** written down before authoring

**Proposal.** The roster's selection rule is written before any set is authored: which populations and
vocabularies, why those, and the rule that **no set was chosen because of how the artifact behaved** on
similar data. The rule text is stored with the corpus manifest.

**Why.** "Do not optimize for artifact performance" is currently a slogan; this makes it auditable. It
pairs with A1: A3 is the rule, A1 is the freeze.

### A4 — named author, reviewer and attestation in the manifest

**Proposal.** Per set, the corpus manifest carries: `authored_by`, `reviewed_by`,
`blind_to_artifact_output: true|false`, the `independence` tag (D1's `blind-single-author` /
`blind-second-reviewer` / `external-import`), and `attested_on` (a date).

**Why.** D1 names the reviewer; D7 lists "per-set independence and population tags". The **names** and the
**attestation date** are what a referee asks for, and what a single-author project needs to make its
ceiling visible rather than implied.

## 4. The two owner decisions this card raises (neither is a research-lane call)

### O1 — may **developer lanes** author label sets?

**Owner-supplied in session (2026-12-04); not present in the repo record.** The ratified D1 has the owner
authoring and a second person reviewing.

**If yes, three conditions must be attached, or the prereg's independence requirement breaks:**

1. **Lane clearance.** Authoring corpus text for umpire is not inside any ctxvm lane's ownership
   (`handoff/LANES.md`: research owns `research/**`; hermes, opencode and dsh own their packages), so a
   lane authoring sets is a new cross-lane task with no owner clearance on record. The umpire side would
   own the artefact.
2. **Evaluation independence.** Prereg §3.2.2 requires that authoring and review are by *"people who did
   not run the evaluation"*. A lane that authors sets and also runs the G3 evaluation breaks that. The
   evaluation must be run by someone who authored nothing.
3. **The single-author ceiling.** If the sets are authored by one lane (or one person), the independence
   tag is `blind-single-author` and the claim ceiling applies as D1 states: *"five new label sets authored
   by one party, blind to the artifact's output"*, **not** independent validation.

**Research advice:** keep D1 as the default and take O1 as an **option** that must be ruled explicitly,
with the three conditions above. It buys a second pair of eyes on the labels, which is the weakest axis of
a one-person corpus; it does not buy a new population or a new measurement.

### O2 — may a set be **sized up** if its labels are imbalanced or it has many scopes?

**Conflicts with a ratified answer.** D5 fixes 144 held-out + 288 fit per set (2,160 decisions total),
which fits the ratified Q4 run cap of 2,200 with ~2 % slack; prereg §4.3 makes a set below the floor
**not evaluable**, counted against the corpus.

**If accepted, it must be bounded:** the size-up decision is taken **before the corpus freeze**, the
condition (imbalance / scope count) is written into the plan **before authoring**, and the Q4 run cap is
re-set accordingly. **Never in-run.** Otherwise "size up" becomes an unfrozen knob on the power
calculation — the same hazard the +0.02 margin would be if it moved after the data.

### 4.1 Ratification record (2026-12-04)

- **A1 — RATIFIED (owner, 2026-12-04).** Pre-commit test set / roster freeze; add-only, never replace. Rationale (research-grounded): prevents cherry-picking/selective disclosure (Leaderboard Illusion, Longpre arXiv:2504.20879; Benchmark Lottery, Houlsby arXiv:2107.07002; Trenches, Schoelkopf arXiv:2405.14782). Matches prereg §6.3 and rides D9 pre-decode gate.
- **A2 — RATIFIED (owner, 2026-12-04).** Per-set `policy.md` population+limitations block. Rationale: dataset-documentation practice (Longpre arXiv:2411.00266; SQuALITY/Bowman arXiv:2022.emnlp-main.75; ROOTS arXiv:2303.03915; Shankar arXiv:2503.07879); makes per-set rows interpretable and separates label-set vs domain result (prereg §8).
- **A3 — RATIFIED (owner, 2026-12-04).** Selection rule written down before authoring, stored with manifest. Rationale: converts "do not optimize for artifact performance" to auditable rule; closes roster-level gap left by post-output prohibition (same selective-disclosure evidence as A1). Preregistration-specific literature UNVERIFIED in DB (0 hits), but repo prereg §3.2 already mandates; no external citation required.
- **A4 — RATIFIED WITH CAVEAT (owner, 2026-12-04).** Named author/reviewer + blind flag + independence tag + `attested_on` in manifest. Rationale: named/dated provenance fields supported (ROOTS; Pearce audit framework arXiv:2503.10965; FM Transparency Index). **Caveat (binding):** DB contains zero attestation/TEE/trust literature and Roger (arXiv:2308.15605) shows tampering defeats self-reported measurement — these fields make independence **visible, not verified**. Single-author claim ceiling (D10/D1) remains attached; fields are provenance, not attestation (checksum≠attestation).
- **O1 — APPROVED AS OPTION (owner, 2026-12-06).** Default remains D1 (owner authors; independent reviewer). Developer-lane authoring allowed only with: (1) lane clearance, (2) evaluation independence (prereg §3.2.2; non-negotiable, self-favor/selection-bias risk), (3) single-author claim ceiling when applicable. Gain is qualified review depth, not a new population/measurement.
- **O2 — APPROVED AS OPTION (owner, 2026-12-07).** Default remains D5 fixed 432 rows/set (2,160 total) within Q4 2,200/run. Size-up allowed only as pre-declared, pre-freeze contingency (never in-run): (1) pre-freeze only, (2) objective condition written before authoring and frozen in manifest with actual per-set size (imbalance/scope threshold → bounded size-up; record in A2 limitations; report per vocabulary without becoming a new selection axis per A3), (3) Q4 cap re-set before capture starts (post-start cap change = deviation, prereg §7).

## 5. What is **not** changed by this card

D1–D10 stand as ratified: the author/reviewer rule (D1), blind independence (D2), in-umpire location with
the external-import path (D3), the set shape and disjointness (D4), the budget of K = 5 × 432 rows =
2,160 decisions (D5), the split mechanics (D6), the file and manifest layout (D7), the cost treatment
(D8), the six acceptance gates (D9) and the claim ceiling (D10). The prereg's thresholds, metrics,
denominators, exclusions, sizing rule, intervals, decision rule and claim ceiling are untouched. **A1–A4
are ratified (A4 with visible-not-verified caveat); O1–O2 remain owner decisions with the conditions above.**

## 6. Verification (2026-12-04)

```sh
# Q2/Q3/Q4 are ratified; the ratified answer is D1-D10
grep -n 'Q2 RATIFIED\|Q3 RATIFIED\|Q4 RATIFIED' reports/RR-G3D19-DECISIONSET-20261203.md
git log --oneline -1 -- reports/RR-G3-CORPUS-PLAN-20261204.md          # e3ff28e

# the ratified D-items this card cites
grep -n '| D1 |\|| D4 |\|| D5 |\|| D6 |\|| D7 |\|| D9 |' reports/RR-G3-CORPUS-PLAN-20261204.md

# prereg: set selection is already forbidden post-output; the roster freeze is not stated
grep -n -A3 'Independence (the falsifier' /home/theb/Documents/umpire/design/W9-G3-PREREG.md
grep -n 'roster' /home/theb/Documents/umpire/design/W9-G3-PREREG.md reports/RR-G3-CORPUS-PLAN-20261204.md || echo 'no roster freeze stated'

# the earlier draft's premise is not in the repo record
grep -rn 'developer lane\|lanes may author' reports/ handoff/ design/ | head -5 || echo '(no hit: O1 premise is session-only)'

# lane ownership, for O1 condition 1
grep -n 'research lane\|hermes lane\|opencode lane\|dsh lane' handoff/LANES.md | head -6
```

## 7. Claim ceiling

No cost, paging-quality, model-quality, safety, availability, redaction or determinism claim. Page-table
derivation determinism only where stated elsewhere; model output determinism never. `never_observed`
remains right-censored. This is a **construction** recommendation — it is not evidence of transfer, and
nothing in G3 is verifiable until the corpus and the hash-pinned evaluator exist.

## 8. Proposed LOG02 row (do not append without owner authorization)

```text
| RR-G3-CORPUS-RECOMMENDATION-20261204 | g3-corpus-amendments | RESHAPED FROM A PARALLEL Q2 ANSWER INTO AMENDMENTS TO THE RATIFIED G3 CORPUS PLAN (Q2 AND Q3 RATIFIED 2026-12-04 AGAINST D1-D10 IN reports/RR-G3-CORPUS-PLAN-20261204.md, e3ff28e; REOPENS NOTHING). FOUR AMENDMENTS: A1 FREEZE THE SET ROSTER (IDS, POPULATIONS, VOCABULARIES, DIVERSITY RATIONALE) IN THE CORPUS-LEVEL MANIFEST BEFORE THE FIRST DECODE (THE PREREG FORBIDS SELECTING A SET AFTER SEEING ARTIFACT OUTPUT BUT DOES NOT FREEZE THE ROSTER); A2 A POPULATION-AND-LIMITATIONS BLOCK IN EACH SET policy.md (POPULATION, VOCABULARY, KNOWN LIMITATIONS); A3 THE SET-SELECTION RULE WRITTEN DOWN BEFORE AUTHORING (NO SET CHOSEN BECAUSE OF HOW THE ARTIFACT BEHAVED); A4 NAMED AUTHOR, REVIEWER, BLIND-TO-ARTIFACT-OUTPUT FLAG, INDEPENDENCE TAG AND ATTESTATION DATE PER SET IN THE MANIFEST. TWO OWNER DECISIONS: O1 MAY DEVELOPER LANES AUTHOR LABEL SETS (SESSION-SUPPLIED, NOT IN THE REPO RECORD) - ONLY WITH LANE CLEARANCE, EVALUATION INDEPENDENCE (PREREG 3.2.2: AUTHORING AND REVIEW BY PEOPLE WHO DID NOT RUN THE EVALUATION) AND THE SINGLE-AUTHOR CLAIM CEILING; O2 MAY A SET BE SIZED UP FOR IMBALANCE OR SCOPES (CONFLICTS WITH THE RATIFIED D5 BUDGET AND Q4 CAP - ONLY PRE-FREEZE, WITH THE CONDITION WRITTEN BEFORE AUTHORING AND THE CAP RE-SET; NEVER IN-RUN). ALREADY-COVERED SECTIONS (SET SHAPE, BLIND INDEPENDENCE, LABEL POLICY, FLOOR, SPLIT, MANIFEST, REPORTING, ABORT RULES) MAP TO D2, D4-D7, D9 AND PREREG 4.2/6.3/7/10; Q2/Q3/Q4 ARE NOT REOPENED. NO SPEC/CODE/CAPTURE/DECODE/SPEND/PUSH. CARD: reports/RR-G3-CORPUS-RECOMMENDATION-20261204.md |
```

## 9. Not done here (owner acts)

- A1–A4 ratified (2026-12-04); O1/O2 approved as options with conditions (2026-12-06/07). The ratified plan D1–D10 and the prereg are unchanged except A1–A4/O1/O2 conditions now constrain corpus construction as recorded above.
- No corpus rows, labels or real messages proposed; the actual ≥5 sets remain work for whoever authors them.
- No write to any prereg, spec, schema, corpus or installed copy; no capture, decode, server start, model
  call or spend; no push by this card.
