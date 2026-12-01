# MASTER PROMPT — Hermes lane: embed the join result as a private bundle member

Status: **ROUTED — implementation authorized by owner decision 7.3 (2026-12-01).**
Lane: **Hermes / live / tools tests**. No Rust, sealed spec, frozen corpus, host, `research/**`,
installed-copy, gateway, live model call, sync, restart, profile/config change, corpus growth,
publication, or push.

## Authority

- Card `design/experiment-runs/CTXVM-COLLECTOR-ATTEMPT-LIFECYCLE-CARD-20261130.md` §7a decision 3.
- Accepted AttemptBundle/verifier plane; `FREEZE_MEMBERS` already permits extra private members.

## Scope

1. In `tools/collect-shadow.py`, when an attempt directory contains `join/result.json`, include its
   bytes as the private bundle member `legacy/join-result.json`.
2. Do not embed raw `join.stdout.txt` / `join.stderr.txt`; they remain legacy attempt artifacts.
   The `join` receipt (rc/stdout/stderr) in the legacy receipt stays unchanged.
3. Missing join result is allowed: omission is explicit, not fabricated; no empty placeholder member.
4. The verifier/admission outputs remain authoritative; the join member is reporting continuity only.
5. Bound the member to the existing join result file, private visibility through the existing
   manifest entry; no schema/contract change.
6. Add a collector test proving the member is present when `join/result.json` exists, absent when it
   does not, and that raw stdout/stderr never appear as members.

## Acceptance

- `python3 -m pytest tools/test_collect_shadow.py -q`
- `python3 -m pytest packages/hermes -q`
- `git diff --check` clean
- committed-tree `python3 tools/ci-rehearsal.py` green before review

## Boundaries

No recovery semantics, B.5, lease, intent, host, spec, corpus, Rust, research, installed-copy, live
call, sync, restart, or push changes.
