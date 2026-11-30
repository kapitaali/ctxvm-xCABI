# RR-ATTEMPT-BUNDLE-VERIFIER-CARD-20261130 — proposed card drafted

Design lane. Date: 2026-11-30. Owner routing: **not yet granted**; the card is PROPOSED only.

Drafted `design/experiment-runs/CTXVM-ATTEMPT-BUNDLE-VERIFIER-CARD-20261130.md` from the accepted
architecture §2.3, Step 1 contracts §4, addenda §§0, A, B.3–B.7, C, D.2–D.6, E, and the accepted
SessionContext / PageKey / canonical store receipts. No production or test code changed.

The card defines:

- immutability boundary for written bundles and exact member schemas;
- manifest core / `bundle_id` vector and atomic freeze protocol;
- verifier API and CLI with total status precedence and exact exit codes;
- internal, full, and record-set verification;
- immutable receipt, verdict result, and admission schemas/digests;
- explicit recovery under `--recover --store-root`;
- counters, privacy canaries, fault injection, and four outcome vectors.

It records two authority discrepancies and resolves them in favor of the later addenda: receipts exclude
`bundle_id`, and `admitted` is a verifier state rather than a receipt outcome.

Next step: owner routes the card to an implementation lane. No sync, restart, live batch, corpus growth,
publication, or push is authorized by this proposal.
