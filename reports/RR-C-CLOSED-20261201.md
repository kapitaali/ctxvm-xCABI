# RR-C-CLOSED-20261201 — installed plugin sync/restart closure

## Decision: C CLOSED

Owner authorization is explicit in-thread. The authorized target was
`027aed28468bac1b261b15afb8f8c35bbfd08948` / ctxvm-tracer `0.13.53` — **not** the later
`12c6344` deferral-record commit. The rollback copy lives outside `~/.hermes/plugins/`.

## Verified state

| item | evidence |
|---|---|
| authorized commit | `027aed28468bac1b261b15afb8f8c35bbfd08948` |
| installed version | `plugin.yaml` 0.13.53; `PLUGIN_VERSION = "0.13.53"` |
| sync check | `bash tools/sync-plugin.sh --check` → repo==installed==manifest 0.13.53, 0 drift, isolated load 0.13.53 |
| gateway | `hermes-gateway.service` active (running), pid 188933, started after the installed files |
| rollback | `~/.hermes/backups/ctxvm-tracer.rollback-0.13.37-20261201T145819Z`, complete 0.13.37, outside `plugins/` |
| host | H6 `git:58a570080a9d142739e2a6d63273e3e24bba0f2d` verified as the host HEAD |

## Boundaries unchanged

No live model call, no experiment use, no corpus growth, no publication, no push. Any future live use
remains separately authorized and requires a real `ctxvm-host-capability-snapshot/v1` (no
placeholder); H6 rules unchanged.

## Executor identity

The executor was the owner-authorized external operator/other agent; this session did not run the
sync or restart. Executor identity is recorded as owner-authorized, not independently provable from
this session. H6 is verified above; the executor claim remains a report, not a cryptographic fact.
