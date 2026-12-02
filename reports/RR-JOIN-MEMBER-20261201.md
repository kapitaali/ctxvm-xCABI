# RR-JOIN-MEMBER-20261201 — join result private bundle member

## Change

`tools/collect-shadow.py` now adds `join/result.json` bytes as the private bundle member
`legacy/join-result.json` when the join result exists. The raw `join.stdout.txt` and
`join.stderr.txt` remain legacy attempt artifacts and are never bundle members. When
`join/result.json` is absent, the member is omitted; no placeholder is written. The legacy receipt's
`join` rc/stdout/stderr block is unchanged, and verifier/admission outputs remain authoritative.

No schema, contract, lease, recovery, host, or B.5 change.

## Test

Added `test_join_result_is_offered_as_private_member_without_raw_logs` in
`tools/test_collect_shadow.py`: with a join result, every attempt receives
`legacy/join-result.json` with the exact bytes; without one, the member is absent; raw stdout/stderr
names never appear in the members mapping (present/absence are subtests).

## Verification

- `python3 -m pytest tools/test_collect_shadow.py -q` → 64 passed, 109 subtests.
- `CTXVM_RUST_BIN_DIR=…/rust/target/release python3 -m pytest packages/hermes -q` → 450 passed,
  15 subtests.
- `git diff --check` clean.
- Committed-tree `python3 tools/ci-rehearsal.py` and `bash tools/run-ci.sh`: see final line below.

No live model call, sync, restart, profile/config change, corpus growth, publication, or push.
