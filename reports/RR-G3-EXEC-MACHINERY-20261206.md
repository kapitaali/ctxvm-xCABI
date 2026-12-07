# RR-G3-EXEC-MACHINERY-20261206 — research pass: the G3 execution machinery (evaluator, tests, corpus builder, templates)

Date: 2026-12-06. Lane: **research** (owns `research/**`). No code landed in either repo by this pass:
the artefacts below are **staged** and delivered through an owner-run copy script. No capture, no decode,
no model call, no spend, no tag, no publish, no push, no change to any frozen input, spec, schema or
corpus byte.

Companion drafts (owner places; both are outside the repo at authoring time):

- `umpire/spec/g3_eval.py` — the **evaluator** (card section 3.5's contract, the ratified section 6.1
  rule, the E1 margin scale, the E2 apply-path pin).
- `umpire/spec/test_g3_eval.py` — the **test suite** (18 tests).
- `umpire/calibration/make_corpus_g3.py` — the **corpus builder** (the mechanical 80 % of authoring a
  set; it never invents content).
- `umpire/calibration/g3/POLICY-TEMPLATE.md`, `umpire/calibration/g3/LABELLING-WORKSHEET.md` — the
  per-set policy skeleton and the human labelling worksheet.

## 1. Why this pass

After Q1–Q5 were ratified (ctxvm `reports/RR-G3D19-DECISIONSET-20261203.md`; umpire `deb9da1`), the
remaining execution gates were two artefacts, and both were missing on disk on 2026-12-06:

| gate | state on 2026-12-06 |
|---|---|
| the corpus | `calibration/g3/` **does not exist** — no `<set_id>/`, no manifest, no hashes |
| the evaluator | **does not exist** — and card section 3.5 requires it to *exist, be committed and be hash-pinned in the corpus manifest* **before the first decode** |

The evaluator is the half that is not human labour: it can be written, reviewed and pinned *while* the
labels are being authored, which is exactly how the card orders the work. This pass builds it.

## 2. What the evaluator implements (and what it deliberately does not)

- **Modes** `report` / `write PATH` / `check PATH`, the same three-mode shape as `spec/calibration_ci.py`
  and `spec/transfer_eval.py`; `check` recomputes and exits 1 on drift.
- **Offline, stdlib-only**, plus the repository's own `spec/calibration_tools.py` — that module **is** the
  apply path (erratum E2): the artifact's confidence is `isotonic_apply(points, top_probability)` with
  `artifact["isotonic"]["points"]`, the same call `spec/transfer_eval.py:78` makes. The manifest pins
  that file's sha256, its import (`spec/ledger_tools.py`), the artifact, and the evaluator's own sha256;
  the evaluator **refuses to score** if any pinned hash differs.
- **Fixed constants inside**, no environment variable and no CLI knob: bootstrap n=2000 / seed=42; ECE
  bins=10; log-loss clip 1e-6; margin **0.02 absolute in each metric's own units** (E1); per-set guard
  +0.04; K ≥ 5; cross-fit folds=5; excluded fraction limit 2 %; the card's section 4.1 metric formulas.
- **Per-set rows in the output**, and the aggregate is recomputed **from** the per-set records.
- **The ratified rule** (section 6.1): PASS iff the cluster-bootstrap 95 % upper bound ≤ +0.02, no set's
  point Δ above +0.04, the artifact not worse than raw beyond the margin on any set, and all K sets
  evaluated and reported; FAIL iff the aggregate lower bound > +0.02 or the artifact is worse than raw
  beyond the margin on any set; **INCONCLUSIVE otherwise, and INCONCLUSIVE is not a PASS**. The headline
  verdict is the **primary** metric's (Brier); the co-primary (log-loss) and secondary (ECE) verdicts are
  reported beside it, never substituted for it, and a disagreement is **flagged, not absorbed**.
- The verifier does not emit a "no detectable degradation" wording anywhere — that phrase belongs to the
  inherited non-inferiority rule, which is not inherited.

## 3. Two readings the card admits, stated rather than silently chosen

**Both readings were CONFIRMED by the owner on 2026-12-07** (see
`reports/RR-G3-READINGS-CONFIRMED-20261207.md` and umpire
`design/W9-G3-RATIFICATION-20261204.md` §7). They settle an *interpretation*, not a threshold: the
margin, the set floor, the row budget, the capture cap and the decision rule are unchanged, and
**capture, decode and spend remain separately owner-authorized**.

1. **Cross-fitting (section 3.3).** The fit part is split into 5 folds; for each fold an isotonic/1 map
   is fitted on the **other four** folds; each held-out row's T_i confidence is the **mean** of the five
   leave-one-fold-out maps applied to it. No held-out row is in the fit part, and no fit-part row is
   scored by a map that saw it. The card's phrase *"out-of-fold prediction set"* is read as this
   cross-fitted prediction. **Confirmed by the owner, 2026-12-07.**
2. **Exclusions (section 4.2).** *attempted* = the corpus rows; *decoded* = the corpus ids present in the
   capture; *excluded* = the difference; raw rows with no corpus id are reported separately as
   `unexpected_rows`. A set above 2 % excluded is **not evaluated**, so it cannot enter the aggregate.
   **Confirmed by the owner, 2026-12-07.**

## 4. The corpus builder: the mechanical 80 %, and its boundary

`calibration/make_corpus_g3.py` takes a human-written `authoring.json` (rows with ids, texts and gold
labels; the policy text; the population note; the known limitations; the independence fields) and writes
`corpus.jsonl` (the exact shape `calibration/capture.py` validates), `split.json` (root seed, per-set
seed, ratio, per-label counts, the assignment), `policy.md` (the A2 population-and-limitations block
included) and a per-set `checksums.sha256`; then `finalize --stage freeze` writes the corpus-level
manifest and `checksums.sha256` **before any decode** (card 3.4 step 0), and `finalize --stage capture`
adds each set's `capture.meta.json` and `raw.jsonl` hashes so the evaluator can pin them (3.5).

**It never invents corpus content.** It refuses: duplicate ids or texts, a gold label outside the
vocabulary, blank/padded/multiline/non-ASCII text, a vocabulary outside 2–5 labels, a label with too few
rows to split, and a held-out part below the **≥100** floor (Q3's coupling) unless `--min-heldout` says
otherwise. A set that cannot be evaluated is refused at build time rather than at scoring time.

## 5. Verification (2026-12-06, in a scratch tree outside both repos)

| check | command | result |
|---|---|---|
| the test suite | `python3 spec/test_g3_eval.py` | **18 tests, 0 failures** (a scratch tree holding copies of umpire's `calibration_tools.py`, `ledger_tools.py`, `transfer_eval.py` and the W9 arm captures) |
| **the numbers are the shipped numbers** | the differential test recomputes the W9 A1 arm and compares | reproduces the **published** A1 figures (`reports/RR-W9TRANSFER-20261101.md:23-25`): ECE A0 0.0558 / arm 0.1239 / Δ +0.0682 [−0.0190, +0.1230]; Brier 0.1517 / 0.1454 / Δ −0.0063 [−0.0362, +0.0224]; accuracy 0.7333 / 0.8222 / Δ +0.0889 [+0.0222, +0.1556] — and `g3_eval`'s own metric and bootstrap functions agree with `spec/transfer_eval.py`'s to 4 decimals on the same rows |
| the rule's boundaries | the decision-rule tests | PASS / FAIL (aggregate lower bound) / FAIL (worse than raw) / INCONCLUSIVE (straddling interval, per-set guard, K < 5, a set not evaluable); **INCONCLUSIVE is never PASS** |
| the formulas | the formula tests | the card's log-loss by hand (with the 1e-6 clip), ECE with 10 bins (0.45 on the fixture, and it differs from the 2-bin value) |
| the cross-fitting | the cross-fit test | no fold model uses its own fold; the prediction equals the independently recomputed mean of the leave-one-fold-out maps |
| the modes | the mode tests | `report` is byte-stable across runs; `write` then `check` → rc 0; a tampered verdict → `check` rc 1 "DRIFT"; a tampered input file → the evaluator refuses; a manifest without the capture stage → the evaluator refuses |
| the whole pipeline | generator + evaluator on a synthetic 5-set corpus | `build` ×5 → `finalize --stage freeze` → fixture capture → `finalize --stage capture` → `g3_eval.py report` (per-set rows, aggregate, per-metric verdicts, headline) → `write` → `check` rc 0 |

## 6. Limits and claim ceiling

- This card makes **no** causal, cost, cost-saving, paging-quality, model-quality, safety, availability,
  redaction or determinism claim. The only determinism asserted is byte-stable recomputation of the
  evaluator's own output and of the synthetic fixture, measured above.
- **No new measurement is produced.** The only numbers are the W9 A1 figures **reproduced** from the
  existing capture, and the fixture's synthetic outputs (which are fixture artefacts, not results).
- The corpus is still absent: `calibration/g3/` does not exist in the umpire checkout, so **nothing about
  transfer has been measured**, and the evaluator has never seen a real label set.
- The evaluator is a **draft for the umpire lane to review and land**; the research lane writes no
  umpire byte. Two wiring steps are outside this lane's files and need the owner's hand: adding the
  suite to `tools/run-ci.sh` (gate 2/3) and adding the verdict check to the gates job.
- The two readings in section 3 are interpretations of frozen text and are flagged for confirmation.

## 7. Reproduction

```sh
# the suite (in the umpire checkout, once the files are landed)
python3 spec/test_g3_eval.py
python3 -m unittest discover -s spec -p 'test_g3_eval.py'

# the evaluator's three modes
python3 spec/g3_eval.py report
python3 spec/g3_eval.py write calibration/g3/verdict.json
python3 spec/g3_eval.py check calibration/g3/verdict.json     # exit 1 on drift

# the corpus builder
python3 calibration/make_corpus_g3.py build --set calibration/g3/<set_id>/authoring.json
python3 calibration/make_corpus_g3.py finalize --stage freeze   # BEFORE any decode
python3 calibration/make_corpus_g3.py finalize --stage capture  # before scoring

# the freeze check the card names (card 3.4, step 0)
sha256sum -c calibration/g3/checksums.sha256

# the differential test's published reference (the numbers it must reproduce)
grep -n 'ECE     A0 0.0558\|Brier   A0 0.1517\|acc     A0 0.7333' reports/RR-W9TRANSFER-20261101.md
```

## 8. Not done here (owner acts)

- No file written into `/home/theb/Documents/ctxvm` or `~/Documents/umpire`; no commit, no stage, no push.
- **No corpus**: no set, no row, no label, no capture. The evaluator and the builder are the machinery,
  not the data.
- No capture, decode, server start, model call or spend; no change to any frozen input, spec, schema,
  corpus or installed copy; no CI or ledger change.
