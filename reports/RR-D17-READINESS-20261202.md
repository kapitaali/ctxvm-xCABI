# RR-D17-READINESS-20261202 — research pass: D17's undefined "enough data" turned into a checkable exit condition

Date: 2026-12-02. Lane: **research** (owns `research/**`). No code change, no spec/schema/corpus/adapter
byte changed, no package byte changed, no tag, no publish, no submission, no index entry, no model call, no
spend, no push. This card records a research pass and the draft it produced; **it decides nothing**.

Companion draft (owner places; it is outside the repo at authoring time):

- `design/CTXVM-D17-RELEASE-READINESS-CHECKLIST-20261202.md` — the **D17 release-readiness checklist**:
  an indicator checklist in three groups (artefact readiness, measurement depth, consent/transparency), a
  proposed decision rule with per-item dated waivers, two prepare-only text drafts (first-run notice,
  flaw-report route), six owner questions, limits, and repro commands.

## 1. Why this pass

D17 is ruled as **(c) hold** — *"packages and registries will be kept unreleased until we have enough
data"* (`reports/RR-D17RULING-20261118.md:3-9`) — with **no threshold, sample size, metric, or date**. The
research card `reports/RR-OWNER-DECISIONS-20261202.md:72-77` named the framing (D17-1 … D17-6: an
indicator checklist rather than a volume phrase, a named list of measurement gaps, a flaw-report route, a
consent gate independent of volume, D19 sequencing, and the transparency cost of an open-ended hold) but
did not turn it into something a reader could check. This pass does that, against the files on disk.

The gap between "hold until there is enough data" and "here is the checklist" is the whole reason the
hold can sit indefinitely: a condition without an inspectable form is re-decided by whoever is closest to
the decision at the time.

## 2. Findings

| # | finding | anchor |
|---|---|---|
| D17-7 | **The hold is intact at the registries but is not enforced by the manifests.** Re-verified 2026-12-02: `npm view @ctxvm/{node,hermes,opencode,ai-sdk} version` → **E404 ×4**. But `packages/node/package.json` (40 lines, read 2026-12-02) carries **no `"private": true`** — it has `"version": "0.1.1"`, `"license": "Apache-2.0"`, `"publishConfig": {"access": "public"}` and a `files` allow-list of `["dist", "README.md"]`. The other three npm packages (`packages/hermes/package.json:4`, `packages/opencode/package.json:4`, `packages/ai-sdk/package.json:4`) and `packages/deepseek/package.json:4` do carry `"private": true`. **Correction to the earlier card:** `reports/RR-OWNER-DECISIONS-20261202.md:66` states that "all four `package.json` files carry `"private": true`"; that is true for three of the four npm packages and for `@ctxvm/dsh`, and **not** for `@ctxvm/node` (file wins, `AGENTS.md` §6). The same overstatement is in `reports/RR-D17SCOPE-20261118.md:13`. | repo measurement (2026-12-02) + live registry check |
| D17-8 | **The Rust crates are not publish-blocked by manifest either.** No `publish = false` key exists in any of the four crate manifests; `rust/Cargo.toml:9-14` lists `ctxvm-core`, `ctxvm-codec`, `ctxvm-tokenizer`, `ctxvm-conformance` at version `0.1.0`. `design/packaging.md` §6.3 measured `cargo publish --dry-run` exit **0** for `ctxvm-codec` on **2026-10-29** (the path-dependency crates exit 101) — a **stale** measurement that must be re-run before any release. | repo files + dated packaging measurement (marked stale) |
| D17-9 | **The mechanical safety net that does exist is the release workflow, and it is sound.** `.github/workflows/release.yml:7-23` is `workflow_dispatch` only with `dry_run` defaulting to **true**; the `publish` job is an intentional stub that `exit 1`, and it runs only when `github.ref == 'refs/tags/v0.1.0'`. `git tag -l` → **0 tags** (2026-12-02). So today the hold depends on nobody running a publish command, not on the manifests. The recommended enforcement (add `"private": true` / `publish = false`) is belt-and-braces. | repo measurement (2026-12-02) |
| D17-10 | **A released PyPI artefact would be a broken install today.** `packages/py/pyproject.toml` declares `ctxvm-py` 0.1.0 (Apache-2.0, `requires-python >=3.9`); `design/packaging.md` §6.4 records that the wheel is a subprocess wrapper with no Rust binaries, so a user who installs only the wheel gets `RuntimeError: ctxvm <name> binary not found`. This is an **artefact-readiness** fact independent of the data question — the hold is currently protecting users from a broken wheel as much as from thin evidence. | repo files + dated packaging measurement (marked stale) |
| D17-11 | **The measurement gaps are sample-size and locator gaps, not performance gaps.** Hard-fault recall ≥95 % is **UNMEASURED at n=4** against a gate that needs n ≥ 30 with a bootstrap CI lower bound (`reports/RR-W3-20261029.md:17-21`, `reports/RR-UNVERIFIED-20261119.md:13`). Part II's METR figures are **UNVERIFIED** because they rest on secondary reports with no primary locator (`research/uncommitted/white-paper-Part-II_reviewed.md:184`). E1 is **mixed**: control **41 `identifier_scan` / 21 `tool_recall`** over **96 turns**, 17 traces, 15 fault-bearing paths; label advantage **42.9 % `tool_recall`** vs **2.4 % `identifier_scan`** against the preregistered ≤10 % stop rule — a positive on one source and a negative on the other, on **n = 21** `tool_recall` events, so the intervals are not significance claims (`research/e1-offline/result.json`, `research/e1-offline/RR-E1-RESULT.md`). | repo measurement (2026-12-02) + repo card |
| D17-12 | **Of the named gaps, only one is movable at $0.** E1 is an offline replay over the frozen corpus (`research/e1-offline/`), so more fault-bearing traces cost no model call; B1 needs capture volume, which is owner-gated; B2 needs a document, not an experiment. That asymmetry is the argument for a **per-item, dated waiver** rule instead of an all-or-nothing gate: a single red item should not freeze the hold by default, and one green item should not release it. | repo measurement + my inference (marked) |
| D17-13 | **The consent half of D17 is a release-time gate that is currently not met, and it does not depend on data volume.** The rule stands (D6/D14: no registry release ships capture as silent default-on; first-run notice minimum — `reports/RR-D17RULING-20261118.md:18-19`), and the white paper records the current state plainly: capture is default-on in owner-run builds and **"a first-run notice is a proposed change, not a shipped one"**, with the opt-out `CTXVM_TRACE=0` discoverable only by reading the documentation (`research/white-paper/white-paper.md:618`). D17 is therefore not one undifferentiated blocker: the consent half can be **prepared now** (prepare-only, no tag/submit). | repo files (research lane's own `research/**` text) |
| D17-14 | **There is no flaw-report route in the repo.** `.github/` contains only `workflows/`; there is no `ISSUE_TEMPLATE/` directory, no `SECURITY.md`, and no defect-report document anywhere in the tree (checked 2026-12-02); `design/packaging.md` has no defect route either. The audit of 12 AI reporting systems gives the five challenges to design against — discoverability, scope, information collection, coordination, strict-liability guidance — plus the machine-readable report property ([arXiv:2606.31567](https://arxiv.org/abs/2606.31567), **abstract-verified 2026-12-02**). `design/packaging.md` §3 also records the trademark position as **UNVERIFIED** (no USPTO/EUIPO/WIPO register was queried); this card changes nothing there. | repo measurement (2026-12-02) + abstract-verified anchor |

## 3. What the draft proposes (summary)

- **Three groups, one decision rule.** A: artefact readiness (10 items; 3 mechanical gaps: `@ctxvm/node`
  manifest, crate `publish` flags, the PyPI wheel). B: measurement depth (6 named gaps, each with its
  sample size or locator). C: consent and transparency (4 items; C1 not met, C4 has no re-review trigger).
  **Release-ready** = every A and C item MET or WAIVED-with-date, every B item closed or WAIVED-with-date,
  and **C1 never waivable by a measurement waiver**.
- **No volume threshold.** The checklist is about inspectable state; the only volume numbers are the
  sample sizes of the named gaps.
- **Two prepare-only text drafts** (no package byte touched): a first-run notice naming the trace
  directory and the opt-out, and a flaw-report route with the five FLARE-AI challenges as its design
  checklist plus a machine-readable report form.
- **Six owner questions** (Q1 checklist vs volume; Q2 per-item waiver; Q3 mechanical enforcement;
  Q4 flaw-report route; Q5 first-run notice ownership; Q6 re-review trigger).

## 4. Handoff state re-checked on 2026-12-02 (files win over the older brief)

| item | state on disk |
|---|---|
| ctxvm HEAD | `f1d81ff` "Owner decisions: G3 prereg draft, D19 omission-wire routing card" — **Deliverable A is landed** (design card + this lane's RR card), not pending |
| ctxvm W22 port | `a907eab` "Port DSH adapter hardening follow-up into ctxvm" — **Deliverable B is landed**, including the `reports/LOG02.md` row |
| umpire HEAD | `ef9a651` "Owner decisions: G3 prereg draft, D19 omission-wire routing card" — `design/W9-G3-PREREG.md` is present |
| staged payload vs landed bytes | **identical** for all 3 Deliverable-A files and all 8 Deliverable-B files (`cmp -s` per file, 2026-12-02); both `SHA256SUMS` manifests verify (`sha256sum -c`, 3 + 8 files, all OK) |
| `reports/LOG02.md` | the `RR-W22-HARDEN-20261201` row is present and exact; there is **no** `RR-OWNER-DECISIONS-20261202` row yet (shared surface: review lane's claim or the owner's explicit word) |
| day file | **no** `reports/RR-DAY-20261202.md` exists (shared surface, review lane) |
| `bash tools/check-handoff.sh` | **ALL HANDOFF CHECKS PASS**, rc=0 (the older brief's "OVERSIZE handoff/PROJECT-STATE.md" note is stale: `handoff/PROJECT-STATE.md` is 5861/6144 B) |
| `bash tools/git-hygiene.sh` | "OK: the shared index agrees with HEAD", rc=0 |
| working tree | **20 dirty paths**, all foreign WIP (research/e0, research/fixture-bank, research/shadow-analysis, design/experiment-runs/SHADOW-OBSERVER-FIX2-PROMPT.md, several untracked reports/RR-E0*, RR-E2*, RR-EXP-META, RR-PART*). Untouched by this lane |

## 5. Limits and claim ceiling

- This card makes **no** causal, cost, cost-saving, paging-quality, model-quality, safety, availability,
  redaction or determinism claim. The only determinism asserted in the referenced work is **page-table
  derivation**, never model output.
- **No new measurement is produced.** Every number is a repo measurement or a registry check re-run on
  2026-12-02 with its command, or a figure carried from a dated card whose date is named.
  `design/packaging.md`'s registry and `cargo publish --dry-run` results are dated **2026-10-29** and are
  marked stale in the draft.
- External claims carry their tier at first mention: **abstract-verified** (fetched 2026-12-02). Nothing
  beyond an abstract is asserted.
- `never_observed` stays right-censored. No experiment was run; no model was called; nothing was spent.
- The D17 ruling is untouched; the checklist is a **proposal** for the exit condition and changes no
  release surface, no consent rule, and no sealed or frozen byte.

## 6. Reproduction

```sh
# live registry state (D17-7): E404 x4
for p in node hermes opencode ai-sdk; do npm view "@ctxvm/$p" version; done

# manifest facts (D17-7, D17-8)
grep -n '"private"\|"version"\|"license"\|"publishConfig"' packages/*/package.json
grep -rn '^publish' rust/crates/*/Cargo.toml rust/Cargo.toml || echo "no publish= key"
grep -n 'license\|version' rust/Cargo.toml packages/py/pyproject.toml

# release safety net (D17-9)
sed -n '1,52p' .github/workflows/release.yml
git tag -l | wc -l

# gap states (D17-11)
grep -n 'hard-fault recall\|n = 4\|n=4' reports/RR-UNVERIFIED-20261119.md reports/RR-W3-20261029.md
grep -n 'METR' research/uncommitted/white-paper-Part-II_reviewed.md
python3 -c "import json;d=json.load(open('research/e1-offline/result.json'));print(d['aggregate'],d['rates'],d['advantage'],d['verdict'])"

# consent state (D17-13) and the flaw-route gap (D17-14)
grep -n 'first-run notice' research/white-paper/white-paper.md design/redaction-block.md
ls .github; ls .github/ISSUE_TEMPLATE 2>/dev/null || echo "no issue template"

# handoff state (§4)
cd /home/theb/Documents/ctxvm && git log --oneline -3 && git status --short
bash tools/check-handoff.sh; bash tools/git-hygiene.sh
```

## 7. Not done here (owner acts)

- No ratification of the checklist; no placement in `design/`; no change to the D17 ruling; no tag, publish,
  submission, index entry, registry action, package byte, spec byte, corpus byte or installed-copy byte.
- **The shared `reports/LOG02.md` row and the day-file section for this card are not written.** A proposed
  row text is delivered alongside the card for the owner or the review lane to append if authorized.
- No commit and no push.
