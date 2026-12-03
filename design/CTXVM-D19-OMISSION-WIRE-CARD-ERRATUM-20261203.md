# CTXVM-D19-OMISSION-WIRE — erratum 2026-12-03

**Status: PROPOSED erratum to a PROPOSED routing card. It ratifies nothing, authorises no spec, schema,
codec, validator, vector, adapter, corpus or installed-copy edit, and no run.**
**Folded into `design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md` on 2026-12-03 (owner direction “go with these”, option 1); this file remains the audit record.**
Date: 2026-12-03. Lane: ctxvm research lane (drafted outside the repo; owner places it).
Target: `design/CTXVM-D19-OMISSION-WIRE-CARD-20261202.md` (committed `f1d81ff`, status PROPOSED).

The original card stays byte-identical so that what the owner read on 2026-12-02 stays auditable. The
owner may instead fold these edits into the card in the same commit.

**Three items, all locator-level.** E1 corrects a **wrong locator** in §5 of the card; E2 adds the two
locators the card asserts without one; E3 records the version scope of those locators. **Nothing else
changes**: the placement options, the naming table and recommendation, the tolerance discussion, the
five-touchpoint list, the research findings D19-a…g, the instrument dependency, the claim ceiling, and
owner questions Q1–Q5 stand exactly as written.

---

## E1 — §5's locator for "the last 200 selections" is wrong (correction)

### As written (card §5, first bullet)

> - the engine's own call log keeps the **last 200** selections
>   (`packages/hermes/live/context_engine.py:503`);

### What line 503 actually is

`packages/hermes/live/context_engine.py:503` is

```python
def _registered_page_keys(valid_context: Any, override: Any = None) -> Dict[str, Dict[str, Any]]:
```

— the **session-generation page-key registry**, not the call log. The measurement itself is right; the
pointer is not.

### Where the last-200 cap actually lives

| what | locator (current tree) | evidence |
|---|---|---|
| the call log itself | `packages/hermes/live/context_engine.py:570` — `CALL_LOG: List[Dict[str, int]] = []` | declaration |
| the **last-200** cap | `packages/hermes/live/context_engine.py:1125` — `del CALL_LOG[:-200]` | the truncation that keeps 200 entries |

### The correction

Replace the bullet with:

> - the engine's own call log keeps the **last 200** selections
>   (`packages/hermes/live/context_engine.py:570` declares `CALL_LOG`; `:1125` truncates it with
>   `del CALL_LOG[:-200]`);

---

## E2 — add the two missing locators (same measurements)

The card's next two bullets are correct but unpointed. Replace them with:

> - the sidecar helper returns only the **last 80** (`packages/hermes/live/__init__.py:711` —
>   `return list(CALL_LOG)[-80:]`);
> - the measured 0.13.21 sidecar's `callSizes` holds **16** entries — the **dropping selections only**
>   — so **25 of the 41 calls have no before/after at all**
>   (`packages/hermes/live/__init__.py:894` — the `callSizes` field of the sidecar record);

---

## E3 — version scope of these locators (discipline note)

The **locators** above are the current tree (the hermes plugin 0.13.53 accepted in the repo's state of
record). The **counts** (16 of 41, 25 of 41 without before/after) remain the 0.13.21 sidecar
measurement the card cites, and stay as measured then. The two are not re-measured by this erratum: no
live capture, no session, no installed-copy sync.

The instrument ask is unchanged and still stands: keep **every** call's before/after **and** the per-call
dropped **identities**, uncensored, for the calls in scope — otherwise the ruled fail-closed check has
nothing to read and the nested-set identity question stays **UNVERIFIED**
(`reports/RR-OMISSIONANSWER-20261113.md` §1.2, §3).

---

## Not changed, and what still blocks the next step

- Placement (Q1), names and D-number (Q2), tolerance and same-engine comparison (Q3), scoped-view
  versioning (Q4), and card placement / ordering against the instrument ask (Q5) are **unchanged**.
- The §5 dependency stands: this is a **hermes-lane** ask and a **separate card**; this lane writes no
  `packages/**` byte.
- No spec, schema, codec, validator, conformance vector, adapter, corpus, installed-copy or gateway
  byte is touched by this erratum. No run, no spend, no push.
