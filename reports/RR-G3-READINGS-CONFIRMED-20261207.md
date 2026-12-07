# RR-G3-READINGS-CONFIRMED-20261207 — owner confirms the two G3 evaluator readings (cross-fitting, exclusions)

Date: 2026-12-07. Lane: **research** (owns `research/**`). No code landed in either repo by this pass:
the amendments below are **staged** and delivered through an owner-run copy script. No capture, no
decode, no model call, no spend, no tag, no publish, no push, no change to any frozen input, spec,
schema or corpus byte.

Companion drafts (owner places; both are outside the repo at authoring time):

- `umpire/spec/g3_eval.py` — the **amended evaluator**: the header now records that both readings were
  confirmed by the owner on 2026-12-07, and each bullet carries the confirmation inline. The evaluator's
  **numbers and rule are unchanged**; only the header note and its sha256 change.
- `umpire/design/W9-G3-RATIFICATION-20261204.md` — the **amended answers-of-record card**: a new §7
  ("Readings confirmed (owner, 2026-12-07)") states the two readings, what the confirmation does and
  does not do, and that the prereg's own bytes are unchanged.
- `ctxvm/reports/RR-G3-EXEC-MACHINERY-20261206.md` — the **amended RR card**: §3 now records the
  confirmation instead of asking for it.

Also shipped for the owner to paste: `ctxvm-reports/recorded-readings-block.txt` — the "Recorded
(2026-12-07)" block for `reports/RR-G3D19-DECISIONSET-20261203.md`. **This lane does not write that
card** (it is the owner's live decision record).

## 1. What the owner confirmed, in the owner's words

> confirm the two evaluator readings (cross-fit = 5 leave-one-fold-out maps averaged per held-out row;
> exclusions = attempted corpus rows, decoded present, excluded difference; stray raw rows reported
> separately). Capture/decode/spend remain separately owner-authorized.

## 2. What each confirmed reading is, precisely

| # | frozen text | the confirmed reading | where it lives in the code |
|---|---|---|---|
| 1 | prereg §3.3 — *"split its fit part into K = 5 folds … T_i's score on R_i's held-out rows is the out-of-fold prediction set"* | **cross-fit = 5 leave-one-fold-out maps averaged per held-out row**: for each fold an isotonic/1 map is fitted on the **other four** folds; each held-out row's T_i confidence is the **mean** of the five maps applied to it. No held-out row is in the fit part; no fit-part row is scored by a map that saw it. Fold assignment derives from the set's own recorded seed | `spec/g3_eval.py` `cross_fitted_confidences()` |
| 2 | prereg §4.2 — *"the report states `decoded / attempted / excluded` per set, and a set with >2 % excluded rows is inconclusive"* | **exclusions = attempted corpus rows, decoded present, excluded the difference**; raw rows with no corpus id are reported **separately** as `unexpected_rows`. A set above 2 % excluded is **not evaluated**, so it cannot enter the aggregate | `spec/g3_eval.py` `evaluate_set()` (and `verdict_for()`) |

The prereg's own bytes are **unchanged**: `design/W9-G3-PREREG.md` stays as drafted on 2026-12-02 and
amended by E1–E4. What changed is the **reading** of two passages of it, now recorded beside the card
rather than written into it.

## 3. What the confirmation does and does not do

- It settles an **interpretation, not a threshold**. The margin (0.02 absolute per metric), the set floor
  (K ≥ 5 coupled to ≥ K × 100 held-out rows), the row budget (144 held-out + 288 fit per set), the
  capture cap (450 per set / 2,200 per run), the decision rule and the per-set guard are **unchanged**;
  no number in the record moves.
- It authorises **no** capture, decode, evaluator run, server start, model call or spend. **Capture,
  decode and spend remain separately owner-authorized.**
- The two operational gates are still open and neither is a decision: `calibration/g3/` still does not
  exist (no set, no manifest, no hashes), and the corpus plus its freeze are what the next owner act
  is.
- The evaluator's sha256 changes with the header note. The corpus manifest — which does not exist yet —
  will pin the **new** hash at freeze time; any manifest pinning the old hash is refused by the
  evaluator's drift check, which is the intended behaviour.
- The umpire CI wiring is already in place (`tools/run-ci.sh`: the suite in gate 2/3, and a **conditional**
  verdict check that skips until `calibration/g3/verdict.json` exists).

## 4. State verified on 2026-12-07

| item | state |
|---|---|
| ctxvm | `3782525` "G3 execution machinery: evaluator, tests, corpus builder" — the RR card and its LOG02 row committed; `origin/main` = `3782525` (the push is on the remote) |
| umpire | `07e9273` "G3 execution machinery: evaluator, tests, corpus builder" — the evaluator, the tests, the builder and the `tools/run-ci.sh` wiring committed; `origin/main` = `07e9273` |
| the corpus | `calibration/g3/` holds the two templates only — **no set, no manifest, no hashes** |
| the readings | confirmed by the owner on 2026-12-07; **not yet recorded on disk** before this pass |

## 5. Limits and claim ceiling

- This card makes **no** causal, cost, cost-saving, paging-quality, model-quality, safety, availability,
  redaction or determinism claim. The only determinism asserted is byte-stable recomputation of the
  evaluator's own output.
- **No new measurement is produced.** The amendments change prose and one file's hash; no number moves.
- The confirmation is an **owner decision recorded**, not a research-lane finding.
- `never_observed` stays right-censored.

## 6. Reproduction

```sh
# the confirmation as it now reads, in the three places
grep -n 'CONFIRMED BY THE OWNER 2026-12-07' /home/theb/Documents/umpire/spec/g3_eval.py
grep -n -A12 '## 7. Readings confirmed' /home/theb/Documents/umpire/design/W9-G3-RATIFICATION-20261204.md
grep -n 'Confirmed by the owner, 2026-12-07' /home/theb/Documents/ctxvm/reports/RR-G3-EXEC-MACHINERY-20261206.md

# the numbers and the rule are untouched by the amendments
cd /home/theb/Documents/umpire && python3 spec/test_g3_eval.py

# the corpus is still absent, and the CI verdict check stays skipped until it exists
ls /home/theb/Documents/umpire/calibration/g3
grep -n 'g3 verdict' /home/theb/Documents/umpire/tools/run-ci.sh
```

## 7. Not done here (owner acts)

- No file written into either repo by this lane; no commit, no stage, no push.
- **No corpus**: no set, no row, no label, no capture. The evaluator and the builder are the machinery,
  not the data.
- No capture, decode, server start, model call or spend; no change to any frozen input, spec, schema or
  corpus byte; no CI change.
- The day file (`reports/RR-DAY-20261207.md`) belongs to the review lane.
