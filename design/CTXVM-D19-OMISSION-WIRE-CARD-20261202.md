# CTXVM-D19-OMISSION-WIRE — per-call omission record on the wire: owner routing card

**Status: PROPOSED — owner routing required before any spec, schema, adapter or design edit.**
Date: 2026-12-02. Lane: ctxvm research lane (drafted outside the repo; owner places it).
Sponsor: the still-open owner decision **D19** (omission representation), whose reviewer ruling
stands and whose remaining choice is **placement and names**.

No spec byte, schema byte, corpus byte, adapter byte, installed copy, gateway state, model call,
spend, publication or push is authorized by this card.

## 0. Authority

- `reports/RR-OMISSIONANSWER-20261113.md` — the reviewer's ruling: **the wire**, per **call** grain,
  **fail-closed** rule, **new names**; `residentTokens` is **not** repurposed.
- `reports/RR-OMISSION-20261113.md` — the proposal the ruling answers.
- `handoff/packets/P12-omission-representation.md` + `handoff/QUESTIONS.md:18` — the packet and the
  reviewer answer of record.
- `handoff/PROJECT-STATE.md:37` — **D19**: reviewer-ruled wire; **owner: ratify placement/names**.
- `AGENTS.md` §4 law 2 (RFC-0.1 additive + version-gated, **five touchpoints**), law 3 (`ts` rides
  last), law 4 (the codec is strict on purpose), and `spec/rfc-0.1/COMPATIBILITY.md` C1 (identity is
  verb-dependent; dispatch on the event type, never on which fields are present).
- Research inputs for the naming and placement advice: §8 below.

## 1. Problem statement (measured, not hypothetical)

A trace cannot currently say **what it left out**:

- `turn.render.evictedTokens` is a **lagging cumulative**; in the confirmation capture it read
  **210,856** against **38,764** unique tokens removed, and the v0 validator does not check it
  (`research/uncommitted/white-paper-Part-II_reviewed.md` §2.4).
- "Zero stubs" is **true by construction** when a trace has no `page.evict` row — in drop mode that
  absence is expected; in stub mode a missing row is an **attestation failure** (same source).
- `turn.render.residentTokens` is **whole-table residency**, pinned by the adapter and constant
  across turns — it is not the request's residency (same source).
- Consequently a **trace-only monitor view shows the model pages it never received** (same source,
  §6.3).

The ruled direction is that the identity of an omission belongs **on the wire** (a trace, not a
sidecar), so a consumer can tell "the harness said it removed this" from "the harness said nothing".
The sidecar stays a **documented fallback** for harnesses that cannot report removals — which
already includes the OpenCode adapter, which has **no removal concept at all**
(`reports/RR-OMISSIONANSWER-20261113.md` §2).

## 2. What the ruling already fixes (not reopened here)

| item | ruling | locator |
|---|---|---|
| carrier | the **wire** (an additive, **optional** list of removed-page identities) | `RR-OMISSIONANSWER-20261113.md` §0 |
| absence semantics | **omitted-when-unknown**; absence = unknown, **never zero** | same §0, §1.3 |
| grain | **per call** (Hermes buckets ≈2.1 requests per turn; removals differ *within* a turn, so a turn-grain list would merge them) | same §1.1; the 42-calls/20-turns and 41-`perApiRequest`/20-turns measurements |
| rule shape | **fail closed**: for every call, `before − after` equals the sum of the removed pages' tokens within a stated tolerance; a missing entry for a call with `before > budget` is a **failure**; a capture with removals and no list is a **violation** | same §1.2 |
| existing field | `residentTokens` is **not** repurposed | same §1.3 |
| scope | **addition**, under **new names** | same §0 |
| whether a second field is needed | **no**: RFC-0.1 R5's `page.declare.turn` is enough for "pages that existed at turn N" (declared turn = arrival turn) | same §1.3 |

## 3. The open owner choice: placement (options 1 vs 2)

The ruling requires a **per-call** list, and the wire's `turn.render` is **per turn** — the ruling
itself records this tension and leaves it to the owner (`RR-OMISSIONANSWER-20261113.md` §1.1). Two
placements survive; a third (a per-turn list) is **ruled out** by the grain requirement.

### Option 1 — a per-turn event carrying per-call entries

`turn.render` gains an optional field carrying a list of per-call entries, e.g.

```json
{"type":"turn.render","turn":7,"residentTokens":38,"evictedTokens":0,
 "removals":[{"call":2,"pages":[{"logicalRef":"tool:read_file({…})",
                                 "contentHash":"sha256:…","tokens":4385}]}],
 "ts":"…"}
```

- **Pros:** one event, no new verb, the grain is preserved inside the field, the additive surface is
  one optional field on an existing event type, and the existing "tail facts" flush model
  (`packages/node/src/tracer.ts` `finish()`) already re-derives `turn.render` rows idempotently from
  live state — so a per-turn container with per-call entries fits the existing emission machinery.
- **Cons:** `turn.render` is a **turn**-scoped row and would now carry **call**-scoped facts; a
  consumer that assumes one row = one turn must read the list. It also grows the row: the measured
  cost is **113 bytes per removal**, ≈**8.5 KB** for a 75-drop/41-call session, ≈**20 KB** for a
  100-call session (`RR-OMISSIONANSWER-20261113.md` §2) — and it puts that cost on **every** turn
  row of every trace.
- **Open sub-choice:** whether the per-call entries are **nested under the turn** (above) or
  **flattened with a call index**. Nested is the reading above; flattened makes the fail-closed
  "missing entry for a call" check easier to state per call.

### Option 2 — a new per-call verb

A new event type carrying the per-call removal list, e.g. `call.removals` or `request.omissions`,
with its own per-call row.

- **Pros:** the grain is native — one row = one call; no turn-scoped row carries call-scoped facts;
  the fail-closed check is a per-row check; a consumer can stream per-call omissions without
  unpacking turn rows. The name states the fact.
- **Cons:** a **new verb** is the bigger change: **five touchpoints** (`AGENTS.md` §4 law 2), a
  **D-number**, a **conformance vector**, the strict-codec allowlist entry, the v0.1 schema branch,
  the `check_version` gate and a validator negative — and the sealed v0 schema must keep rejecting
  it (`spec/rfc-0/` is sealed; law 1).

### Owner decision required (Q1)

**Option 1 or Option 2.** Research advice in §8: the grain requirement is the tie-breaker, and a
**fact-named per-call verb** is the cheaper thing to reason about for consumers; but Option 1 has a
strictly smaller additive surface and reuses an existing emission path. **This card does not
decide** — §8 states the trade-off and the recommendation, and the ruling reserves the call to the
owner.

## 4. The open owner choice: names

The ruling fixes that names are **new** and that the existing fields are **not** repurposed. Two
name families, each with a **mechanism** name and a **fact** name:

| slot | mechanism-flavoured | fact-flavoured (recommended) | note |
|---|---|---|---|
| the per-call list container | `removals` / `droppedPages` | **`omittedPages`** or **`removedPages`** | "dropped"/"evicted" already mean a specific engine action; the wire fact is "not sent" |
| the scoped-view export field (a **separate addition under a new name**) | `monitorView` | **`scopedView`** (with a version) | the ruling: the scoped view is an addition under a new name, not a repurposing of `residentTokens` |
| the per-call index inside a turn-scoped container | `call` / `callIndex` | **`call`** | zero-based or one-based is a spec call; recommend **zero-based**, matching `event.seq` convention in the repo |

### Why the fact-flavoured names (research advice, §8)

`evicted`/`dropped` are **already** ambiguous in this codebase: `turn.render.evictedTokens` is a
lagging cumulative and the Hermes shadow record's `droppedPages` is an engine-side list
(`packages/hermes/live/context_engine.py:844`). A wire field whose name repeats those words invites
the exact conflation the ruling was written to prevent. The **fact** is "this page was not sent in
this request" — a name in that register is immune to the engine's internal vocabulary changing.

Also note the collision hazard inside the family: `logicalRef` + `contentHash` is the **nested**
identity shape of `page.declare`; every other page-carrying verb carries the **flat** shape. A new
verb or field carrying page identities must pick one and say so explicitly
(`spec/rfc-0.1/COMPATIBILITY.md` C1).

## 5. What the fail-closed rule needs from the instrument (the hermes-lane ask)

The ruling's check reads a **complete, uncensored per-call record**. Today that record does not
exist in one place (`RR-OMISSIONANSWER-20261113.md` §1.2):

- the engine's own call log keeps the **last 200** selections
  (`packages/hermes/live/context_engine.py:570` declares `CALL_LOG`; `:1125` truncates it with
  `del CALL_LOG[:-200]`);
- the sidecar helper returns only the **last 80** (`packages/hermes/live/__init__.py:711` —
  `return list(CALL_LOG)[-80:]`);
- the measured 0.13.21 sidecar's `callSizes` holds **16** entries — the **dropping selections only**
  — so **25 of the 41 calls have no before/after at all**
  (`packages/hermes/live/__init__.py:894` — the `callSizes` field of the sidecar record).

*Locator scope (E3):* the locators above are the current tree (hermes plugin 0.13.53 in the repo's
state of record). The counts (16 of 41, 25 of 41 without before/after) remain the 0.13.21 sidecar
measurement the card cites, and stay as measured then. No live capture, no session, no installed-copy
sync by this erratum fold.

⇒ The concrete instrument ask: keep **every** call's before/after **and** the per-call dropped
**identities**, uncensored, for the calls in scope. Without it the ruled check has nothing to read,
and the nested-set identity question (did two selections inside one turn drop the same pages?)
stays **UNVERIFIED** (`RR-OMISSIONANSWER-20261113.md` §3).

**This is a separate lane's ask and a separate card.** This card records the dependency; it does
not request the hermes edit and does not touch `packages/hermes/**`.

## 6. Scope of a future implementation (sketch, not authorised)

If the owner routes this, the implementation card would cover, at minimum:

1. the **spec** clause (new name, grain, omission semantics, the fail-closed rule and its tolerance,
   the "no removals reported" case);
2. the **five touchpoints** (`AGENTS.md` §4 law 2): Rust model — declared **before `ts`** — the
   codec `FIELD_ALLOWLIST` (`rust/crates/ctxvm-codec/src/jsonl.rs:57`), the v0.1 schema branch with
   `additionalProperties: false`, the `check_version` gate, and a validator negative; then the
   **conformance vector**;
3. the **adapter** emitters (Hermes reports removals; OpenCode does not — the field stays optional
   and the sidecar remains the documented fallback);
4. the **verifier** check that a capture with removals and no list is a violation;
5. the **scoped-view export** as a separate addition with its own name and version;
6. **no change** to `residentTokens`, to `turn.render.evictedTokens`'s meaning, or to any sealed v0
   byte.

The **tolerance** for the per-call sum check is an open owner choice (Q2): it must be stated in
the spec, not left to a consumer. Note the tokenizer-estimate error is the natural bound (the
comparison is between two estimates), and that a stricter option is to compare **within the same
engine** so both sides share one estimator.

## 7. Owner decisions requested

- **Q1 — placement:** Option 1 (per-turn event with per-call entries) or Option 2 (new per-call
  verb). §3.
- **Q2 — names:** the container name, the scoped-view export name, the per-call index name, and the
  **D-number** (the ruling leaves it open: one with the D18 compatibility line, or separate). §4.
- **Q3 — the fail-closed tolerance:** the stated tolerance for the per-call sum check, and whether
  it is compared within one engine (shared estimator) or across estimators. §6.
- **Q4 — the scoped view's own versioning:** whether the scoped-view export carries a version and a
  registry identity (§8 research advice).
- **Q5 — placement of this card** in `design/` (owner clears placement) and whether it proceeds
  before or after the instrument ask in §5 is satisfied. §5 notes the dependency.

## 8. Research-grounded advice (with evidence tiers)

Everything below is **advice for the owner's decision**, not a decision. External claims carry the
locator and the tier at first mention.

| # | advice | anchor |
|---|---|---|
| D19-a | **Name the fact, not the mechanism, and keep restoration out of the field.** All three omission prior arts keep the authoritative store outside the lossy live view and make the removal *addressable* rather than merely countable: DTOC retains full tool outputs externally and inserts compact placeholders with selective reconstruction ([arXiv:2609.26121](https://arxiv.org/abs/2609.26121), abstract-verified 2026-12-02); Scroll keeps an append-only Event Log plus an eviction index with exact addresses so evicted spans are materialisable on demand ([arXiv:2608.21690](https://arxiv.org/abs/2608.21690), abstract-verified); ACM gives the agent context-editing tools with external offload ([arXiv:2607.23809](https://arxiv.org/abs/2607.23809), abstract-verified). Common shape ⇒ the wire field should carry *which pages left and how much*, with the restore path as a separate scoped-view concern (which is what the ruling already does). | abstracts |
| D19-b | **Do not reuse "evicted" or "dropped" in the wire name.** `evictedTokens` is a lagging cumulative and `droppedPages` is an engine-side list; reusing those words guarantees the two get conflated again (the measured 210,856 vs 38,764). Prefer a name meaning "removed from *this request*". | repo measurement + naming inference |
| D19-c | **Prefer a per-call verb if the consumer is the priority; prefer the turn-scoped container if the additive surface is the priority.** The failure mode in this literature is a **pooled average concealing a fragile stratum** ([arXiv:2608.00583](https://arxiv.org/abs/2608.00583), local read-level notes, `research/uncommitted/materials/papers/notes_2608.00583.md`) and a monitor view that shows the model pages it never received (the ctxvm-side measurement in §1). Both argue the consumer must be able to read **per call** without unpacking turn rows — which is Option 2's advantage; Option 1's advantage is a strictly smaller additive surface and an existing emission path. The card leaves the call to the owner. | notes + repo measurement |
| D19-d | **Give the scoped view its own version identity and treat it as an information-shaped artifact, not a dump.** Dumping more information can *hurt* monitor detection (post-hoc justifications; extract-and-evaluate helps, +16.8 pts on BigCodeBench with GPT-4.1-mini) ([arXiv:2601.21112](https://arxiv.org/abs/2601.21112), local read-level notes), and the corpus's own mining ranks **versioned monitor views + a view registry** as the top development priority (monitor concept: 53 papers, **19 of them in 2026**; `research/datamining/datamining.json`). A scoped view therefore needs a version/registry id and a derived-from-trace definition. | notes + repo datamining counts |
| D19-e | **The omission record is also what makes context attribution well-posed for ctxvm.** Context attribution by context ablation needs to know which context was *present* and which was *absent* ([arXiv:2409.00729](https://arxiv.org/abs/2409.00729), abstract-verified). That is the strongest research-side argument for the wire over the sidecar — and, with only 14 corpus papers touching page-level context concepts and none before 2023 (`research/datamining/datamining.json`), the reason to keep page granularity and **not** add a sentence-level verb. | abstract + repo datamining counts |
| D19-f | **Inherit the redaction posture explicitly.** The list carries identities/hashes, not bodies, but `logicalRef` can embed paths and tool arguments — the same class the G4 sidecar-first carrier handles. The future implementation card should say which redaction treatment the omission list inherits and that `stubText`/`reason` stay deferred. | repo files (G4 ruling) + `research/uncommitted/white-paper-Part-II_reviewed.md` §9 |
| D19-g | **The ruling's own falsifier is already half-fired.** The "second harness that cannot report removals" condition already holds (OpenCode has no removal concept) — which is *why* the field must stay optional and the sidecar must remain a documented fallback, not a bug to fix. | `RR-OMISSIONANSWER-20261113.md` §2-§3 |

## 9. Claim ceiling

No cost, paging-quality, model-quality, determinism, availability, redaction or safety claim. The
only determinism asserted anywhere in this work is **page-table derivation** (byte-identical
derivation across machines), never model output. The omission record makes a claim about **what the
harness said it sent**; it is not a claim that the harness was honest — that is the separate
attestation tier the white paper names as out of scope
(`research/uncommitted/white-paper-Part-II_reviewed.md` §3).

## 10. Proposed next steps (owner-gated)

1. Owner answers Q1–Q5.
2. A separate implementation card is drafted with the chosen placement, names, D-number and the
   five-touchpoint list.
3. A separate instrument card goes to the hermes lane for the uncensored per-call record (§5).
4. Only then: spec, schema, codec, validator, vector, adapter, verifier.

No step above is authorized by this card.
