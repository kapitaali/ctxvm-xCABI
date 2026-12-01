# RR-COLLECTOR-LIFECYCLE-DECISIONS-20261201 — §7 owner decisions

Recorded in `design/experiment-runs/CTXVM-COLLECTOR-ATTEMPT-LIFECYCLE-CARD-20261130.md` §7a.

| item | decision |
|---|---|
| §7.1 collector seam | **Seam adopted**: thin CLI + `packages/hermes/live/collector_lifecycle.py`; no in-place refactor. Already implemented and accepted. |
| §7.2 `selection.jsonl` | **Compatibility mirror kept**, never authority. No deprecation timeline in this card; removal needs separate routing after readers migrate. |
| §7.3 join/reporting | **Embed `join/result.json` as private bundle member `legacy/join-result.json`**; raw stdout/stderr stay legacy-only; verifier/admission outputs authoritative. |
| §7.4 owner proof | **CLI flag**, consumed only by recovery/quiescence paths; malformed fails closed. |

Follow-up implementation card routed to the Hermes lane:
`design/experiment-runs/CTXVM-COLLECTOR-JOIN-MEMBER-FOLLOWUP-20261201.md`.

No code, live call, sync, restart, corpus growth, publication, or push in this decision step.
