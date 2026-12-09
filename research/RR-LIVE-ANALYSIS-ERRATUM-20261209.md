# RR-LIVE-ANALYSIS-ERRATUM-20261209 — erratum to RR-LIVE-ANALYSIS-20261209 (committed `7c7fdfb`)

Date: 2026-12-09. Lane: research. DRAFT, uncommitted. Corrects the committed report in place
by erratum, not rewrite (append-only law). Privacy unchanged: aggregates and hashes only; the
secret-scan verdict remains CANNOT-SHIP, so no trace content appears here.

## Provenance of this erratum (inputs pinned)
- Input: `/home/theb/.local/state/ctxvm/traces/*.jsonl` — **200 files, 27 MB, 168 unique
  SHA256 digests** (32 duplicate-content files; "200 files" ≠ 200 independent sessions).
  Filename+size+sha256 manifest: regenerated with
  `cd /home/theb/.local/state/ctxvm/traces && sha256sum *.jsonl` (200 lines; unique digests
  `awk '{print $1}' | sort -u | wc -l` → 168).
- Repo HEAD at measurement: `7c7fdfb0b874f05d16025dfa32855af58158bfe6` (the report commit itself).
- Rust binaries (sha256, first 16): replay `6718693a46420876`, profile `462a1de0f7c2be83`,
  diff `20dd761fa665ae77`, stream `cf8b83699494c396`.
- The original report's counts describe a **different input snapshot**: deltas factor exactly
  as one 135-event trace (66 declares + 66 renders + 1 turn.render + 1 call.meta + 1 fault).
  No trace mtime/ctime newer than the report → no live-mutation claim; conclusion is an
  **unreconciled input-version mismatch**, now pinned by the manifest above.

## Corrected results (current snapshot, 2026-12-09)

### 1. Replay
200/200 traces exit 0, **0 divergences** (page-table derivation only — law 8 scope), **plus
1,848 `faultOfResidentPage` telemetry violations across 72 traces** (all one class; violations
are telemetry, not replay failures — they were missing from the original report and belong in
the results; "200/200 clean" without them is easy to misread).

### 2. Event volume (current snapshot)
6,724 events, 0 unparseable: `page.declare` 3,151 · `page.fault` 1,852 · `page.render` 983 ·
`turn.render` 267 · `call.meta` 267 · `session.open` 200 · `page.evict` 4.
(Original report's arithmetic slip: its raw fault total said 1,853 while its own source
entries summed to 1,852; current snapshot measures 1,852 = 1,837 + 15 exactly.)

### 3. Profile aggregates (current snapshot)
pages 3,120 · declaredTokens 4,164,921 · faults 1,852 · evictions 4 · residentAtEnd 3,120 ·
stubbedAtEnd 0 · faultlessPages 1,273 (faultlessTokens 2,605,669) · turnsWithRows 267 ·
fault-bearing traces **72** of 200.

### 4. Faults by source (raw events; stratified, never pooled)
`identifier_scan` 1,837 · `tool_recall` 15 · `explicit_api` 0 · `semantic` 0 (sum 1,852).
Hard-fault evidence: 15 tool_recall + 0 explicit_api — below the hard-fault gate's n ≥ 30;
**this is not a hard-fault-recall measurement**.

### 5. Sidecar reconciliation — the 550-fault "discrepancy" is mechanical, now reconciled
- 277 sidecars = **200 digest-matched** (every current trace has a sidecar whose
  `traceDigest` equals the trace's sha256) + **77 stale** sidecars with no current-trace digest.
- Filename-matched pairs (148): raw faults = coverage faults in every pair — **1,850 = 1,850**,
  identical per-source counts, 0 disagreements.
- Digest-matched current set: raw 1,852 = coverage 1,852 exactly.
- Stale sidecars carry exactly **550 faults**; coverage grand total 2,402 = 1,852 + 550.
- The 129 filename-orphaned sidecars split into **52 renamed/current** (recoverable by digest)
  and **77 stale**. This replaces the original "recorded as-is, not reconciled".

### 6. Coverage validation
`tools/coverage_check.py TRACE MANIFEST` over filename pairs: **148 pass, 0 fail, 129
filename-orphans** (split as above).

### 7. Token / prefix aggregates (denominators stated)
- `turn.render` (267 rows): residentTokens Σ 8,556,726 · evictedTokens Σ 16,534 · headroom Σ 44,923,746.
- `call.meta` (267 rows): **197 carry `providerUsage`, 70 do not** — sums over the 197 only:
  inputTokens 4,043,776 · outputTokens 219,844 · cachedInputTokens 50,031,408. Not a cost or
  cache-quality conclusion.

### 8. Environment stream (W14)
`stream --json`: **43 non-null env groups + 1 empty unknown group of 153 sessions**
(distribution: 41 singletons, 2 groups of 3, 1 unknown group of 153 = 200). The original
"~5 sessions per env" hid this skew.

### 9. Monitor features (unlabeled live data — no verdicts, per W18)
141/200 traces have both features defined (the 59 others are **abstentions — features
undefined — not read errors; 0 read errors**). On the 141: fault_density mean 8.0031 /
median 0.1111 / max 163.0; waste mean 0.8060 / median 0.9996 / min −0.1679 / max 1.0.
Waste remains the identifier-touched share upper bound. `monitor_replay.py` itself is
corpus-bound (17 frozen corpus traces with scenario labels); live traces have no adjudicated
labels — the labels are the gap.

### 10. Secret scan (counts only)
`dq-secret-scan.py` over the 200 traces (w8-dq-v1, 17 patterns): **4,201 matches —
path.abs_home 4,192, ipv4.any 5, hostname.internal 4; zero key/token-pattern matches; verdict
CANNOT-SHIP.** Redaction (`redaction-block.py`) remains blocking for any sharing.

## What stands from the original report
Privacy posture, CANNOT-SHIP result, replay 200/200 zero-divergence (scoped correctly),
coverage 148/0, token sums (reproduced exactly), claim ceiling (no cost-saving claim, no
model-output determinism, no safety claim).

## Repro
All commands in §Provenance and the original report §7; the manifest command above pins the
input set; binary hashes and HEAD pinned above.
