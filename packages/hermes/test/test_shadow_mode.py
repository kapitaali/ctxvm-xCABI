"""Shadow-mode tests — opt-in, content-free, no-perturbation, per-session."""
import copy
import json
import os
import stat
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

_HERMES = Path(__file__).resolve().parents[1]
for p in (str(_HERMES), str(_HERMES / "src"), str(_HERMES / "live")):
    if p not in sys.path:
        sys.path.insert(0, p)

import live
if "agent.context_engine" not in sys.modules:
    import copy
    import types
    from abc import ABC, abstractmethod
    agent = types.ModuleType("agent")
    ce_mod = types.ModuleType("agent.context_engine")
    class _Host(ABC):
        last_prompt_tokens = last_completion_tokens = last_total_tokens = 0
        threshold_tokens = context_length = compression_count = 0
        threshold_percent = 0.75
        protect_first_n = 3
        protect_last_n = 6
        emit_automatic_compaction_status = True
        @property
        @abstractmethod
        def name(self): ...
        @abstractmethod
        def update_from_response(self, usage): ...
        @abstractmethod
        def should_compress(self, prompt_tokens=None): ...
        @abstractmethod
        def compress(self, messages, current_tokens=None, focus_topic=None,
                     force=False, memory_context=""): ...
        def clone_for_agent(self): return copy.deepcopy(self)
        def on_session_reset(self): self.last_prompt_tokens = 0; self.compression_count = 0
        def get_status(self):
            # Same shape as the engine suite's stub: the two modules share one
            # `agent.context_engine` in sys.modules, so a thinner dict here makes the engine suite's
            # status assertions order-dependent (found in the combined run, 2026-11-29).
            last_prompt = max(self.last_prompt_tokens, 0)
            return {
                "last_prompt_tokens": last_prompt,
                "threshold_tokens": self.threshold_tokens,
                "context_length": self.context_length,
                "usage_percent": min(100, last_prompt / self.context_length * 100)
                if self.context_length else 0,
                "compression_count": self.compression_count,
            }
        def select_context(self, *a, **k): return None
    ce_mod.ContextEngine = _Host
    agent.context_engine = ce_mod
    sys.modules["agent"] = agent
    sys.modules["agent.context_engine"] = ce_mod
import context_engine as ce
import importlib.util
_pp_spec = importlib.util.spec_from_file_location(
    "shadow_profile_policy", _HERMES / "live" / "profile_policy.py")
assert _pp_spec is not None and _pp_spec.loader is not None
profile_policy = importlib.util.module_from_spec(_pp_spec)
_pp_spec.loader.exec_module(profile_policy)
from plugin import Tracer, TraceInit
from shadow_schema import ShadowSchemaError, validate_record


def _tx(n=20, chars=20000):
    out = [{"role": "system", "content": "sys"}, {"role": "user", "content": "go"}]
    for i in range(1, n + 1):
        out.append({"role": "assistant", "content": "", "tool_calls": [{
            "id": f"c{i}", "type": "function",
            "function": {"name": "read_file", "arguments": json.dumps({"path": f"notes/f{i}.md"})}}]})
        out.append({"role": "tool", "content": ("f%d" % i) + "." * chars,
                    "tool_call_id": f"c{i}"})
    return out


class ShadowPolicyTests(unittest.TestCase):
    def test_profile_setting_is_read_and_defaults_false(self):
        d = Path(tempfile.mkdtemp(prefix="ctxvm-shadow-policy-"))
        cfg = d / "config.yaml"
        cfg.write_text("context:\n  engine: compressor\nplugins:\n  entries:\n"
                       "    ctxvm-tracer:\n      settings:\n        shadowSelection: true\n")
        self.assertTrue(profile_policy.read_yaml_subset(cfg)["shadowSelection"])
        cfg.write_text("context:\n  engine: compressor\n")
        pol = profile_policy.policy(d)
        self.assertFalse(pol["shadowSelection"])
        self.assertEqual(pol["shadowSelectionSource"], "default")

    def test_env_cannot_enable_shadow(self):
        e = ce.build_engine(v_budget=30000)
        with mock.patch.dict(os.environ, {"CTXVM_SHADOW_SELECTION": "true"}):
            self.assertFalse(e._shadow_selection)
            self.assertFalse(e._shadow_explicit)


class ShadowPlannerTests(unittest.TestCase):
    def test_control_shadow_plan_does_not_change_request_or_live_state(self):
        home = Path(tempfile.mkdtemp(prefix="ctxvm-shadow-home-"))
        pol = {"engine": "compressor", "budget": 30000, "budgetSource": "settings",
               "profile": "w8-shadow", "arm": "control", "home": str(home),
               "selectionMode": "fresh", "selectionModeSource": "default",
               "stubDropped": "off", "stubDroppedSource": "default",
               "shadowSelection": True, "shadowSelectionSource": "settings"}
        e = ce.build_engine(v_budget=30000)
        plans = []
        e.set_legacy_observer(lambda p: None, plans.append)
        tx = _tx()
        before = json.dumps(tx, sort_keys=True)
        pages_before = dict(e._pages)
        pins_before = list(e._pin_order)
        with mock.patch.object(ce, "_POLICY_MOD", types.SimpleNamespace(policy=lambda: dict(pol))):
            out = e.select_context(list(tx))
        self.assertIsNone(out)
        self.assertEqual(json.dumps(tx, sort_keys=True), before)
        self.assertEqual(e._pages, pages_before)
        self.assertEqual(e._pin_order, pins_before)
        self.assertEqual(len(plans), 1)
        self.assertTrue(plans[0]["shadow"])
        self.assertTrue(plans[0]["shadowSelection"])
        self.assertFalse(plans[0]["policyApplied"])
        self.assertTrue(plans[0]["requestUnchanged"])
        self.assertGreater(plans[0]["droppedCount"], 0)

    def test_shadow_off_and_on_return_the_same_control_result(self):
        home = Path(tempfile.mkdtemp(prefix="ctxvm-shadow-home-"))
        pol = {"engine": "compressor", "budget": 30000, "budgetSource": "settings",
               "profile": "w8-shadow", "arm": "control", "home": str(home),
               "selectionMode": "fresh", "selectionModeSource": "default",
               "stubDropped": "off", "stubDroppedSource": "default",
               "shadowSelection": True, "shadowSelectionSource": "settings"}
        results = []
        for shadow in (False, True):
            e = ce.build_engine(v_budget=30000, shadow_selection=shadow)
            with mock.patch.object(ce, "_POLICY_MOD", types.SimpleNamespace(policy=lambda: dict(pol))):
                results.append(e.select_context(list(_tx())))
        self.assertEqual(results[0], results[1])
        self.assertIsNone(results[0])


class ShadowRecordTests(unittest.TestCase):
    def setUp(self):
        live._clear_env_for_tests()
        self.home = Path(tempfile.mkdtemp(prefix="ctxvm-shadow-record-"))
        self.tr = Tracer(TraceInit(agent_id="hermes", model="m", provider="p", budget_tokens=30000))
        self.tr.page({"tool": "read_file", "args": {"path": "notes/f2.md"},
                      "content": "SECRET BODY", "toolEffect": "READ_ONLY"})
        live._state().setdefault("policy_by_session", {})["s1"] = {"home": str(self.home)}

    def test_record_is_hashed_private_and_content_free(self):
        payload = {"budgetTokens": 30000, "residentTokens": 50000, "floorTokens": 10000,
                   "droppedTokens": 20000, "droppedPages": [{"ids": ["notes/f2"],
                   "tokens": 20000, "contentHash": self.tr._declared[
                       self.tr.refs_for_identity_tokens([["notes/f2"]])[0]]["contentHash"]}],
                   "selectionMode": "fresh", "selectionHash": "sha256:" + "a" * 64,
                   "prefixHash": "sha256:" + "b" * 64, "trigger": None,
                   "policyApplied": False}
        live._write_shadow_record("s1", payload, self.tr)
        path = self.home / "ctxvm-shadow" / "selection.jsonl"
        self.assertTrue(path.exists())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        rec = json.loads(path.read_text())
        self.assertEqual(rec["schema"], "ctxvm-shadow-selection/v1")
        self.assertTrue(rec["dropped_pages"][0]["page_id"].startswith("sha256:"))
        text = path.read_text()
        for forbidden in ("SECRET BODY", "notes/f2.md", "tool:read_file", "arguments"):
            self.assertNotIn(forbidden, text)
        self.assertTrue(rec["request_unchanged"])

    def test_two_sessions_produce_disjoint_records(self):
        live._state().setdefault("policy_by_session", {})["s2"] = {"home": str(self.home)}
        payload = {"budgetTokens": 30000, "residentTokens": 50000, "floorTokens": 10000,
                   "droppedTokens": 20000, "droppedPages": [{"ids": ["notes/f2"],
                   "tokens": 20000, "contentHash": self.tr._declared[
                       self.tr.refs_for_identity_tokens([["notes/f2"]])[0]]["contentHash"]}],
                   "selectionMode": "fresh", "selectionHash": "sha256:" + "a" * 64,
                   "prefixHash": "sha256:" + "b" * 64, "trigger": None,
                   "policyApplied": False}
        live._write_shadow_record("s1", payload, self.tr)
        live._write_shadow_record("s2", payload, self.tr)
        rows = [json.loads(l) for l in (self.home / "ctxvm-shadow" / "selection.jsonl").read_text().splitlines()]
        self.assertEqual([r["session_id"] for r in rows], ["s1", "s2"])
        self.assertEqual([r["call_index"] for r in rows], [0, 0])

    def test_write_failure_is_visible_and_fail_open(self):
        with mock.patch.object(Path, "mkdir", side_effect=OSError("read-only")):
            live._write_shadow_record("s1", {}, self.tr)
        self.assertEqual(live._state()["shadowWriteFailuresProcess"], 1)
        self.assertEqual(live._state()["shadowWriteFailuresBySession"]["s1"], 1)

    def test_shadow_write_failures_are_isolated_by_session(self):
        live._state().setdefault("policy_by_session", {})["s2"] = {"home": str(self.home)}
        ref = self.tr.refs_for_identity_tokens([["notes/f2"]])[0]
        payload = {"budgetTokens": 30000, "residentTokens": 50000, "floorTokens": 10000,
                   "droppedTokens": 20000, "droppedPages": [{"ids": ["notes/f2"],
                   "tokens": 20000, "contentHash": self.tr._declared[ref]["contentHash"]}],
                   "selectionMode": "fresh", "selectionHash": "sha256:" + "a" * 64,
                   "prefixHash": "sha256:" + "b" * 64, "trigger": None,
                   "policyApplied": False}
        with mock.patch.object(Path, "mkdir", side_effect=OSError("read-only")):
            live._write_shadow_record("s1", {}, self.tr)
        live._write_shadow_record("s2", payload, self.tr)
        trace = self.tr.finish().jsonl
        first = live._coverage_manifest("s1", "s1.jsonl", trace)["plugin"]
        second = live._coverage_manifest("s2", "s2.jsonl", trace)["plugin"]
        self.assertEqual(first["shadowWriteFailures"], 1)
        self.assertEqual(second["shadowWriteFailures"], 0)
        self.assertEqual(first["shadowWriteFailuresProcess"], 1)
        self.assertEqual(second["shadowWriteFailuresProcess"], 1)

    def test_historical_page_id_uses_the_payload_hash_not_latest(self):
        ref = "file:same.md"
        self.tr.page({"ref": ref, "kind": "file", "content": "v1"})
        v1 = self.tr._declared[ref]["contentHash"]
        self.tr.page({"ref": ref, "kind": "file", "content": "v2"})
        v2 = self.tr._declared[ref]["contentHash"]
        payload = {"budgetTokens": 30000, "residentTokens": 50000, "floorTokens": 10000,
                   "droppedTokens": 20000, "droppedPages": [{"ids": ["same.md"],
                   "tokens": 20000, "contentHash": v1}], "selectionMode": "fresh",
                   "selectionHash": "sha256:" + "a" * 64,
                   "prefixHash": "sha256:" + "b" * 64, "trigger": None,
                   "policyApplied": False}
        live._write_shadow_record("s1", payload, self.tr)
        rec = json.loads((self.home / "ctxvm-shadow" / "selection.jsonl").read_text())
        expected = "sha256:" + __import__("hashlib").sha256((ref + "|" + v1).encode()).hexdigest()
        wrong = "sha256:" + __import__("hashlib").sha256((ref + "|" + v2).encode()).hexdigest()
        self.assertEqual(rec["dropped_pages"][0]["page_id"], expected)
        self.assertNotEqual(rec["dropped_pages"][0]["page_id"], wrong)

    def test_ambiguous_identity_tokens_use_exact_content_hash(self):
        first_ref = 'tool:read_file({"path":"same.md"})'
        exact_ref = 'tool:search_files({"path":"same.md"})'
        self.tr.page({"ref": first_ref, "kind": "tool_result", "content": "other body"})
        self.tr.page({"ref": exact_ref, "kind": "tool_result", "content": "target body"})
        exact_hash = self.tr._declared[exact_ref]["contentHash"]
        payload = {"budgetTokens": 30000, "residentTokens": 50000, "floorTokens": 10000,
                   "droppedTokens": 20000,
                   "droppedPages": [{"ids": ["same.md"], "tokens": 20000,
                                     "contentHash": exact_hash}],
                   "selectionMode": "fresh", "selectionHash": "sha256:" + "a" * 64,
                   "prefixHash": "sha256:" + "b" * 64, "trigger": None,
                   "policyApplied": False}
        live._write_shadow_record("s1", payload, self.tr)
        rec = json.loads((self.home / "ctxvm-shadow" / "selection.jsonl").read_text())
        expected = "sha256:" + __import__("hashlib").sha256(
            (exact_ref + "|" + exact_hash).encode()).hexdigest()
        self.assertEqual(rec["dropped_pages"][0]["page_id"], expected)

    def test_empty_identity_tokens_use_unique_exact_content_hash(self):
        ref = 'tool:read_file({"path":"L2.md"})'
        self.tr.page({"ref": ref, "kind": "tool_result", "content": "large body"})
        exact_hash = self.tr._declared[ref]["contentHash"]
        payload = {"budgetTokens": 30000, "residentTokens": 50000, "floorTokens": 10000,
                   "droppedTokens": 20000,
                   "droppedPages": [{"ids": [], "tokens": 20000,
                                     "contentHash": exact_hash}],
                   "selectionMode": "fresh", "selectionHash": "sha256:" + "a" * 64,
                   "prefixHash": "sha256:" + "b" * 64, "trigger": None,
                   "policyApplied": False}
        live._write_shadow_record("s1", payload, self.tr)
        rec = json.loads((self.home / "ctxvm-shadow" / "selection.jsonl").read_text())
        expected = "sha256:" + __import__("hashlib").sha256(
            (ref + "|" + exact_hash).encode()).hexdigest()
        self.assertEqual(rec["dropped_pages"][0]["page_id"], expected)

    def test_unique_exact_hash_resolves_despite_nonmatching_identity_tokens(self):
        ref = 'tool:read_file({"path":"L2.md"})'
        self.tr.page({"ref": ref, "kind": "tool_result", "content": "large body"})
        exact_hash = self.tr._declared[ref]["contentHash"]
        payload = {"budgetTokens": 30000, "residentTokens": 50000, "floorTokens": 10000,
                   "droppedTokens": 20000,
                   "droppedPages": [{"ids": ["unrelated"], "tokens": 20000,
                                     "contentHash": exact_hash}],
                   "selectionMode": "fresh", "selectionHash": "sha256:" + "a" * 64,
                   "prefixHash": "sha256:" + "b" * 64, "trigger": None,
                   "policyApplied": False}
        live._write_shadow_record("s1", payload, self.tr)
        rec = json.loads((self.home / "ctxvm-shadow" / "selection.jsonl").read_text())
        expected = "sha256:" + __import__("hashlib").sha256(
            (ref + "|" + exact_hash).encode()).hexdigest()
        self.assertEqual(rec["dropped_pages"][0]["page_id"], expected)

    def test_invalid_record_is_rejected_before_write(self):
        payload = {"budgetTokens": -1, "residentTokens": 1, "floorTokens": 0,
                   "droppedTokens": 2, "droppedPages": [], "selectionMode": "fresh",
                   "selectionHash": None, "prefixHash": None, "trigger": None,
                   "policyApplied": False}
        live._write_shadow_record("s1", payload, self.tr)
        self.assertFalse((self.home / "ctxvm-shadow" / "selection.jsonl").exists())
        self.assertEqual(live._state()["shadowWriteFailuresProcess"], 1)
        self.assertEqual(live._state()["shadowWriteFailuresBySession"]["s1"], 1)

    def test_repositioned_pages_are_populated_and_hashed(self):
        ref = self.tr.refs_for_identity_tokens([["notes/f2"]])[0]
        ch = self.tr._declared[ref]["contentHash"]
        payload = {"budgetTokens": 30000, "residentTokens": 50000, "floorTokens": 10000,
                   "droppedTokens": 0, "droppedPages": [],
                   "repositionedPages": [{"ids": ["notes/f2"], "tokens": 20000,
                                          "contentHash": ch}],
                   "selectionMode": "fresh", "selectionHash": "sha256:" + "a" * 64,
                   "prefixHash": "sha256:" + "b" * 64, "trigger": None,
                   "policyApplied": False}
        live._write_shadow_record("s1", payload, self.tr)
        rec = json.loads((self.home / "ctxvm-shadow" / "selection.jsonl").read_text())
        self.assertEqual(len(rec["repositioned_pages"]), 1)
        self.assertTrue(rec["repositioned_pages"][0]["page_id"].startswith("sha256:"))

    def test_schema_rejects_invalid_counts_hashes_and_shape(self):
        good = json.loads((Path(__file__).resolve().parents[3] /
                           "tools/fixtures/shadow/valid.jsonl").read_text())
        validate_record(good)
        cases = []
        for field, value in (("budget_tokens", -1), ("dropped_tokens", 999999),
                             ("selection_hash", None), ("prefix_hash", None)):
            bad = json.loads(json.dumps(good)); bad[field] = value; cases.append(bad)
        bad = json.loads(json.dumps(good)); bad["extra"] = 1; cases.append(bad)
        bad = json.loads(json.dumps(good)); bad["dropped_pages"][0]["page_id"] = "raw"; cases.append(bad)
        for bad in cases:
            with self.assertRaises(ShadowSchemaError):
                validate_record(bad)


class ShadowParityTests(unittest.TestCase):
    def test_duplicate_page_control_shadow_matches_real_plan(self):
        home = Path(tempfile.mkdtemp(prefix="ctxvm-shadow-parity-"))
        control = {"engine": "compressor", "budget": 20000, "budgetSource": "settings",
                   "profile": "w8-shadow", "arm": "control", "home": str(home),
                   "selectionMode": "fresh", "selectionModeSource": "default",
                   "stubDropped": "off", "stubDroppedSource": "default",
                   "shadowSelection": True, "shadowSelectionSource": "settings"}
        paged = dict(control, engine="ctxvm", arm="paged")
        msgs = [{"role": "system", "content": "sys"}, {"role": "user", "content": "go"}]
        # Same PageId twice -> second-demand pin/reposition, then pressure.
        for i in range(2):
            msgs.append({"role": "assistant", "content": "", "tool_calls": [{
                "id": f"dup{i}", "type": "function", "function": {
                    "name": "read_file", "arguments": json.dumps({"path": "dup.md"})}}]})
            msgs.append({"role": "tool", "content": "same", "tool_call_id": f"dup{i}"})
        for i in range(10):
            msgs.append({"role": "assistant", "content": "", "tool_calls": [{
                "id": f"u{i}", "type": "function", "function": {
                    "name": "read_file", "arguments": json.dumps({"path": f"u{i}.md"})}}]})
            msgs.append({"role": "tool", "content": ("u%d" % i) + "." * 20000,
                         "tool_call_id": f"u{i}"})
        real = ce.build_engine(v_budget=20000)
        real_plans = []
        real.set_legacy_observer(lambda p: None, real_plans.append)
        with mock.patch.object(ce, "_POLICY_MOD", types.SimpleNamespace(policy=lambda: dict(paged))):
            real.select_context(list(msgs))
        shadow_engine = ce.build_engine(v_budget=20000)
        shadow_plans = []
        shadow_engine.set_legacy_observer(lambda p: None, shadow_plans.append)
        with mock.patch.object(ce, "_POLICY_MOD", types.SimpleNamespace(policy=lambda: dict(control))):
            shadow_engine.select_context(list(msgs))
        self.assertEqual(real_plans[0]["droppedCount"], shadow_plans[0]["droppedCount"])
        self.assertEqual(real_plans[0]["repositionedCount"], shadow_plans[0]["repositionedCount"])
        self.assertEqual(real_plans[0]["selectionHash"], shadow_plans[0]["selectionHash"])
        self.assertGreater(real_plans[0]["repositionedCount"], 0)


class ShadowLiveIntegrationTests(unittest.TestCase):
    def setUp(self):
        live._clear_env_for_tests()
        self.home = Path(tempfile.mkdtemp(prefix="ctxvm-shadow-live-"))
        self.traces = Path(tempfile.mkdtemp(prefix="ctxvm-shadow-live-traces-"))
        (self.home / "config.yaml").write_text(
            "context:\n  engine: compressor\nplugins:\n  entries:\n"
            "    ctxvm-tracer:\n      settings:\n        budgetTokens: 24000\n"
            "        shadowSelection: true\n")
        self.pol = {"engine": "compressor", "budget": 24000, "budgetSource": "settings",
                    "profile": "w8-shadow", "arm": "control", "home": str(self.home),
                    "selectionMode": "fresh", "selectionModeSource": "default",
                    "stubDropped": "off", "stubDroppedSource": "default",
                    "shadowSelection": True, "shadowSelectionSource": "settings"}

    def test_control_pre_api_request_writes_record_and_attests(self):
        class Ctx:
            def __init__(self): self.hooks = {}; self.commands = {}
            def register_hook(self, n, cb): self.hooks[n] = cb; return lambda: None
            def on_unload(self, cb): return None
            def register_command(self, n, cb, description=""): self.commands[n] = cb; return None
            def get_config(self, key): return None
            def register_context_engine(self, engine): self.engine = engine

        with mock.patch.dict(os.environ, {"CTXVM_TRACE_DIR": str(self.traces),
                                          "HERMES_HOME": str(self.home)}):
            ctx = Ctx()
            live.register(ctx)
            h = ctx.hooks
            h["on_session_start"](session_id="live-s", model="m", provider="p")
            msgs = _tx(n=20, chars=20000)
            tr = live._state()["plugin"].tracer_for("live-s")
            # Declare the exact pages the request carries, so the shadow writer
            # can resolve ids to refs and historical content hashes.
            for m in msgs:
                if m.get("role") != "tool":
                    continue
                cid = m["tool_call_id"]
                call = next(c for x in msgs if x.get("role") == "assistant"
                            for c in (x.get("tool_calls") or []) if c.get("id") == cid)
                args = json.loads(call["function"]["arguments"])
                tr.page({"tool": "read_file", "args": args, "content": m["content"],
                         "toolEffect": "READ_ONLY"})
            h["pre_llm_call"](session_id="live-s", conversation_history=msgs)
            before = json.dumps(msgs, sort_keys=True)
            h["pre_api_request"](session_id="live-s", request_messages=msgs,
                                 conversation_history=msgs, system_prompt="sys")
            self.assertEqual(json.dumps(msgs, sort_keys=True), before)
            record_path = self.home / "ctxvm-shadow" / "selection.jsonl"
            self.assertTrue(record_path.exists())
            records = [json.loads(l) for l in record_path.read_text().splitlines()]
            self.assertGreaterEqual(len(records), 1)
            for rec in records:
                validate_record(rec)
                self.assertFalse(rec["policy_applied"])
                self.assertTrue(rec["request_unchanged"])
            h["on_session_end"](session_id="live-s")
        cov = json.loads((self.traces / "live-s.coverage.json").read_text())["plugin"]
        self.assertTrue(cov["shadowSelection"])
        self.assertEqual(cov["shadowSelectionSource"], "settings")
        self.assertGreater(cov["shadowSelections"], 0)
        self.assertEqual(cov["engineSelections"], 0)
        self.assertEqual(cov["shadowWriteFailures"], 0)


class ShadowObserverRoutingTests(unittest.TestCase):
    """Named observer routing (2026-11-29): one engine serves every session, ids are explicit.

    Red on 0.13.37: the last registrar received every session's plan, and a foreign plan reached the
    wrong tracer. There is no task-local or global "current session" to inherit.
    """

    POL = {"engine": "compressor", "budget": 30000, "budgetSource": "settings",
           "profile": "w8-shadow", "arm": "control",
           "selectionMode": "fresh", "selectionModeSource": "default",
           "stubDropped": "off", "stubDroppedSource": "default",
           "shadowSelection": True, "shadowSelectionSource": "settings"}

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="ctxvm-route-home-"))
        self.pol = dict(self.POL, home=str(self.home))
        self.engine = ce.build_engine(v_budget=30000)
        ce._OBSERVERS.clear()
        # Install the policy directly, not through mock.patch: two threads entering and exiting one
        # patch object corrupt its undo stack and leak the stub into the engine suite that runs next
        # (found in the combined invocation, 2026-11-29).
        self._saved_policy = ce._POLICY_MOD
        ce._POLICY_MOD = types.SimpleNamespace(policy=lambda: dict(self.pol))

    def tearDown(self):
        ce._POLICY_MOD = self._saved_policy
        ce._OBSERVERS.clear()
        ce._LEGACY_OBSERVER.update({"cb": None, "plan": None})

    def _plan(self, session_id=ce._UNSET, engine=None):
        return (engine or self.engine).select_context(list(_tx()), session_id=session_id)

    def test_interleaved_sessions_reach_only_their_own_plan_callback(self):
        a, b = [], []
        self.assertTrue(self.engine.set_observer("sid-a", lambda p: None, a.append))
        self.assertTrue(self.engine.set_observer("sid-b", lambda p: None, b.append))
        self._plan("sid-a")
        self._plan("sid-b")
        self.assertEqual((len(a), len(b)), (1, 1))
        self.assertTrue(a[0]["shadow"])
        self.assertTrue(b[0]["shadow"])

    def test_observer_receives_the_session_it_was_emitted_for(self):
        seen = []
        self.engine.set_observer("sid-a", lambda p: None,
                                 lambda p, session_id=None: seen.append(session_id))
        self._plan("sid-a")
        self.assertEqual(seen, ["sid-a"])

    def test_explicit_none_delivers_nothing_even_with_a_legacy_observer(self):
        legacy, named = [], []
        self.engine.set_legacy_observer(lambda p: None, legacy.append)
        self.engine.set_observer("sid-a", lambda p: None, named.append)
        self._plan(None)
        self.assertEqual((len(legacy), len(named)), (0, 0))

    def test_missing_id_after_a_prior_call_does_not_inherit_the_session(self):
        a = []
        self.engine.set_observer("sid-a", lambda p: None, a.append)
        self._plan("sid-a")
        self._plan()                      # no session argument at all
        self.assertEqual(len(a), 1)

    def test_missing_registration_id_registers_nothing_and_no_legacy_fallback(self):
        plans = []
        self.assertFalse(self.engine.set_observer(None, lambda p: None, plans.append))
        self.assertFalse(self.engine.set_observer("bad\nid", lambda p: None, plans.append))
        self._plan("sid-a")
        self._plan()
        self.assertEqual(plans, [])

    def test_true_concurrent_overlap_keeps_each_callback_on_its_own_session(self):
        import threading
        barrier = threading.Barrier(2, timeout=10)
        seen = {"sid-a": [], "sid-b": []}
        engines = {}
        for sid in ("sid-a", "sid-b"):
            eng = ce.build_engine(v_budget=30000)
            engines[sid] = eng

            def cb(payload, session_id=None, _sid=sid):
                # Both callbacks are inside select_context at the same time: a cross-delivery would
                # leave one thread waiting and break the barrier.
                barrier.wait()
                seen[_sid].append(session_id)

            self.assertTrue(eng.set_observer(sid, lambda p: None, cb))
        errors = []

        def run(sid):
            try:
                self._plan(sid, engine=engines[sid])
            except BaseException as exc:  # noqa: BLE001 - surfaced by the assertion below
                errors.append(exc)

        threads = [threading.Thread(target=run, args=(sid,)) for sid in ("sid-a", "sid-b")]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=20)
        self.assertEqual(errors, [])
        self.assertEqual(seen, {"sid-a": ["sid-a"], "sid-b": ["sid-b"]})

    def test_control_shadow_routing_uses_the_explicit_session(self):
        a, b = [], []
        self.engine.set_observer("sid-a", lambda p: None, a.append)
        self.engine.set_observer("sid-b", lambda p: None, b.append)
        self.engine._emit_shadow_plan(list(_tx()), {"budget": 24000}, applied=False,
                                      session_id="sid-b")
        self.assertEqual((len(a), len(b)), (0, 1))
        self.assertTrue(b[0]["shadow"])
        self.assertTrue(b[0]["shadowSelection"])

    def test_legacy_api_is_explicit_and_survives_no_id_calls(self):
        plans = []
        self.engine.set_legacy_observer(lambda p: None, plans.append)
        self._plan()
        self.assertEqual(len(plans), 1)

    def test_clear_observer_stops_delivery(self):
        a = []
        self.engine.set_observer("sid-a", lambda p: None, a.append)
        self.assertTrue(self.engine.clear_observer("sid-a"))
        self.assertFalse(self.engine.clear_observer("sid-a"))
        self._plan("sid-a")
        self.assertEqual(a, [])

    def test_foreign_payload_through_the_wrong_tracer_writes_nothing(self):
        home_b = Path(tempfile.mkdtemp(prefix="ctxvm-foreign-b-"))
        traces = Path(tempfile.mkdtemp(prefix="ctxvm-foreign-traces-"))
        st = live._state()
        st.setdefault("policy_by_session", {})["sid-b"] = {"home": str(home_b)}
        tr_a = Tracer(TraceInit(agent_id="a", model="m", provider="p", budget_tokens=1000))
        tr_a.page({"tool": "read_file", "args": {"path": "a.md"}, "content": "A body"})
        ref = 'tool:read_file({"path":"a.md"})'
        payload = {"shadowSelection": True, "budgetTokens": 1000,
                   "droppedPages": [{"ids": ["a.md"], "tokens": 10,
                                     "contentHash": tr_a._declared[ref]["contentHash"],
                                     "kind": "tool_result"}]}
        tr_b = Tracer(TraceInit(agent_id="b", model="m", provider="p", budget_tokens=1000))
        try:
            with mock.patch.dict(os.environ, {"CTXVM_TRACE_DIR": str(traces)}):
                live._write_shadow_record("sid-b", payload, tr_b, session_match=False)
        finally:
            st["policy_by_session"].pop("sid-b", None)
        self.assertFalse((home_b / "ctxvm-shadow" / "selection.jsonl").exists())
        self.assertEqual(st["shadowWriteFailuresBySession"]["sid-b"], 1)
        log = (traces / "_swallowed.log").read_text()
        self.assertIn("shadow_page_unresolved", log)
        self.assertIn("reason=no_ref", log)
        self.assertIn("session_match=false", log)
        self.assertNotIn("a.md", log)

    def test_malicious_diagnostic_fields_cannot_reach_the_log(self):
        home = Path(tempfile.mkdtemp(prefix="ctxvm-canary-home-"))
        traces = Path(tempfile.mkdtemp(prefix="ctxvm-canary-traces-"))
        st = live._state()
        st.setdefault("policy_by_session", {})["sid-x"] = {"home": str(home)}
        tr = Tracer(TraceInit(agent_id="x", model="m", provider="p", budget_tokens=10))
        payload = {"shadowSelection": True, "budgetTokens": 10,
                   "droppedPages": [{"ids": ["\nINJECTLINE"], "tokens": 1,
                                     "contentHash": "sha256:PATHLEAK\nERROR forged",
                                     "kind": "KINDLEAK\nERROR forged"}]}
        try:
            with mock.patch.dict(os.environ, {"CTXVM_TRACE_DIR": str(traces)}):
                live._write_shadow_record("sid-x", payload, tr, session_match=False)
        finally:
            st["policy_by_session"].pop("sid-x", None)
        log = (traces / "_swallowed.log").read_text()
        for canary in ("KINDLEAK", "PATHLEAK", "INJECTLINE", "ERROR forged", "sid-x"):
            self.assertNotIn(canary, log)
        self.assertIn("kind=invalid_kind", log)
        self.assertIn("hash=invalid_hash", log)
        self.assertEqual(log.count("\n"), 1)
        self.assertEqual(live._diag_count(True), "invalid_count")
        self.assertEqual(live._diag_count(-1), "invalid_count")
        self.assertEqual(live._diag_count(10 ** 9), "invalid_count")
        self.assertEqual(live._diag_count(7), "7")
        self.assertEqual(live._diag_reason("no_ref"), "no_ref")
        self.assertEqual(live._diag_reason("free text"), "invalid_reason")

    def test_real_paged_delivery_passes_the_session_to_strict_callbacks(self):
        got = {"plans": [], "evictions": []}

        def plan_cb(payload, session_id=None):
            if session_id != "sid-a":
                raise AssertionError(f"plan origin {session_id!r}")
            got["plans"].append(payload)

        def eviction_cb(payload, session_id=None):
            if session_id != "sid-a":
                raise AssertionError(f"eviction origin {session_id!r}")
            got["evictions"].append(payload)

        self.assertTrue(self.engine.set_observer("sid-a", eviction_cb, plan_cb))
        paged = dict(self.pol, engine="ctxvm", arm="paged", shadowSelection=False)
        saved = ce._POLICY_MOD
        ce._POLICY_MOD = types.SimpleNamespace(policy=lambda: dict(paged))
        try:
            selected = self.engine.select_context(list(_tx()), session_id="sid-a")
        finally:
            ce._POLICY_MOD = saved
        self.assertIsInstance(selected, list)
        self.assertEqual(len(got["plans"]), 1, "strict plan callback must accept the delivery")
        self.assertEqual(len(got["evictions"]), 1,
                         "strict eviction callback must accept the delivery")

    def test_numeric_payload_canaries_cannot_reach_the_log(self):
        home = Path(tempfile.mkdtemp(prefix="ctxvm-num-home-"))
        traces = Path(tempfile.mkdtemp(prefix="ctxvm-num-traces-"))
        st = live._state()
        st.setdefault("policy_by_session", {})["sid-n"] = {"home": str(home)}
        tr = Tracer(TraceInit(agent_id="n", model="m", provider="p", budget_tokens=10))
        base = {"shadowSelection": True, "budgetTokens": 10, "residentTokens": 10,
                "floorTokens": 0, "droppedTokens": 0, "policyApplied": False,
                "selectionMode": "fresh", "droppedPages": [], "repositionedPages": []}
        cases = [
            ("budgetTokens", "BUDGETCANARY\nFORGED-LINE", "invalid_budget_tokens"),
            ("residentTokens", "RESIDENTCANARY\nX", "invalid_resident_tokens"),
            ("floorTokens", -1, "invalid_floor_tokens"),
            ("droppedTokens", True, "invalid_dropped_tokens"),
            ("policyApplied", "yes", "invalid_policy_applied"),
            ("selectionMode", "MODE\nCANARY", "invalid_selection_mode"),
        ]
        try:
            for field, value, code in cases:
                payload = dict(base)
                payload[field] = value
                log = traces / "_swallowed.log"
                if log.exists():
                    log.unlink()
                with mock.patch.dict(os.environ, {"CTXVM_TRACE_DIR": str(traces)}):
                    live._write_shadow_record("sid-n", payload, tr, session_match=True)
                text = log.read_text()
                self.assertIn(f"shadow_record_invalid reason={code}", text, field)
                self.assertNotIn("CANARY", text, field)
                self.assertNotIn("FORGED", text, field)
                self.assertEqual(text.count("\n"), 1, field)
            # Page tokens take the same path, after the page itself resolves.
            tr.page({"tool": "read_file", "args": {"path": "a.md"}, "content": "A body"})
            h = tr._declared['tool:read_file({"path":"a.md"})']["contentHash"]
            payload = dict(base, droppedPages=[{"ids": ["a.md"], "tokens": "TOKCANARY\nX",
                                                "contentHash": h, "kind": "tool_result"}])
            log = traces / "_swallowed.log"
            if log.exists():
                log.unlink()
            with mock.patch.dict(os.environ, {"CTXVM_TRACE_DIR": str(traces)}):
                live._write_shadow_record("sid-n", payload, tr, session_match=True)
            text = log.read_text()
            self.assertIn("shadow_record_invalid reason=invalid_page_tokens", text)
            self.assertNotIn("TOKCANARY", text)
            self.assertEqual(text.count("\n"), 1)
        finally:
            st["policy_by_session"].pop("sid-n", None)

    def test_named_routing_leaves_request_pages_and_pins_untouched(self):
        a = []
        self.engine.set_observer("sid-a", lambda p: None, a.append)
        tx = _tx()
        before = json.dumps(tx, sort_keys=True)
        pages_before = copy.deepcopy(self.engine._pages)
        pins_before = list(self.engine._pin_order)
        out = self._plan("sid-a")
        self.assertIsNone(out)
        self.assertEqual(json.dumps(tx, sort_keys=True), before)
        self.assertEqual(self.engine._pages, pages_before)
        self.assertEqual(self.engine._pin_order, pins_before)
        self.assertEqual(len(a), 1)


class ObserverLifetimeTests(unittest.TestCase):
    """Observer cleanup: no retained callbacks, and cleanup survives a flush failure."""

    def setUp(self):
        live._clear_env_for_tests()
        self.home = Path(tempfile.mkdtemp(prefix="ctxvm-life-home-"))
        self.traces = Path(tempfile.mkdtemp(prefix="ctxvm-life-traces-"))
        (self.home / "config.yaml").write_text(
            "context:\n  engine: compressor\nplugins:\n  entries:\n"
            "    ctxvm-tracer:\n      settings:\n        budgetTokens: 24000\n"
            "        shadowSelection: true\n")
        ce._OBSERVERS.clear()

    def tearDown(self):
        ce._OBSERVERS.clear()
        live._clear_env_for_tests()

    def _register(self):
        class Ctx:
            def __init__(self):
                self.hooks = {}
                self.unload = None
                self.engine = None

            def register_hook(self, name, cb):
                self.hooks[name] = cb
                return lambda: None

            def on_unload(self, cb):
                self.unload = cb

            def register_command(self, name, cb, description=""):
                return None

            def get_config(self, key):
                return None

            def register_context_engine(self, engine):
                self.engine = engine

        ctx = Ctx()
        with mock.patch.dict(os.environ, {"CTXVM_TRACE_DIR": str(self.traces),
                                          "HERMES_HOME": str(self.home)}):
            live.register(ctx)
        return ctx

    def test_clear_observer_releases_callback_and_tracer_references(self):
        import gc
        import weakref

        engine = ce.build_engine(v_budget=24000)

        class _TracerRef:
            tag = "tracer"

        def make():
            tracer = _TracerRef()
            def cb(payload, session_id=None):
                return tracer
            self.assertTrue(engine.set_observer("sid-a", cb, cb))
            return weakref.ref(cb), weakref.ref(tracer)

        cb_ref, tracer_ref = make()
        self.assertIsNotNone(cb_ref())
        self.assertTrue(engine.clear_observer("sid-a"))
        gc.collect()
        self.assertIsNone(cb_ref(), "the closed session's callback is still reachable")
        self.assertIsNone(tracer_ref(), "the closed session's tracer is still reachable")
        self.assertFalse(hasattr(engine, "_observer_ref"),
                         "the routing remnant must not survive")

    def test_session_end_cleanup_runs_when_the_flush_raises(self):
        ctx = self._register()
        ctx.hooks["on_session_start"](session_id="live-s", model="m", provider="p")
        engine = live._state()["engine_obj"]
        self.assertIsNotNone(engine)
        self.assertTrue(engine.set_observer("live-s", lambda p: None,
                                            lambda p, session_id=None: None))
        vm = live._state()["plugin"]
        with mock.patch.object(vm, "finish_all", side_effect=RuntimeError("flush boom")):
            with self.assertRaises(RuntimeError):
                ctx.hooks["on_session_end"](session_id="live-s")
        self.assertNotIn("live-s", ce._OBSERVERS,
                         "a flush failure must not skip observer cleanup")

    def test_unload_cleanup_runs_when_the_flush_raises(self):
        ctx = self._register()
        ctx.hooks["on_session_start"](session_id="live-s", model="m", provider="p")
        engine = live._state()["engine_obj"]
        self.assertTrue(engine.set_observer("live-s", lambda p: None,
                                            lambda p, session_id=None: None))
        self.assertIsNotNone(ctx.unload)
        vm = live._state()["plugin"]
        with mock.patch.object(vm, "finish_all", side_effect=RuntimeError("flush boom")):
            with self.assertRaises(RuntimeError):
                ctx.unload()
        self.assertEqual(ce._OBSERVERS, {}, "unload must clear every observer")


class ShadowWriterBoundsTests(unittest.TestCase):
    """Writer-level evidence bounds and selection-mode validation (fix4, 2026-11-29)."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="ctxvm-bounds-home-"))
        self.traces = Path(tempfile.mkdtemp(prefix="ctxvm-bounds-traces-"))
        self.sid = "sid-w"
        live._state().setdefault("policy_by_session", {})[self.sid] = {"home": str(self.home)}
        self.tracer = Tracer(TraceInit(agent_id="w", model="m", provider="p", budget_tokens=10))
        self.tracer.page({"tool": "read_file", "args": {"path": "a.md"}, "content": "A"})
        self.page_hash = self.tracer._declared['tool:read_file({"path":"a.md"})']["contentHash"]

    def tearDown(self):
        live._state().get("policy_by_session", {}).pop(self.sid, None)
        live._state().get("shadowWriteFailuresBySession", {}).pop(self.sid, None)

    def _payload(self, **over):
        payload = {"shadowSelection": True, "budgetTokens": 10, "residentTokens": 10,
                   "floorTokens": 0, "droppedTokens": 0, "policyApplied": False,
                   "selectionMode": "fresh", "droppedPages": [], "repositionedPages": [],
                   "selectionHash": "sha256:" + "0" * 16,
                   "prefixHash": "sha256:" + "1" * 16, "trigger": None}
        payload.update(over)
        return payload

    def _write(self, payload):
        log = self.traces / "_swallowed.log"
        record = self.home / "ctxvm-shadow" / "selection.jsonl"
        for path in (log, record):
            if path.exists():
                path.unlink()
        with mock.patch.dict(os.environ, {"CTXVM_TRACE_DIR": str(self.traces)}):
            live._write_shadow_record(self.sid, payload, self.tracer, session_match=True)
        return log

    def _record_lines(self):
        path = self.home / "ctxvm-shadow" / "selection.jsonl"
        return path.read_text().splitlines() if path.exists() else []

    def test_safe_int_accepts_the_evidence_range(self):
        for value in (0, 1_000_000, 1_048_576, 2 ** 63 - 1):
            self.assertEqual(live._safe_int(value), value)
        for value in (-1, 2 ** 63, True, False, "1048576", None):
            self.assertIsNone(live._safe_int(value), value)
        # The log renderer keeps its own, much smaller bound.
        self.assertEqual(live._diag_count(1_048_576), "invalid_count")
        self.assertEqual(live._diag_count(1_000_000), "1000000")

    def test_a_schema_valid_large_record_is_written_and_validated(self):
        big = 2 ** 63 - 1
        payload = self._payload(
            budgetTokens=big, residentTokens=big, floorTokens=big - 1, droppedTokens=big - 1,
            droppedPages=[{"ids": ["a.md"], "tokens": big,
                           "contentHash": self.page_hash, "kind": "tool_result"}])
        log = self._write(payload)
        lines = self._record_lines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        validate_record(record)
        self.assertEqual(record["budget_tokens"], big)
        self.assertEqual(record["dropped_pages"][0]["tokens"], big)
        self.assertFalse(log.exists())

    def test_invalid_selection_modes_fail_closed(self):
        cases = [("missing", ce._UNSET), ("none", None), ("empty", ""), ("zero", 0),
                 ("false", False), ("list", []), ("dict", {}), ("upper", "FRESH"),
                 ("newline", "fresh\nCANARY")]
        for name, value in cases:
            payload = self._payload()
            if value is ce._UNSET:
                payload.pop("selectionMode")
            else:
                payload["selectionMode"] = value
            log = self._write(payload)
            self.assertEqual(self._record_lines(), [], name)
            self.assertEqual(live._state()["shadowWriteFailuresBySession"][self.sid], 1, name)
            text = log.read_text()
            self.assertIn("shadow_record_invalid reason=invalid_selection_mode", text, name)
            self.assertEqual(text.count("\n"), 1, name)
            self.assertNotIn("CANARY", text, name)
            live._state()["shadowWriteFailuresBySession"].pop(self.sid, None)

    def test_fresh_and_stable_are_accepted(self):
        for mode in ("fresh", "stable"):
            log = self._write(self._payload(selectionMode=mode))
            lines = self._record_lines()
            self.assertEqual(len(lines), 1, mode)
            self.assertEqual(json.loads(lines[0])["policy"]["mode"], mode)
            self.assertFalse(log.exists(), mode)

    def test_schema_cross_field_rules_still_fail_closed(self):
        cases = [
            ("budget_zero", {"budgetTokens": 0}, "budget_tokens must be positive"),
            ("floor_gt_resident", {"floorTokens": 11},
             "floor_tokens must be <= resident_tokens"),
            ("dropped_gt_resident", {"droppedTokens": 11},
             "dropped_tokens must be <= resident_tokens"),
        ]
        for name, over, message in cases:
            log = self._write(self._payload(**over))
            self.assertEqual(self._record_lines(), [], name)
            self.assertEqual(live._state()["shadowWriteFailuresBySession"][self.sid], 1, name)
            text = log.read_text()
            self.assertIn("ShadowSchemaError", text, name)
            self.assertIn(message, text, name)
            live._state()["shadowWriteFailuresBySession"].pop(self.sid, None)


if __name__ == "__main__":
    unittest.main(verbosity=2)