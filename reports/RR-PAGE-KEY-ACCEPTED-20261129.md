# RR-PAGE-KEY-ACCEPTED-20261129 — Step 1 PageKey accepted

Independent acceptance lane. Date: 2026-11-29. Subject: ctxvm plugin **0.13.48**, fix stack
`8dfb437` → `d47ff99` → `2e6af36` → `09eeafb`, with accepted host **H6 `58a57008…`** unchanged.

Authority: `design/experiment-runs/CTXVM-PAGE-KEY-CARD-20261129.md`,
`design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` §2.2,
`design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md` §3, and
`design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §§A.1, B.1, B.2.
Process authority: `experiments/REVIEWER-ASSURANCE-PLAN-20261129.md`.

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push. Installed/live plugin remains **0.13.37**.

## 1. Verdict

**ACCEPTED.** PageKey minting, exact carriage, canonical identity, derived-id compatibility, sidecar
privacy, and fail-closed validation are accepted for the Step 1 scope. The two clean-context reviewers
initially found one blocker each; both were fixed and independently re-checked at `09eeafb`.

This is **implementation acceptance** only. It does not authorize sync, restart, a new live batch,
corpus growth, publication, or push. Canonical store/writer, AttemptBundle/verifier, and lease cards
remain separate workstreams.

## 2. Reviewer-assurance compliance

- **Evidence tiers:** every load-bearing closure claim is Tier A (committed test/probe) or Tier B
  (exact locator plus independent command output). No reviewer prose alone decided acceptance.
- **Regression-first:** both blockers have committed failing-to-passing probes on exact commits.
- **Independent reproduction:** two reviewers worked from the artifact and authority without prior
  verdicts or implementation reports; both returned ACCEPTED after targeted re-review of the fixes.
- **Provenance:** exact commits recorded; `CTXVM_*` cleared for plugin suites; clean extraction/archive
  used for host and final seam checks; commands and counts recorded below.
- **Drift:** verdict is bound to plugin `09eeafb`/0.13.48 and host H6; later tree changes require a new
  review obligation.

## 3. Verified green evidence

| check | result |
|---|---|
| `test_page_key.py` | 13 passed |
| `test_session_context.py` | 61 passed |
| focused `test_context_engine.py` + `test_shadow_mode.py` | 110 passed |
| full `pytest packages/hermes` with built Rust binaries | 360 passed, 7 skipped, 15 subtests (367 outcomes) |
| `run-ci.sh` | ALL GATES GREEN |
| committed rehearsal | 4/4 jobs green |
| handoff / hygiene / diff check | pass / OK / clean |
| compile, AST-duplicate, CJK, secret, home-path sweeps | clean |

The H6 probe still reproduces exactly at plugin 0.13.48:

```text
probe_id=sha256:c66df6da93737f2bfa739aea05ff4b47c6ac68cfa31bc6cc640fae3afb3d7243
capability_hash=sha256:a83f0682237bed1b2a71f8c0b84000ef03735bcfa6d000e86b44db91bfcaed21
```

Ruff was not available in the acceptance environment; authoritative CI was run independently.

## 4. Blocker closures found during review

### Collision fail-open — closed

`_validated_page_keys` could re-admit a colliding key when a duplicate arrived after the colliding pair.
It now records collided derived ids and rejects every later entry with that id
(`packages/hermes/live/context_engine.py:565–592`). The three-entry case is a committed regression.

Probe outcomes after fix:

```text
two colliding (A,B)          -> {}
three, duplicate after (A,B,A) -> {}
many duplicates (A,B,A,A,B)   -> {}
all identical (A,A,A)         -> all retained (not a collision)
non-colliding keys            -> both retained
```

### Raw `logical_ref` sidecar leak — closed

`_without_page_keys` strips PageKey documents before `plan_by_session`, `call_sizes_by_session`, and
shadow-record payloads reach sidecar state (`packages/hermes/live/__init__.py:1377–1383`, applied at
sidecar entry points). A live-hook probe with a canary ref reported:

```text
plan_by_session SECRET: False  pageKey: False
call_sizes_by_session SECRET: False  pageKey: False
coverage SECRET: False  pageKey: False
wire identical: True  pageKey in wire: False  call_id in wire: False
```

### Explicit-map foreign-key fail-open — closed

`_registered_page_keys` now returns `{}` without a valid registered context and intersects an explicit
override with the exact registered per-generation map
(`packages/hermes/live/context_engine.py:475–491`). Foreign and stale overrides are dropped; a narrowed
override containing only already-registered keys still works.

## 5. Accepted behavior

- Exact `ctxvm-page-key/v1` field set, B.1 canonical bytes/digest, lowercase 8-hex wire hash, opaque
  UTF-8 ref up to 64 KiB with no NUL, exact equality.
- `page_id` vector and distinct same-ref/v1-v2 identities; collision never merges.
- Mint at successful declaration only; no mint on error; exact call-id binding without latest-by-ref
  reconstruction.
- Session-keyed, generation-scoped registry; no process-global current session; stale/foreign/malformed
  keys fail closed.
- Plan and eviction observers receive the same in-memory key while emitted wire bytes remain unchanged.
- Historical adapter uses exact `page.declare` fields; token/stem/history reconstruction is absent.
- Flat-install import fallback works for installed layouts.

## 6. Nice-to-haves and limitations

- The engine still relies on the session-keyed registry rather than an explicit `page_keys=` kwarg from
  the host; the card seam was aligned to this adapter-side mechanism and evidence behavior is equivalent.
- `detect_page_id_collision()` is a public helper; the engine enforces collision handling inline.
- The standalone B.5 timeout/dispatch and other accepted Step 1 contracts remain unchanged.
- Four UC1/UC2 golden-parity failures seen by a reviewer without `CTXVM_RUST_BIN_DIR` reproduce on the
  accepted baseline and pass with built binaries/CI; they are environmental.
- No canonical record, receipt, bundle, verifier, or lease authority was added.

## 7. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, broad determinism, availability, or
redaction claim. `never_observed` remains right-censored. Candidate pins remain offline-only.

This acceptance adds one report, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No production or test code
changed in the acceptance lane. No push.
