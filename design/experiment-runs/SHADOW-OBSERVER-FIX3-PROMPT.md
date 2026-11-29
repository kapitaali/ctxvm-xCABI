MASTER PROMPT — Hermes plugin/host lanes: close observer fix2 review blockers

Authority: `reports/RR-SHADOW-OBSERVER-FIX2-REVIEW-20261129.md`. No live model call, installed-copy sync,
gateway restart, profile/config change, publish, or push.

1. **Real delivery identity:** pass the resolved `session_id` to `_deliver()` at both real ctxvm plan and
   eviction sites. Add an integrated test using the default timeout-30 host dispatcher, real plugin
   registration/callbacks, and a real paged selection; strict callbacks must receive the forwarded id.
2. **Content-free failures:** validate every payload-derived scalar before `int()`/`bool()` conversion.
   Make `_swallow()` bounded, single-line, and content-free; never render raw exception text. Add final-log
   canaries for budget/resident/floor/dropped counts, page tokens, booleans, policy strings, newlines, and
   path-like text.
3. **Observer lifetime:** remove the unused `_observer_ref` routing remnant or clear it correctly on
   session end/unload. Run observer cleanup in `finally` so flush failure cannot skip it. Add tests proving
   callbacks/tracers are released and cleanup runs when flush raises.
4. Nice-to-haves: reject positional-only `session_id` in host signature detection; make the host integration
   fixture portable; add an internal-`TypeError` regression.
5. Rerun focused/full Hermes suites, host boundary and relevant host suites, full CI, committed rehearsal,
   kit, hygiene, diff, compile, CJK, secret, and home-path sweeps. Hand back exact counts and probe receipts.

0.13.39 remains unaccepted for sync or a new live batch until independent re-review passes.
