# RR-G3-Q5-RATIFICATION-20261204 — research pass: G3 Q5 (placement + ratification date), the answers of record, and two stale lines to rotate

Date: 2026-12-04. Lane: **research** (owns `research/**`). No code change, no spec/schema/codec/validator/
vector/adapter/corpus byte changed, no package byte changed, no capture, no decode, no model call, no
spend, no push. This card records a research pass and the draft it produced; **it decides nothing**.

Companion draft (owner places; it is outside the repo at authoring time):

- `umpire/design/W9-G3-RATIFICATION-20261204.md` — the **ratification record** for Q5: the ratified object
  with commit locators, the dates of record, the answers Q1–Q5 as ratified, the exact header to append to
  the card, the *Done when* reading, the two operational gates that remain open, and the frozen list.

Also shipped for the owner to paste: `ctxvm-reports/recorded-q5-block.txt` — the "Recorded — Q5" block for
`reports/RR-G3D19-DECISIONSET-20261203.md`. **This lane does not write that card** (it is the owner's live
decision record, actively edited); the text is delivered for the owner or the review lane.

## 1. State verified on 2026-12-04 (files win)

| fact | state |
|---|---|
| umpire HEAD | `b8f579c` "g3 corpus plan" — carries the **erratum** (155 lines) and the **corpus plan** (240 lines) |
| the prereg card's **E1–E4 fold** | **uncommitted** in this checkout: `git diff --stat -- design/W9-G3-PREREG.md` → **30 insertions, 8 deletions**; the erratum's one-line "Folded into …" note is also uncommitted |
| the card itself | `ef9a651`, draft date **2026-12-02**, status PROPOSED; §9 Q1 now carries the E1 per-metric margin ratification text |
| ctxvm decision record | `reports/RR-G3D19-DECISIONSET-20261203.md` — **Q1, Q2, Q3, Q4 ratified** (owner, 2026-12-04); "**G3 Q5 and D19 Q1–Q5 remain open**" |
| `calibration/g3/` | **does not exist** — no `<set_id>/`, no manifest, no hashes |
| the g3-evaluator | **does not exist** — §3.5 requires it committed and hash-pinned **before the first decode** |
| roadmap G3 line | `ctxvm/design/ROADMAP-OPENCODE-LANE.md:872` still `[ ]`; `:875-876` still says *"nothing is preregistered yet"*; `:879` still says *"prereg card still owed"* — **all three are stale** |
| state line | `ctxvm/handoff/PROJECT-STATE.md:22` next-three still reads *"G3 prereg, D17 publication, D19 owner-gated"* — stale after ratification |

## 2. What Q5 is, and the answer

Q5 asks two things and unlocks one: **confirm the card's path** in umpire `design/`; **ratify the date**;
then G3's *Done when* is satisfiable.

**Answer of record (proposed for the owner to sign):**

1. **Placement** — confirmed: `umpire/design/W9-G3-PREREG.md`, with the erratum and the corpus plan as
   sibling files. The three **stay separate**: the card is what a referee reads, the erratum is the audit
   trail, the corpus plan is the Q2 answer.
2. **Date** — the card's **draft/frozen date stays 2026-12-02**; the **ratification date is 2026-12-04**,
   recorded beside the card rather than written into it. Rewriting the card's date would destroy the
   property that makes a preregistration worth anything: that its thresholds predate the data.
3. **The two owner acts, in order** — (i) **commit the fold first** (a ratification must point at a
   commit, not at a dirty working tree); (ii) then append the ratification header and record the answer.

## 3. The *Done when*, read honestly

The roadmap's Done-when requires a card that is umpire-side, referee-checkable, with "frozen thresholds
**+ parse code**", dated after the 2026-11-18 approval (`ROADMAP-OPENCODE-LANE.md:877-879`). After
ratification, the card satisfies every element **under the contract reading** — §3.5 freezes the
parse-code *contract* — while the **existence** reading (the evaluator code) stays open until the
evaluator is written and hash-pinned, which §3.5 requires before the first decode anyway.

**Ratification closes the governance gate; it does not make G3 runnable.** Two operational gates remain,
and neither is a decision: the corpus does not exist, and the evaluator does not exist. Both sit inside
the separately-authorized execution step (Q2's artifact half; Q4's capture act).

## 4. The two stale lines to rotate (proposed text; not written by this lane)

`design/ROADMAP-OPENCODE-LANE.md` and `handoff/PROJECT-STATE.md` are **not** the research lane's to edit
(design/ needs owner clearance; handoff/ is review-lane owned). Proposed replacements, for the owner or
the review lane:

| file | as written | proposed |
|---|---|---|
| `design/ROADMAP-OPENCODE-LANE.md:872` | `- [ ] **G3. Equivalence-test preregistration …**` | `- [x] **G3. Equivalence-test preregistration …**` |
| `…:875-876` | *"nothing is preregistered yet, and nothing runs before it is"* | *"preregistered 2026-12-02, ratified 2026-12-04 (`umpire/design/W9-G3-PREREG.md`, + `…-ERRATUM-20261203.md`, + `…-CORPUS-PLAN-20261204.md`); the corpus and the hash-pinned evaluator are still owed, and nothing runs before they exist"* |
| `…:879` | *"prereg card still owed, dated after approval"* | *"prereg card exists (2026-12-02), ratified 2026-12-04; Q1–Q4 answered in `ctxvm/reports/RR-G3D19-DECISIONSET-20261203.md`; corpus + evaluator owed"* |
| `handoff/PROJECT-STATE.md:22` | *"G3 prereg, D17 publication, D19 owner-gated (P11/H19 closed on disk); page.evict/stub wire landed."* | *"G3 prereg ratified 2026-12-04 — corpus + hash-pinned evaluator still owed (Q2 artifact half, §3.5); D17 publication, D19 owner-gated (P11/H19 closed on disk); page.evict/stub wire landed."* |

## 5. What is frozen from 2026-12-04

The ratification record lists them: margin **0.02 absolute per metric** (ECE = 2 points; Brier/log-loss =
the card's proposal, not P5-derived); the **+0.04** per-set guard (anti-masking, **not** multiplicity
control); **K ≥ 5** coupled to **≥ K × 100 held-out rows** with `n ≈ 180(h/2)²` on the total; the
**2:1** fit:held-out ratio; ECE **10 bins**; bootstrap **n = 2000, seed = 42**, resampled unit = the set;
the capture caps **450 per set / 2,200 per run** at the measured 10.8–12.6 s/decision; the four PASS
conditions and **INCONCLUSIVE ≠ PASS**; no selective disclosure; the offline `isotonic_apply` apply path.
Any change to a threshold, margin, metric, exclusion, floor, budget or cap after this date is a
**deviation** (§7) unless it comes as a new dated amendment card; any change to the evidence base aborts
the run and starts a new freeze (§7).

## 6. Limits and claim ceiling

- This card makes **no** causal, cost, cost-saving, paging-quality, model-quality, safety, availability,
  redaction or determinism claim. The only determinism asserted in the referenced work is **page-table
  derivation**, never model output.
- **No new measurement is produced.** Every number is a repo state check or a locator, dated 2026-12-04.
- The external-claim caveats that ride with the Q1 ratification are carried unchanged: the TOST /
  equivalence machinery and the cluster-bootstrap theory are **UNVERIFIED in the research DB**, and an
  external citation is owed at use; the +0.04 guard is not a multiplicity correction.
- The ratification record is a **proposal for the owner's signature**. It authorises no capture, decode,
  evaluator run, model call or spend, and changes no repo byte.
- `never_observed` stays right-censored.

## 7. Reproduction

```sh
# umpire state: the fold is uncommitted; the erratum and the corpus plan are committed
git -C /home/theb/Documents/umpire log --oneline -3
git -C /home/theb/Documents/umpire diff --stat -- design/W9-G3-PREREG.md
git -C /home/theb/Documents/umpire show --stat --oneline b8f579c

# the answers of record
grep -n 'Q1 RATIFIED\|Q2 RATIFIED\|Q3 RATIFIED\|Q4 RATIFIED\|remain open' \
  /home/theb/Documents/ctxvm/reports/RR-G3D19-DECISIONSET-20261203.md

# the two operational gates that remain
ls /home/theb/Documents/umpire/calibration/g3 2>&1 | head -2
find /home/theb/Documents/umpire -maxdepth 2 -iname '*g3*' -not -path '*/.git/*'

# the stale lines to rotate
grep -n 'prereg card still owed\|nothing is preregistered yet' /home/theb/Documents/ctxvm/design/ROADMAP-OPENCODE-LANE.md
grep -n 'G3 prereg' /home/theb/Documents/ctxvm/handoff/PROJECT-STATE.md

# the card's own gates that still bind
grep -n 'sha256sum -c calibration/g3\|hash-pinned\|before the first decode' /home/theb/Documents/umpire/design/W9-G3-PREREG.md
```

## 8. Not done here (owner acts)

- No ratification performed by this lane; the prereg card is **not modified** (the header text in the
  ratification record is for the owner to append after committing the fold).
- No write to `reports/RR-G3D19-DECISIONSET-20261203.md` (the owner's live decision record) and no write
  to `design/ROADMAP-OPENCODE-LANE.md` or `handoff/PROJECT-STATE.md` — proposed texts only.
- **No LOG02 row appended and no day-file section** — shared surfaces; the row text is delivered for the
  owner or the review lane to append if authorized.
- No commit and no push.
