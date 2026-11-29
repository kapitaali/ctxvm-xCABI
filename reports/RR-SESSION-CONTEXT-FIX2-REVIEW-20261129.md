# RR-SESSION-CONTEXT-FIX2-REVIEW-20261129 — H3 / 0.13.44 not accepted

Independent fix2 re-review lane. Date: 2026-11-29. Subjects:

- ctxvm plugin `1f70b9d` (0.13.44), report `f57c78b`;
- Hermes host `H3 = ec16cb60ffdb5bd8ad935db9c7fb37cc1fa67042`.

Authority: `design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md`,
`design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX2-PROMPT.md`, the accepted Step 1 contracts/addenda,
and `reports/RR-SESSION-CONTEXT-FIX-REVIEW-20261129.md`.

No live model call, session creation, profile/gateway/config change, installed-copy sync, restart,
corpus growth, publication, or push. Installed plugin manifest remains 0.13.37.

## 1. Verdict

**NOT ACCEPTED.** Fix2 closes the probe-integrity/reproducibility area (C) and the generation-error
area (D). Lifecycle `finally` behavior, valid-key observer partitioning, exact timeout conversion,
and the main suites also pass. Residual blocking defects remain in A, B, E, and F:

1. fresh host provider output is forwarded without canonical/identity validation;
2. strict JSON still accepts lone-surrogate object keys;
3. three B.5 grammars still accept trailing LF, and an NFD profile id is retained;
4. contextual session APIs do not normalize NFD session ids;
5. context-free live session-end cleanup clears every profile sharing a raw session id;
6. the host B.5 builder does not validate `profile_id`;
7. the host silently filters malformed fallback-chain entries before validation.

No PageKey, canonical store, AttemptBundle, verifier, or lease authority was reviewed or added.

## 2. Independently reproduced green evidence

| check | result |
|---|---|
| plugin `test_session_context.py` | 50 passed |
| plugin focused shadow/engine | 110 passed |
| full plugin with built Rust binaries | 329 passed, 7 skipped, 15 subtests (336 outcomes) |
| clean H3 archive session + boundary + select-context | 44 passed |
| clean legacy `fec00a87` archive boundary + select-context | 13 passed |
| clean-tree `run-ci.sh` | ALL GATES GREEN |
| committed rehearsal | 4/4 jobs green |
| handoff / hygiene / diff check | pass / OK / clean |
| compile, AST-duplicate, CJK, secret, home-path sweeps | clean |

Additional passed edges:

- the committed generator reproduces the H3 receipt exactly from the 118-byte, no-LF synthetic vector;
- a second run with different `resolved_at`/`tested_at` preserves `probe_id` and `capability_hash`;
- probe parser/builder separation, trusted capability-hash verification, tamper rejection, and exact
  check ordering pass;
- holder/read/write generation failures map to `SessionGenerationStorageError`; corrupt/conflict
  errors and no-mint/no-reset behavior pass;
- lifecycle `finally` cleanup, interrupted CLI cleanup, gateway unload, cached-hit canonical identity
  checks, and default-timeout forwarding pass;
- valid `session_key` observer partitioning delivers only the matching profile; legacy no-context
  routing remains green;
- fractional milliseconds are rejected and runtime dispatch is derived from the validated integer;
- older-engine compatibility, internal-`TypeError` no-retry, explicit hook forwarding, and request-byte
  equality pass.

Ruff was not installed in the review environment, so the implementer's ruff receipt was not repeated.
The authoritative CI gate was run independently and is green.

### Test-harness note

The standard clean H3 archive command passes 44/44. An extra isolated run using
`--confcutdir=tests/agent` bypasses Hermes's shared `tests/conftest.py` home sandbox and fails one
new assertion that hard-codes profile `default` after setting a temporary `HERMES_HOME`; production
correctly resolves that isolated home as `custom`. This is not counted as a production blocker, but
the assertion could be made self-contained.

## 3. Blocker A — fresh provider output is not validated

Cached hits are now revalidated, but the fresh path at `agent/conversation_loop.py:1461-1468` checks
only `isinstance(context, dict)` before caching and forwarding.

```text
fake provider ensure() -> {"bad": 1}
fresh_bad_provider_forwarded=True
```

A canonical but foreign context is also cached and delivered. This violates the card's rule that a
missing/malformed provider or entry forwards no context and that the host verifies embedded
`(profile_id, session_id)` before forwarding.

Require `valid_session_context(context)`, a non-null cache key, and exact embedded identity before
assigning either cache attribute. Add malformed, foreign, and boolean-generation fake-provider tests.

## 4. Blocker B — strict JSON and B.5 canonical validation remain incomplete

### B1. Lone-surrogate object keys pass the raw JSON boundary

`packages/hermes/live/session_context.py:164-173` UTF-8-validates string values but checks only
`isinstance(key, str)` for mapping keys. `load_json_strict()` therefore returns:

```text
{"\ud800":1}                 -> accepted
{"outer":[{"\udfff":2}]}     -> accepted
{"value":"\ud800"}           -> rejected invalid_utf8
```

B.1 rejects unpaired surrogates in every string, and fix2 explicitly claimed raw-boundary rejection.
Exact-schema checks prevent these mappings from becoming valid `SessionContext` values, but the raw
JSON contract is still open. UTF-8-validate keys as well as values, with top-level and nested tests.

### B2. Three B.5 grammars still use `.match()` with `$`

`session_context.py:396,399,402` accepts trailing LF in `resolver_version`, `host_build`, and
`plugin_version`; `effective_config_hash()` then returns a digest.

```text
resolver_version="1.0.0\n"       accepted=True
host_build="git:<40 hex>\n"     accepted=True
plugin_version="0.13.44\n"      accepted=True
```

Use `fullmatch()` for these exact grammars.

### B3. NFD B.5 profile ids are retained instead of rejected

`session_context.py:404-406` checks that normalization is possible, but `:434` stores the original
value.

```text
profile_id="e\u0301" -> accepted and returned as NFD
```

B.5 requires an already-normalized NFC id and the parser promises not to repair. Require
`normalize_context_id(item) == item`.

## 5. Blocker E — contextual normalization and live cleanup are not profile-safe

### E1. NFD session ids lose contextual lookup, validation, and cleanup

Registration normalizes a context's session id to NFC, but contextual APIs use the looser legacy
`normalize_session_id()` and raw `_SESSION_INDEX` keys
(`packages/hermes/live/context_engine.py:369,387-392,402-446`).

```text
register session_id="e\u0301" -> registered under NFC
current_session_context("e\u0301", "p") -> None
validate_session_context("e\u0301", context) -> None
clear_session_context("e\u0301", "p") -> False
```

H3 forwards the raw `agent.session_id` alongside the normalized context, so a valid NFD input loses
named delivery and cleanup. Use normalized-id semantics for contextual APIs while preserving the
legacy observer grammar for no-context routing.

### E2. Context-free live session-end clears every profile with the same raw id

H3's production plugin `on_session_end` payloads do not include `session_context`. The live cleanup
therefore takes the unqualified path at `packages/hermes/live/__init__.py:1964-1983`, which calls
`clear_observer()` and `clear_session_context()` without a profile/key. Those APIs remove every
matching partition (`context_engine.py:1199-1203,411-421`).

```text
two profiles, same raw session id: contexts=2, observers=2
context-free on_session_end(session_id=same)
after: contexts=0, observers=0
```

This violates the profile partition and lets one session end erase another profile's runtime state.
Prefer forwarding the same immutable context on all production `on_session_end` payloads and
requiring successful validation before keyed cleanup. Until then, clear only an unambiguous single
partition; an ambiguous raw id must fail closed rather than clear all profiles.

## 6. Blocker F — host B.5 input validation is still incomplete

### F1. `profile_id` is hashed without normalized-id validation

`agent/context_engine.py:484` inserts `profile_id` into the 16-value object without validating it.

```text
build_effective_config_values(profile_id="a/b", ...) -> values + hash
```

Empty, whitespace, `.`/`..`, NFD, overlong, and non-string values are likewise accepted. Require
`normalize_generation_id(profile_id) == profile_id` and reject the whole value set otherwise.

### F2. Malformed fallback-chain entries are silently filtered before the strict builder

`agent/conversation_loop.py:1445-1449` applies `or []` and drops every non-dict entry before calling
the now-strict builder.

```text
agent._fallback_chain=[None] -> context still built
[valid_entry, None] -> valid entry retained, None silently discarded
bare string chain -> reduced to empty list
```

This defeats fix2's reject-the-whole-set rule. Distinguish absent/`None` from malformed input,
require a list/tuple of dict entries, and reject any malformed entry before extracting provider/model
values.

## 7. Closed areas

### C — probe integrity and reproducibility: PASS

- emitted checks must already be sorted; builder canonicalization is separate;
- trusted capability object is required and capability/host/version/result/probe identity are checked;
- committed generator + vector exactly reproduce the H3 receipt;
- fixed-input `probe_id=sha256:7d5dcada…e38404` and
  `capability_hash=sha256:2ad463b6…93f50d` are stable across timestamp changes.

### D — generation error taxonomy: PASS

Holder acquisition is inside the typed boundary. Read/write/holder failures map to
`SessionGenerationStorageError`; corrupt/conflict errors pass through; fault injection shows no mint
or reset.

## 8. Required fix order

Routed as `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX3-PROMPT.md`:

1. validate fresh provider output and embedded identity before caching/forwarding;
2. UTF-8-validate JSON object keys; finish B.5 `fullmatch` and NFC profile validation;
3. normalize contextual session APIs without weakening legacy observer routing;
4. forward context on production session-end payloads or implement unambiguous/fail-closed cleanup;
5. validate host `profile_id` and reject malformed fallback chains without filtering;
6. add every reproduced edge as a regression and rerun plugin/host/legacy suites, CI, rehearsal, kit,
   hygiene, diff, compile, CJK, secret, home-path, and available ruff checks against clean H4 / plugin
   0.13.45 pins; regenerate the probe receipt.

No sync, restart, or new live batch until independent re-acceptance.

## 9. Non-blocking hardening

- Make the foreign-cache test's expected profile self-contained rather than relying on the shared
  conftest sandbox.
- Validate supplied observer `session_key` grammar and ownership in `set_observer()`/`clear_observer()`;
  authorized live callers already compute valid digests.
- The probe generator serializes all checks as `pass`; it is a reproducible receipt generator, not an
  executable capability-test runner. The suites provide the behavioral evidence.
- Reject contradictory timeout/dispatch pairs in the standalone B.5 builder; the real runtime path
  already derives the correct pair.

## 10. Claim ceiling and applied scope

No causal, safety, cost-saving, paging-quality, model-quality, broad determinism, availability, or
redaction claim. Fixed-input probe identity is the only determinism statement here.
`never_observed` remains right-censored. Candidate pins remain offline-only.

This review adds one report, one fix3 work order, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No production or test code
changed in the review lane. No push.
