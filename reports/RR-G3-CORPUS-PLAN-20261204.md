# RR-G3-CORPUS-PLAN-20261204 — research pass: a default, owner-ratable proposal for G3 Q2 (the corpus)

Date: 2026-12-04. Lane: **research** (owns `research/**`). No code change, no spec/schema/codec/validator/
vector/adapter/corpus byte changed, no package byte changed, no capture, no decode, no model call, no
spend, no push. This card records a research pass and the draft it produced; **it decides nothing**.

Companion draft (owner places; it is outside the repo at authoring time):

- `umpire/design/W9-G3-CORPUS-PLAN-20261204.md` — the **default proposal for Q2**: ten defaults (D1–D10)
  answering *who authors and reviews, the independence rule, where it is authored, what a set is, the
  confirmed K / row budget, the split mechanics, the files and manifests, the cost, the acceptance gates
  and the claim ceiling*, each with the one thing to change if the owner disagrees.

## 1. Why this pass

Q2 is the prereg's own named **binding constraint**: *"Who authors the ≥5 new label sets, at what cost, on
what authoring independence rule, and whether authoring happens in umpire or outside it"* — and, per the
card, *"without it the card cannot be executed"* (`umpire/design/W9-G3-PREREG.md` §9 Q2, §3.2.7). It has
been repeatedly reported as "still open" because it is a **question with several sub-parts and no
proposed default**: Q1, Q3 and Q4 each had a concrete proposal to react to; Q2 did not.

This pass supplies the missing thing: a default the owner can accept with edits, where every requirement
either reuses machinery that already exists in the umpire repo or is checkable by a command.

## 2. What the defaults rest on (verified today)

| fact | value | locator |
|---|---|---|
| the corpus is the scarce input and is project-authored | *"No second-domain corpus exists; authoring one ourselves would make the corpus even more project-authored than the existing one"* | `umpire/design/W9-TRANSFER.md:78-80` |
| the prereg's independence requirement | *"A set may not be authored, edited, or selected after looking at the artifact's calibrated output on it … Authoring and review are by people who did not run the evaluation"* | prereg §3.2.2 |
| existing labelling policy (the shape a set's policy should take) | *"Gold is the **primary action the sender needs**; an explicit ask beats mentioned context"*, per-label meanings, and the billing-vs-technical / existing-vs-new tie-breaks | `umpire/calibration/README.md:62-76` |
| corpus row shape and the capture tool's validation | `{id, state:{text}, message, labels:[…], gold, split}`; all rows of a file share one `labels` set; `split ∈ {train, validation, test}`; the tool has `--resume` | `umpire/calibration/capture.py:78-89,127-137`; row shape from `calibration/corpus-v2.jsonl` |
| deterministic stratified split with a fixed seed | `SEED = 20261023`; `SPLIT_COUNTS` per label (40/20/20) | `calibration/make_corpus.py:43-44`, `make_corpus_v2.py:25,52` |
| the existing corpus's split and fit sizes | 240 train / 120 validation / 120 test (60/30/30 per label); isotonic fitted on train+validation = 360, evaluated once on 120 | `calibration/README.md:37-38,116-117` |
| the capture meta schema already exists | `umpire-calibration-capture/0.1`: pin hashes, seed, host hash, platform, python, `wall_seconds`, `captured`, latency stats, the exact command | `calibration/corpus-v3.capture.meta.json` |
| the manifest format already exists | repo-root-relative `sha256sum -c` manifests, verified from the repo root | `calibration/checksums-v3.sha256`; `tools/run-ci.sh:37-41` |
| where a new corpus is gated | gate 1/3 ledger conformance (raw **and** calibrated), gate 1/3 checksums, gate 2/3 the drift-checked verdict | `tools/run-ci.sh:28-41,56-57` |
| measured capture rate (for the budget) | **10.8–12.6 s/decision**: W9 run 32 min 20 s for 180 decisions; corpus-v3 6060.5 s for 480 decisions | `reports/RR-W9TRANSFER-20261101.md:3-5`; `calibration/corpus-v3.capture.meta.json` |
| the capture is $0 by construction | local CPU runner, 4 threads, `-c 2048`; W9 recorded "CPU only, zero monetary spend" | `corpus-v3.capture.meta.json` `.pin.server_invocation`; `RR-W9TRANSFER-20261101.md:5` |
| the fit-side arm and the within-set fit need **no** capture | F reuses the existing corpus; T_i is fitted offline from R_i's fit part by cross-fitting | prereg §3.1, §3.3 |
| the K ↔ row coupling Q3 endorsed | a set below the **≥100 held-out rows** floor is not evaluable and counts against the corpus | prereg §3.2.5, §4.3 |

## 3. The defaults, in one table

| id | question | default |
|---|---|---|
| D1 | who authors / reviews | **owner authors; a second person who has not run the evaluation reviews**; if none exists, `independence: blind-single-author` and the claim ceiling drops (§8 of the draft) |
| D2 | independence | **blind**: policy frozen → labelled without model output → set hashed before the first decode → no post-decode edit (new set id instead) |
| D3 | where authored | **inside umpire** (`calibration/g3/<set_id>/`); outside authoring arrives as files+hashes and umpire **imports and captures** it (`provenance: external-import`) |
| D4 | what a set is | a distinct **2–5 label vocabulary** over a distinct population; label names disjoint from the fit corpus's four; rows **disjoint** from every other set and from the fit corpus (id **and** content hash); real (de-identified) population preferred, synthetic allowed and tagged |
| D5 | K and budget | **K = 5 × 432 rows = 2,160 rows / 2,160 decisions**; per set **144 held-out + 288 fit (2:1)**; **≈6.5–7.6 h, $0** |
| D6 | split | reuse the repo's stratified split; **per-set seed derived from a recorded root seed**; split names `train` (fit) / `test` (held-out) so `capture.py` is unmodified; assignment stored, not recomputed |
| D7 | files | per set: `policy.md`, `corpus.jsonl`, `split.json`, capture outputs, `capture.meta.json`, `checksums.sha256`; corpus-level `manifest.json` + `checksums.sha256` |
| D8 | cost | capture **2,160 decisions ≈ 6.5–7.6 h, $0**; **authoring/review time UNMEASURED** (no measurement exists in the repo) — recorded per set if the owner tracks it |
| D9 | "done" | **six acceptance gates** (freeze, disjointness, evaluability, capture soundness, evaluator pinned incl. the E2 apply-path pin, gates green) — all true **before** the first decode |
| D10 | what it buys | a label-set transfer verdict on 5 sets under one pin/seed/machine; **not** domain transfer, model quality or safety; K=5 fragility stays; `never_observed` stays right-censored |

**Consistency check with the other decisions:** the D5 budget (2,160 decisions) fits the recommended Q4
run cap (2,200) and per-set cap (450); the 3:1 alternative (2,880 decisions, ≈8.6–10.1 h) would need a new
cap. The D5 held-out count (144) satisfies the ≥100 floor Q3's coupling line protects.

## 4. The two honest weak points (stated, not hidden)

1. **Independence is the one default that a single-person project cannot satisfy.** The draft does not
   pretend otherwise: D1 sets the single-author tag and **caps the claim** ("transfers to five new label
   sets authored by one person, blind to the artifact's output" — not independent validation). That is
   the same limitation `W9-TRANSFER.md:78-80` already records for the existing corpus.
2. **Authoring effort is unpriced.** The compute is measured (≈6.5–7.6 h, $0); the human labelling is not
   measured anywhere in the repo, so the draft records it as UNMEASURED and puts the number in the
   per-set `policy.md` if the owner tracks it. The owner is the only party who can price it, and it — not
   the decode — is the real cost of Q2.

## 5. Limits and claim ceiling

- This card makes **no** causal, cost, cost-saving, paging-quality, model-quality, safety, availability,
  redaction or determinism claim. The only determinism asserted in the referenced work is **page-table
  derivation**, never model output.
- **No new measurement is produced.** Every number is a repo measurement, a file check or an arithmetic
  application of a measured rate to a planned volume, with its locator.
- External claims carry their tier; none are used for a new finding in this pass beyond the cards already
  tiered (the corpus-authoring motivation stays the prereg's own, §3.2).
- The proposal is a **proposal**: it answers Q2 in a form the owner can accept or amend; it ratifies
  nothing, proposes no corpus content, and starts nothing.
- `never_observed` stays right-censored.

## 6. Reproduction

```sh
# the binding constraint and the independence requirement
grep -n -A6 'Who authors the sets' /home/theb/Documents/umpire/design/W9-G3-PREREG.md
grep -n -A4 'Independence' /home/theb/Documents/umpire/design/W9-G3-PREREG.md

# the project-authored limitation this default inherits
grep -n -A4 'What this cannot show' /home/theb/Documents/umpire/design/W9-TRANSFER.md

# the existing labelling policy, corpus shape, split seed and tool contract
sed -n '62,76p' /home/theb/Documents/umpire/calibration/README.md
sed -n '78,89p' /home/theb/Documents/umpire/calibration/capture.py
grep -n 'SEED\|SPLIT_COUNTS' /home/theb/Documents/umpire/calibration/make_corpus.py /home/theb/Documents/umpire/calibration/make_corpus_v2.py
grep -n 'add_argument' /home/theb/Documents/umpire/calibration/capture.py

# the measured rates the budget uses
python3 -c "import json;d=json.load(open('/home/theb/Documents/umpire/calibration/corpus-v3.capture.meta.json'));print(d['capture']['wall_seconds'],d['counts']['total'],d['capture']['wall_seconds']/d['counts']['total'])"
grep -n '10:17:44Z\|32 min 20 s' /home/theb/Documents/umpire/reports/RR-W9TRANSFER-20261101.md

# the gates a new corpus must join
grep -n 'calibration corpora\|calibration checksums\|transfer verdict' /home/theb/Documents/umpire/tools/run-ci.sh
```

## 7. Not done here (owner acts)

- No ratification of Q2 or of any other G3 question; no corpus rows, labels or real messages proposed; no
  capture, decode, server start, model call or spend; no write to any umpire or ctxvm repo byte.
- **The shared `reports/LOG02.md` row and the day-file section for this card are not written.** A proposed
  row text is delivered alongside the card for the owner or the review lane to append if authorized.
- No commit and no push.
