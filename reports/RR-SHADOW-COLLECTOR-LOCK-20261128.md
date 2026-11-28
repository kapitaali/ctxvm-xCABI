# RR-SHADOW-COLLECTOR-LOCK-20261128 — single-run collector lock

Hermes/tools lane. Date: 2026-11-28.
Authority: `RR-SHADOW-BATCH-CONCURRENCY-REVIEW-20261128` requires a single-run lock before any new batch.
No live model call, session creation, profile/gateway/config change, restart, pin activation, publish, or push.

## 1. What was done

`Collector.run()` now acquires a non-blocking exclusive `flock` after preflight and before the first
attempt:

- lock path: `<validated trace dir>/.shadow-collector.lock`;
- lock file mode: `0600`;
- lock scope: the entire attempt loop and aggregate write;
- release: unconditional `LOCK_UN` and close in `finally`;
- contention: fail closed with `PreflightError` before any session runner call;
- `--preflight-only` remains read-only and does not acquire the run lock.

The lock coordinates collectors sharing the validated gateway trace directory. It does not prevent
unrelated Hermes sessions or non-collector writes.

## 2. Verification

```text
$ python3 -m pytest tools/test_collect_shadow.py -q
60 passed, 107 subtests passed

$ python3 research/shadow-analysis/test_join.py -q
Ran 6 tests
OK

$ python3 -m pytest packages/hermes/test/test_shadow_mode.py -q
17 passed
```

New no-model coverage proves:

- an externally held lock blocks `run()` before the session runner is called;
- a successful run creates a 0600 lock file and releases it;
- existing snapshot, receipt, route, quota, and denominator tests remain green.

Real read-only preflight with the ratified manifest returned rc=0 on plugin 0.13.37 with fallback
disabled, 57 baseline sessions, and the frozen model/provider. No model turn or session creation occurred.

Full CI and committed rehearsal are green:

```text
[ctxvm-ci] ALL GATES GREEN
rehearsal OK — 4 job(s), every run step green in a pristine clone
```

Kit, hygiene, compile, diff, AST-duplicate, CJK, and production secret/home-path sweeps pass.

## 3. Limitations and next actions

- The lock is implemented but no new live batch is authorized or started.
- The shadow-record ref-resolution defect documented in `packages/hermes/BUG_REPORT.md` remains a
  separate owner-gated fix decision; this card does not weaken schema or collector gates.
- The prior ratified result remains admissible under its concurrency addendum.
- A future batch still needs an owner ruling, frozen inputs, and fresh preflight.

## 4. Repro commands

```bash
for v in $(env | grep '^CTXVM' | cut -d= -f1); do unset "$v"; done
python3 -m pytest tools/test_collect_shadow.py -q
python3 research/shadow-analysis/test_join.py -q
python3 -m pytest packages/hermes/test/test_shadow_mode.py -q
python3 -m py_compile tools/collect-shadow.py tools/test_collect_shadow.py
bash tools/run-ci.sh
python3 tools/ci-rehearsal.py
bash tools/check-handoff.sh
bash tools/git-hygiene.sh
git diff --check
```

## 5. Applied

This report, one four-pipe `reports/LOG02.md` row, one `reports/RR-DAY-20261128.md` section, and a separate
PROJECT-STATE delta. No push.
