# RR-CARD-ERRATA-20261203 — independent review verified against disk; two errata drafted (G3 margin scale + apply-path pin, D19 locator fix)

Date: 2026-12-03. Lane: **research** (owns `research/**`). No code change, no spec/schema/codec/validator/
vector/adapter/corpus byte changed, no package byte changed, no run, no capture, no model call, no spend,
no tag, no publish, no push. This card records a verification pass and the two errata it produced; **it
decides nothing and ratifies nothing**.

Companion drafts (owner places; both are outside the repo at authoring time):

- `umpire/design/W9-G3-PREREG-ERRATUM-20261203.md` — erratum to the G3 prereg: **E1** pins the margin's
  scale per metric, **E2** pins which code path applies the artifact, **E3** two typos, **E4** what is
  inherited versus new.
- `ctxvm/design/CTXVM-D19-OMISSION-WIRE-CARD-ERRATUM-20261203.md` — erratum to the D19 routing card:
  **E1** corrects a wrong locator in §5, **E2** adds two locators, **E3** version scope of the locators.

## 1. What this pass did

An independent review of the two landed cards was supplied. This pass **verified the review's checkable
claims against the files on disk** instead of accepting the summary, then fixed what the check found.
Result: the review's two substantive concerns are **confirmed**, its typographic nits are **confirmed**,
its headline verdicts (accept both as PROPOSED; block nothing; neither runnable yet) **stand**, and the
verification surfaced **one defect the review did not name** — a wrong locator in the D19 card, which is
this lane's own error.

## 2. Review claims vs. the files

| # | review claim | how it was checked | verdict |
|---|---|---|---|
| 1 | G3 is umpire-side, referee-checkable, frozen thresholds + parse code, dated after the 2026-11-18 approval | `umpire/design/W9-G3-PREREG.md` (334 lines) — status PROPOSED, date 2026-12-02; §0 cites `ctxvm/reports/RR-G3APPROVE-20261118.md`; §3.5 parse-code contract; §6 decision rule | **confirmed** |
| 2 | G3 is distinct from W9-TRANSFER; P5 already ran drop-one-label transfer via `transfer_eval.py` | `umpire/spec/transfer_eval.py:19-20` carries the inherited non-inferiority rule and `:78` applies the artifact with `isotonic_apply`; the card's §0.1 already separates the question and the corpus | **confirmed**; made explicit in erratum **E4** (method inherited, corpus+rule new) |
| 3 | frozen inputs with hashes; `sha256sum -c` before decode; drift → abort; censoring → not run | card §2, §3.4, §3.5, §7 | **confirmed** |
| 4 | arms F / R_i / T_i; K ≥ 5; K = 5 cross-fit; `calibration/g3/<set_id>` | card §3.1–§3.3 | **confirmed** |
| 5 | metrics and denominators frozen; `decoded / attempted / excluded`; >2 % excluded → inconclusive | card §4.1–§4.2 (`:177-180`) | **confirmed** |
| 6 | sizing n ≈ 180 × (h/2)²; percentile + cluster bootstrap n=2000 seed=42 | card §4.3–§4.4; constants match `umpire/spec/calibration_ci.py:40-41` and `umpire/spec/transfer_eval.py:37-38` | **confirmed** |
| 7 | small-K caveat; per-set results primary; parse-code contract; decision rule; UNKNOWN → INCONCLUSIVE; no selective disclosure; claim ceiling | card §4.4, §6.1–§6.4, §11 | **confirmed** |
| 8 | **Q1: the equivalence-bound rule replaces the inherited non-inferiority rule and needs ratification** | card §6.1–§6.2, §9 Q1; the motivating numbers are in `ctxvm/reports/RR-P5CAL-20261110.md:17-18,54` | **confirmed** — and the card's own framing has a scale defect (below) |
| 9 | **The margin's scale is ambiguous: "±2 point" (ECE) vs "+0.02 in the metric's own units" (Brier primary)** | `RR-P5CAL-20261110.md:17-18` (A1 7.5 %→12.2 % ECE, A2 4.9 %→6.8 % ECE) and `:60` ("margin ±2 points") ⇒ the inherited margin is **ECE**-scale; card §1/§9/§6.4 say "±2 points" while §6.1 tests **Brier** with "≤ +0.02" | **confirmed and corrected** — erratum **E1** |
| 10 | **G3 must pin transfer_eval-style `isotonic_apply`, not `decide(calibration=…)`** | two distinct paths exist: offline `umpire/spec/calibration_tools.py:123` (`isotonic_apply`), wrapper `:144` (`artifact["isotonic"]["points"]`), used by `spec/transfer_eval.py:78`; live server `umpire/harness/umpire.py:256` `decide(..., calibration=artifact)` → `umpire/mcp_server.py:308` → `calibrated` sidecar. Card §3.5 freezes the evaluator's *shape* but never says which path produces the confidence | **confirmed and pinned** — erratum **E2** |
| 11 | typos: "umber house convention"; `Accuracy (1/\|S\|))`; report name `RR-W9G3` | card `:324` reads "(umber house convention)"; `:171` reads `(1/\|S\|))`. The **name** `reports/RR-W9G3-<date>.md` matches umpire's house shape (`AGENTS.md:59,108`; existing `reports/RR-W9TRANSFER-20261101.md`, `reports/RR-W9DESIGN-20261101.md`) ⇒ **the name stands**, only the word "umber" is wrong | **confirmed** — erratum **E3** |
| 12 | D19 honours the ruling: wire, per-call, optional, omitted-when-unknown, absence ≠ zero, before−after = Σ removed ± tolerance, missing entry ⇒ failure, removals-without-list ⇒ violation, `residentTokens` not repurposed, new names, addition, OpenCode fallback | card §2 table and §8 (D19-a…g) against `ctxvm/reports/RR-OMISSIONANSWER-20261113.md` | **confirmed** |
| 13 | D19 measured claims: `evictedTokens` 210,856 vs 38,764 lagging cumulative; ≈113 B per removal ≈ 8.5 KB / ≈20 KB | `ctxvm/reports/RR-OMISSIONANSWER-20261113.md:95-97,130` (113 B per removal; 75 × 113 B ≈ 8.5 KB; ≈20 KB per 100-call session) | **confirmed** (repo measurement, tier unchanged) |
| 14 | **D19 §5 instrument dependency: engine last-200, sidecar last-80, `callSizes` 16 of 41, 25 of 41 without before/after** | the **counts** are the card's 0.13.21 measurement; the **locators** were checked in the current tree: `packages/hermes/live/context_engine.py:570` declares `CALL_LOG` and `:1125` truncates it (`del CALL_LOG[:-200]`); `packages/hermes/live/__init__.py:711` returns `list(CALL_LOG)[-80:]`; `:894` carries `callSizes`. **The card points at `context_engine.py:503`, which is `_registered_page_keys(...)` — not the call log** | **counts confirmed, locator wrong** — erratum **E1** (plus **E2** added locators, **E3** version scope) |
| 15 | D19 stops before any spec/schema/adapter edit; needs the hermes instrument + owner Q1–Q5 + a separate implementation card + a D-number | card §5–§7 | **confirmed** |
| 16 | shared properties: both PROPOSED, no edits, claim ceiling, no push/spend/live, locators cited, UNKNOWN flagged | both cards' status blocks and §11 | **confirmed** |
| 17 | RR-OWNER-DECISIONS-20261202 is accurate | read on disk; its §3 sentence "all four `package.json` files carry `"private": true`" is **inaccurate for `@ctxvm/node`** — already corrected in `reports/RR-D17-READINESS-20261202.md` (D17-7) | **confirmed accurate except that one sentence**, which stands corrected |

## 3. What changed, and what did not

**Two errata, three substantive items, zero decisions.** E1 (margin scale) and E2 (apply-path pin) are
the review's two concerns, turned into exact replacement text. E3 (typos) is mechanical. E4 states which
parts of G3 are inherited from P5 deliberately — the method — and which are new — the corpus, the rule,
the primary unit of evidence — so §0.1 cannot be read as saying the method is new. The D19 erratum
corrects this lane's wrong locator and adds two locators for measurements the card already made.

**Unchanged in both cards:** thresholds, arms, denominators, exclusions, sizing, intervals, stop and
deviation rules, no-selective-disclosure, the claim ceiling, and owner questions. In G3, **Q1 now
explicitly includes the per-metric ratification of the margin**; Q2–Q5 stand. In D19, Q1–Q5 stand.

**Still blocked, unchanged:** G3 needs Q1 ratified, the ≥5 new label sets (Q2, the binding constraint),
Q3–Q5, and a hash-pinned evaluator that satisfies §3.5 **including E2's apply-path pin**. D19 needs the
owner Q1–Q5, the separate hermes-lane instrument card, and then a separate implementation card.

## 4. Limits and claim ceiling

- This card makes **no** causal, cost, cost-saving, paging-quality, model-quality, safety, availability,
  redaction or determinism claim. The only determinism asserted in the referenced work is **page-table
  derivation**, never model output.
- **No new measurement is produced.** Every number here is a repo measurement or a file check with a
  locator and a command, dated 2026-12-03. The D19 counts stay the 0.13.21 sidecar measurement; only
  the locators were re-pointed.
- The errata **ratify nothing**: they are proposals for the owner, exactly like the cards they amend.
- The landed cards are **not modified** by this pass — the errata are separate files, so the bytes the
  owner read on 2026-12-02 stay auditable. The owner may fold them into the cards instead.
- `never_observed` stays right-censored. No experiment was run; no model was called; nothing was spent.

## 5. Reproduction

```sh
# G3 erratum: the margin scale
grep -n 'A1 7.5\|A2 4.9\|margin ±2 points\|+4.7 points' /home/theb/Documents/ctxvm/reports/RR-P5CAL-20261110.md
grep -n '±2 point\|+0.02\|Accuracy(S)\|umber house\|RR-W9G3' /home/theb/Documents/umpire/design/W9-G3-PREREG.md

# G3 erratum: the two apply paths
grep -n 'def isotonic_apply\|artifact\["isotonic"\]' /home/theb/Documents/umpire/spec/calibration_tools.py
grep -n 'isotonic_apply' /home/theb/Documents/umpire/spec/transfer_eval.py
grep -n 'def decide\|calibration=' /home/theb/Documents/umpire/harness/umpire.py /home/theb/Documents/umpire/mcp_server.py
grep -n 'BOOTSTRAP_N\|BOOTSTRAP_SEED\|bins=10' /home/theb/Documents/umpire/spec/calibration_ci.py /home/theb/Documents/umpire/spec/transfer_eval.py /home/theb/Documents/umpire/spec/calibration_tools.py

# D19 erratum: the call-log locators
grep -n 'CALL_LOG' /home/theb/Documents/ctxvm/packages/hermes/live/context_engine.py
grep -n 'CALL_LOG\|callSizes' /home/theb/Documents/ctxvm/packages/hermes/live/__init__.py
sed -n '503,506p' /home/theb/Documents/ctxvm/packages/hermes/live/context_engine.py   # the wrong locator
grep -n '113 bytes\|8.5 KB\|20 KB' /home/theb/Documents/ctxvm/reports/RR-OMISSIONANSWER-20261113.md

# the reviewer's verdict claims, re-checked
grep -n 'status\|PROPOSED\|Decision rule' /home/theb/Documents/umpire/design/W9-G3-PREREG.md | head -5
grep -n 'Status: PROPOSED' /home/theb/Documents/ctxvm/design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md
```

## 6. Not done here (owner acts)

- No ratification of either card or either erratum; no change to the G3 prereg or the D19 routing card
  themselves; no change to the D17 ruling; no tag, publish, submission, registry action, package/spec/
  corpus/adapter byte, installed-copy byte or gateway change.
- **The shared `reports/LOG02.md` row and the day-file section for this card are not written.** A
  proposed row text is delivered alongside the card for the owner or the review lane to append if
  authorized.
- No commit and no push.
