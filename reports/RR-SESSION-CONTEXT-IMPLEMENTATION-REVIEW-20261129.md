# RR-SESSION-CONTEXT-IMPLEMENTATION-REVIEW-20261129 — Step 1 not accepted; six blocker areas remain

Review lane. Date: 2026-11-29. Subjects: ctxvm `809d21a` (production `39da583`/`809d21a`, plugin 0.13.42)
and Hermes host `1006cfb36088097042bb35d57e3b3b419b788f64`. No live model call, session creation,
profile/gateway/config change, installed-copy sync, restart, pin activation, publish, or push.

## 1. Verdict

**NOT ACCEPTED.** The implementation lands the main shape, but six blocker areas remain: host cache cleanup,
canonical JSON/timestamp validation, capability-probe integrity, generation storage-error mapping,
profile-partitioned/atomic runtime registration, and host capability/effective-config integration.

The accepted observer-routing behavior remains green. Installed copy remains 0.13.37.

## 2. What passed

- Plugin `test_session_context.py`: **38 passed**.
- Plugin focused shadow/engine suite: **110 passed**.
- Full Hermes suite: **317 passed, 7 skipped, 15 subtests** (324 total outcomes).
- Host `test_session_context.py`: **18 passed**.
- Host H boundary + select-context + session-context suites: **31 passed**.
- Legacy `fec00a87` boundary + select-context suites: **13 passed** from a clean detached worktree.
- Full clean-tree CI: **ALL GATES GREEN**; committed rehearsal: **4/4 green**.
- Plugin constant and manifest both report **0.13.42**.
- Package/flat import single-engine tests pass.
- Request neutrality and existing 0.13.41 observer/writer suites remain green.
- Diff, AST-duplicate, CJK, and production home-path/secret sweeps pass.

The older-host receipt gap is closed for review purposes by the clean legacy worktree run; a standalone
archive was not required to reproduce compatibility.

## 3. Blocker A — host cache cleanup is not wired to lifecycle

`session_context_for_agent()` returns `agent._ctxvm_session_context` before consulting the provider
(`agent/conversation_loop.py:1357-1359`). `SessionContextProvider.clear()`/`clear_all()` clear only provider
state (`agent/context_engine.py:500-511`), and no host lifecycle seam calls them or removes the agent cache.

No-model probe:

```text
first=1
cached_after_provider_clear=1
after_cache_clear=2
repository_increments=2
```

A same-process session end/unload or session-id transition can therefore keep forwarding generation 1.
Plugin-side cleanup does not repair the host cache. Invalidate both caches at the real lifecycle boundary in
`finally`, and key or verify the cached context against normalized `(profile_id, session_id)`.

## 4. Blocker B — canonical JSON and timestamp validation are incomplete

`canonical_json_bytes()` rejects floats and non-string keys only at the top level/immediate mapping values
(`packages/hermes/live/session_context.py:146-166`). Nested values bypass the B.1 integers-only and
string-key rules:

```text
canonical_json_bytes({"a":[1.5]})       -> accepted
canonical_json_bytes({"a":[{1:"x"}]})  -> accepted as {"a":[{"1":"x"}]}
```

Duplicate-key rejection is also not implemented for raw JSON input. `_TIMESTAMP_RE` checks shape only, so
`parse_host_capabilities()` accepts `2026-99-99T99:99:99.999Z` (`:112,297-299`).

Required: recursive type/key/float validation, duplicate-key rejection at the parse boundary, and real
RFC 3339 calendar/time validation.

## 5. Blocker C — capability-probe integrity is not verified

`parse_capability_probe()` (`packages/hermes/live/session_context.py:440-474`) checks `capability_hash`
grammar and probe self-consistency but never recomputes the hash from a trusted capability core. A forged
hash with a recomputed `probe_id` is accepted:

```text
forged_capability_hash_accepted=True
```

The routed card requires validation to recompute `capability_hash`. Supply the trusted capability object (or
an explicit verified capability-core artifact) to the validator and reject mismatches.

## 6. Blocker D — generation storage errors escape the typed contract

The SQLite adapter uses generic `translated()` (`persistence/sqlite/housekeeping/session_generation.py:32-36`).
A holder `sqlite3.OperationalError` emerges as `TransientStoreError`, not `SessionGenerationStorageError`:

```text
storage_error_type=TransientStoreError
is_contract_error=False
```

Map sqlite/OS failures to `SessionGenerationStorageError` without minting/resetting, and preserve corruption/
conflict errors. Add fault-injection tests for read and increment paths.

## 7. Blocker E — runtime registry is not profile-partitioned and CAS is not atomic

`_SESSION_CONTEXTS` is keyed by raw `session_id`
(`packages/hermes/live/context_engine.py:313-353`), not `digest({profile_id, session_id})`. Distinct profiles
with the same session id collide:

```text
register(profile-a)=registered
register(profile-b)=foreign_session_context
registry_keys=["same-session"]
```

The CAS also has no lock. A 500-iteration two-thread stress probe with forced switching produced both
threads returning `registered` for generations 1 and 2. Key by `session_key` and make registration/clear
atomic under a lock or equivalent synchronization.

## 8. Blocker F — host capabilities/effective config are not integrated

`resolve_host_capabilities()` exists but has no runtime call site outside tests. The provider never resolves
or retains the capability object. `build_effective_config_values()` hardcodes `hook_timeout_ms=30000`,
`hook_dispatch_mode="bounded_worker"`, and both fallback digests to `None`
(`agent/context_engine.py:383-430`), rather than reading the effective host configuration.

Required: resolve capabilities once at registration, read actual timeout/dispatch and fallback lists,
validate all B.5 values, retain the immutable capability result, and include it in the probe/config evidence.

## 9. Required fix order

Routed as `design/experiment-runs/CTXVM-SESSION-CONTEXT-FIX-PROMPT.md`:

1. wire host cache/provider cleanup and session identity checks;
2. make canonical JSON, duplicate-key, and timestamp validation total;
3. verify capability hashes against a trusted capability core;
4. map generation storage failures to the typed error;
5. partition and synchronize the plugin registry/CAS;
6. integrate host capability and effective-config resolution;
7. add all reproduced probes as regressions and rerun plugin/host/legacy suites, CI, rehearsal, and sweeps.

No sync, restart, or new live batch until independent re-acceptance.

## 10. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` remains right-censored. Candidate pins remain offline-only.

## 11. Applied

This review, one four-pipe `reports/LOG02.md` row, one `reports/RR-DAY-20261129.md` section, a focused fix
prompt, and a separate PROJECT-STATE delta. No production or test code changed in the review lane. No push.
