# RR-G3-A4-BUILDER-FIX-20261208 — the A4 blind flag is required at build time, the decision prompt must name the vocabulary, and four reconciliation findings on the five authoring skeletons

Date: 2026-12-08. Lane: **research** (owns `research/**`). No code landed in either repo by this pass:
the amendments are **staged** and delivered through an owner-run copy script. No capture, no decode,
no model call, no spend, no tag, no publish, no push, no change to any frozen input, spec, schema or
corpus byte, and **the five `authoring.json` skeletons are left untouched**.

Companion drafts (owner places; all three are outside the repo at authoring time):

- `umpire/calibration/make_corpus_g3.py` — the **amended builder** (rebased on the other lane's
  committed fix): the A4 provenance is **required at build time**, a contradictory blind flag is
  refused, the **decision prompt must name the set's vocabulary** (with a composer for it), and the
  frozen policy renders the independence tag and the blind flag.
- `umpire/calibration/g3/POLICY-TEMPLATE.md` — the **amended template**: the independence tag and the
  blind flag are rendered from the authoring file, with the "provenance, not attestation" note.
- `umpire/calibration/test_make_corpus_g3.py` — the **other lane's test file, unchanged**, plus five
  build-time cases (8 tests total).

## 1. State: the other lane's fix is in, and this bundle sits on top of it

The other lane reported a real gap: A4 says the manifest carries `blind_to_artifact_output`, but the
builder copied only `independence` (plus the author/reviewer/attestation dates) into the manifest entry,
and the flag was not rendered into `policy.md`. Verified on the pre-fix builder:
`grep -c 'blind_to_artifact_output' calibration/make_corpus_g3.py` → **0**; the flag existed only in
`authoring.json`, invisible in both frozen outputs.

They then landed the fix themselves (`f9db132`): the one-line manifest addition,
`calibration/test_make_corpus_g3.py` (3 tests) and a `tools/run-ci.sh` line, with `bash tools/run-ci.sh`
→ ALL GATES GREEN.

**This bundle is rebased on `f9db132` and changes none of their behaviour that their tests observe:**

- their manifest line is **kept**;
- their three test cases — flag true, flag false, flag absent → `None` — **pass unchanged** against the
  amended builder (measured: 3 tests, OK);
- their CI wiring is untouched.

What remains for the freeze is therefore **not** "carry the flag" (done) but three things the landed
fix does not do: the flag and the rest of the A4 provenance are **not required** (so a set with `TBD`
provenance can still be frozen, and the manifest would carry the placeholder as if it were provenance);
the flag is **not checked for contradictions**; and the **decision prompt is not required to name the
set's vocabulary** — which is the freeze blocker in §4.2.

## 2. What the amended builder does

| change | where | why |
|---|---|---|
| the manifest entry carries **`blind_to_artifact_output`** beside `independence` and the A4 dates | `finalize()` | **the other lane's line, kept** |
| the **A4 fields are required at build time**: `authored_by`, `reviewed_by`, `blind_to_artifact_output`, `independence`, `attested_on`, `authored_on` must be filled and not `TBD`; the flag must be a boolean | `load_authoring()` | a set cannot be built with placeholder provenance, so the normal path cannot freeze one either. The freeze **warns** about placeholders rather than refusing, so their test cases keep their behaviour |
| a **contradiction is refused at build time**: a `blind-*` tag with the flag false | `load_authoring()` | a tag that claims blindness cannot sit next to a flag that denies it. `blind_to_artifact_output: false` is therefore only coherent with the `external-import` tag |
| the **decision prompt must name the set's vocabulary**: every label must appear in `guide_text` as a **token** (not a bare substring) | `load_authoring()` | see §4 finding 2 — this is the check that would have caught the skeletons' generic guide |
| `guide_examples` may be supplied **instead of** `guide_text`, and the builder composes the fit corpus's shape (labels, one example each, `Message: `) | `compose_guide()` | the fit corpus's guide names the labels and shows an example each; a composed guide cannot drift from the set's vocabulary |
| `policy.md` renders the **independence tag** and the **blind flag** — from the template **and** from the fallback template | `render_policy()` + `POLICY-TEMPLATE.md` | the frozen policy is what a reader consults; the flag must be visible there. The owner recorded the policy rendering as optional — it is an enhancement here, not a compliance fix |

Nothing else changed: the split rule, the seed derivation, the row checks, the floor, the freeze and
capture stages, the checksums and the output file names are as committed.

## 3. Test evidence (2026-12-08)

| suite | against | result |
|---|---|---|
| the other lane's `test_make_corpus_g3.py`, **byte-identical** | the amended builder | **3 tests, OK** — no case superseded, no behaviour changed |
| this bundle's `test_make_corpus_g3.py` (their three cases + five build-time ones) | the amended builder | **8 tests, OK** — the five added cases cover: the guide must name the vocabulary; an unfilled A4 field; a contradictory blind flag; `guide_examples` composed into a guide; the policy rendering the blind flag |
| the five real skeletons, copied into a scratch tree | the amended builder | the skeleton as it stands is **refused** for the guide (`guide_text does not name the label(s) ['approve', 'request_changes', 'comment'] — the decision prompt must carry the set's own vocabulary, as the fit corpus's guide does`); with the guide fixed it is refused for the unfilled A4 field; with a contradictory flag it is refused; with A4 filled and consistent it builds, and `policy.md` shows the tag and the flag |
| `finalize --stage freeze` on a built set | the amended builder | the manifest entry carries `blind_to_artifact_output` beside the A4 provenance — the other lane's behaviour, unchanged |

## 4. Four reconciliation findings on the five skeletons

Read from disk on 2026-12-08 (the skeletons are untracked; **this lane did not modify them**).

1. **The skeletons pre-empt the roster.** `calibration/g3/ROSTER.md` still carries **`OWNER: TBD` in
   eight places** — the roster is unfilled — while the skeletons already fix five populations and five
   vocabularies. A1/A3 require the roster (and the selection rule) to be written **before** any set is
   authored; as it stands the corpus-level record and the per-set records disagree about what was
   decided, and only one of them is written down. **Pick one and make them agree**: either fill the
   roster with the skeletons' values (adopting their populations/vocabularies and writing the A3 rule
   text for them), or apply the staged roster proposal (Deliverable K) and regenerate the skeletons from
   it. Two rosters must not exist.
2. **The skeletons' `guide_text` names no label.** All five carry
   *"Read the message and choose exactly one label from this set's vocabulary. Message: "*. The fit
   corpus's guide names the four labels and gives an example each, because the guide **is** the decision
   prompt: without the vocabulary, the capture would not be about the set's labels at all. The amended
   builder now refuses this, and `guide_examples` composes a conforming guide from one example per label.
   **This is a freeze blocker**, and it is the check the amended builder adds.
3. **The arities are uniform (3, 3, 3, 3, 3).** The roster's own diversity requirement is about
   populations and vocabularies, so this is a legitimate choice, not an error — but it leaves the
   **arity effect untested**: the number of classes changes the top-probability geometry, which is one
   of the shifts the artifact's calibration has to survive. The staged proposal (Deliverable K) varies
   arity 5/4/4/3/2 for that reason. Either is defensible; it should be a **recorded** choice, not an
   accident of the skeleton template.
4. **One vocabulary is a labelling task, not a routing task.** `g3-04`'s `positive` / `negative` /
   `mixed` over product reviews is **sentiment labelling**: the "primary action the sender needs" rule
   that the fit corpus's policy uses has no counterpart there, and A3 asks for vocabularies that are
   *decision-relevant to the sender decision the artifact makes*. `g3-05`'s `critical` / `high` / `low`
   over operations alerts is defensible on that reading (severity triage **is** a decision). Options:
   replace `g3-04`'s vocabulary with a routing-shaped one, or record the departure and its reason in the
   A3 selection rule (the rule allows the owner to say why a vocabulary is decision-relevant, and says a
   drop must be recorded for feasibility, never for artifact behaviour).

For the record, the skeletons' populations form a coherent **software-development** shift away from the
fit corpus's customer-support domain (code review, issue tracker, internal documents, product reviews,
ops alerts) — a clean single-axis domain shift, and a different trade-off from the staged proposal's
five-industry spread (which included a deliberate near-domain hard case). Both are legitimate; the
roster must say which one is the corpus.

## 5. Three flaws this amendment had, found by testing itself, and fixed

Recorded because they are the kind of thing a reviewer should be able to check:

1. **A substring match is not a token match.** The first version of the guide check tested
   `lab not in guide`; with the test fixture's one-letter labels, the article *"a"* in an English
   sentence satisfied it. The check is now **token-bounded** (`_mentions_label`, a word-boundary regex).
   A label that is itself a common word can still false-pass — D4 keeps such labels (the fit corpus's
   `other`) out of the roster anyway.
2. **The fallback policy template was weaker than the template file.** When `POLICY-TEMPLATE.md` is
   absent, `render_policy()` used a built-in string that carried neither the independence tag nor the
   blind flag — the exact gap this amendment closes, re-opened on the fallback path. The fallback now
   carries both.
3. **A composed guide was not written back.** `load_authoring()` composed the guide locally, but
   `build()` read `spec["guide_text"]` again — so a set with `guide_examples` and no `guide_text` crashed
   with a `TypeError` instead of building. The composed guide is now stored back into the spec.

## 6. What is unchanged

- The **prereg's** bytes, the Q2 plan's D1–D10, A1–A4, O1, O2 and the evaluator readings (2026-12-07)
  are untouched by this pass.
- The **other lane's landed fix** (`f9db132`) is kept, not overwritten: the manifest line is in the
  amended builder, their three test cases pass unchanged, and their CI wiring is untouched.
- The **five skeletons** are untouched: their rows stay empty by design, their `TBD` fields stay `TBD`,
  and their values stay as drafted.
- The builder's split rule, seed derivation, row validation, floor, freeze/capture stages and checksums
  are as committed at `07e9273`.

## 7. Limits and claim ceiling

- This card makes **no** causal, cost, cost-saving, paging-quality, model-quality, safety, availability,
  redaction or determinism claim. The only determinism asserted is byte-stable recomputation of the
  evaluator's own output and of the builder's split.
- **No new measurement is produced.** The amendments change refusals, one carried field and one rendered
  field; no number moves.
- **No corpus content** is proposed: no rows, no labels, no messages, no real data. Authoring time stays
  **UNMEASURED**.
- The proposals in §4 are the **owner's** calls: which roster, which arities, which vocabulary for
  `g3-04`.
- **Capture, decode and spend remain separately owner-authorized**; this pass authorises none of them.

## 8. Reproduction

```sh
# the other lane's fix, and what it does not cover
git -C /home/theb/Documents/umpire show --stat --oneline f9db132
grep -n 'blind_to_artifact_output' /home/theb/Documents/umpire/calibration/make_corpus_g3.py

# the skeletons' guides name no label
python3 - <<'PY'
import json, pathlib
for i in range(1, 6):
    d=json.loads(pathlib.Path(f"/home/theb/Documents/umpire/calibration/g3/g3-0{i}/authoring.json").read_text())
    print(f"g3-0{i}: labels named in the guide ->", [l for l in d["labels"] if l in d["guide_text"]])
PY

# the roster is still unfilled while the skeletons are written
grep -c 'OWNER: TBD' /home/theb/Documents/umpire/calibration/g3/ROSTER.md

# after the amendment (in the umpire checkout)
cd /home/theb/Documents/umpire
python3 -m unittest calibration/test_make_corpus_g3.py -v      # 8 tests
python3 calibration/make_corpus_g3.py build --set calibration/g3/g3-01/authoring.json   # refused: guide/A4
python3 spec/test_g3_eval.py
bash tools/run-ci.sh
```

## 9. Not done here (owner acts)

- No file written into either repo by this lane; no commit, no stage, no push.
- **The five skeletons are untouched** — the builder now tells the author exactly what is missing.
- No capture, decode, server start, model call or spend; no change to any frozen input, spec, schema or
  corpus byte; no CI change.
- The day file (`reports/RR-DAY-20261208.md`) belongs to the review lane.
