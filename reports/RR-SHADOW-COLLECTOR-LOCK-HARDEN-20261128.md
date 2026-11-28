# RR-SHADOW-COLLECTOR-LOCK-HARDEN-20261128 — shadow-keyed preflight lock

Hermes/tools lane. Date: 2026-11-28.
Authority: review findings on `RR-SHADOW-COLLECTOR-LOCK-20261128` and the concurrency ruling.
No live model call, session creation, profile/gateway/config change, restart, pin activation, publish, or push.

## 1. What changed

The initial lock used the trace directory and was acquired after preflight. Review found two bypass or
race concerns. This follow-up closes them:

- the lock now keys directly on the validated `--shadow` file, not `--trace-dir`;
- `run()` opens the shadow file read-only and takes the exclusive non-blocking `flock` before preflight;
- the lock is held through preflight, all attempts, and aggregate write;
- `_run_locked()` checks an in-process lock-owner fd and fails closed if called directly;
- release remains unconditional in `finally`;
- `--preflight-only` remains read-only and does not acquire the run lock.

No extra lock file is created. The advisory lock coordinates collectors using the same shadow file;
it does not block unrelated Hermes sessions or non-collector writers.

## 2. Verification

```text
$ python3 -m pytest tools/test_collect_shadow.py -q
61 passed, 107 subtests passed

$ python3 research/shadow-analysis/test_join.py -q
Ran 6 tests
OK

$ python3 -m pytest packages/hermes/test/test_shadow_mode.py -q
17 passed
```

New no-model coverage proves:

- an externally held shadow-file lock blocks both preflight and session execution;
- preflight observes that the collector already owns the lock;
- successful execution releases the shadow-file lock and creates no trace-directory lock file;
- direct `_run_locked()` invocation fails closed before any session call.

Full CI, kit, hygiene, compile, diff, AST-duplicate, CJK, and production secret/home-path sweeps pass.

## 3. Limitations and next actions

- The lock is an operational guard for collectors sharing the shadow file. It does not replace the
  owner-gated per-session observer fix, which requires a host-side `session_id` discriminator.
- No new live batch is authorized or started.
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
