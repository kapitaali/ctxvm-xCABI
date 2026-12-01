# RR-PLUGIN-SYNC-DECISION-20261201 — installed copy sync/restart

## Decision: SUPERSEDED — C CLOSED 2026-12-01

Historical deferral; superseded by `reports/RR-C-CLOSED-20261201.md` after explicit owner
authorization and the executed sync/restart.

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

## Authorization-packet review (2026-12-01)

The prepared packet was not executed. Two corrections are required before any future authorization:

1. **Use `tools/sync-plugin.sh`, not a manual `cp -a live/.`.** The source `live/` does not contain
   `plugin.py`; the adapter imports the committed `packages/hermes/src/plugin.py`. The read-only
   `bash tools/sync-plugin.sh --check` reports drift for `plugin.py`, `context_engine.py`,
   `__init__.py`, and `plugin.yaml`, while `attempt_bundle.py`, `canonical_store.py`,
   `collector_lifecycle.py`, `ctxvm.py`, `experiment_lease.py`, `host_capability.py`,
   `intent_contract.py`, `page_key.py`, and `session_context.py` are deliberately not synced because
   `__init__.py` does not import them. A manual copy would leave the old core and could break the
   installed plugin import.
2. **Put the rollback copy outside `~/.hermes/plugins/`** (for example `~/.hermes/backups/`) so the
   plugin loader cannot discover it as a second plugin.

`sync-plugin.sh --check` evidence at 2026-12-01: repo 0.13.53 vs installed 0.13.37/manifest
0.13.37, version disagreement (expected while deferred), and the drift list above. No sync/restart
was performed.

## Tree acceptance update (2026-12-01)

Independent review accepted the complete 0.13.53 tree at HEAD `12c6344`: version provenance,
live-tree cleanliness, full CI, committed rehearsal, 450+15 Hermes tests, collector/verifier suites,
node parity, handoff, hygiene, and all review closures intact. That review is an acceptance
recommendation; owner ratification of the tree does not lift this deferral. Sync/restart/live still
requires a separate owner authorization naming the accepted commit, rollback copy, exact
stop/sync/start steps, post-start proofs, H6, snapshot source/digest, and unchanged
telemetry/capture boundaries.
