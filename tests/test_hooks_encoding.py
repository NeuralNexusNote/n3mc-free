"""Lone surrogates, UTF-8 and the audit log."""
import io
import json
import sys

from n3memorycore import n3mc_hook, n3mc_stop_hook, n3memory
from n3memorycore.core import processor as p
from n3memorycore.core.database import get_connection


class TestSanitizerUnit:
    def test_strips_lone_high_surrogate(self):
        assert p.sanitize_surrogates("a\ud83db") == "ab"

    def test_strips_lone_low_surrogate(self):
        assert p.sanitize_surrogates("a\ude00b") == "ab"

    def test_clean_japanese_unchanged(self):
        assert p.sanitize_surrogates("日本語のテキスト") == "日本語のテキスト"

    def test_complete_emoji_pair_preserved(self):
        assert p.sanitize_surrogates("a😀b") == "a😀b"
        assert p.sanitize_surrogates("a😀b") == "a😀b"

    def test_recursive_dict(self):
        assert p.sanitize_surrogates({"k": "a\ud83d"}) == {"k": "a"}

    def test_recursive_list(self):
        assert p.sanitize_surrogates(["a\ud83d", ["b\ude00"]]) == ["a", ["b"]]

    def test_none_passthrough(self):
        assert p.sanitize_surrogates(None) is None and p.sanitize_surrogates(3) == 3


class TestSanitizedAcceptedBySQLite:
    def test_sanitized_text_inserts_without_unicode_error(self, conn):
        from n3memorycore.core import database as d
        d.insert_memory(conn, d.new_id(), p.sanitize_surrogates("x\ud83dy"), d.now_iso(), "o")
        assert conn.execute("SELECT content FROM memories").fetchone()["content"] == "xy"


class TestPurifyAppliesSanitization:
    def test_purify_strips_surrogates_alongside_code_blocks(self):
        assert p.purify_text("a\ud83d\n```\nc\n```") == "a\n[code omitted]"

    def test_purify_handles_empty(self):
        assert p.purify_text("") == ""


class _NoChild:
    """subprocess.run replacement: the hook's children are not started in this test."""
    def __init__(self):
        self.calls = []

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)

        class R:
            returncode = 0
        return R()


class TestAuditLogLoneSurrogate:
    def _check(self, monkeypatch, mod, isolated_home):
        monkeypatch.setattr(mod.subprocess, "run", _NoChild())
        monkeypatch.setattr(sys, "stdin", io.StringIO('{"session_id":"s","prompt":"\\ud83d lone","last_assistant_message":"\\ud83d"}'))
        assert mod.main() == 0
        lines = (isolated_home["mem"] / "audit.log").read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1
        rec = json.loads(lines[0])
        assert rec["payload"]["prompt"] == "\ud83d lone"

    def test_hook_keeps_one_line(self, monkeypatch, isolated_home, capfd):
        self._check(monkeypatch, n3mc_hook, isolated_home)
        assert "could not be written" not in capfd.readouterr().err

    def test_stop_hook_keeps_one_line(self, monkeypatch, isolated_home, capfd):
        self._check(monkeypatch, n3mc_stop_hook, isolated_home)
        assert "could not be written" not in capfd.readouterr().err
