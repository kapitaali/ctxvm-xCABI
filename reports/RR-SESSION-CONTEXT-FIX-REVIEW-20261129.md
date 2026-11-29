# RR-SESSION-CONTEXT-FIX-REVIEW-20261129 — H2 / 0.13.43 not accepted

Independent re-review lane. Date: 2026-11-29. Subjects:

- ctxvm plugin `6010f0f78311fda0c0b9888d632ee2ab1a2da3bd` (0.13.43), report `e33a3c3`;
- Hermes host `H2 = 0aa3c6260a38626ab47f1b3fa4e00b93cd7b5ae5`.

Authority: `design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md`, the accepted Step 1
contracts/addenda, and `reports/RR-SESSION-CONTEXT-IMPLEMENTATION-REVIEW-20261129.md`.

No live model call, session creation, profile/gateway/config change, installed-copy sync, restart,
corpus growth, publication, or push. Installed plugin manifest remains 0.13.37.

## 1. Verdict

**NOT ACCEPTED.** The first fix pass closes important parts of the original six areas, and the main
suites remain green. Six areas still contain blocking defects:

1. host lifecycle cleanup and cached-context identity verification;
2. `SessionContext` validation bypass and trailing-LF grammar acceptance;
3. probe canonical validation and exact receipt reproducibility;
4. generation holder-acquisition error mapping;
5. profile-safe observer delivery;
6. exact effective-config timeout conversion and B.5 validation.

The accepted 0.13.41 observer-routing baseline remains green. No PageKey, store, bundle, verifier, or
lease authority was reviewed or added.

## 2. Independently reproduced green evidence

| check | result |
|---|---|
| plugin `test_session_context.py` | 44 passed |
| plugin focused shadow/engine | 110 passed |
| full plugin with built Rust binaries | 323 passed, 7 skipped, 15 subtests |
| H2 archive `test_session_context.py` | 25 passed |
| H2 archive session + boundary + select-context | 38 passed |
| clean legacy `fec00a87` archive boundary + select-context | 13 passed |
| clean-tree `run-ci.sh` | ALL GATES GREEN |
| committed rehearsal | 4/4 jobs green |
| handoff / hygiene / diff check | pass / OK / clean |
| compile, AST-duplicate, CJK, secret, home-path sweeps | clean |

The detached plugin checkout initially lacked `rust/target/release`; four binary-dependent tests failed
with missing `export`. Rerunning with built binaries and then running clean CI was green. This was an
environment prerequisite, not a production defect.

Additional passed edges:

- recursive float/non-string-key rejection, strict duplicate-key parsing, and real calendar/time
  timestamp checks;
- forged capability-hash rejection with a recomputed `probe_id`;
- `session_key` registry partitioning and 500 forced two-thread CAS races;
- current/read and `_execute_write` storage-error mapping, corrupt/conflict preservation, and no
  mint/reset on the tested write failure;
- package/flat imports share one engine/registry state;
- H2 capability hash reproduces exactly; the committed probe is self-consistent and passes trusted
  capability validation;
- request-neutrality and existing observer/writer suites remain green.

Ruff was not installed in the review environment, so the implementer's ruff receipt was not repeated.
The authoritative CI gate was run independently and is green.

## 3. Blocker A — real shutdown cleanup and cached identity

### A1. Normal shutdown/unload still does not reset the host runtime entry

`run_agent.py:183-188` only invokes the context-engine end hook, and
`run_agent.py:907-919` never calls `reset_session_context()`. Normal CLI shutdown
(`hermes_cli/cli_shutdown.py:102-124`) and gateway cleanup (`gateway/run_shutdown.py:1258-1281`) use
that path.

A no-model probe with an end hook raising `late flush failed` left both the agent cache and provider
present; the next `ensure()` returned generation 1. An explicit reset made the next generation 2.

The interrupted CLI path also resets before invoking `on_session_end`
(`hermes_cli/cli_shutdown.py:201-214`), not in a `finally` after end/flush processing.

`reset_session_context()` itself is correctly guarded, and `/new` plus compression seams are wired,
but the real normal shutdown/unload boundary required by card §§2.1 and 3 is not.

### A2. Cached context identity is not verified before forwarding

`agent/conversation_loop.py:1393-1397` compares only the separate cache-key attribute, then returns the
cached dictionary without checking its embedded `session_id`/`profile_id`.

```text
cache_key=("default", "s1")
cached session_id="other-session", profile_id="other-profile"
foreign_cache_forwarded=True
```

This violates the host verification rule in card §2.1. Validate the cached canonical context and its
identity before reuse; mismatch must invalidate and rebuild or forward no context.

## 4. Blocker B — validated instances and grammars bypass the contract

### B1. `SessionContext` instances bypass all validation

`packages/hermes/live/session_context.py:252-253` returns `as_dict()` immediately for a
`SessionContext` instance. The public dataclass constructor does not validate.

```text
SessionContext(generation=True) parse accepted=True
register_session_context(...)="registered"
stored generation=True
```

A trusted-type fast path must not bypass NFC, field types, bounds, lease consistency, digest grammar,
or surrogate checks. Revalidate through the canonical mapping path or make construction itself
validating and infallible.

### B2. `$`-anchored grammars accept a trailing LF

`session_context.py:111-115` uses `$` with `.match()`. Python `$` matches before a final newline, so
trailing-LF values pass fields that have no later parser:

```text
host_build="git:<40 hex>\n" accepted=True
contract_version="1.0.0\n" accepted=True
probe request digest="sha256:<64 hex>\n" accepted=True
```

Use `fullmatch()` or `\Z` for every exact grammar, including context/config/run-id digests. Timestamp
validation happens to reject the newline later through `strptime`, but the shared regex remain wrong.

## 5. Blocker C — probe parser repairs input; exact receipt is not reproducible

### C1. Unsorted checks are silently repaired

`session_context.py:439-454` sorts checks, and `parse_capability_probe()` calls it at `:527-541`.
The parser verifies `probe_id` over the original unsorted array, then returns sorted checks while
retaining that ID.

```text
unsorted_checks_accepted=True
returned_id_recomputes=False
```

The card requires exact lexicographic order and the module promises never to repair. Builders may
canonicalize builder input; parsers must reject a noncanonical emitted artifact.

### C2. Trailing-LF probe fields pass

The same `$` issue lets a probe with newline-suffixed request digests and a recomputed `probe_id` pass
`parse_capability_probe()` (`:512-526`). This is part of the exact-grammar fix in B2.

### C3. The committed `probe_id` cannot be reproduced from committed inputs

From clean H2, the capability hash reproduces exactly:

```text
capability_hash=sha256:578445a35fddc7ce351623586ef350450eb2d8777f86c9f9f6521078b092f938
probe_id_self_consistent=True
request_digests_equal=True
trusted_parse=True
```

However, the host test's fixed synthetic request hashes to
`sha256:c336ac16b7b7c01f371f303d774be334902e321a2ae7be64761a8982dd42ddf9`, while the committed
receipt carries `sha256:31af9b29a5bd25973e0278b6937aedb498bd3dcb4b9508b71d26c1da057743d0`.
No generator or exact synthetic request bytes are committed. Therefore the committed
`probe_id=sha256:de5af3d7…68df6` cannot be independently regenerated from the repository, as card
§8.15 requires.

Commit a content-free probe generator and its fixed synthetic request vector, or regenerate the
receipt from the already-documented host test vector. Raw session/request content remains forbidden.

## 6. Blocker D — holder acquisition escapes the typed error

`persistence/sqlite/housekeeping/session_generation.py:47` acquires `holder()` before the typed-error
mapping at `:68-74`.

```text
current   -> SessionGenerationStorageError
increment -> OperationalError (not SessionGenerationStorageError)
```

Move holder acquisition inside the mapped boundary. Preserve `SessionGenerationCorruptError` and
`SessionGenerationConflictError`, and keep the no-mint/no-reset behavior.

## 7. Blocker E — context-bearing callbacks can cross profiles

The registry is correctly partitioned, but `_observer_for()` resolves only raw `session_id`
(`packages/hermes/live/context_engine.py:1140-1153`). Context-bearing emission uses that observer
without checking `_SESSION_INDEX` ambiguity (`:720-722`, live path `:780-781,887-938,1016-1033`).

With profile-a and profile-b registered under the same raw session id, an emission naming profile-b
was delivered to the callback registered under that raw id for profile-a:

```text
ambiguous_index_size=2
cross_profile_delivery=["profile-b"]
```

Legacy no-context routing may remain unchanged. Context-bearing delivery must bind to `session_key`
or fail closed when the raw id is ambiguous; it must never select a callback by raw id alone.

## 8. Blocker F — timeout conversion and B.5 validation remain incomplete

### F1. Fractional milliseconds are rounded, not rejected

`agent/conversation_loop.py:1425-1428` calls `to_integral_value()` and converts without checking that
the exact decimal result is integral.

| configured seconds | exact ms | context built | advertised ms | advertised dispatch | actual dispatch |
|---:|---:|---|---:|---|---|
| 0.0005 | 0.5000 | yes | 0 | inline | bounded_worker |
| 1.2345 | 1234.5000 | yes | 1234 | bounded_worker | bounded_worker |

B.5 requires rejection unless `Decimal(str(seconds)) * 1000` is integral. Derive dispatch only from
the validated millisecond value.

### F2. Malformed B.5 values are accepted or silently repaired

`agent/context_engine.py:442-443` checks `plugin_version` only as nonempty, not semver;
`:456-457` checks `trace_dir_id` only with `startswith("sha256:")`. `_digest_string_list()` at
`:383-392` silently drops invalid fallback entries and accepts a bare string.

A probe with invalid semver, invalid trace digest, and malformed fallback ids produced host values
and a hash while the strict plugin parser rejected the same values. Invalid fallback input included
non-string entries, URL/path syntax, an empty id, and a model id with multiple slashes; the host
hashed only surviving providers and retained the invalid model.

Reject the entire value set unless every B.5 value and every fallback public id is valid. Do not filter
malformed entries into a different configuration.

## 9. Required fix order

Routed as `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX2-PROMPT.md`:

1. finish host lifecycle cleanup at normal/interrupted shutdown and unload; verify cached identity;
2. revalidate `SessionContext` instances and use exact full-string grammars;
3. reject noncanonical probes and commit a reproducible synthetic probe generator/receipt;
4. map holder-acquisition failures in `increment()`;
5. bind context-bearing observer delivery to the profile/session key or fail closed;
6. enforce integral decimal milliseconds and complete B.5 validation without silent fallback drops;
7. add every reproduced edge as a regression and rerun plugin/host/legacy suites, CI, rehearsal,
   kit, hygiene, diff, compile, CJK, secret, and home-path sweeps against new clean H3 / plugin pins.

No sync, restart, or new live batch until independent re-acceptance.

## 10. Non-blocking hardening

- `load_json_strict()` accepts a lone surrogate string; schema parsers reject it later. Rejecting it at
  the raw JSON boundary would be clearer.
- NFD profile-qualified lookup/clear misses an NFC-registered entry. Normalize all public id arguments.
- Document or reconsider unqualified `clear_session_context(sid)`, which removes every profile entry
  for that raw id.

## 11. Claim ceiling and applied scope

No causal, safety, cost-saving, paging-quality, model-quality, broad determinism, availability, or
redaction claim. Fixed-input probe identity is the only determinism statement here.
`never_observed` remains right-censored. Candidate pins remain offline-only.

This review adds one report, one fix2 work order, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta. No production or test code
changed in the review lane. No push.
