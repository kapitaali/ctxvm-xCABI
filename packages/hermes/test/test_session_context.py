"""Contract tests for `ctxvm-session-context/v1`, capabilities and the capability probe (Step 1)."""

import json
import sys
import unittest
from pathlib import Path

_HERMES = Path(__file__).resolve().parents[1]
for path in (str(_HERMES), str(_HERMES / "src"), str(_HERMES / "live")):
    if path not in sys.path:
        sys.path.insert(0, path)

# The plugin's own suite runs without the Hermes host: install the ABC it imports.
if "agent.context_engine" not in sys.modules:
    import types
    from abc import ABC, abstractmethod

    _agent = types.ModuleType("agent")
    _agent.__path__ = []
    _ce = types.ModuleType("agent.context_engine")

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
        def compress(self, messages, current_tokens=None, focus_topic=None, force=False,
                     memory_context=""): ...

        def select_context(self, request_messages, **kwargs):
            return None

        def get_status(self):
            last_prompt = max(self.last_prompt_tokens, 0)
            return {
                "last_prompt_tokens": last_prompt,
                "threshold_tokens": self.threshold_tokens,
                "context_length": self.context_length,
                "usage_percent": min(100, last_prompt / self.context_length * 100)
                if self.context_length else 0,
                "compression_count": self.compression_count,
            }

        def on_session_reset(self):
            self.last_prompt_tokens = 0
            self.compression_count = 0

        def bind_session_state(self, **kwargs):
            return None

    _ce.ContextEngine = _Host
    sys.modules["agent"] = _agent
    sys.modules["agent.context_engine"] = _ce

from live import session_context as sc

CONFIG_HASH = "sha256:" + "0" * 64


def context(**over):
    value = {
        "schema": sc.SESSION_CONTEXT_SCHEMA,
        "session_id": "sess-1",
        "profile_id": "default",
        "run_id": None,
        "generation": 1,
        "fencing_token": None,
        "effective_config_hash": CONFIG_HASH,
    }
    value.update(over)
    return value


def capability(**over):
    value = {
        "schema": sc.HOST_CAPABILITIES_SCHEMA,
        "host_build": "git:" + "a" * 40,
        "contract_version": "1.0.0",
        "resolved_at": "2026-11-29T12:00:00.000Z",
        "select_context_session_id": "supported",
        "hook_timeout_ms": 30000,
        "hook_dispatch_mode": "bounded_worker",
        "trace_dir_binding": "supported",
        "observer_lifecycle": "supported",
        "structured_status": "unknown",
        "experiment_lease": "unsupported",
    }
    value.update(over)
    return value


def checks(status="pass"):
    return [{"id": name, "status": status} for name in sc.PROBE_CHECK_IDS]


class SessionContextValueTests(unittest.TestCase):
    def test_exact_field_set_and_round_trip(self):
        parsed = sc.parse_session_context(context())
        assert parsed is not None
        self.assertEqual(set(parsed.as_dict()), {
            "schema", "session_id", "profile_id", "run_id", "generation", "fencing_token",
            "effective_config_hash"})
        self.assertEqual(sc.canonical_session_context(parsed), context())

    def test_field_set_is_exact(self):
        self.assertIsNone(sc.parse_session_context(context(extra=1)))
        missing = context()
        missing.pop("generation")
        self.assertIsNone(sc.parse_session_context(missing))
        self.assertIsNone(sc.parse_session_context("not a mapping"))
        self.assertIsNone(sc.parse_session_context(None))

    def test_schema_const(self):
        self.assertIsNone(sc.parse_session_context(context(schema="ctxvm-session-context/v2")))

    def test_generation_and_fencing_bounds(self):
        for good in (1, 2 ** 63 - 1):
            self.assertIsNotNone(sc.parse_session_context(context(generation=good)))
        for bad in (0, -1, 2 ** 63, True, False, 1.0, "1", None):
            self.assertIsNone(sc.parse_session_context(context(generation=bad)), bad)

    def test_lease_binding_consistency(self):
        run = "sha256:" + "b" * 32
        self.assertIsNone(sc.parse_session_context(context(run_id=run)))
        self.assertIsNone(sc.parse_session_context(context(fencing_token=1)))
        ok = context(run_id=run, fencing_token=2 ** 63 - 1)
        self.assertIsNotNone(sc.parse_session_context(ok))
        for bad in (0, -1, 2 ** 63, True, "1"):
            self.assertIsNone(sc.parse_session_context(context(run_id=run, fencing_token=bad)), bad)

    def test_run_id_grammar(self):
        for bad in ("sha256:" + "b" * 31, "sha256:" + "B" * 32, "b" * 32, 7):
            self.assertIsNone(sc.parse_session_context(context(run_id=bad, fencing_token=1)), bad)

    def test_config_hash_grammar(self):
        for bad in ("sha256:" + "0" * 63, "0" * 64, None, 1):
            self.assertIsNone(sc.parse_session_context(context(effective_config_hash=bad)), bad)

    def test_id_normalization_is_nfc(self):
        decomposed = "e\u0301"
        parsed = sc.parse_session_context(context(session_id=decomposed))
        assert parsed is not None
        self.assertEqual(parsed.session_id, "\u00e9")

    def test_id_boundaries(self):
        self.assertIsNotNone(sc.parse_session_context(context(profile_id="a" * 256)))
        self.assertIsNone(sc.parse_session_context(context(profile_id="a" * 257)))
        self.assertIsNone(sc.parse_session_context(context(profile_id="")))
        # 256 UTF-8 bytes, not 256 code points.
        self.assertIsNone(sc.parse_session_context(context(profile_id="\u00e9" * 129)))

    def test_id_rejections(self):
        for bad in (" a", "a ", "a/b", "a\\b", ".", "..", "a\x00b", "a\nb", 7, None, b"a",
                    "a\ud800"):
            self.assertIsNone(sc.normalize_context_id(bad), repr(bad))
            self.assertIsNone(sc.parse_session_context(context(session_id="ok", profile_id=bad)) if bad != "ok"
                              else None)

    def test_canonical_bytes_and_digest_vectors(self):
        value = {"a": 1, "b": [True, None], "z": "\u00e4"}
        self.assertEqual(sc.canonical_json_bytes(value), b'{"a":1,"b":[true,null],"z":"\xc3\xa4"}')
        self.assertEqual(
            sc.digest(value),
            "sha256:0ce0693c2b376460fe81e2944ea8977c30788526076cc9cd168f76824968a018")

    def test_canonical_form_rejects_floats_and_non_string_keys(self):
        with self.assertRaises(sc.SessionContextError):
            sc.canonical_json_bytes({"a": 1.5})
        with self.assertRaises(sc.SessionContextError):
            sc.canonical_json_bytes({1: "a"})

    def test_canonical_json_rejects_nested_floats_and_non_string_keys(self):
        for value in ({"a": [1.5]}, {"a": [{1: "x"}]}, [{"a": [1.0]}], {"a": {"b": [float("nan")]}}):
            with self.assertRaises(sc.SessionContextError):
                sc.canonical_json_bytes(value)

    def test_duplicate_keys_are_rejected_at_the_parse_boundary(self):
        with self.assertRaises(sc.SessionContextError):
            sc.load_json_strict('{"a":1,"a":2}')
        with self.assertRaises(sc.SessionContextError):
            sc.load_json_strict('{"a":{"b":1,"b":2}}')
        self.assertIsNone(sc.parse_session_context('{"a":1,"a":2}'))
        duplicate = ('{"schema":"ctxvm-session-context/v1","schema":"ctxvm-session-context/v1",'
                     '"session_id":"s","profile_id":"p","run_id":null,"generation":1,'
                     '"fencing_token":null,"effective_config_hash":"sha256:' + "0" * 64 + '"}')
        self.assertIsNone(sc.parse_session_context(duplicate))

    def test_lone_surrogate_object_keys_are_rejected(self):
        for text in ('{"\\ud800":1}', '{"outer":[{"\\udfff":2}]}', '{"a":{"\\ud800":1}}'):
            with self.assertRaises(sc.SessionContextError):
                sc.load_json_strict(text)

    def test_b5_grammars_reject_trailing_lf_and_nfd_profile(self):
        base = {
            "session_context_schema": sc.SESSION_CONTEXT_SCHEMA,
            "host_capability_schema": sc.HOST_CAPABILITIES_SCHEMA,
            "resolver_version": "1.0.0",
            "host_build": "git:" + "a" * 40,
            "plugin_version": "0.13.44",
            "profile_id": "default",
            "engine": "ctxvm",
            "budget_tokens": 24000,
            "selection_mode": "fresh",
            "shadow_selection": False,
            "stub_mode": "off",
            "trace_dir_id": "sha256:" + "b" * 64,
            "hook_timeout_ms": 30000,
            "hook_dispatch_mode": "bounded_worker",
            "fallback_provider_digest": None,
            "fallback_model_digest": None,
        }
        for over in ({"resolver_version": "1.0.0\n"}, {"host_build": "git:" + "a" * 40 + "\n"},
                     {"plugin_version": "0.13.44\n"}, {"profile_id": "e\u0301"}):
            self.assertIsNone(sc.parse_effective_config_values({**base, **over}), over)
        self.assertIsNotNone(sc.parse_effective_config_values(base))
        self.assertIsNone(sc.parse_effective_config_values({**base, "hook_timeout_ms": 0}))
        self.assertIsNotNone(sc.parse_effective_config_values(
            {**base, "hook_timeout_ms": 0, "hook_dispatch_mode": "inline"}))

    def test_timestamps_are_real_calendar_times(self):
        for bad in ("2026-99-99T99:99:99.999Z", "2026-02-30T00:00:00.000Z",
                    "2026-11-29T24:00:00.000Z", "2026-11-29T12:60:00.000Z",
                    "2026-11-29T12:00:00Z"):
            self.assertFalse(sc.valid_timestamp(bad), bad)
            self.assertIsNone(sc.parse_host_capabilities(capability(resolved_at=bad)), bad)
        self.assertTrue(sc.valid_timestamp("2026-02-28T23:59:59.999Z"))

    def test_session_key_and_context_hash_vectors(self):
        parsed = sc.parse_session_context(context())
        self.assertEqual(sc.session_key(parsed),
                         "sha256:bc05fe5e009e8ee2ee1fe29bfba101c9f32577d9ad165f495fe4a635996fa539")
        self.assertEqual(sc.session_context_hash(parsed),
                         "sha256:d95585f08febb80fdfa413f75f726dff855f58ec1e6cdb37f5b89732b5932087")

    def test_context_hash_binds_every_field(self):
        base = sc.session_context_hash(context())
        variants = [context(run_id="sha256:" + "b" * 32, fencing_token=1),
                    context(generation=2), context(effective_config_hash="sha256:" + "1" * 64),
                    context(session_id="sess-2"), context(profile_id="other")]
        hashes = {base} | {sc.session_context_hash(item) for item in variants}
        self.assertEqual(len(hashes), 1 + len(variants))
        # A tampered stored hash is visible as a different context hash, never repaired.
        tampered = sc.parse_session_context(context(effective_config_hash="sha256:" + "1" * 64))
        self.assertNotEqual(sc.session_context_hash(tampered), base)

    def test_session_context_instance_is_revalidated_not_trusted(self):
        forged = sc.SessionContext(session_id="s", profile_id="p", run_id=None,
                                   generation=True, fencing_token=None,
                                   effective_config_hash="sha256:" + "0" * 64)
        self.assertIsNone(sc.parse_session_context(forged))
        with self.assertRaises(sc.SessionContextError):
            sc.canonical_session_context(forged)

    def test_trailing_lf_is_rejected_by_every_grammar(self):
        run = "sha256:" + "a" * 32 + "\n"
        self.assertIsNone(sc.parse_session_context(context(run_id=run, fencing_token=1)))
        self.assertIsNone(sc.parse_session_context(
            context(effective_config_hash="sha256:" + "0" * 64 + "\n")))
        self.assertIsNone(sc.parse_host_capabilities(capability(host_build="git:" + "a" * 40 + "\n")))
        self.assertIsNone(sc.parse_host_capabilities(capability(contract_version="1.0.0\n")))
        probe = sc.build_capability_probe(capability(), checks(), b"R", b"R",
                                          "2026-11-29T12:00:01.000Z")
        forged = dict(probe, request_before_sha256=probe["request_before_sha256"] + "\n")
        core = dict(forged)
        core.pop("probe_id")
        core.pop("tested_at")
        forged["probe_id"] = sc.digest(core)
        self.assertIsNone(sc.parse_capability_probe(forged, capability()))

    def test_validate_generation(self):
        parsed = sc.parse_session_context(context(generation=7))
        self.assertTrue(sc.validate_generation(parsed, 7))
        self.assertFalse(sc.validate_generation(parsed, 8))
        self.assertFalse(sc.validate_generation(parsed, None))
        self.assertFalse(sc.validate_generation(parsed, True))
        self.assertFalse(sc.validate_generation(None, 7))


class EffectiveConfigTests(unittest.TestCase):
    def values(self, **over):
        value = {
            "session_context_schema": sc.SESSION_CONTEXT_SCHEMA,
            "host_capability_schema": sc.HOST_CAPABILITIES_SCHEMA,
            "resolver_version": sc.RESOLVER_VERSION,
            "host_build": "git:" + "a" * 40,
            "plugin_version": "0.13.42",
            "profile_id": "default",
            "engine": "ctxvm",
            "budget_tokens": 32000,
            "selection_mode": "fresh",
            "shadow_selection": False,
            "stub_mode": "off",
            "trace_dir_id": "sha256:" + "b" * 64,
            "hook_timeout_ms": 30000,
            "hook_dispatch_mode": "bounded_worker",
            "fallback_provider_digest": None,
            "fallback_model_digest": None,
        }
        value.update(over)
        return value

    def test_exact_fields_and_order(self):
        ordered = sc.parse_effective_config_values(self.values())
        assert ordered is not None
        self.assertEqual(tuple(ordered), sc.EFFECTIVE_CONFIG_FIELDS)
        self.assertEqual(len(ordered), 16)

    def test_hash_is_stable_and_order_independent(self):
        first = sc.effective_config_hash(self.values())
        second = sc.effective_config_hash(dict(reversed(list(self.values().items()))))
        assert first is not None and second is not None
        self.assertEqual(first, second)
        self.assertRegex(first, r"^sha256:[0-9a-f]{64}$")
        self.assertNotEqual(first, sc.effective_config_hash(self.values(budget_tokens=1)))

    def test_value_rejections(self):
        for over in ({"budget_tokens": 0}, {"budget_tokens": 2 ** 31}, {"budget_tokens": True},
                     {"selection_mode": "later"}, {"engine": "other"}, {"shadow_selection": 1},
                     {"stub_mode": "on"}, {"hook_timeout_ms": -1}, {"hook_timeout_ms": 2 ** 31},
                     {"hook_dispatch_mode": "thread"}, {"resolver_version": "1.0"},
                     {"host_build": "git:" + "A" * 40}, {"trace_dir_id": None},
                     {"fallback_provider_digest": "sha256:" + "c" * 63}):
            self.assertIsNone(sc.parse_effective_config_values(self.values(**over)), over)
        missing = self.values()
        missing.pop("budget_tokens")
        self.assertIsNone(sc.parse_effective_config_values(missing))


class CapabilityAndProbeTests(unittest.TestCase):
    def test_capability_object_exact(self):
        self.assertIsNotNone(sc.parse_host_capabilities(capability()))
        self.assertIsNone(sc.parse_host_capabilities(capability(extra=1)))
        self.assertIsNone(sc.parse_host_capabilities(capability(select_context_session_id="yes")))
        self.assertIsNone(sc.parse_host_capabilities(capability(hook_timeout_ms=2 ** 31)))
        self.assertIsNone(sc.parse_host_capabilities(capability(hook_timeout_ms=True)))
        self.assertIsNone(sc.parse_host_capabilities(capability(resolved_at="2026-11-29T12:00:00Z")))
        self.assertIsNone(sc.parse_host_capabilities(capability(host_build="a" * 40)))

    def test_capability_hash_binds_matrix_but_not_resolved_at(self):
        base = sc.capability_hash(capability())
        self.assertEqual(base, sc.capability_hash(capability(
            resolved_at="2026-11-29T12:00:01.000Z")))
        self.assertNotEqual(base, sc.capability_hash(capability(structured_status="supported")))

    def test_probe_pass_and_determinism(self):
        first = sc.build_capability_probe(capability(), checks(), b"REQUEST", b"REQUEST",
                                          "2026-11-29T12:00:01.000Z")
        second = sc.build_capability_probe(capability(), checks(), b"REQUEST", b"REQUEST",
                                           "2026-11-29T12:00:02.000Z")
        self.assertEqual(first["result"], "pass")
        self.assertEqual(first["probe_id"], second["probe_id"])
        self.assertEqual(first["request_before_sha256"], first["request_after_sha256"])
        self.assertEqual(first["capability_hash"], sc.capability_hash(capability()))
        self.assertIsNotNone(sc.parse_capability_probe(first, capability()))

    def test_probe_fails_on_request_mutation_or_a_failed_check(self):
        mutated = sc.build_capability_probe(capability(), checks(), b"REQUEST", b"REQUEST-X",
                                            "2026-11-29T12:00:01.000Z")
        self.assertEqual(mutated["result"], "fail")
        self.assertIsNotNone(sc.parse_capability_probe(mutated, capability()))
        failed = sc.build_capability_probe(capability(), checks("fail"), b"R", b"R",
                                           "2026-11-29T12:00:01.000Z")
        self.assertEqual(failed["result"], "fail")

    def test_forged_capability_hash_with_recomputed_probe_id_is_rejected(self):
        probe = sc.build_capability_probe(capability(), checks(), b"R", b"R",
                                          "2026-11-29T12:00:01.000Z")
        forged = dict(probe)
        forged["capability_hash"] = "sha256:" + "9" * 64
        core = dict(forged)
        core.pop("probe_id")
        core.pop("tested_at")
        forged["probe_id"] = sc.digest(core)
        self.assertIsNone(sc.parse_capability_probe(forged, capability()))
        # The validator refuses to run without a trusted capability object.
        self.assertIsNone(sc.parse_capability_probe(probe))
        self.assertIsNotNone(sc.parse_capability_probe(probe, capability()))

    def test_parser_rejects_unsorted_checks_and_builder_canonicalizes(self):
        probe = sc.build_capability_probe(capability(), list(reversed(checks())), b"R", b"R",
                                          "2026-11-29T12:00:01.000Z")
        self.assertEqual([entry["id"] for entry in probe["checks"]], sorted(sc.PROBE_CHECK_IDS))
        unsorted_probe = dict(probe, checks=list(reversed(probe["checks"])))
        core = dict(unsorted_probe)
        core.pop("probe_id")
        core.pop("tested_at")
        unsorted_probe["probe_id"] = sc.digest(core)
        self.assertIsNone(sc.parse_capability_probe(unsorted_probe, capability()))

    def test_probe_checks_are_mandatory_and_sorted(self):
        probe = sc.build_capability_probe(capability(), list(reversed(checks())), b"R", b"R",
                                          "2026-11-29T12:00:01.000Z")
        ids = [entry["id"] for entry in probe["checks"]]
        self.assertEqual(ids, sorted(sc.PROBE_CHECK_IDS))
        self.assertEqual(len(ids), 8)
        for bad in (checks()[:-1], checks() + [checks()[0]], [{"id": "request_neutrality"}]):
            with self.assertRaises(sc.SessionContextError):
                sc.build_capability_probe(capability(), bad, b"R", b"R", "2026-11-29T12:00:01.000Z")

    def test_emitted_probe_tampering_is_rejected(self):
        probe = sc.build_capability_probe(capability(), checks(), b"R", b"R",
                                          "2026-11-29T12:00:01.000Z")
        for key, value in (("probe_id", "sha256:" + "0" * 64),
                           ("result", "fail"), ("capability_hash", "sha256:" + "1" * 64),
                           ("checks", [])):
            tampered = dict(probe)
            tampered[key] = value
            self.assertIsNone(sc.parse_capability_probe(tampered, capability()), key)
        self.assertIsNone(sc.parse_capability_probe({**probe, "extra": 1}, capability()))
        self.assertIsNone(sc.parse_capability_probe(
            json.loads(json.dumps({**probe, "result": "fail"})), capability()))


class RuntimeRegistryTests(unittest.TestCase):
    """The plugin's explicit `register_session_context` CAS and emission validation (§2.1)."""

    def setUp(self):
        import tempfile
        import types
        from live import context_engine as ce
        self.ce = ce
        ce.clear_all_session_contexts()
        self.home = tempfile.mkdtemp(prefix="ctxvm-ctx-home-")
        self._saved_policy = getattr(ce, "_POLICY_MOD", None)
        policy = {"engine": "ctxvm", "budget": 24000, "budgetSource": "settings",
                  "profile": "w8-shadow", "arm": "paged", "home": self.home,
                  "selectionMode": "fresh", "selectionModeSource": "default",
                  "stubDropped": "off", "stubDroppedSource": "default",
                  "shadowSelection": False, "shadowSelectionSource": "default"}
        ce._POLICY_MOD = types.SimpleNamespace(policy=lambda: dict(policy))

    def tearDown(self):
        self.ce.clear_all_session_contexts()
        if self._saved_policy is None:
            if hasattr(self.ce, "_POLICY_MOD"):
                del self.ce._POLICY_MOD
        else:
            self.ce._POLICY_MOD = self._saved_policy

    def ctx(self, **over):
        over.setdefault("generation", 1)
        return context(**over)

    def test_register_absent_is_accepted(self):
        self.assertEqual(self.ce.register_session_context(self.ctx()), "registered")
        self.assertEqual(self.ce.current_session_context("sess-1")["generation"], 1)

    def test_register_identical_is_idempotent(self):
        self.ce.register_session_context(self.ctx())
        self.assertEqual(self.ce.register_session_context(self.ctx()), "idempotent")

    def test_register_higher_generation_replaces(self):
        self.ce.register_session_context(self.ctx(generation=1))
        self.assertEqual(self.ce.register_session_context(self.ctx(generation=2)), "replaced")
        self.assertEqual(self.ce.current_session_context("sess-1")["generation"], 2)

    def test_register_lower_generation_is_stale(self):
        self.ce.register_session_context(self.ctx(generation=2))
        with self.assertRaises(self.ce.SessionContextRejected) as caught:
            self.ce.register_session_context(self.ctx(generation=1))
        self.assertEqual(caught.exception.reason, "stale_session_context")

    def test_register_same_generation_conflict(self):
        self.ce.register_session_context(self.ctx(generation=2))
        with self.assertRaises(self.ce.SessionContextRejected) as caught:
            self.ce.register_session_context(self.ctx(generation=2,
                                                     effective_config_hash="sha256:" + "1" * 64))
        self.assertEqual(caught.exception.reason, "session_context_conflict")

    def test_register_malformed_fails_closed(self):
        for bad in (None, {}, {**self.ctx(), "generation": True}, "ctx"):
            with self.assertRaises(self.ce.SessionContextRejected) as caught:
                self.ce.register_session_context(bad)
            self.assertEqual(caught.exception.reason, "malformed_session_context")
        self.assertIsNone(self.ce.current_session_context("sess-1"))

    def test_select_context_does_not_register(self):
        engine = self.ce.build_engine(v_budget=24000)
        engine.select_context(_messages(), session_id="sess-1", session_context=self.ctx())
        self.assertIsNone(self.ce.current_session_context("sess-1"))

    def test_emission_delivers_the_registered_context_only(self):
        engine = self.ce.build_engine(v_budget=24000)
        self.ce.register_session_context(self.ctx())
        seen = {"plan": [], "evict": []}

        def plan(payload, session_id=None, session_context=None):
            seen["plan"].append(session_context)

        def evict(payload, session_id=None, session_context=None):
            seen["evict"].append(session_context)

        engine.set_observer("sess-1", evict, plan)
        engine.select_context(_messages(), session_id="sess-1", session_context=self.ctx())
        self.assertTrue(seen["evict"], "a dropping selection must reach the eviction callback")
        for received in seen["plan"] + seen["evict"]:
            self.assertIsNotNone(received)
            self.assertEqual(received["generation"], 1)
            self.assertEqual(received["schema"], "ctxvm-session-context/v1")

    def test_emission_without_registration_names_nothing(self):
        engine = self.ce.build_engine(v_budget=24000)
        seen = []
        engine.set_observer("sess-1",
                            lambda p, session_id=None, session_context=None: seen.append(session_context),
                            lambda p, session_id=None, session_context=None: seen.append(session_context))
        engine.select_context(_messages(), session_id="sess-1", session_context=self.ctx(generation=3))
        self.assertTrue(seen)
        self.assertTrue(all(item is None for item in seen))

    def test_emission_with_stale_generation_delivers_nothing(self):
        engine = self.ce.build_engine(v_budget=24000)
        self.ce.register_session_context(self.ctx(generation=2))
        seen = []
        engine.set_observer("sess-1",
                            lambda p, session_id=None, session_context=None: seen.append(session_context),
                            lambda p, session_id=None, session_context=None: seen.append(session_context))
        engine.select_context(_messages(), session_id="sess-1", session_context=self.ctx(generation=1))
        self.assertTrue(seen)
        self.assertTrue(all(item is None for item in seen))

    def test_control_shadow_emission_delivers_the_context(self):
        engine = self.ce.build_engine(v_budget=24000)
        self.ce.register_session_context(self.ctx())
        seen = []
        engine.set_observer("sess-1", lambda p: None,
                            lambda p, session_id=None, session_context=None: seen.append(session_context))
        engine._emit_shadow_plan(_messages(), {"engine": "compressor", "home": "/nonexistent"},
                                 applied=False, session_id="sess-1", session_context=self.ctx())
        self.assertTrue(seen)
        self.assertEqual(seen[0]["generation"], 1)

    def test_clear_session_context(self):
        self.ce.register_session_context(self.ctx())
        self.assertTrue(self.ce.clear_session_context("sess-1"))
        self.assertIsNone(self.ce.current_session_context("sess-1"))
        self.assertFalse(self.ce.clear_session_context("sess-1"))

    def test_validated_cleanup_rejects_a_stale_generation(self):
        self.assertEqual(self.ce.register_session_context(self.ctx(generation=1)), "registered")
        self.assertEqual(self.ce.register_session_context(self.ctx(generation=2)), "replaced")
        self.assertFalse(self.ce.clear_validated_session_partition("sess-1", self.ctx(generation=1)))
        self.assertEqual(self.ce.current_session_context("sess-1")["generation"], 2)
        self.assertTrue(self.ce.clear_validated_session_partition("sess-1", self.ctx(generation=2)))
        self.assertIsNone(self.ce.current_session_context("sess-1"))


    def test_cross_profile_same_session_id_is_partitioned(self):
        self.assertEqual(self.ce.register_session_context(self.ctx(profile_id="profile-a")),
                         "registered")
        self.assertEqual(self.ce.register_session_context(self.ctx(profile_id="profile-b")),
                         "registered")
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "profile-a"))
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "profile-b"))
        self.assertIsNone(self.ce.current_session_context("sess-1"), "ambiguous without a profile")
        self.assertTrue(self.ce.clear_session_context("sess-1", "profile-a"))
        self.assertIsNone(self.ce.current_session_context("sess-1", "profile-a"))
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "profile-b"))

    def test_registration_is_atomic_under_forced_concurrency(self):
        import threading
        for _ in range(200):
            self.ce.clear_all_session_contexts()
            barrier = threading.Barrier(2)
            results = []
            errors = []

            def worker(generation):
                barrier.wait()
                try:
                    results.append(self.ce.register_session_context(
                        self.ctx(generation=generation)))
                except Exception as exc:  # noqa: BLE001 - recorded, asserted below
                    errors.append(getattr(exc, "reason", None) or type(exc).__name__)

            threads = [threading.Thread(target=worker, args=(g,)) for g in (1, 2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(results.count("registered"), 1, (results, errors))
            self.assertTrue(set(errors) <= {"stale_session_context"}, (results, errors))
            self.assertTrue(set(results) <= {"registered", "replaced"}, (results, errors))
            self.assertEqual(self.ce.current_session_context("sess-1")["generation"], 2)


    def test_committed_probe_generator_is_deterministic(self):
        import importlib.util
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location(
            "ctxvm_probe_generator", root / "tools" / "emit_capability_probe.py")
        generator = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        import sys
        sys.modules["ctxvm_probe_generator"] = generator
        spec.loader.exec_module(generator)
        vector = (root / "test" / "vectors" / "capability-probe-request.json").read_bytes()
        self.assertFalse(vector.endswith(b"\n"))
        first = generator.build(capability(), vector, "2026-11-29T12:00:01.000Z", sc)
        second = generator.build(capability(), vector, "2026-11-29T12:00:02.000Z", sc)
        self.assertEqual(first["probe_id"], second["probe_id"])
        self.assertEqual(first["request_before_sha256"], sc.digest_bytes(vector))
        self.assertIsNotNone(sc.parse_capability_probe(first, capability()))

    def test_context_bearing_delivery_is_partitioned_by_session_key(self):
        from live import context_engine as ce
        ce.clear_all_session_contexts()
        a = self.ctx(profile_id="profile-a")
        b = self.ctx(profile_id="profile-b")
        ce.register_session_context(a)
        ce.register_session_context(b)
        key_a = sc.session_key(a)
        key_b = sc.session_key(b)
        seen_a, seen_b = [], []

        def plan_a(payload, session_id=None, session_context=None):
            seen_a.append(session_context)

        def plan_b(payload, session_id=None, session_context=None):
            seen_b.append(session_context)

        engine = ce.build_engine(v_budget=24000)
        engine.set_observer("sess-1", lambda p: None, plan_a, session_key=key_a)
        engine.set_observer("sess-1", lambda p: None, plan_b, session_key=key_b)
        pol = {"engine": "compressor", "home": "/nonexistent"}
        engine._emit_shadow_plan(_messages(), pol, applied=False, session_id="sess-1",
                                 session_context=a)
        self.assertEqual(len(seen_a), 1)
        self.assertEqual(seen_b, [])
        engine._emit_shadow_plan(_messages(), pol, applied=False, session_id="sess-1",
                                 session_context=b)
        self.assertEqual(len(seen_b), 1)
        self.assertIsNone(engine._observer_for("plan", "sess-1"), "ambiguous raw id is fail-closed")
        self.assertIs(engine._observer_for("plan", "sess-1", session_key=key_a), plan_a)
        ce.clear_all_session_contexts()

    def test_nfd_profile_lookup_is_normalized(self):
        from live import context_engine as ce
        ce.clear_all_session_contexts()
        self.assertEqual(ce.register_session_context(
            self.ctx(profile_id="\u00e9")), "registered")
        self.assertIsNotNone(ce.current_session_context("sess-1", "e\u0301"))
        ce.clear_all_session_contexts()


    def test_nfd_session_id_contextual_lookup_validate_clear(self):
        from live import context_engine as ce
        ce.clear_all_session_contexts()
        nfd = "e\u0301"
        nfc = "\u00e9"
        context_nfd = self.ctx(session_id=nfd)
        self.assertEqual(ce.register_session_context(context_nfd), "registered")
        stored = ce.current_session_context(nfd, "default")
        self.assertIsNotNone(stored)
        self.assertEqual(stored["session_id"], nfc)
        self.assertIsNotNone(ce.validate_session_context(nfd, stored))
        self.assertTrue(ce.clear_session_context(nfd, "default"))
        self.assertIsNone(ce.current_session_context(nfd, "default"))
        ce.clear_all_session_contexts()

    def test_context_free_end_does_not_clear_another_profile(self):
        from live import context_engine as ce
        ce.clear_all_session_contexts()
        a = self.ctx(profile_id="profile-a")
        b = self.ctx(profile_id="profile-b")
        ce.register_session_context(a)
        ce.register_session_context(b)
        key_a = sc.session_key(a)
        key_b = sc.session_key(b)
        engine = ce.build_engine(v_budget=24000)
        engine.set_observer("sess-1", lambda p: None, lambda p: None, session_key=key_a)
        engine.set_observer("sess-1", lambda p: None, lambda p: None, session_key=key_b)
        # Context-free cleanup: ambiguous raw id must change nothing.
        self.assertFalse(ce.clear_session_context("sess-1"))
        self.assertFalse(engine.clear_observer("sess-1"))
        self.assertIsNotNone(ce.current_session_context("sess-1", "profile-a"))
        self.assertIsNotNone(ce.current_session_context("sess-1", "profile-b"))
        # A keyed cleanup removes exactly one profile.
        self.assertTrue(ce.clear_session_context("sess-1", "profile-a"))
        self.assertIsNone(ce.current_session_context("sess-1", "profile-a"))
        self.assertIsNotNone(ce.current_session_context("sess-1", "profile-b"))
        ce.clear_all_session_contexts()


class LifecycleCleanupTests(unittest.TestCase):
    """Per-turn end keeps identity; finalize clears the exact validated partition."""

    def setUp(self):
        import tempfile
        import live
        from live import context_engine as ce
        self.live = live
        self.ce = ce
        live._clear_env_for_tests()
        ce.clear_all_session_contexts()
        self.home = tempfile.mkdtemp(prefix="ctxvm-life-")

    def tearDown(self):
        self.ce.clear_all_session_contexts()
        self.live._clear_env_for_tests()

    def _ctx_obj(self, **over):
        over.setdefault("generation", 1)
        return context(**over)

    def _register_live(self):
        import os
        from unittest import mock

        class Ctx:
            def __init__(self):
                self.hooks = {}
                self.commands = {}

            def register_hook(self, name, cb):
                self.hooks[name] = cb
                return lambda: None

            def on_unload(self, cb):
                return None

            def register_command(self, name, cb, description=""):
                self.commands[name] = cb
                return None

            def get_config(self, key):
                return None

            def register_context_engine(self, engine):
                self.engine = engine

        env = mock.patch.dict(os.environ, {
            "HERMES_HOME": self.home,
            "CTXVM_FEATURES": "trace",
            "CTXVM_TRACE_DIR": os.path.join(self.home, "traces"),
        })
        env.start()
        self.addCleanup(env.stop)
        ctx = Ctx()
        self.live.register(ctx)
        return ctx

    def test_per_turn_end_keeps_the_context_and_turn_two_validates(self):
        ctx = self._register_live()
        value = self._ctx_obj()
        ctx.hooks["on_session_start"](session_id="sess-1", model="m", provider="p",
                                      session_context=value)
        ctx.hooks["pre_llm_call"](session_id="sess-1", conversation_history=_messages(),
                                  session_context=value)
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "default"))
        ctx.hooks["on_session_end"](session_id="sess-1", messages=[], session_context=value)
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "default"),
                             "per-turn end must not delete session identity")
        self.assertIsNotNone(self.ce.validate_session_context("sess-1", value))
        engine = self.live._state().get("engine_obj")
        engine.select_context(_messages(), session_id="sess-1", session_context=value)

    def test_finalize_clears_only_a_validated_current_context(self):
        ctx = self._register_live()
        gen2 = self._ctx_obj(generation=2)
        self.ce.register_session_context(gen2)
        # stale generation-1 payload must not delete the generation-2 entry
        ctx.hooks["on_session_finalize"](session_id="sess-1",
                                         session_context=self._ctx_obj(generation=1))
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "default"))
        # malformed payload with only a profile must not delete anything
        ctx.hooks["on_session_finalize"](session_id="sess-1",
                                         session_context={"profile_id": "default"})
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "default"))
        ctx.hooks["on_session_finalize"](session_id="sess-1", session_context=gen2)
        self.assertIsNone(self.ce.current_session_context("sess-1", "default"))

    def test_context_free_finalize_is_ambiguous_and_keeps_both_profiles(self):
        self._register_live()
        a = self._ctx_obj(profile_id="profile-a")
        b = self._ctx_obj(profile_id="profile-b")
        self.ce.register_session_context(a)
        self.ce.register_session_context(b)
        ctx = self._register_live()
        ctx.hooks["on_session_finalize"](session_id="sess-1")
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "profile-a"))
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "profile-b"))

    def test_preturn_registration_covers_resume_without_session_start(self):
        ctx = self._register_live()
        value = self._ctx_obj()
        self.assertIsNone(self.ce.current_session_context("sess-1", "default"))
        ctx.hooks["pre_llm_call"](session_id="sess-1", conversation_history=_messages(),
                                  session_context=value)
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "default"))

    def test_engine_real_boundary_end_clears_validated_partition(self):
        self.ce.clear_all_session_contexts()
        value = self._ctx_obj()
        self.ce.register_session_context(value)
        engine = self.ce.build_engine(v_budget=24000)
        engine.clear_all_observers()
        key = sc.session_key(value)
        engine.set_observer("sess-1", lambda p: None, lambda p: None, session_key=key)
        engine.on_session_end("sess-1", [], session_context=value)
        self.assertIsNone(self.ce.current_session_context("sess-1", "default"))
        self.assertIsNone(engine._observer_for("plan", "sess-1"))

    def test_stale_pre_llm_context_does_not_install_observers(self):
        ctx = self._register_live()
        gen2 = self._ctx_obj(generation=2)
        self.ce.register_session_context(gen2)
        ctx.hooks["pre_llm_call"](session_id="sess-1", conversation_history=_messages(),
                                  session_context=self._ctx_obj(generation=1))
        engine = self.live._state().get("engine_obj")
        self.assertIsNone(engine._observer_for("plan", "sess-1"),
                          "a rejected pre-turn context must not install observers")
        self.assertIsNotNone(self.ce.current_session_context("sess-1", "default"))
        ctx.hooks["pre_llm_call"](session_id="sess-1", conversation_history=_messages(),
                                  session_context=gen2)
        self.assertIsNotNone(engine._observer_for(
            "plan", "sess-1", session_key=sc.session_key(gen2)))

    def test_malformed_supplied_profile_fails_closed(self):
        from live import context_engine as ce
        ce.clear_all_session_contexts()
        ce.register_session_context(self._ctx_obj(profile_id="profile-a"))
        for bad in ("a/b", "\ud800", "", ".", 7, None):
            self.assertIsNone(ce.current_session_context("sess-1", bad), bad)
        self.assertIsNotNone(ce.current_session_context("sess-1"))


def _messages():
    messages = [{"role": "system", "content": "sys"}, {"role": "user", "content": "go"}]
    for index in range(10):
        messages.append({"role": "assistant", "content": "", "tool_calls": [{
            "id": f"c{index}", "type": "function",
            "function": {"name": "read_file", "arguments": json.dumps({"path": f"n/f{index}.md"})}}]})
        messages.append({"role": "tool", "content": f"f{index}" + "." * 20000,
                         "tool_call_id": f"c{index}"})
    return messages


class ConfigFactsTests(unittest.TestCase):
    def test_engine_facts_are_the_contract_values(self):
        from live import context_engine as ce
        import live
        facts = ce.build_engine(v_budget=24000).ctxvm_config_facts()
        self.assertEqual(set(facts), {"plugin_version", "engine", "budget_tokens",
                                      "selection_mode", "shadow_selection", "stub_mode",
                                      "trace_dir_id"})
        self.assertEqual(facts["plugin_version"], live.PLUGIN_VERSION)
        self.assertEqual(facts["plugin_version"], ce.PLUGIN_VERSION)
        self.assertIn(facts["engine"], ("ctxvm", "compressor"))
        self.assertEqual(facts["selection_mode"], "fresh")
        self.assertIsInstance(facts["shadow_selection"], bool)
        self.assertIn(facts["stub_mode"], ("off", "recoverable"))
        self.assertRegex(facts["trace_dir_id"], r"^sha256:[0-9a-f]{64}$")


class LiveRegistrationTests(unittest.TestCase):
    """The live adapter registers at session start and clears on session end."""

    def setUp(self):
        import tempfile
        import live
        from live import context_engine as ce
        self.live = live
        self.ce = ce
        live._clear_env_for_tests()
        ce.clear_all_session_contexts()
        self.home = tempfile.mkdtemp(prefix="ctxvm-live-ctx-")

    def tearDown(self):
        self.ce.clear_all_session_contexts()
        self.live._clear_env_for_tests()

    def test_session_start_registers_and_session_end_clears(self):
        import os
        from unittest import mock

        class Ctx:
            def __init__(self):
                self.hooks = {}
                self.commands = {}

            def register_hook(self, name, cb):
                self.hooks[name] = cb
                return lambda: None

            def on_unload(self, cb):
                return None

            def register_command(self, name, cb, description=""):
                self.commands[name] = cb
                return None

            def get_config(self, key):
                return None

            def register_context_engine(self, engine):
                self.engine = engine

        with mock.patch.dict(os.environ, {"HERMES_HOME": self.home}):
            ctx = Ctx()
            self.live.register(ctx)
            ctx.hooks["on_session_start"](session_id="live-s", model="m", provider="p",
                                          session_context=context(session_id="live-s"))
            import sys
            engine = self.live._state().get("engine_obj")
            self.assertIsNotNone(engine, "register() must build the engine")
            module = sys.modules[type(engine).__module__]
            registered = module.current_session_context("live-s")
            self.assertIsNotNone(registered)
            self.assertEqual(registered["generation"], 1)
            ctx.hooks["on_session_finalize"](session_id="live-s",
                                             session_context=context(session_id="live-s"))
            self.assertIsNone(module.current_session_context("live-s"))
            # A missing engine object must not leave a validated partition behind.
            module.register_session_context(context(session_id="live-s"))
            self.live._state()["engine_obj"] = None
            ctx.hooks["on_session_finalize"](session_id="live-s",
                                             session_context=context(session_id="live-s"))
            self.assertIsNone(module.current_session_context("live-s"))


if __name__ == "__main__":
    unittest.main()
