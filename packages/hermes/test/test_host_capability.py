"""Host capability snapshot and B.5 v2 regressions."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_H = Path(__file__).resolve().parents[1]
for _p in (str(_H), str(_H / "src"), str(_H / "live")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import host_capability as hc  # noqa: E402
import session_context as sc  # noqa: E402

HOST = "git:" + "a" * 40
TRACE = "sha256:" + "b" * 64


def _snapshot(**over):
    value = hc.build_snapshot(collected_at="2026-11-30T00:00:00.000Z", host_build=HOST,
                              plugin_version="0.13.52", resolver_version="1.0.0",
                              hook_timeout_ms=30000, hook_dispatch_mode="bounded_worker",
                              trace_dir_id=TRACE)
    value.update(over)
    return value


def test_snapshot_exact_shape_and_digest():
    snap = _snapshot()
    assert hc.validate_snapshot(snap) == snap
    assert hc.snapshot_digest(snap) == hc.snapshot_digest(dict(snap))
    assert hc.snapshot_digest(snap).startswith("sha256:") and len(hc.snapshot_digest(snap)) == 71
    for bad in (_snapshot(extra=1), _snapshot(source="placeholder"), _snapshot(host_build="bad"),
                _snapshot(hook_timeout_ms=True), _snapshot(trace_dir_id="sha256:short")):
        with pytest.raises(hc.SnapshotError):
            hc.validate_snapshot(bad)


def test_b5_v2_parse_and_hash():
    snap = _snapshot()
    values = [
        sc.SESSION_CONTEXT_SCHEMA, sc.HOST_CAPABILITIES_SCHEMA, sc.HOST_CAPABILITY_SNAPSHOT_SCHEMA,
        hc.snapshot_digest(snap), "snapshot", "1.0.0", HOST, "0.13.52", "w8-shadow",
        "compressor", 24000, "fresh", True, "off", TRACE, 30000, "bounded_worker", None, None,
    ]
    mapping = dict(zip(sc.EFFECTIVE_CONFIG_FIELDS_V2, values))
    assert len(sc.EFFECTIVE_CONFIG_FIELDS_V2) == 19
    assert sc.parse_effective_config_values_v2(mapping) == mapping
    assert sc.effective_config_hash_v2(mapping) == sc.digest(values)
    bad = dict(mapping, source="implicit")
    assert sc.parse_effective_config_values_v2(bad) is None
    assert sc.parse_effective_config_values_v2(dict(mapping, extra=1)) is None
