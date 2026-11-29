MASTER PROMPT — Hermes plugin lane: implement `ctxvm-page-key/v1` carriage

Status: **OWNER-ROUTED IMPLEMENTATION CARD — implementation authorized; independent acceptance required.**
Date: 2026-11-29. Owner routing: user instruction following H6 / 0.13.47 Step 1 SessionContext acceptance.
Authority:

- `design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md` §2.2
- `design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md` §3
- `design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md` §§A.1, B.1, B.2
- `reports/RR-SESSION-CONTEXT-FIX5-ACCEPTED-20261129.md` for the accepted identity boundary

No live model call, installed-copy sync, gateway restart, profile/config change, corpus growth,
publication, or push. The accepted 0.13.41 observer routing, Step 1 SessionContext contracts, and
frozen wire schema must remain green.

## 0. Scope boundary

Write scope: `packages/hermes/live/page_key.py` (new), `packages/hermes/live/context_engine.py`,
`packages/hermes/live/__init__.py`, `packages/hermes/src/plugin.py`, and plugin tests. No Rust,
spec, corpus, host, `tools/`, `research/**`, or installed-copy changes.

Implement only PageKey minting, exact carriage, validation, and derived-id compatibility. Do **not**
implement the canonical record store, transactional writer, AttemptBundle, receipt/admission persistence,
verifier CLI, or lease authority. Those are later cards.

## 1. Contract

`ctxvm-page-key/v1` has exactly `schema` (const), `logical_ref`, and `content_hash`.

- `logical_ref`: non-empty UTF-8 string, at most 64 KiB, no NUL (addendum B.2); NFC normalization is
  not applied because the ref is opaque exact identity.
- `content_hash`: `sha256:<8 lowercase hex>` (wire PageId grammar).
- canonical bytes follow addendum B.1; `page_key_hash = digest(canonical_page_key)` is a contract digest.
- equality is exact on `(logical_ref, content_hash)`; same ref with two hashes is two distinct pages.
- `page_id = "sha256:" + sha256((logical_ref + "|" + content_hash).encode("utf-8")).hexdigest()` for
  historical sidecar compatibility. The canonical PageKey document remains authoritative.
- two distinct PageKeys deriving the same `page_id` are a `page_id_collision`; never merge them.

## 2. Minting and carriage

- The tracer mints the PageKey at successful `page.declare` from the exact logical ref and exact wire
  `content_hash`; declaration failure yields no PageKey.
- `Tracer.page()` returns the PageKey in its in-memory declaration record, keyed by the normalized
  `tool_call_id` when present.
- The Hermes host does not own tracer PageKeys and has no `page_keys` argument at its `select_context`
  call site. `live/__init__.py` therefore builds the validated `call_id → PageKey` map at the post-tool
  seam and registers it with the engine under the validated registered `session_key`/generation.
  `select_context()` and `_emit_shadow_plan()` accept explicit `page_keys` for direct callers and use the
  session-keyed registry otherwise. Missing/invalid maps leave the request unchanged and named PageKey
  evidence disabled; no process-global current-session state is introduced.
- Classification, plan payloads, observers, and a future writer carry the same immutable key object.
  No layer reconstructs it from display tokens, stems, latest-by-ref maps, or tracer history.
- Raw `logical_ref` stays in memory. Diagnostics must emit only digests/reason codes; the canonical store
  later stores only derived hashes.

## 3. Engine seam

- `select_context()` and `_emit_shadow_plan()` accept optional `page_keys` and validate each value against
  a registered SessionContext. A PageKey from another session/generation is foreign.
- The engine attaches the exact PageKey to classified units by `call_id`. If a tool result has no exact
  declared key, the unit remains unbound for PageKey evidence; legacy sidecar behavior may continue only
  without named evidence.
- Plan/observer payloads may carry the in-memory PageKey as `pageKey`; emitted xCABI wire bytes are
  unchanged and continue to use the 8-hex wire content hash.
- A PageKey is never used to infer missing identity or to authorize a write in this card.

## 4. Historical compatibility

- Provide a pure adapter that mints a PageKey from exact `page.declare` wire fields (`logicalRef`,
  `contentHash`) for offline replay.
- Historical artifacts lacking exact identity remain structurally replayable but PageKey-unbound.
- Reverse reconstruction from tokens, stems, or tracer history is forbidden.

## 5. Required no-model regressions

1. exact field set, canonical bytes/digests, NFC/UTF-8/NUL/boundary rejections;
2. 8-hex content-hash grammar and lowercase-only rule;
3. equality distinct for same ref/v1-v2 hashes; derived `page_id` vector; collision detection;
4. mint on successful declaration, no mint on failure, call-id map binding and no latest-by-ref effect;
5. forwarding through classification/plan/observer unchanged, including two threads with distinct keys;
6. malformed/foreign/stale page keys fail closed without changing the model request;
7. historical adapter from exact `page.declare` fields and exclusion of token-only artifacts;
8. existing SessionContext, observer-routing, writer, schema, and canonical byte suites remain green.

## 6. Verification

Run with `CTXVM_*` cleared:

```sh
python3 -m pytest packages/hermes/test/test_page_key.py -q
python3 -m pytest packages/hermes/test/test_session_context.py packages/hermes/test/test_context_engine.py packages/hermes/test/test_shadow_mode.py -q
python3 -m pytest packages/hermes -q
bash tools/run-ci.sh
python3 tools/ci-rehearsal.py --committed
bash tools/check-handoff.sh
bash tools/git-hygiene.sh
git diff --check
```

Record exact counts, clean pins, and deviations in `reports/RR-PAGE-KEY-20261129.md`.

## 7. Claim ceiling

No causal, safety, cost-saving, paging-quality, model-quality, determinism, availability, or redaction
claim. `never_observed` stays right-censored. No new live batch or corpus growth.
