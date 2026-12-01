# RR-SHAPES-IDENTITY-20261201 — collector shape-set alias

Lane: Hermes/live. Plugin 0.13.53. No behavior change. No live model call, sync, restart, corpus
growth, publication, or push.

## Change

`packages/hermes/live/collector_lifecycle.py` now imports `intent_contract` and sets:

```python
SHAPES = _intent_contract.INTENT_SHAPES
```

This replaces the local three-shape literal with the canonical frozenset identity. No other live
module carries a duplicate canonical shape set; `attempt_bundle._SHAPES` already aliases the same
object.

Regression: `test_shape_set_is_the_canonical_identity` asserts
`collector_lifecycle.SHAPES is intent_contract.INTENT_SHAPES`.

## Verification

| check | result |
|---|---|
| collector lifecycle tests | 26 passed |
| full Hermes | 450 passed, 15 subtests |
| collector CLI | 62 passed, 107 subtests |
| `git diff --check` | clean |
| CI / rehearsal / hygiene / handoff | see gate record |
