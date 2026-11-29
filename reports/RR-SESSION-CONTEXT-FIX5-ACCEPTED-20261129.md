# RR-SESSION-CONTEXT-FIX5-ACCEPTED-20261129 — Step 1 SessionContext accepted

Independent acceptance lane. Date: 2026-11-29. Subjects:

- ctxvm plugin `f0dec83` (0.13.47), implementation report `2f45ae3`;
- Hermes host `H6 = 58a570080a9d142739e2a6d63273e3e24bba0f2d`.

Authority: `design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md` (owner-routed),
`design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md`, its erratum, and the accepted Step 1
contracts/addenda. Process authority: `experiments/REVIEWER-ASSURANCE-PLAN-20261129.md`.

No live model call, session creation, profile/gateway/config change, installed-copy sync, restart,
corpus growth, publication, or push. Installed plugin manifest remains **0.13.37**.

## 1. Verdict

**ACCEPTED.** The five fix4 blockers are closed with committed regressions on the exact pins. The
prior E1–E6 lifecycle closures and the earlier A/B/C/D/F closures remain intact. Step 1 `SessionContext`,
generation storage, host capability forwarding, capability probe, and explicit plugin routing are
accepted for their defined scope.

This is **implementation acceptance**, not authorization to sync the installed copy, restart the
gateway, run a new live batch, grow the corpus, publish, or push. PageKey, canonical store,
AttemptBundle, receipt/admission persistence, verifier CLI, and lease authority remain separate cards.

## 2. Reviewer-assurance compliance

- **Evidence tiers:** all load-bearing closure claims are Tier A (committed tests, validator/replay,
  hashes, and probes) or Tier B (exact locators plus independent command output). No Tier C/D claim
  is used to accept a blocker.
- **Regression-first:** the fix4 failing probes were re-run against H6/0.13.47. The exact-profile
  forget, provider clear, stale pre-LLM observer, clean-pin counts, and concurrent registry cases now
  pass on committed trees.
- **Independent reproduction:** two clean-context reviewers were given the exact commits and
  authority without prior verdicts or fix reports. Both returned ACCEPTED; disagreements would have
  been recorded rather than averaged.
- **Provenance:** exact commits/diffs recorded; `CTXVM_*` cleared for plugin/full runs; standard clean
  archive commands used for host suites; commands and outputs listed below.
- **Drift:** verdict is bound to `f0dec83`/`2f45ae3` and H6 `58a570080…`; later tree changes create a
  new review obligation.

## 3. Verified green evidence

| check | result |
|---|---|
| plugin `test_session_context.py` | 61 passed |
| plugin focused shadow/engine | 110 passed |
| full plugin with built Rust binaries | 340 passed, 7 skipped, 15 subtests (347 outcomes) |
| clean H6 `test_session_context.py` | 42 passed |
| clean H6 archive session + boundary + select-context | 55 passed |
| clean legacy `fec00a87` archive boundary + select-context | 13 passed |
| clean-tree `run-ci.sh` | ALL GATES GREEN |
| committed rehearsal | 4/4 jobs green |
| handoff / hygiene / diff check | pass / OK / clean |
| compile, AST-duplicate, CJK, secret, home-path sweeps | clean |

Reproducible probe evidence from `git archive H6` plus the committed 118-byte no-LF vector:

```text
probe_id=sha256:c66df6da93737f2bfa739aea05ff4b47c6ac68cfa31bc6cc640fae3afb3d7243
capability_hash=sha256:f13f82b33b8693fecef858b74e9eb2b792580753a2ff4b3dab340e21002965d7
request_before_sha256=request_after_sha256=sha256:bf538bef…42ddf9
```

The generator accepts both bare 40-hex and `git:<40hex>` build ids. Two runs with different
`tested_at` produced the same `probe_id` and `capability_hash`, and the generated object exactly matched
the committed receipt.

## 4. Independent closure reproduction

| fix4 blocker | H6/0.13.47 result |
|---|---|
| Clean-pin evidence | H6 commits all decisive tests: clean 42 and 55, with no WIP |
| Registry partition | `forget_runtime_context('same','profile-a')` leaves `profile-b`; exact-key regression passes |
| Registry concurrency | one `RLock` around remember/forget/read; 4-thread × 200-iteration regression passes |
| Cleanup consistency | provider clear/clear_all and finalize forget the global entry; regressions pass |
| Stale pre-turn fail-closed | stale generation installs no observer, leaves generation 2, and a later valid context installs normally |

Additional trace-worthy probes:

```text
RUNTIME_KEYS_AFTER_EXACT_FORGET=[('profile-b','same')]
RUNTIME_AFTER_PROVIDER_CLEAR=[]
AFTER_STALE_OBSERVER_KEYS=[]
AFTER_VALID_OBSERVER_KEYS=['sha256:70a04fb3…aca576caeb63']
```

## 5. Scope checks preserved from earlier lanes

- Generation high-water: mint 1, unconditional absent-runtime increment, single `BEGIN IMMEDIATE`,
  typed storage/corrupt/conflict errors, no reset, no retry loop.
- Canonical contract: B.1 recursive key/value UTF-8 checks, duplicate-key rejection, real RFC 3339,
  exact `fullmatch` grammars, NFC ids, bounded integers, lease consistency.
- Probe: exact field set, eight mandatory checks, trusted capability hash, sorted checks, self-consistent
  and reproducible identity.
- Host forwarding: signature detection, older-engine compatibility, internal-`TypeError` no-retry,
  request-byte neutrality, same context on start/pre-LLM/pre-API/real end/finalize seams.
- Plugin routing: explicit CAS before observers, validate-only selection/emission, profile-partitioned
  observer delivery, no process-global “current session”, package/flat single module state.
- Capability/effective config: B.8 matrix with unproven states fail-closed; B.5 16 ordered values,
  strict public ids, exact digest grammar, integral decimal milliseconds, and consistent timeout/dispatch.

## 6. Limitations and non-blocking observations

- Ruff was not installed in the acceptance environment; the implementer's ruff receipt was not repeated.
  Authoritative CI was run independently and is green.
- One clean-context reviewer ran the full plugin suite without `CTXVM_RUST_BIN_DIR` and saw four UC1/UC2
  golden-parity failures. The same four fail at parent `bf0b439`; with built binaries they pass, and
  `run-ci.sh` is green. They are environmental, not introduced by `f0dec83`.
- One reviewer could not collect `tests/agent/test_context_engine_host_contract.py` because of a missing
  `dotenv` dependency; that file is unchanged by the diff. A separate `test_commit_memory_session_context_engine.py`
  home-I/O-guard failure reproduces on baseline `fec00a87` and is pre-existing/environmental.
- Nice-to-haves, not blockers:
  - `finalize_session()` dispatches plugin finalize hooks before core Relay finalization.
  - End/finalize context lookup uses the active profile; gateway/CLI callers enter the owning scope, and
    durable cleanup still occurs via `reset_session_context`.
  - `owner_instance_id` is not yet retained in the runtime registry; no lease authority is in scope.
  - The per-agent context cache is not lock-protected for same-agent concurrent calls; host call sites are
    single-threaded and distinct-agent concurrency is verified safe.
  - `validate_session_context()` has no explicit profile argument; the host performs the §2.1 pre-forward
    identity check.
  - Timeout/dispatch coupling is enforced in code/host but not yet documented in the addenda prose.
  - A legacy raw-id observer with no context can still receive a one-argument callback; no Step 1 evidence
    format is persisted yet.

## 7. Applied scope and claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, broad determinism, availability, or
redaction claim. Fixed-input probe identity is the only determinism statement. `never_observed` remains
right-censored; candidate pins remain offline-only.

This acceptance adds one report, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. The ignored local assurance-plan
frontier note was also updated for readers. No production or test code changed in the acceptance lane.
No push.
