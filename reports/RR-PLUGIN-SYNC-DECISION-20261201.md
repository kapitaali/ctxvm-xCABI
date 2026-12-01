# RR-PLUGIN-SYNC-DECISION-20261201 — installed copy sync/restart

## Decision: DEFER — no sync, no restart

Evidence at decision time:

- tree plugin: `0.13.53` (`packages/hermes/live/__init__.py`, `plugin.yaml` match);
- installed plugin: `0.13.37` (`~/.hermes/plugins/ctxvm-tracer/__init__.py`, `plugin.yaml` match);
- gateway running: pid 6029 (`hermes-gateway`).

No copy, gateway stop/start, restart, or live call was performed. Live use remains unauthorized per
`reports/RR-4C-ERRATUM-LIVE-ROUTING-20261201.md`.

## Why defer

1. The 0.13.53 tree has now been independently accepted at HEAD `12c6344`, but acceptance of the tree
   does not authorize sync/restart/live; the live-use decision remains explicitly no.
2. Syncing/restarting changes the running gateway and invalidates the installed-version evidence used
   by the current capture baseline; that requires a separate owner authorization.
3. The host H6 and telemetry/capture boundaries must remain unchanged during any sync decision.

## Preconditions for a future sync approval

A later approval must name and verify:

- accepted tree commit and plugin version (`0.13.53` or successor);
- backup/rollback copy of the installed `0.13.37` plugin;
- gateway stop, sync, and start commands with the owner present;
- post-start proof: plugin version `0.13.53`, capability probe unchanged/expected, gateway healthy,
  no installed-copy drift, and a no-model smoke check;
- confirmation that no live model call, corpus growth, or publication occurs as part of the sync.

Until then the installed copy stays `0.13.37` and the gateway stays as-is.

## Tree acceptance update (2026-12-01)

Independent review accepted the complete 0.13.53 tree at HEAD `12c6344`: version provenance,
live-tree cleanliness, full CI, committed rehearsal, 450+15 Hermes tests, collector/verifier suites,
node parity, handoff, hygiene, and all review closures intact. That review is an acceptance
recommendation; owner ratification of the tree does not lift this deferral. Sync/restart/live still
requires a separate owner authorization naming the accepted commit, rollback copy, exact
stop/sync/start steps, post-start proofs, H6, snapshot source/digest, and unchanged
telemetry/capture boundaries.
