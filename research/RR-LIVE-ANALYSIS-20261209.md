# RR-LIVE-ANALYSIS-20261209 — aggregate analysis of live traces (`~/.local/state/ctxvm/traces`)

Date: 2026-12-09. Lane: research. DRAFT, uncommitted.
**Privacy:** this report contains aggregates and counts only. No trace content, no page text,
no matched secret values. Law 9: live traces never leave the machine unredacted. Scan verdict
below is CANNOT-SHIP, so nothing here is shareable beyond counts.

## Scope and method
- Dir: `/home/theb/.local/state/ctxvm/traces` — 200 `*.jsonl` traces, 27 MB, 277
  `*.coverage.json` sidecars, `.meta.json`/`.live.json` per session.
- All commands run locally; no model calls, no network, no spend. Rust CLIs used prebuilt at
  `rust/target/debug/{replay,profile,diff,stream}` (ctxvm @ current HEAD).
- Repro: every number below has its command in §7.

## Results

### 1. Replay determinism (page-table derivation only)
`replay <trace> --output …` over all 200 traces: **exit 0 for 200/200 — zero divergences**.
Scope per law 8: this proves byte-identical page-table *derivation*, never model output.

### 2. Event volume (raw `type` histogram, 6,859 events, 0 unparseable)
`page.declare` 3,217 · `page.fault` 1,853 · `page.render` 1,049 · `turn.render` 268 ·
`call.meta` 268 · `session.open` 200 · `page.evict` 4 · (`page.pin/unpin` 0).

### 3. Profile aggregates (`profile` over 200 traces)
- pages 3,186 · declaredTokens 4,210,540 · turnsWithRows 268 · evictions 4 ·
  residentAtEnd 3,186 · stubbedAtEnd 0 · faultlessPages 1,338 (faultlessTokens 2,647,403)
- fault-bearing traces: **73 of 200**; top: `session-a47fde9a…` 279 faults/8 turns,
  `session-bb8f30b7…` 163/1, `session-ae4563af…` 130/1, second `session-a47fde9a…` 107/9,
  `24896e13-041…` 82/1, `session-d69e2919…` 77/7.

### 4. Faults by source — stratified, never pooled (raw events)
`identifier_scan` 1,837 · `tool_recall` 15 · `explicit_api` 0 · `semantic` 0.
Coverage sidecars sum to 2,403 faults (`identifier_scan` 2,381 / `tool_recall` 22) — the
raw-event vs coverage counts **disagree** (1,853 vs 2,403); recorded as-is, not smoothed.
The earlier review claim "247 faults across 4 files" does **not** reproduce from this dir
(max single file 279). Both discrepancies are written down per the failure protocol.

### 5. Tool-effect classes (W15)
Declares by class (coverage): READ_ONLY 891, MUTATING 505. Fail-safe direction consistent
with the W15 law (unregistered → MUTATING); no READ_ONLY stamp on unregistered names is
checkable downstream via `tools/coverage_check.py`.

### 6. Token / prefix aggregates (W13-relevant, token fields only)
- `turn.render` (267): residentTokens Σ 8,556,726 · evictedTokens Σ 16,534 · headroom Σ 44,923,746
- `call.meta` (267): providerUsage sums — inputTokens 4,043,776 · outputTokens 219,844 ·
  cachedInputTokens 50,031,408 (cached > input: prefix-heavy traffic, consistent with the
  W13 "billed every turn" motivation; provider-reported, marked as such).

### 7. Environment stream (W14)
`stream --json` over the dir: 200 sessions grouped into **40 `env-*` groups + 1 `(unknown)`**
(~5 sessions per env) — the stream join works on live data; cross-session `diff` within an
env group is the next step for repeated-setup measurement.

### 8. Coverage validation
`tools/coverage_check.py TRACE.jsonl MANIFEST.coverage.json` over all pairs:
**148 pass, 0 fail, 129 sidecars without a matching trace** (orphan/suffixed replays).

### 9. Tier-1 monitor features (W18 harness, unlabeled live data)
`monitor_replay.py` is corpus-bound (`corpus/m*/*.jsonl`, scenario labels from drop READMEs) —
it scored the 17 frozen corpus traces, not the live dir; live traces have no adjudicated
labels, which per W18 is the gap, so no detector verdicts are claimed here. The feature
computations over the live traces (`read_events`, `thrash_index`, `waste`): 141/200 traces
scored, 59 errored (feature undefined on sparse traces — abstain, per the harness rule);
fault_density mean 8.00 / median 0.111 / max 163.0 (top: `session-bb8f30b7…` 163,
`session-ae4563af…` 130, `24896e13-041…` 82); waste mean 0.806 / median 1.000 / min −0.168 /
max 1.000 — waste here is the identifier-touched share **upper bound**, not "context never read".

### 10. Secret/redaction scan (counts only)
`tools/dq-secret-scan.py` over the 200 traces (17-pattern w8-dq-v1 list): **4,201 matches —
path.abs_home 4,192, ipv 5, hostname.internal 4; zero key/token-pattern matches; verdict
CANNOT-SHIP.** Confirms law 9/§4: redaction pipeline (`redaction-block.py`) is blocking for
any sharing; this report carries counts only.

## Limitations
- Counts differ by counting surface (raw events 1,853 faults vs coverage 2,403) — recorded,
  not reconciled here. 129 orphan sidecars are unexplained (likely suffixed replays).
- 59/200 traces lack the features the monitors need → abstain, not zero.
- Monitor verdicts: none for live data (no labels); corpus-bound tool confirmed.
- `waste`/`fault_density` are descriptive features, not detectors; no safety claim.
- Determinism claim is scoped to page-table derivation (200/200 divergence-free replay).

## Claim ceiling
No cost or cost-saving claim (none measured; law 7). No model-output determinism. No safety,
availability, or redaction claim — the scan says CANNOT-SHIP. Aggregates only; raw content
never read into any report.

## Repro commands
```sh
T=/home/theb/.local/state/ctxvm/traces; R=~/Documents/ctxvm/rust/target/debug
for f in $T/*.jsonl; do $R/replay "$f" --output /dev/null; echo "$? $(basename $f)"; done | awk '{print $1}' | sort | uniq -c   # 200 0
for f in $T/*.jsonl; do $R/profile "$f" --output /tmp/p.json; done                                  # aggregate summary fields
$R/stream $T --json                                                                                  # env groups
for m in $T/*.coverage.json; do t="${m%.coverage.json}"; [ -f "$t" ] && python3 ~/Documents/ctxvm/tools/coverage_check.py "$t" "$m"; done | …  # 148 pass
python3 ~/Documents/ctxvm/tools/dq-secret-scan.py $T/*.jsonl | grep -c '^ *match'                   # 4201
```
