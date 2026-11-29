# RR-PAGE-KEY-20261129 — PageKey mint and exact carriage landed

Implementation lane. Date: 2026-11-29. Authority:
`design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md`-lineage owner routing for the next Step 1
card: `design/experiment-runs/CTXVM-PAGE-KEY-CARD-20261129.md`. Prior gate:
`reports/RR-SESSION-CONTEXT-FIX5-ACCEPTED-20261129.md` (host H6, plugin 0.13.47 accepted).

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push. Installed plugin remains **0.13.37**. Plugin source is bumped to **0.13.48** so
the effective-config hash distinguishes this behavior; the accepted host **H6 `58a57008…`** is unchanged.

## 1. What landed

- `packages/hermes/live/page_key.py` (new): exact `ctxvm-page-key/v1` with `schema`, `logical_ref`, and
  `content_hash`; B.1 canonical bytes/digest; wire `sha256:<8 lowercase hex>`; opaque UTF-8 ref up to
  64 KiB with no NUL; exact equality; historical `page_id = sha256:sha256(logical_ref + "|" + content_hash)`;
  collision detection; and an offline adapter from exact `page.declare` fields.
- `packages/hermes/src/plugin.py`: `Tracer.page()` mints a PageKey at successful declaration from the
  exact ref and wire hash, records it by normalized `tool_call_id`, and returns a detached copy via
  `page_keys()`. Failed declarations mint nothing. `on_post_tool_call` passes the host's
  `tool_call_id` into the declaration.
- `packages/hermes/live/__init__.py`: after each successful post-tool declaration, the adapter supplies
  the call-id → PageKey map to the engine's session-generation-scoped registry using the validated
  registered SessionContext. This is the adapter-side host seam; no Hermes host commit was changed.
- `packages/hermes/live/context_engine.py`: `select_context` and `_emit_shadow_plan` accept optional
  explicit `page_keys`; otherwise they use the registry keyed by the registered session's
  `session_key` and generation. `_PageUnit` carries the exact PageKey by call id. Plan and eviction
  observer payloads carry `pageKey` in memory; wire trace bytes are unchanged. Malformed, colliding,
  stale-generation, and ambiguous-map entries fail closed without changing the request.
- `packages/hermes/live/session_context.py`: scope comment updated to point at `page_key.py`.
- Plugin version is consistently `0.13.48` in `plugin.yaml`, `live/__init__.py`, and context engine.

## 2. Verification

With `CTXVM_*` cleared unless noted:

| check | result |
|---|---|
| `pytest packages/hermes/test/test_page_key.py -q` | 11 passed |
| `pytest packages/hermes/test/test_session_context.py -q` | 61 passed |
| `pytest packages/hermes/test/test_context_engine.py packages/hermes/test/test_shadow_mode.py -q` | 110 passed |
| full `pytest packages/hermes -q` with built Rust binaries | 358 passed, 15 subtests |
| `bash tools/run-ci.sh` | ALL GATES GREEN |
| `git diff --check`, compile, AST-duplicate, CJK, secret, home-path sweeps | clean |

`run-ci.sh` also proved canonical byte identity, schema validators, corpus checksums, export
round-trip, and hub byte identity. Ruff was not available in the implementation environment; the CI
gate was run independently.

## 3. Contract evidence

- Exact field set, canonical bytes, contract digest, and 8-hex lowercase wire hash are pinned.
- Same ref with v1/v2 hashes remains two distinct pages; the derived `page_id` vector is pinned.
- Derived-id collisions drop both keys from named evidence rather than merging them.
- Successful declarations mint call-id keys; error declarations mint none; same-ref v1/v2 keeps
  distinct call-id keys; `page_keys()` returns a detached copy.
- Registered keys are generation-scoped: generation 2 cannot read generation 1's map.
- A forced page_id collision is dropped by the engine validator.
- An exact declared key reaches the plan observer through the registered session generation.
- Historical adapter accepts exact wire fields and rejects missing identity. No token/stem/history
  reconstruction exists.

## 4. Deviations and limitations

- The card says the engine receives the map "supplied by the host." This implementation uses the
  plugin's host-facing adapter (`live/__init__.py`) to supply it into a session-keyed engine registry,
  because the Hermes host does not own tracer PageKeys and its `select_context` call site has no such
  argument. This preserves no process-global current-session state and keeps the host pin unchanged,
  but it is a deviation from a literal host-argument reading and should be reviewed.
- PageKey carries no session/generation field by contract. Foreignness is enforced by the host-supplied
  per-session map and the validated registered SessionContext, not by an embedded session id.
- The per-agent tracer call-id map is in-memory only; no canonical record, receipt, bundle, verifier,
  or lease authority was added.
- PageKey is carried into observer payloads but not yet persisted; the canonical-store/writer card will
  define the durable boundary and must not emit raw `logical_ref`.

## 5. Claim ceiling and next gate

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` stays right-censored. Independent acceptance is the next gate. No sync,
restart, live batch, corpus growth, or push.

This lane adds one card, one report, one four-pipe `reports/LOG02.md` row, one
`reports/RR-DAY-20261129.md` section, and a separate PROJECT-STATE delta.
