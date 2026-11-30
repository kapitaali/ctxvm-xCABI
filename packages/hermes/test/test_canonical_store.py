"""Canonical store/writer regressions (`ctxvm-shadow-record/v1`, addenda D.1–D.4)."""

from __future__ import annotations

import errno
import fcntl
import json
import os
import sys
import threading
from pathlib import Path

import pytest

_HERMES = Path(__file__).resolve().parents[1]
for _path in (str(_HERMES), str(_HERMES / "src"), str(_HERMES / "live")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from shadow_schema import SCHEMA as INNER_SCHEMA  # noqa: E402

# Imported lazily: `context_engine` captures its host-ABC branch at import time, so importing it
# before `test_context_engine` installs its stub would leave `build_engine` permanently inert.
cs = ce = pk = sc = None


def _load():
    global cs, ce, pk, sc
    if cs is None:
        import canonical_store as _cs
        import context_engine as _ce
        import page_key as _pk
        import session_context as _sc
        cs, ce, pk, sc = _cs, _ce, _pk, _sc

CONFIG_HASH = "sha256:" + "0" * 64
ATTEMPT = "sha256:" + "c" * 64
SELECTION = "sha256:" + "a" * 64


def _context(profile="default", session="sess-1", generation=1, run_id=None, fencing=None):
    _load()
    return {
        "schema": sc.SESSION_CONTEXT_SCHEMA,
        "session_id": session,
        "profile_id": profile,
        "run_id": run_id,
        "generation": generation,
        "fencing_token": fencing,
        "effective_config_hash": CONFIG_HASH,
    }


def _page_key(ref="secret-ref"):
    _load()
    return pk.parse_page_key({"schema": pk.PAGE_KEY_SCHEMA, "logical_ref": ref,
                              "content_hash": "sha256:abcd1234"})


def _record(page_id=None, **over):
    record = {
        "schema": INNER_SCHEMA,
        "session_id": "sess-1",
        "turn": 1,
        "call_index": 0,
        "ts": "2026-11-30T00:00:00.000Z",
        "policy": {"name": "keep-law", "version": "1.0.0", "mode": "fresh"},
        "budget_tokens": 100,
        "resident_tokens": 50,
        "floor_tokens": 0,
        "dropped_tokens": 10,
        "dropped_pages": ([{"page_id": page_id, "tokens": 10, "kind": "tool_result"}]
                          if page_id else []),
        "repositioned_pages": [],
        "selection_hash": SELECTION,
        "prefix_hash": "sha256:" + "b" * 64,
        "trigger": None,
        "request_unchanged": True,
        "policy_applied": False,
    }
    record.update(over)
    return record


class _Base:
    def setup_method(self):
        _load()
        ce.clear_all_session_contexts()
        cs.reset_counters()
        self.context = _context()
        assert ce.register_session_context(self.context) == "registered"
        self.key = _page_key()
        assert ce.register_page_keys("sess-1", self.context, {"c1": self.key})
        self.page_id = pk.page_id(self.key)

    def teardown_method(self):
        ce.clear_all_session_contexts()
        cs.reset_counters()

    def write(self, root, **over):
        kwargs = dict(root=str(root), session_id="sess-1", session_context=self.context,
                      attempt_id=ATTEMPT, record=_record(self.page_id))
        kwargs.update(over)
        return cs.write_record(**kwargs)

    def files(self, root):
        return [Path(dp) / name for dp, _, names in os.walk(root) for name in names]


class TestEnvelope(_Base):
    def test_exact_fields_and_record_id_vector(self):
        envelope = cs.build_envelope(self.context, ATTEMPT, _record())
        assert set(envelope) == {
            "schema", "record_id", "attempt_id", "session_key", "session_context_hash",
            "generation", "run_id", "fencing_token", "record"}
        assert envelope["schema"] == cs.RECORD_SCHEMA
        assert envelope["record"] == _record()
        assert envelope["session_key"] == sc.session_key(self.context)
        assert envelope["session_context_hash"] == sc.session_context_hash(self.context)
        assert envelope["generation"] == 1
        assert envelope["run_id"] is None and envelope["fencing_token"] is None
        assert envelope["record_id"] == (
            "sha256:624f14d32952204b6d494a110faf680ee5c757c6e48a832d97f76987d37c6b33")

    def test_canonical_bytes_have_no_space_and_one_lf(self):
        envelope = cs.build_envelope(self.context, ATTEMPT, _record())
        payload = cs.canonical_record_bytes(envelope)
        assert payload.endswith(b"\n") and not payload.endswith(b"\n\n")
        assert b": " not in payload and b", " not in payload
        assert payload.decode("utf-8").count("\n") == 1

    def test_lease_binding_and_rejections(self):
        run = "sha256:" + "d" * 32
        leased = _context(run_id=run, fencing=3)
        assert cs.build_envelope(leased, ATTEMPT, _record())["fencing_token"] == 3
        for bad in (_context(fencing=3), _context(run_id=run), _context(generation=True),
                    _context(generation=0), _context(session="a/b")):
            with pytest.raises(cs.CanonicalRecordError):
                cs.build_envelope(bad, ATTEMPT, _record())
        with pytest.raises(cs.CanonicalRecordError):
            cs.build_envelope(self.context, "sha256:short", _record())
        with pytest.raises(cs.CanonicalRecordError):
            cs.build_envelope(self.context, ATTEMPT, _record(extra=1))

    def test_record_id_mismatch_is_rejected(self):
        envelope = cs.build_envelope(self.context, ATTEMPT, _record())
        envelope["record_id"] = "sha256:" + "e" * 64
        with pytest.raises(cs.CanonicalRecordError) as caught:
            cs.canonical_record_bytes(envelope)
        assert caught.value.reason == "record_id_mismatch"

    def test_context_object_with_as_dict_is_normalized(self):
        class DuckContext:
            def __init__(self, value):
                self.value = value

            def as_dict(self):
                return dict(self.value)

        envelope = cs.build_envelope(DuckContext(self.context), ATTEMPT, _record())
        assert envelope["session_key"] == sc.session_key(self.context)


class TestCommit(_Base):
    def test_written_file_layout_mode_and_mirror(self, tmp_path):
        result = self.write(tmp_path)
        assert result.outcome == "written" and not result.duplicate
        files = self.files(tmp_path)
        records = [path for path in files if path.suffix == ".json" and "records" in path.parts]
        assert len(records) == 1
        assert records[0].name == result.record_id.split(":", 1)[1] + ".json"
        assert records[0].parent.parent.name == "1"
        assert records[0].stat().st_mode & 0o777 == 0o600
        mirror = tmp_path / "ctxvm-shadow" / "selection.jsonl"
        assert mirror.exists()
        lines = mirror.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1 and json.loads(lines[0]) == _record(self.page_id)
        assert cs.counters()["shadowSelections"] == 1

    def test_duplicate_is_idempotent_and_conflict_is_rejected(self, tmp_path):
        first = self.write(tmp_path)
        again = self.write(tmp_path)
        assert again.outcome == "written" and again.duplicate
        assert again.record_id == first.record_id
        assert cs.counters()["shadowSelections"] == 1
        changed = self.write(tmp_path, record=_record(self.page_id, ts="2026-11-30T00:00:01.000Z"))
        assert changed.outcome == "rejected"
        assert changed.reason == "canonical_record_mismatch"
        assert cs.counters()["shadowRejected"] == 1

    def test_b1_invalid_inner_string_is_a_typed_rejection(self, tmp_path):
        result = self.write(tmp_path, record=_record(self.page_id, ts="bad\ud800ts"))
        assert result.outcome == "rejected"
        assert result.reason == "invalid_record"
        assert self.files(tmp_path) == []
        assert cs.counters()["shadowSelections"] == 0

    def test_lock_contention_writes_nothing(self, tmp_path):
        session_hash = sc.session_key(self.context).split(":", 1)[1]
        partition = tmp_path / "ctxvm-shadow" / "sessions" / session_hash / "1"
        partition.mkdir(parents=True)
        lock_path = partition / ".writer.lock"
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.write(tmp_path)
            assert result.outcome == "rejected" and result.reason == "writer_lock_busy"
            assert not list((partition / "records").glob("*.json"))
            assert not (tmp_path / "ctxvm-shadow" / "selection.jsonl").exists()
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def test_malformed_and_foreign_leave_no_files_or_counters(self, tmp_path):
        result = self.write(tmp_path, record=_record(self.page_id, schema="wrong"))
        assert result.outcome == "rejected" and result.reason == "invalid_record"
        assert not (tmp_path / "ctxvm-shadow").exists()
        assert cs.counters()["shadowSelections"] == 0

        foreign = _page_key("other-ref")
        result = self.write(tmp_path, record=_record(pk.page_id(foreign)))
        assert result.outcome == "rejected" and result.reason == "page_key_foreign"
        assert not (tmp_path / "ctxvm-shadow").exists()

        result = self.write(tmp_path, record=_record(self.page_id, session_id="sess-2"))
        assert result.outcome == "rejected" and result.reason == "session_mismatch"
        assert not (tmp_path / "ctxvm-shadow").exists()

        result = self.write(tmp_path, session_context=_context(profile="other"))
        assert result.outcome == "unbound" and result.reason == "session_context_not_registered"
        assert not (tmp_path / "ctxvm-shadow").exists()

    def test_link_and_fsync_failures_clean_temp_and_write_nothing(self, tmp_path, monkeypatch):
        def _boom(*args, **kwargs):
            raise OSError(errno.EIO, "boom")

        monkeypatch.setattr(cs.os, "link", _boom)
        result = self.write(tmp_path)
        assert result.outcome == "rejected" and result.reason == "io_error"
        assert not list(tmp_path.rglob(".record-*.tmp"))

        monkeypatch.undo()
        monkeypatch.setattr(cs.os, "fsync", _boom)
        result = self.write(tmp_path)
        assert result.outcome == "rejected" and result.reason == "io_error"
        assert not list(tmp_path.rglob(".record-*.tmp"))

    def test_parent_fsync_failure_keeps_the_committed_record(self, tmp_path, monkeypatch):
        def _boom(path):
            raise OSError(errno.EIO, "parent fsync")

        monkeypatch.setattr(cs, "_fsync_dir", _boom)
        result = self.write(tmp_path)
        assert result.outcome == "written"
        assert any("records" in path.parts for path in self.files(tmp_path))

    def test_mirror_failure_is_a_warning_not_a_rollback(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cs, "_append_mirror", lambda root, record: False)
        result = self.write(tmp_path)
        assert result.outcome == "written" and result.mirror_failed
        assert any("records" in path.parts for path in self.files(tmp_path))
        assert cs.counters()["mirrorFailed"] == 1
        assert any(item["reason"] == "mirror_failed" for item in cs.diagnostics())

    def test_raw_logical_ref_never_reaches_a_file_or_result(self, tmp_path):
        sentinel = "secret-ref"
        result = self.write(tmp_path)
        blobs = [path.read_bytes() for path in self.files(tmp_path)]
        blobs.append(repr(result).encode())
        blobs.append(repr(cs.counters()).encode())
        blobs.append(repr(cs.diagnostics()).encode())
        assert all(sentinel.encode() not in blob for blob in blobs)

    def test_two_sessions_and_generations_do_not_cross_write(self, tmp_path):
        other_context = _context(profile="profile-b", session="sess-2", generation=2)
        assert ce.register_session_context(other_context) == "registered"
        other_key = _page_key("other-ref")
        assert ce.register_page_keys("sess-2", other_context, {"c1": other_key})
        outcomes = []

        def run(context, session, key):
            outcomes.append(cs.write_record(
                root=str(tmp_path), session_id=session, session_context=context,
                attempt_id=ATTEMPT, record=_record(pk.page_id(key), session_id=session)))

        threads = [
            threading.Thread(target=run, args=(self.context, "sess-1", self.key)),
            threading.Thread(target=run, args=(other_context, "sess-2", other_key)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert [item.outcome for item in outcomes] == ["written", "written"]
        session_hashes = {sc.session_key(self.context).split(":")[1],
                          sc.session_key(other_context).split(":")[1]}
        seen = {part for path in self.files(tmp_path) for part in path.parts
                if part in session_hashes}
        assert seen == session_hashes
        assert cs.counters()["shadowSelections"] == 2
