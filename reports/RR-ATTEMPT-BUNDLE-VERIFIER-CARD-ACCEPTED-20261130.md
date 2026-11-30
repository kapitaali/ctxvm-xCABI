# RR-ATTEMPT-BUNDLE-VERIFIER-CARD-ACCEPTED-20261130 — proposed card accepted for routing

Design-review lane. Date: 2026-11-30. Subject:
`design/experiment-runs/CTXVM-ATTEMPT-BUNDLE-VERIFIER-CARD-20261130.md`, final SHA-256
`810e3967d8a8453b2f2d8b528d0e28d829d9b70f31702160a1145701e037f1aa`.

A clean-context reviewer initially returned BLOCKED with six omissions where the base contract conflicted
with controlling addenda. All were corrected and re-reviewed:

1. full `--quarantine-temp TEMP_PATH --store-root ROOT --reason REASON [--host-quiescent]` CLI, reason
   enum, lock order, and exact `ctxvm-quarantine-result/v1`;
2. private bundle members `session-context.json`, `records/<record_id_hex>.json`, collector `prompt.txt`,
   and context-hash cross-checks;
3. no-replace final bundle rename and `bundle_conflict`;
4. `verify_receipt`, `read_receipt`, and `reconcile_run` APIs with receipt-verification result and
   non-written outcome coverage;
5. `fixture` and `prompt` mandatory check ids plus `unsupported_version`;
6. exact `(code, path-with-null-first, message)` UTF-8 sort rule.

A final re-review also corrected the check-id list to use D.5 `bundle_digest` (not `manifest_digest`),
named the full-verification ids `attempt_intent`, `bundle_link`, and `receipt_store`, and returned
**ACCEPTED for owner routing**. No further blocker remains.

## Authority hashes bound to this acceptance

```text
6da647f9d87fe9ef3f8c52a90a9706e73b487cec29a9e000291de50261b49e9e  design/CTXVM-CAPTURE-ARCHITECTURE-20261129.md
6f4e59823e0aa1dac481a6a1b21079bb785aa023a2a3aca25ba542075d4fa96c  design/CTXVM-CAPTURE-ARCHITECTURE-ERRATUM-20261129.md
c41f2e2da8eb0084a6fb7fa3648118cb2bb7f3937cfebc42cb39da15197a9748  design/CTXVM-CAPTURE-STEP1-CONTRACTS-20261129.md
cb94c479b63f17cde9f50b4cb973a8f1ff89cec72fdf01a05191ec7b3b16507b  design/CTXVM-CAPTURE-STEP1-ADDENDA-20261129.md
e37281c67f8f5e1e2634a858393b55b18284d1e99ec2737fc3d9acd383fe93a7  design/experiment-runs/CTXVM-SESSION-CONTEXT-CARD-20261129.md
a47f156cc7c7ee00dcc5fce178b179224a719b64871e224ba5ac05e0c1c796a5  reports/RR-SESSION-CONTEXT-FIX5-ACCEPTED-20261129.md
cc9a32a976af89c35326f9a769803e8f4147e15c2b5282cef3f305fb9f7502c1  reports/RR-PAGE-KEY-ACCEPTED-20261129.md
50e8ad7fc133cf6e37eaa5596a55c9357221eb98ad9ee73fad44ff38ca0389bb  reports/RR-CANONICAL-STORE-WRITER-ACCEPTED-20261130.md
```

## Boundary

This is a **proposed-card review acceptance**, not implementation authorization. Owner routing to a lane
is still required. No production code changed in this lane. No sync, restart, live batch, corpus growth,
publication, or push is authorized.
