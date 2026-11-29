MASTER PROMPT — capture-contract lane: define non-written attempt evidence lifecycle

Authority: `reports/RR-CAPTURE-STEP1-ADDENDA-REVIEW-20261129.md`. The staged addenda are otherwise complete.
No implementation, sync, restart, live call, corpus growth, publish, or push.

Resolve the single blocker by choosing one model:

1. every attempt gets an immutable AttemptBundle, including `not_invoked`, `unbound`, and `rejected`; or
2. written attempts get bundles and all outcomes get a separate immutable receipt store.

Specify durable persistence, deterministic identity/idempotency, verifier/admission semantics, counter
reconciliation, public-export policy, crash recovery, and duplicate conflicts for non-written outcomes.
Amend the base architecture wording if model 2 is chosen. Add a no-model contract test/vector for each
outcome. Hand back a revised addenda document for independent review.
