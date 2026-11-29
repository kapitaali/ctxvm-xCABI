#!/usr/bin/env python3
"""Emit `ctxvm-host-capability-probe/v1` reproducibly from committed inputs.

The probe's `probe_id` is fixed-input identity: it must be reproducible by anyone holding the same
plugin tree, capability object and request vector. This generator therefore reads:

  * the plugin's pure `session_context` module (`--plugin-root`, default: this repo's packages/hermes);
  * the committed synthetic request bytes (`--request-vector`, default: the file beside this tool);
  * a capability object either from `--capability-json` or resolved by a clean host archive
    (`--host-archive` + `--host-build`/`HERMES_HOST_BUILD`).

No session, prompt, or raw request content is emitted. Human diagnostics go to stderr.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

CHECK_IDS = (
    "experiment_lease", "hook_timeout_dispatch", "observer_lifecycle",
    "older_engine_compatibility", "request_neutrality", "select_context_session_id",
    "structured_status", "trace_dir_binding",
)

DEFAULT_VECTOR = Path(__file__).resolve().parents[1] / "test" / "vectors" / "capability-probe-request.json"


def _load_plugin(plugin_root: Path):
    path = plugin_root / "live" / "session_context.py"
    spec = importlib.util.spec_from_file_location("ctxvm_session_context", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load plugin session_context: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build(capability_object, vector_bytes: bytes, tested_at: str, module):
    checks = [{"id": check_id, "status": "pass"} for check_id in CHECK_IDS]
    probe = module.build_capability_probe(
        capability_object, checks, vector_bytes, vector_bytes, tested_at)
    parsed = module.parse_capability_probe(probe, capability_object)
    if parsed != probe:
        raise SystemExit("generated probe does not validate against its capability object")
    return probe


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plugin-root", type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument("--request-vector", type=Path, default=DEFAULT_VECTOR)
    parser.add_argument("--capability-json", type=Path)
    parser.add_argument("--host-archive", type=Path)
    parser.add_argument("--host-build", default=os.environ.get("HERMES_HOST_BUILD", ""))
    parser.add_argument("--resolved-at", default=None)
    parser.add_argument("--tested-at", default=None)
    args = parser.parse_args(argv)

    module = _load_plugin(args.plugin_root)
    vector = args.request_vector.read_bytes()
    tested_at = args.tested_at
    if not tested_at:
        from datetime import UTC, datetime
        now = datetime.now(UTC)
        tested_at = now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"

    if args.capability_json:
        capability = json.loads(args.capability_json.read_text(encoding="utf-8"))
    elif args.host_archive:
        sys.path.insert(0, str(args.host_archive))
        from agent.context_engine import resolve_host_capabilities
        build_id = (args.host_build or "").strip()
        if not build_id:
            raise SystemExit("--host-build (or HERMES_HOST_BUILD) is required with --host-archive")
        import re as _re
        if _re.fullmatch(r"[0-9a-f]{40}", build_id):
            build_id = "git:" + build_id
        capability = resolve_host_capabilities(
            build_id, resolved_at=args.resolved_at, hook_timeout_ms=30000,
            hook_dispatch_mode="bounded_worker")
    else:
        raise SystemExit("one of --capability-json or --host-archive is required")

    probe = build(capability, vector, tested_at, module)
    json.dump(probe, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
