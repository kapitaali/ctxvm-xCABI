# RR-OWNER-DECISIONS-20261202 — research pass on three owner gates (G3 prereg, D17 hold, D19/P11/H19), with two cards drafted

Date: 2026-12-02. Lane: **research** (owns `research/**`). No code change, no spec/schema/corpus/adapter
byte changed, no model call, no spend, no publication, no push. This card records a research pass and the
two drafts it produced; **it decides nothing**.

Companion drafts (owner places; both are outside the repo at authoring time):

- `umpire/design/W9-G3-PREREG.md` — the **G3** preregistration card (umpire-side, referee-checkable,
  thresholds + parse-code contract frozen).
- `ctxvm/design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md` — the **D19** routing card (placement options,
  naming options, fail-closed tolerance, the hermes-lane instrument dependency).

## 1. State correction first (file-wins, `AGENTS.md` §6)

`handoff/PROJECT-STATE.md:22` reads *"G3 prereg, D17 publication, D19/P11/H19 owner-gated"*. On disk,
**P11 and H19 are closed**; only D19 of that trio is genuinely open.

| item | disk evidence | true state |
|---|---|---|
| **P11** (canonical order) | `handoff/QUESTIONS.md:17` — answered 2026-11-11, "(c) owner, (a) pointer; test FIRST"; `82f6a03` landed the vector pair + the level-2 derived-page-table assertion (`rust/crates/ctxvm-conformance/tests/key_order.rs`); `spec/rfc-0.1/COMPATIBILITY.md` applied as **D18**, C2 points at the vectors and the test | **closed on the ctxvm side.** Residual: D18 says the number "may be renumbered"; umpire's `00-SPEC.md:45` has its own ordering clause (informational, not validator-enforced) and does **not** point at ctxvm's conformance test |
| **H19** (docs/quickstart placement) | `AGENTS.md:53` lists `docs/`; `docs/quickstart.md` present (2,930 B); `reports/RR-DAY-20261120.md` closes it (owner "yes"); `design/ROADMAP-HERMES-LANE.md:172` ticked | **closed.** Residual: the quickstart says "nothing is published yet" — consistent with the D17 hold |
| **D19** (omission representation) | reviewer-ruled the wire (`reports/RR-OMISSIONANSWER-20261113.md`); `handoff/PROJECT-STATE.md:37` — "owner: ratify placement/names" | **open**: placement, naming, D-number, tolerance |

**Suggested action:** rotate `handoff/PROJECT-STATE.md:22` so the owner's queue shows only the two truly open
items (G3 prereg, D19 placement/naming) plus D17's undefined condition. A queue padded with closed items reads
as three pending decisions and invites re-litigating P11/H19. *(Review-lane file; not touched here.)*

## 2. G3 — calibration-transfer equivalence prereg

**Owed** (`reports/RR-G3APPROVE-20261118.md`): an umpire-side, referee-checkable prereg card with frozen
thresholds + parse code, **dated after 2026-11-18**. Frozen design carried from `reports/RR-P5CAL-20261110.md`:
margin **±2 pt**; **Brier/log-loss primary, ECE secondary**; **≥5 held-out NEW label sets** (the set is the
generalisation unit); **cluster bootstrap across sets**; **cross-fitting**; sizing `n ≈ 180 × (h/2)²`
(h=4 → ~720; h=6 → ~1,620); two-sided falsifier.

### Research-based findings folded into the draft

| # | finding | anchor |
|---|---|---|
| G3-1 | **The prereg must not inherit W9 by citation.** `~/Documents/umpire/design/W9-TRANSFER.md` (frozen 2026-11-01, no run) asks a different question — drop one label from the corpus the map was fitted on, one domain. G3 is ≥5 *new* label sets. Thresholds are restated and dated in the draft. | repo files |
| G3-2 | **The inherited rule is a power statement, not an equivalence test.** W9's rule ("material degradation iff ΔECE > +0.02 **and** the paired 95 % interval excludes 0; no detectable degradation iff the interval includes 0") would have labelled the existing probe's own point estimates — A1 **+4.7** pt, A2 **+1.9** pt — as "no detectable degradation", with A1 already **outside** the ±2 pt margin. The draft replaces it with an **equivalence-bound** rule (upper bound inside the margin), flagged as requiring owner ratification. | repo measurement (`RR-P5CAL` §Verdict 1) + abstract-verified [arXiv:2503.05336](https://arxiv.org/abs/2503.05336) (metrics must be applicable to the real-world decision) |
| G3-3 | **State the decision the metric feeds** — what changes for a caller on PASS vs FAIL — and keep the caller sentence proposed-only until then. | abstract-verified [arXiv:2503.05336](https://arxiv.org/abs/2503.05336) |
| G3-4 | **Publish per-set results next to the aggregate**, and name the cluster interval as *supporting*: with K = 5 clusters it is driven by five resampled numbers. Pooled accuracy concealing a fragile stratum is the documented failure mode ([arXiv:2608.00583](https://arxiv.org/abs/2608.00583), local read-level notes). | notes + my inference on small-cluster behaviour |
| G3-5 | **No selective disclosure:** every arm, every set, every excluded row is reported, including sets that fail. Undisclosed private testing and retracted scores are what produce a distorted leaderboard ([arXiv:2504.20879](https://arxiv.org/abs/2504.20879), abstract-verified). | abstract |
| G3-6 | **Make it rerunnable by a stranger:** exact commands, hashed manifest, pinned evaluator hash, pinned seed/build/machine, deviation log, and the standing gate "no new capture run before this card exists". "Referee-checkable" is a reproducibility requirement, and the documented failure mode is fractured conventions and sensitivity to setup ([arXiv:2405.14782](https://arxiv.org/abs/2405.14782), abstract-verified). | abstract |
| G3-7 | **Frame transfer as distribution shift explicitly:** calibration–accuracy relations are systematic and shift degrades calibration ([arXiv:2106.07998](https://arxiv.org/abs/2106.07998), abstract-verified), so the held-out label sets *are* the shift. | abstract |
| G3-8 | **The corpus plan belongs in the prereg**, with hashes and an authoring-independence rule — or the card is unrunnable. ≥5 new label sets do not exist, and W9 itself records that no second-domain corpus exists and that authoring one makes the corpus more project-authored. | repo files (`W9-TRANSFER.md` §"What this cannot show") + internal precedent (memento case-68: prereg freezes inputs+hashes; stop rule applied mechanically) |
| G3-9 | **Carry P5's per-scope fitting warning:** isotonic over a few dozen rows per scope overfits; fit per scope and report rows per scope. | repo measurement (`RR-P5CAL` §Verdict 2) |

**Binding fact for the owner:** the prereg is cheap; the **corpus** is the scarce input. G3's routing decision is
"who authors ≥5 new label sets, with what independence, under what hash manifest" — not "write the card". The
draft asks exactly that (Q2) plus four smaller questions (decision rule, set floor, capture budget, placement).

## 3. D17 — publication hold

**Ruling (2026-11-18, verbatim):** *"yes, packages and registries will be kept unreleased until we have enough
data"* → **(c) hold**, with a condition but **no threshold, sample size, metric, or date**
(`reports/RR-D17RULING-20261118.md`). Scope correction (`reports/RR-D17SCOPE-20261118.md`): D17 gates
**registry/package release only** — npm, crates.io, PyPI, the OpenCode npm submission, the Hermes catalog
entry. The public GitHub repo, the committed white-paper PDF, the ODPS hub and the XERJ listing are **already
public and unaffected**. Consent rule preserved: **no registry release ships capture as silent default-on; a
first-run notice naming the trace directory and the opt-out is the minimum** (D6/D14).

**Live re-verification 2026-12-02:** `npm view @ctxvm/{node,hermes,opencode,ai-sdk} version` → **E404 for all
four**; all four `package.json` files carry `"private": true`. The hold is intact and deliberate.

### Research-based findings

| # | finding | anchor |
|---|---|---|
| D17-1 | **Turn "enough data" into an indicator checklist, not a volume phrase.** This literature already does indicator-based release scoring, and disclosure usually happened *because someone asked*: FMTI 2024 scored 14 developers against 100 indicators — average **37/100 → 58/100**, with **16.6 indicators newly disclosed on average during the process**. A per-artifact checklist (provenance, structured metadata, version control, license, flaw-report route) makes the hold's exit condition inspectable by an external reader. | abstract-verified [arXiv:2407.12929](https://arxiv.org/abs/2407.12929) (TMLR 2025) |
| D17-2 | **Split artifact readiness from measurement depth, and say which binds.** Artifact readiness is largely met (frozen corpus drops with checksums, RFC + validator + conformance vectors, ODPS hub, public repo, quickstart). The thin side is measurement depth, and the repo's own ledger enumerates it: hard-fault recall **UNMEASURED (n=4)**, Part II METR **UNVERIFIED**, E1 **mixed** (control 41 identifier_scan / 21 tool_recall over 96 turns; advantage **42.9 % tool_recall** vs **2.4 % identifier_scan** against a ≤10 % stop rule — a positive on one source, a negative on the other), W8/W8B closed negative. Naming a few measurements with repro commands makes "enough data" checkable. | repo measurements (`research/e1-offline/RR-E1-RESULT.md`; `handoff/PROJECT-STATE.md` verification status) |
| D17-3 | **Ship a scoped, machine-readable flaw-reporting route before any registry release.** An audit of 12 AI reporting systems found five recurring design gaps (discoverability, scope, information collection, coordination, strict-liability guidance); the proposed system collects triage-relevant information through conditional logic and disseminates standardised, machine-readable reports. A released package with no defect channel accumulates unreported flaws silently — the same asymmetry D19 is about. | abstract-verified [arXiv:2606.31567](https://arxiv.org/abs/2606.31567) (ICML 2026); "To Err Is AI" (AAAI 2025) in the local DB, body not fetched |
| D17-4 | **Keep the consent gate independent of data volume and prepare it now (prepare-only, no tag/submit).** "No registry release ships capture as silent default-on + first-run notice" does not depend on "enough data", so D17 need not be a single undifferentiated blocker. | repo files + abstract-verified [arXiv:2411.00266](https://arxiv.org/abs/2411.00266) (provenance often unclear; few hosts offer structured metadata and version control → structured release artefacts are standard practice) |
| D17-5 | **Sequence D17 with D19 and the omission wire.** The regulatory framing we hold locally is that logs must enable traceability appropriate to intended purpose (AI Act Art. 12 record-keeping, `research/uncommitted/materials/papers/AI_Act_Article_12_Record_Keeping.md`). A release whose trace format cannot attest *omission* is weakest exactly where traceability matters. | local materials + repo files |
| D17-6 | **Weigh the hold against the "closed corpus" cost.** The best-practices paper argues that minimising published information about data harms transparency, accountability and innovation by denying researchers, auditors and affected people what they need. That does not override the consent gate, but an indefinite hold with no published signal has a real cost — another reason to make the exit condition concrete. | abstract-verified [arXiv:2501.08365](https://arxiv.org/abs/2501.08365) (abstract level; body not fetched) |

## 4. D19 — omission representation (the open part of D19/P11/H19)

Ruling to ratify (`reports/RR-OMISSIONANSWER-20261113.md`): an **optional, omitted-when-unknown** list of
removed-page identities with token counts, **per call**, with a **fail-closed** check against the engine's
removed tokens, plus a **separate scoped-view export field under a new name**; `residentTokens` is not
repurposed. Open: **placement** (a per-turn event carrying per-call entries vs a new per-call verb), **names**,
the **D-number**, and the **tolerance**.

**Why it exists, measured** (`research/uncommitted/white-paper-Part-II_reviewed.md` §2.4/§6.3):
"zero stubs" is true *by construction* when a trace has no `page.evict` row; `turn.render.evictedTokens` is a
lagging cumulative (**210,856** against **38,764** unique tokens removed) and the v0 validator does not check
it; a trace-only monitor view therefore shows the model pages it never received.

### Research-based findings folded into the D19 draft

Seven findings are in the draft (§8 there): name the fact not the mechanism; do not reuse "evicted"/"dropped"
(already ambiguous — `evictedTokens` cumulative vs the Hermes shadow record's `droppedPages`); per-call verb if
the consumer is the priority, turn-scoped container if the additive surface is; give the scoped view its own
version identity; the omission record is what makes context attribution well-posed for ctxvm; inherit the
redaction posture explicitly; and note that the ruling's own "second harness that cannot report removals"
falsifier has already fired (OpenCode has no removal concept) — which is *why* the field stays optional.

Anchors: [arXiv:2609.26121](https://arxiv.org/abs/2609.26121), [arXiv:2608.21690](https://arxiv.org/abs/2608.21690),
[arXiv:2607.23809](https://arxiv.org/abs/2607.23809), [arXiv:2409.00729](https://arxiv.org/abs/2409.00729)
(abstract-verified); [arXiv:2601.21112](https://arxiv.org/abs/2601.21112) and [arXiv:2608.00583](https://arxiv.org/abs/2608.00583)
(local read-level notes); `research/datamining/datamining.json` concept counts (`monitor_view` 53 with 19 in 2026;
`page_context` 14, none before 2023; `counterfactual` 80).

**Dependency the card records, not solves:** the ruled fail-closed check reads a *complete, uncensored* per-call
record, which does not exist today — the engine's call log keeps the last **200** selections
(`packages/hermes/live/context_engine.py:503`), the sidecar helper returns the last **80**, and the measured
0.13.21 sidecar's `callSizes` holds **16** entries (the dropping selections only), leaving **25 of 41 calls**
with no before/after. That is a separate hermes-lane card; this lane writes no `packages/**` byte.

## 5. What each decision needs, and from whom

| decision | owner must choose | research lane can do now (no authority needed) |
|---|---|---|
| **G3** | whether to fund the corpus (≥5 new label sets) and who authors it; whether to keep the frozen thresholds; the set floor; the capture budget; placement | the prereg draft (thresholds, parse-code contract, corpus plan, decision rule, falsifier, no-selective-disclosure, reproducibility checklist) |
| **D17** | what "enough data" means (indicator checklist vs named measurements) — the ruling itself stays | the checklist draft and the measurement list with repro commands; the first-run-notice and flaw-report route drafts (prepare-only, no tag/submit) |
| **D19** | placement + naming + D-number; the tolerance; the scoped-view versioning; whether the umpire-side P11 pointer lands | the routing card draft with both placement options costed, naming options, the five-touchpoint list, and the instrument dependency |
| **P11** | whether to renumber D18, and whether umpire's `00-SPEC.md` points at ctxvm's conformance test | nothing structural; the ctxvm pair + C2 pointer are committed |
| **H19** | nothing — closed | rotate the stale `handoff/PROJECT-STATE.md:22` line (review-lane file) |

## 6. Limits and claim ceiling

- This card makes **no** causal, cost, paging-quality, model-quality, determinism, availability, redaction or
  safety claim. The only determinism asserted anywhere in this work is **page-table derivation** (byte-identical
  derivation across machines), never model output.
- External claims carry the tier at first mention: **abstract-verified** (fetched 2026-12-02), **local read-level
  notes** (repo materials), **repo measurement** (with locator), **my inference** (marked). The three omission
  prior arts are also read at method level in Part II; their benchmark numbers are **not** reproduced by ctxvm.
- `never_observed` remains right-censored. No experiment was run; no number in this card is a new result.
- The two drafts are **proposals for owner routing**, not records of decisions, and they change no spec, schema,
  corpus, adapter, installed copy or ledger byte.

## 7. Reproduction (for the counts cited above)

```sh
# live package state (D17-1): all four E404
for p in node hermes opencode ai-sdk; do npm view "@ctxvm/$p" version; done

# E1 counts (D17-2): the preregistered control split
cat research/e1-offline/result.json

# paper DB counts used in §4
python3 - <<'PY'
import json
d = json.load(open('research/datamining/datamining.json'))
print(d['concepts']['monitor_view'], d['concepts']['page_context'], d['concepts']['counterfactual'])
PY

# P11 / H19 close-state locators
git log --oneline -1 -- rust/crates/ctxvm-conformance/tests/key_order.rs
grep -n 'docs/' AGENTS.md
grep -n 'P11 \| P12 ' handoff/QUESTIONS.md
```
