# RR-SESSION-CONTEXT-FIX4-REVIEW-20261129 — H5 / 0.13.46 not accepted

Independent fix4 re-review lane. Date: 2026-11-29. Subjects:

- ctxvm plugin `65d9862` (0.13.46), report `c0b9eb8`;
- Hermes host `H5 = eb0bcb3249a575bf188879760ee6c3ace5f0bec6`.

Authority: `design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md`,
`design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX4-PROMPT.md`, the accepted Step 1 contracts/addenda,
and `reports/RR-SESSION-CONTEXT-FIX3-REVIEW-20261129.md`.

No live model call, session creation, profile/gateway/config change, installed-copy sync, restart,
corpus growth, publication, or push. Installed plugin manifest remains 0.13.37.

## 1. Verdict

**NOT ACCEPTED.** The plugin E1–E6 changes pass their committed regressions, and the H5 probe
reproduces exactly. Acceptance is blocked by clean-pin evidence and by defects in the new host
runtime context registry:

1. the three decisive host tests are uncommitted, so clean H5 is 35/48, not the reported 38/51;
2. `forget_runtime_context()` removes every profile sharing a raw session id;
3. the runtime registry is unsynchronized and can be mutated while cleanup iterates it;
4. provider `clear()`/`clear_all()` and finalize-only paths leave stale runtime entries;
5. stale pre-LLM context registration is swallowed but observer installation continues.

No PageKey, canonical store, AttemptBundle, verifier, or lease authority was reviewed or added.

## 2. Independently reproduced green evidence

| check | result |
|---|---|
| plugin `test_session_context.py` | 60 passed |
| plugin focused shadow/engine | 110 passed |
| full plugin with built Rust binaries | 339 passed, 7 skipped, 15 subtests (346 outcomes) |
| clean H5 archive session + boundary + select-context | 48 passed |
| clean legacy `fec00a87` archive boundary + select-context | 13 passed |
| H5 with the three uncommitted tests applied in a disposable archive | 38 passed |
| clean-tree `run-ci.sh` | ALL GATES GREEN |
| committed rehearsal | 4/4 jobs green |
| handoff / hygiene / diff check | pass / OK / clean |
| compile, AST-duplicate, CJK, secret, home-path sweeps | clean |

Additional passed edges:

- per-turn `on_session_end` no longer deletes `SessionContext`;
- `on_session_finalize` and engine real-boundary `on_session_end` validate before keyed cleanup;
- two-turn, stale-finalize, profile-only malformed-finalize, resume/pre-LLM, real-boundary engine
  cleanup, NFC live binding, and malformed-profile plugin regressions pass;
- H5 `probe_id=sha256:040e5b94…136a4a` and
  `capability_hash=sha256:a83f0682…caed21` reproduce exactly from the committed generator/vector and
  are stable across timestamps;
- prior B/C/D, forwarding, request-neutrality, and package/flat state remain green.

Ruff was not installed in the review environment, so the implementer's ruff receipt was not repeated.
The authoritative CI gate was run independently and is green.

## 3. Blocker — clean-pin test evidence is incomplete

Committed H5 contains only:

```text
agent/context_engine.py
agent/conversation_loop.py
hermes_cli/lifecycle.py
```

It does not contain the three new tests for exact context forwarding, zero-turn engine calls, and
finalize attachment. Those 63 lines remain uncommitted in the primary host checkout:

```text
tests/agent/test_session_context.py
```

Consequently:

```text
clean H5 test_session_context.py: 35 passed
clean H5 combined host suite:      48 passed
with uncommitted tests applied:    38 passed / 51 combined
```

The production code passes the uncommitted tests when they are applied in a disposable archive, but the
reported 38/51 receipt is not reproducible from the committed pin. Card §8 requires host tests for the
pinned build. Commit the tests into a new host pin before acceptance.

## 4. Blocker — host runtime registry is not partition-exact

`agent/context_engine.py:556-567` accepts an optional profile but all lifecycle callers omit it. With
two profiles under one raw session id:

```text
before forget: [('profile-a','same'), ('profile-b','same')]
forget_runtime_context('same')
after forget:  []
```

This erases the other profile's host runtime context. `reset_session_context()`
(`agent/conversation_loop.py:1374-1379`) and `end_session_context()`
(`agent/context_engine.py:689-694`) both call the unqualified form. Derive the exact
`(profile_id, session_id)` from the validated context and remove only that key.

## 5. Blocker — runtime registry is unsynchronized

`_RUNTIME_CONTEXTS` at `agent/context_engine.py:545` is a plain module dict. `remember_runtime_context()`
writes at `:553`, while `forget_runtime_context()` iterates a materialized key list at `:566` and then
pops. Hook dispatch runs on worker threads; a concurrent remember during an unqualified forget can
raise `dictionary changed size during iteration` and skip the final cleanup. Guard all registry
operations with a lock or an equivalent immutable replacement.

## 6. Blocker — runtime entries survive provider and finalize cleanup

`SessionContextProvider.clear()`/`clear_all()` at `agent/context_engine.py:655-661` remove only
`provider._entries`; they do not remove the global runtime entry written by `ensure()` at `:647`.
Direct provider clear therefore leaves `runtime_session_context()` stale.

`finalize_session()` at `hermes_cli/lifecycle.py:99-124` attaches the runtime context to plugin hooks
but never forgets it. Only `end_session_context()` forgets. Finalize-only paths can leave the host
runtime entry indefinitely after the plugin partition has been cleared. Clear the global entry when the
provider entry is cleared and after finalize dispatch has attached it.

## 7. Blocker — stale pre-LLM registration is swallowed but observer installation proceeds

`packages/hermes/live/__init__.py:1802-1807` calls `register_session_context()` and swallows stale,
foreign, or conflict exceptions. Execution continues to named observer installation at
`:1930-1948`, which parses the same payload context and installs callbacks under its generation-stable
`session_key`.

```text
registered generation=2
stale generation=1 register -> stale_session_context
observer installation still proceeds with the stale-derived key
```

The later emission still carries generation 2, so no wrong context value is delivered, but the stale
input is not fail closed at the observer boundary required by card §§2.1/7. If registration is rejected,
do not install or replace a context-keyed observer for that payload.

## 8. Required fix order

Routed as `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX5-PROMPT.md`:

1. commit the three host regressions into a new H6 pin and rerun clean archive suites;
2. make runtime-registry forget exact by validated `(profile_id, session_id)` and add a lock;
3. remove global runtime entries from provider clear/clear_all and finalization;
4. stop observer installation when pre-turn context registration fails;
5. add cross-profile forget, concurrent remember/forget, provider-clear, finalize-retention, and stale
   pre-LLM observer regressions;
6. rerun plugin contract/focused/full suites, H6 and legacy suites, CI, rehearsal, kit, hygiene, diff,
   compile, CJK, secret, home-path, and available ruff checks; regenerate the probe.

No sync, restart, or new live batch until independent re-acceptance.

## 9. Non-blocking hardening

- Let the probe generator accept a bare 40-hex host build or document the required `git:` prefix.
- Reject contradictory timeout/dispatch pairs in the standalone B.5 builder.
- Validate supplied observer `session_key` grammar and ownership in `set_observer()`/`clear_observer()`.

## 10. Claim ceiling and applied scope

No causal, safety, cost-saving, paging-quality, model-quality, broad determinism, availability, or
redaction claim. Fixed-input probe identity is the only determinism statement here.
`never_observed` remains right-censored. Candidate pins remain offline-only.

This review adds one report, one fix5 work order, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No production or test code
changed in the review lane. No push.
