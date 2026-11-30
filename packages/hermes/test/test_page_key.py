"""Step 1 `ctxvm-page-key/v1` contract and exact-carriage tests."""

from __future__ import annotations

import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "src"), str(_ROOT / "live")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Import first: it installs the standalone host ABC stub used by build_engine().
from test_session_context import context as session_context, _messages  # noqa: E402

import live  # noqa: E402
from live import context_engine as ce  # noqa: E402
from live import page_key as pk  # noqa: E402
from live import session_context as sc  # noqa: E402
from plugin import Tracer, TraceInit  # noqa: E402


def page_key(ref: str = "tool:read_file(path=\"a.md\")",
             hash_value: str = "sha256:deadbeef") -> dict:
    return pk.page_key_from_wire(ref, hash_value).as_dict()


class PageKeyContractTests(unittest.TestCase):
    def test_exact_fields_canonical_bytes_and_digest(self):
        key = pk.parse_page_key(page_key())
        self.assertIsNotNone(key)
        self.assertEqual(pk.parse_page_key(key), key)
        self.assertEqual(pk.canonical_page_key(key), {
            "schema": "ctxvm-page-key/v1",
            "logical_ref": "tool:read_file(path=\"a.md\")",
            "content_hash": "sha256:deadbeef",
        })
        self.assertEqual(
            pk.canonical_json_bytes(page_key()),
            b'{"content_hash":"sha256:deadbeef","logical_ref":"tool:read_file(path=\\"a.md\\")",'
            b'"schema":"ctxvm-page-key/v1"}')
        self.assertTrue(pk.page_key_hash(page_key()).startswith("sha256:"))

    def test_grammar_rejections(self):
        for ref, hash_value in (
            ("", "sha256:deadbeef"),
            ("a\x00b", "sha256:deadbeef"),
            ("a\ud800", "sha256:deadbeef"),
            ("x" * (64 * 1024 + 1), "sha256:deadbeef"),
            ("ref", "sha256:deadbeeg"),
            ("ref", "sha256:DEADBEEF"),
            ("ref", "sha256:deadbee"),
            ("ref", "sha256:deadbeeff"),
            ("ref", None),
        ):
            self.assertIsNone(pk.parse_page_key({"schema": "ctxvm-page-key/v1",
                                                 "logical_ref": ref,
                                                 "content_hash": hash_value}),
                              (ref[:16], hash_value))
        self.assertIsNone(pk.parse_page_key({**page_key(), "extra": 1}))

    def test_same_ref_two_hashes_are_distinct_and_page_id_is_stable(self):
        a = page_key(hash_value="sha256:aaaaaaaa")
        b = page_key(hash_value="sha256:bbbbbbbb")
        self.assertNotEqual(pk.parse_page_key(a), pk.parse_page_key(b))
        expected = "sha256:" + __import__("hashlib").sha256(
            b'tool:read_file(path="a.md")|sha256:aaaaaaaa').hexdigest()
        self.assertEqual(pk.page_id(a), expected)
        self.assertEqual(pk.page_id(pk.parse_page_key(a)), expected)

    def test_derived_id_collision_never_merges(self):
        a = page_key(hash_value="sha256:aaaaaaaa")
        b = page_key(ref="tool:read_file(path=\"b.md\")", hash_value="sha256:bbbbbbbb")
        with mock.patch.object(pk, "page_id", return_value="sha256:" + "0" * 64):
            self.assertTrue(pk.detect_page_id_collision(a, b))
        self.assertFalse(pk.detect_page_id_collision(a, a))

    def test_historical_adapter_requires_exact_wire_identity(self):
        self.assertIsNotNone(pk.page_key_from_wire("tool:x()", "sha256:12345678"))
        with self.assertRaises(pk.PageKeyError):
            pk.page_key_from_wire(None, "sha256:12345678")


class TracerMintTests(unittest.TestCase):
    def test_successful_declaration_mints_call_id_key(self):
        tracer = Tracer(TraceInit(agent_id="h", model="m", provider="p", budget_tokens=1000))
        result = tracer.page({"tool": "read_file", "args": {"path": "a.md"},
                              "content": "body", "call_id": "c1"})
        self.assertEqual(result["pageKey"]["content_hash"], result["contentHash"])
        self.assertEqual(tracer.page_keys()["c1"], result["pageKey"])
        snapshot = tracer.page_keys()
        snapshot["c1"]["content_hash"] = "sha256:00000000"
        snapshot["tampered"] = {}
        self.assertEqual(tracer.page_keys()["c1"], result["pageKey"])
        self.assertNotIn("tampered", tracer.page_keys())

    def test_error_declaration_mints_no_key(self):
        plugin = live.create_ctxvm_plugin({"agentId": "h", "model": "m", "provider": "p",
                                           "budgetTokens": 1000})
        plugin.on_post_tool_call({"session_id": "s", "status": "error",
                                  "tool": "read_file", "tool_call_id": "c1",
                                  "result": "body"})
        self.assertEqual(plugin.tracer_for("s").page_keys(), {})

    def test_same_ref_v1_v2_keep_distinct_call_keys(self):
        tracer = Tracer(TraceInit(agent_id="h", model="m", provider="p", budget_tokens=1000))
        one = tracer.page({"ref": "tool:x()", "content": "v1", "call_id": "c1"})
        two = tracer.page({"ref": "tool:x()", "content": "v2", "call_id": "c2"})
        self.assertNotEqual(one["pageKey"], two["pageKey"])
        self.assertEqual(tracer.page_keys()["c1"], one["pageKey"])
        self.assertEqual(tracer.page_keys()["c2"], two["pageKey"])


class EngineCarriageTests(unittest.TestCase):
    def setUp(self):
        ce.clear_all_session_contexts()
        self.ctx = session_context(session_id="sess-1")
        self.home = tempfile.mkdtemp(prefix="ctxvm-page-key-")
        self._saved_policy = getattr(ce, "_POLICY_MOD", None)
        policy = {"engine": "ctxvm", "budget": 24000, "budgetSource": "settings",
                  "profile": "w8-shadow", "arm": "paged", "home": self.home,
                  "selectionMode": "fresh", "selectionModeSource": "default",
                  "stubDropped": "off", "stubDroppedSource": "default",
                  "shadowSelection": False, "shadowSelectionSource": "default"}
        ce._POLICY_MOD = types.SimpleNamespace(policy=lambda: dict(policy))

    def tearDown(self):
        ce.clear_all_session_contexts()
        engine = ce.build_engine()
        if engine is not None:
            engine.clear_all_observers()
        if self._saved_policy is None:
            if hasattr(ce, "_POLICY_MOD"):
                del ce._POLICY_MOD
        else:
            ce._POLICY_MOD = self._saved_policy

    def test_registered_keys_are_generation_scoped(self):
        self.assertEqual(ce.register_session_context(self.ctx), "registered")
        key = page_key()
        self.assertTrue(ce.register_page_keys("sess-1", self.ctx, {"c0": key}))
        self.assertEqual(ce._registered_page_keys(
            sc.parse_session_context(self.ctx)), {"c0": key})
        fresh = dict(self.ctx, generation=2)
        self.assertEqual(ce._registered_page_keys(sc.parse_session_context(fresh)), {})
        self.assertFalse(ce.register_page_keys("sess-1", fresh, {"c0": key}))

    def test_colliding_map_is_dropped(self):
        a = page_key(hash_value="sha256:aaaaaaaa")
        b = page_key(ref="tool:other()", hash_value="sha256:bbbbbbbb")
        with mock.patch.object(ce._page_key, "page_id", return_value="sha256:" + "0" * 64):
            self.assertEqual(ce._validated_page_keys({"c0": a, "c1": b}), {})
            # A later duplicate of a collided key must not re-enter the map.
            self.assertEqual(ce._validated_page_keys({"c0": a, "c1": b, "c2": a}), {})

    def test_override_cannot_introduce_foreign_page_keys(self):
        ce.register_session_context(self.ctx)
        own = page_key(hash_value="sha256:aaaaaaaa")
        foreign = page_key(ref="tool:foreign()", hash_value="sha256:bbbbbbbb")
        self.assertTrue(ce.register_page_keys("sess-1", self.ctx, {"c0": own}))
        valid = sc.parse_session_context(self.ctx)
        self.assertEqual(ce._registered_page_keys(valid, {"c0": own, "foreign": foreign}),
                         {"c0": own})

    def test_page_key_documents_are_stripped_before_sidecar_state(self):
        secret = "SECRET_RAW_REF_probe_zzz_123"
        key = page_key(ref=secret)
        payload = {"droppedPages": [{"ids": ["x"], "pageKey": key}],
                   "removed": [{"tokens": 1, "pageKey": key}]}
        self.assertNotIn("pageKey", json.dumps(live._without_page_keys(payload)))
        self.assertNotIn(secret, json.dumps(live._without_page_keys(payload)))

    def test_exact_key_reaches_plan_observer(self):
        ce.register_session_context(self.ctx)
        keys = {f"c{i}": page_key(ref=f"tool:read_file(path=\"f{i}.md\")",
                                 hash_value=f"sha256:{i:08x}") for i in range(10)}
        self.assertTrue(ce.register_page_keys("sess-1", self.ctx, keys))
        engine = ce.build_engine(v_budget=1000)
        engine.clear_all_observers()
        seen = []
        engine.set_observer("sess-1", lambda payload: None,
                            lambda payload, session_id=None, session_context=None:
                            seen.append(payload), session_key=sc.session_key(self.ctx))
        engine.select_context(_messages(), session_id="sess-1", session_context=self.ctx)
        carried = [page.get("pageKey") for payload in seen
                   for page in payload.get("droppedPages", []) if page.get("pageKey")]
        self.assertTrue(carried)
        for value in carried:
            self.assertIsNotNone(pk.parse_page_key(value))


if __name__ == "__main__":
    unittest.main()
