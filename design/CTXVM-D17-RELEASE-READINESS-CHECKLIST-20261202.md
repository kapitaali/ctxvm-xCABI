# CTXVM-D17-RELEASE-READINESS-CHECKLIST — "enough data" as an inspectable indicator checklist

**Status: PROPOSED — owner routing required before it becomes the D17 exit condition.**
Date: 2026-12-02. Lane: ctxvm research lane (drafted outside the repo; owner places it).
Sponsor: the still-open owner decision **D17** (publication hold).

This card **does not** lift, narrow, or reinterpret the D17 ruling. It proposes the missing half of it:
the ruling says packages and registries stay unreleased **"until we have enough data"** and defines no
threshold, sample size, metric, or date. This card proposes what "enough" could mean as a checklist that
an outside reader can check item by item, and names the items that are still red with the command that
proves it.

No registry action, no tag, no publish, no submission, no index entry, no package byte, no spec byte,
no corpus byte, no model call, no spend, no push is authorized by this card.

## 0. Authority and what is already fixed

- `reports/RR-D17RULING-20261118.md:3-22` — the ruling: *"yes, packages and registries will be kept
  unreleased until we have enough data"* → **(c) hold**, condition but no threshold. The consent rule
  survives: **no registry release ships capture as silent default-on; a first-run notice naming the trace
  directory and the opt-out is the minimum** (D6/D14).
- `reports/RR-D17SCOPE-20261118.md:17-25` — D17 gates **registry/package release only** (npm, crates.io,
  PyPI, the OpenCode npm submission, the Hermes catalog entry). The public repo, the committed
  white-paper PDF, the ODPS hub and the XERJ listing are **already public and unaffected**.
- `handoff/PROJECT-STATE.md:36,53` — D17 HELD; publication blocked "until enough data"; no registry or
  catalog action without a new owner ruling.
- `design/packaging.md` — the **prepare-only** packaging plan of record (W10). This card does not redo it;
  it checks its rows against the files on disk today (§3, Group A) and adds what the plan never had: an
  exit condition for the hold and a flaw-report route.
- `reports/RR-OWNER-DECISIONS-20261202.md:72-77` — the research findings this card operationalises
  (D17-1 … D17-6).

**No new D-number is minted here.** D17 already exists as the hold; D19 is still open; D20 is already
used (`handoff/LANES.md:21`). If the owner wants this as a decision of its own, the number is the owner's
to assign.

## 1. Why a checklist rather than a volume threshold

The indicator-scoring literature already scores artefacts on disclosure practice rather than on how much
data exists, and it found that disclosure mostly happened **because someone asked**: the 2024 Foundation
Model Transparency Index scored 14 developers against 100 transparency indicators and found an average
score of **58 out of 100**, up from an average of **37 out of 100** for 10 developers in 2023, with
developers disclosing information for **16.6 indicators on average that had not been public before**
([arXiv:2407.12929](https://arxiv.org/abs/2407.12929), **abstract-verified 2026-12-02**; TMLR 2025).

The transferable part for D17 is the *mechanism*, not the number: a checklist is checkable by someone who
is not the author, and an unanswered item is visible. A volume phrase ("enough real sessions") is not
checkable and moves with whatever the author is doing at the time.

A second anchor shapes the shape of the flaw-report item: an audit of **12** AI flaw-reporting systems
found **five recurring design challenges** spanning discoverability, scope, information collection,
coordination, and guidance for strict-liability cases; the system built on that audit collects
triage-relevant information through conditional logic and disseminates **standardised, machine-readable**
reports ([arXiv:2606.31567](https://arxiv.org/abs/2606.31567), **abstract-verified 2026-12-02**; ICML 2026).

The corpus-management review adds the provenance half: dataset provenance is often unclear, and only a
few hosting sites offer structured metadata and version control, which is why standardised release
artefacts are treated as standard practice
([arXiv:2411.00266](https://arxiv.org/abs/2411.00266), **abstract-verified 2026-12-02**).

And the cost of holding too long is real, not rhetorical: minimising published information about data
harms transparency, accountability and innovation by denying researchers, auditors and affected people the
information they need ([arXiv:2501.08365](https://arxiv.org/abs/2501.08365), **abstract-verified
2026-12-02**). That does not override the consent gate. It is the reason the exit condition should be
written down now rather than at the end of the hold.

## 2. How to read the checklist

Each item is one of four states, decided by the owner:

| state | meaning |
|---|---|
| **MET** | the item is satisfied by evidence on disk today (evidence named in the row) |
| **GAP** | the item is not satisfied; the row says what would satisfy it and who can do it |
| **WAIVED** | the owner accepts the gap for a named reason and a named date |
| **N/A** | the item does not bind this release (the owner says which releases it binds) |

A **volume** claim is deliberately absent: the checklist is about *inspectable state*, and the only
volume numbers in it are the measurement gaps in Group B, each with its own sample size.

## 3. Group A — artefact readiness (mostly met; the gaps are mechanical)

| id | indicator | state on 2026-12-02 | evidence / repro | what would flip it | who |
|---|---|---|---|---|---|
| A1 | every publishable surface is enumerated and its name is checked | MET (as of the checks below) | `npm view @ctxvm/{node,hermes,opencode,ai-sdk} version` → **E404 ×4** (re-run 2026-12-02). Crates/PyPI name availability was checked 2026-10-29 and is **stale**: `design/packaging.md` §2 | re-run the registry checks at release time; the 2026-10-29 table is 34 days old | owner |
| A2 | the package manifests themselves encode the hold | **GAP for `@ctxvm/node`** | `packages/hermes/package.json:4`, `packages/opencode/package.json:4`, `packages/ai-sdk/package.json:4`, `packages/deepseek/package.json:4` carry `"private": true`. **`packages/node/package.json` does not** (40 lines read 2026-12-02): it has `"version": "0.1.1"`, `"license": "Apache-2.0"`, `"publishConfig": {"access": "public"}` and **no `private` key** | owner adds `"private": true` to `packages/node/package.json`, **or** records that the hold for that package is process-only (workflow gate + no tag) | owner (node lane owns the file) |
| A3 | the Rust crates cannot be published by accident | **GAP** | no `publish = false` key in any of the four crate manifests; `rust/Cargo.toml:9-14` lists `ctxvm-core`, `ctxvm-codec`, `ctxvm-tokenizer`, `ctxvm-conformance`, version `0.1.0`. `design/packaging.md` §6.3 measured `cargo publish --dry-run` exit **0** for `ctxvm-codec` on 2026-10-29 (path-dep crates exit 101) | owner adds `publish = false` to each crate manifest until the release, or accepts the per-crate gate in §7 | owner |
| A4 | the PyPI artefact would install and work | **GAP** | `packages/py/pyproject.toml` (`ctxvm-py` 0.1.0, Apache-2.0, `requires-python >=3.9`). `design/packaging.md` §6.4: the wheel is a subprocess wrapper; a user who installs only the wheel gets `RuntimeError: ctxvm <name> binary not found` | one of the three options in §6.4 (platform wheels bundling the binaries; a documented/auto-installed Rust prerequisite; or keep the binding repo-only) | owner |
| A5 | no automatic publish path exists | MET | `.github/workflows/release.yml:7-23` is `workflow_dispatch` only with `dry_run` defaulting to **true**; the `publish` job is an intentional stub that `exit 1` and only runs when `github.ref == 'refs/tags/v0.1.0'` | (keep as is; it is the mechanical counterpart of A2/A3) | owner |
| A6 | licence is declared and shipped with each artefact | PARTIAL | root `LICENSE` (Apache-2.0) present; `license` fields present in `packages/node/package.json:5`, `packages/hermes/package.json:6`, `packages/py/pyproject.toml:11`, `rust/Cargo.toml:19`; `design/packaging.md` §4.1 records **no copyleft** in either dependency graph, and records the obligation to ship an Apache-2.0 LICENSE with each package and that **no `THIRD-PARTY-NOTICES` file exists yet** | generate `THIRD-PARTY-NOTICES` at publish time; confirm the per-package LICENSE copies the plan claims (`design/packaging.md` §9 claims a committed `packages/node/LICENSE`) | owner |
| A7 | release tags exist and are the publish anchor | GAP (by design) | `git tag -l` → **0 tags** (2026-12-02). `design/packaging.md` §7 plans: tag the exact release commit `v0.1.0`, publish from that tag, then submit index entries pinned to the tag commit | create the tag **only** in the approved release act; the workflow already refuses to publish without `refs/tags/v0.1.0` | owner |
| A8 | the wire and the frozen corpus are inspectable and immutable | MET | `spec/rfc-0/` sealed, `spec/rfc-0.1/` additive with validator, conformance vectors in `rust/crates/ctxvm-conformance`; `corpus/m1` … `corpus/m8`, each with its own `checksums.sha256` (8 files present, listed 2026-12-02); `AGENTS.md` §4 laws 1-2 | — | — |
| A9 | captures carry a machine-readable provenance stamp | MET (with its recorded limit) | `tools/dq-secret-scan.py` stamps scanner SHA-256 + scan-list version + UTC into `provenance.json`, exits 0/1/2, never prints matched bytes (`reports/RR-FIELDAUD-20261107`, cited in `handoff/packets/P3-redaction-default-capture.md:16`); the limit is that the block is an assertion without tamper evidence | — | — |
| A10 | a flaw-report route exists, is discoverable, and is scoped | **GAP** | no `.github/ISSUE_TEMPLATE/` directory, no `SECURITY.md`, no defect-report document in the repo (`.github/` contains only `workflows/`; listed 2026-12-02); `design/packaging.md` has no defect route | owner chooses the route and the format (§6.2) | owner |

**Reading of Group A.** A2, A3 and A4 are the three mechanical gaps; none of them is a research question.
A1 and A7 are release-time checks. A5 is already the safety net, which is why the hold does not currently
depend on A2/A3 being fixed — it depends on nobody running the publish command.

## 4. Group B — measurement depth (the thin side; named gaps, not volumes)

| id | gap | state on 2026-12-02 | evidence / repro | what would close it | who |
|---|---|---|---|---|---|
| B1 | hard-fault recall ≥95 % | **UNMEASURED, n=4** | gate definition `reports/RR-W3-20261029.md:17-21` (bootstrap 95 % CI lower bound, n ≥ 30); status `reports/RR-UNVERIFIED-20261119.md:13`, `handoff/PROJECT-STATE.md:48` | ≥30 ground-truth traces under the current fault semantics; a low score is not the problem, the sample size is | hermes/experiment lanes, owner-authorised capture |
| B2 | Part II METR figures | **UNVERIFIED** | `research/uncommitted/white-paper-Part-II_reviewed.md:184` cites secondary reports of a 26 June 2026 evaluation with no primary locator; `reports/RR-UNVERIFIED-20261119.md:12` | the primary METR report with date and locator — or remove the figures | research lane (owns `research/**`) |
| B3 | E1 label quality | **MIXED** (one positive, one negative) | `research/e1-offline/result.json` + `research/e1-offline/RR-E1-RESULT.md`: control **41 `identifier_scan` / 21 `tool_recall`** over **96 turns** across **17 traces** and **15 fault-bearing paths**; label advantage **42.9 % `tool_recall`** vs **2.4 % `identifier_scan`** against the preregistered ≤10 % stop rule; n = 21 `tool_recall` events, so the intervals are not significance claims; verdict is label-quality signal only | more fault-bearing traces; the `identifier_scan` source stays negative until it is not | research lane (offline replay, $0) |
| B4 | paging behaviour on real sessions | **CLOSED NEGATIVE** (no paging-quality claim) | `reports/RR-POLICYCHOICE-20261112.md`, `reports/RR-W8C-CLOSING-20261113.md`; W8/W8B closed negative, spend stopped | a new ruling on a new prereg, not a re-run | owner |
| B5 | calibration transfer (G3) | **PREREG LANDED, NO RUN, NO CORPUS** | `umpire/design/W9-G3-PREREG.md` (2026-12-02, status PROPOSED) states the corpus does not exist: ≥5 new held-out label sets, authored blind to the artifact's output | the corpus (binding constraint: who authors it) | owner |
| B6 | omission attestation (D19) | **RULED, OWNER-GATED, INSTRUMENT MISSING** | `reports/RR-OMISSIONANSWER-20261113.md`; `design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md` records that the ruled fail-closed check needs a complete, uncensored per-call record that does not exist today (engine call log keeps the last 200 selections, the sidecar returns the last 80, the measured 0.13.21 sidecar's `callSizes` holds 16 of 41 calls) | the D19 ruling + a hermes-lane instrument card | owner, then hermes lane |

**Reading of Group B.** Every item here is a *sample-size or locator* gap, not a performance gap. B1 and
B3 are the only two that a free (no-spend) path could move: B3 is an offline replay over the frozen
corpus, and B1 needs capture volume, which is owner-gated. B2 needs a document, not an experiment.

## 5. Group C — consent and transparency (release-time gates that do not depend on volume)

| id | gate | state on 2026-12-02 | evidence | what would close it | who |
|---|---|---|---|---|---|
| C1 | no silent default-on; first-run notice minimum | **NOT MET for a registry release** | rule: `reports/RR-D17RULING-20261118.md:18-19`, `design/redaction-block.md:85`. Current reality: capture is default-on in owner-run builds and **"a first-run notice is a proposed change, not a shipped one"** (`research/white-paper/white-paper.md:618`); the opt-out `CTXVM_TRACE=0` is documented but discoverable only by reading the docs (same line) | ship the notice from §6.1 in the released package | node/hermes lanes (owner-cleared) |
| C2 | redaction posture is stated at release | PARTIAL | `design/redaction-block.md` (sidecar-first, G4): the block is an assertion without tamper evidence, `keyed-hash` emission deferred until a rule passes the golden vectors | the release notes state the posture and the deferred items | owner |
| C3 | trace storage is disclosed | MET (documented) | `AGENTS.md` §4 law 9: traces land in `${XDG_STATE_HOME:-~/.local/state}/ctxvm/traces` at mode `0700`, real-session traces never leave the machine and never enter `corpus/` unredacted | — | — |
| C4 | the hold has a review trigger, not only a condition | **GAP** | the ruling has no date, threshold or re-review trigger (`reports/RR-D17RULING-20261118.md:7-9`) | owner names a re-review trigger (e.g. "when B1 reaches n ≥ 30", "when the G3 corpus exists", "on any registry submission request") | owner |

## 6. Prepare-only drafts (text only; no byte in any package, spec, corpus or installed copy)

### 6.1 First-run notice — proposed text (not shipped by this card)

Proposed wording for the released package, to be reviewed by the owner and implemented by the node/hermes
lanes. It must satisfy the D6/D14 minimum: **name the trace directory and the opt-out**.

> ctxvm records a trace of every agent turn on this machine, by default.
> Traces are written to `${XDG_STATE_HOME:-~/.local/state}/ctxvm/traces}` (directory mode `0700`) and
> stay on this machine; they are not uploaded anywhere.
> A trace holds page identities, content hashes, token counts and references. It does **not** hold page
> bodies. References, stub text and reason fields can contain file paths and tool arguments.
> To turn capture off, set `CTXVM_TRACE=0` (or `off`, `false`, `no`) before starting the agent.
> The directory is yours to delete at any time; deleting it removes the record.

Open for the owner: whether the notice is printed once per machine or once per session, and whether the
opt-out is shown in the same notice (the D14 minimum says "first-run notice minimum, opt-in stronger").

### 6.2 Flaw-report route — proposed minimum (not shipped by this card)

The audit's five design challenges are the checklist for this item: **discoverability, scope, information
collection, coordination, strict-liability guidance** ([arXiv:2606.31567](https://arxiv.org/abs/2606.31567),
abstract-verified 2026-12-02). The proposed minimum, for the owner to choose among:

1. **Route**: the public repository's issue tracker, with a labelled issue template for defects. The
   template should ask for: version, platform, what was observed, what was expected, a **redacted**
   trace excerpt (never an unredacted capture), and whether capture was on. The redaction posture from
   `design/redaction-block.md` and `tools/dq-secret-scan.py` applies to any submitted trace.
2. **Machine-readable form**: a structured report (JSON) so that a report can be forwarded to several
   destinations without re-typing — the interoperability property the FLARE-AI system is built around.
3. **Scope statement**: which artefacts are in scope (the packages, the wire format, the validators) and
   which are explicitly not (third-party harness bugs, model behaviour).
4. **Coordination**: one place where a report is first filed, so that duplicate work is not done by two
   reporters, and so that a fix can be announced once.
5. **Strict-liability guidance**: one line stating how a report is handled (no legal advice, no warranty)
   so that reporters know what they are and are not getting.

**This is a route design, not a legal clearance.** `design/packaging.md` §3 already records that the
trademark position is **UNVERIFIED** and that no USPTO/EUIPO/WIPO register was queried; nothing in this
card changes that.

## 7. Proposed decision rule (the owner's to adopt, amend or reject)

**Release-ready** = every Group A item is **MET** (or **WAIVED** with a date and a reason), every Group C
item is **MET**, and every Group B item is either closed or **WAIVED** with a date and a reason.

Two properties are deliberate:

- **Per-item waiver, not all-or-nothing.** A single red item (B1 at n=4) should not block the whole
  hold by default, and one green item should not release it. The waiver is the owner's, and it is dated.
- **The consent gate C1 is never waivable by a waiver on a measurement.** "No registry release ships
  capture as silent default-on" is a rule about what is shipped, not a data threshold; it does not become
  waivable because a measurement improved. The owner may change the rule, but only by changing the rule.

## 8. Owner questions (each is a decision only the owner can make)

- **Q1 — Is the indicator checklist the D17 exit condition?** (recommended: yes; alternative: a volume
  threshold, which is not checkable by an outside reader).
- **Q2 — Per-item waiver or all-or-nothing?** (recommended: per-item, dated, with C1 exempt).
- **Q3 — Should the hold be enforced mechanically?** Add `"private": true` to `packages/node/package.json`
  and `publish = false` to the four crate manifests (recommended: yes), or keep it process-only?
- **Q4 — Which flaw-report route is the project's route?** (recommended: the public repo's issue tracker
  with a defect template that asks for a redacted trace excerpt, plus a machine-readable report form).
- **Q5 — First-run notice: who owns it and when?** It is a package change in the node/hermes lanes; it
  must be shipped before any registry release. Recommended: authorise the text now (prepare-only), let the
  owner pick the trigger (C4) at the same time.
- **Q6 — Re-review trigger.** What event re-opens this checklist: B1 reaching n ≥ 30, the G3 corpus
  existing, a registry-submission request, or a date?

## 9. Limits and claim ceiling

- This card makes **no** causal, cost, cost-saving, paging-quality, model-quality, safety, availability,
  redaction or determinism claim. The only determinism asserted anywhere in the referenced work is
  **page-table derivation** (byte-identical derivation across machines), never model output.
- **No new measurement is produced here.** Every number in §3-§5 is a *repo measurement or a registry
  check* re-run on 2026-12-02 with its command, or a figure carried from a dated card whose date is
  named. `design/packaging.md`'s registry and `cargo publish --dry-run` results are dated **2026-10-29**
  and are marked stale; they must be re-run before any release.
- `never_observed` stays right-censored. No experiment was run; no model was called; nothing was spent.
- The external claims carry their tier at first mention: **abstract-verified** (fetched 2026-12-02).
  Nothing in this card is asserted beyond an abstract.
- **D17 stands as ruled.** This card proposes an exit condition; it does not decide that the condition is
  met, and it does not move a single release surface.
- The consent rule (D6/D14) and the sealed/frozen laws (AGENTS §4) are unchanged by this card.

## 10. Reproduction (every command used for §3-§5)

```sh
# A1 npm surfaces (E404 x4 expected at the time of writing)
for p in node hermes opencode ai-sdk; do npm view "@ctxvm/$p" version; done

# A2/A6 manifest facts
grep -n '"private"\|"version"\|"license"\|"publishConfig"' packages/*/package.json
grep -n 'license\|version' rust/Cargo.toml packages/py/pyproject.toml

# A3 crate publish flags (no "publish =" key expected today)
grep -rn '^publish' rust/crates/*/Cargo.toml rust/Cargo.toml || echo "no publish= key"

# A7 tags
git tag -l | wc -l

# A8 frozen corpus
ls corpus/m*/checksums.sha256

# A10 flaw-report route (no ISSUE_TEMPLATE / SECURITY.md expected today)
ls .github; ls .github/ISSUE_TEMPLATE 2>/dev/null || echo "no issue template"

# B1 hard-fault recall status
grep -n 'hard-fault recall\|n = 4\|n=4' reports/RR-UNVERIFIED-20261119.md reports/RR-W3-20261029.md

# B2 METR locator
grep -n 'METR' research/uncommitted/white-paper-Part-II_reviewed.md

# B3 E1 counts (aggregate / rates / advantage / verdict)
python3 -c "import json;d=json.load(open('research/e1-offline/result.json'));print(d['aggregate'],d['rates'],d['advantage'],d['verdict'])"
# authoritative: research/e1-offline/RR-E1-RESULT.md (verbatim runner output)

# C1 consent state
grep -n 'first-run notice' research/white-paper/white-paper.md design/redaction-block.md

# C4 the ruling's missing trigger
grep -n 'enough data\|threshold' reports/RR-D17RULING-20261118.md
```
