"""Layer 4: hook integration (complete recording, chunking, image stripping, audit log, --stop)."""
import io
import json
import os
import sys

import pytest

from n3memorycore import n3memory
from n3memorycore.core import processor as p
from n3memorycore.core.database import get_connection


def run_hook_submit(monkeypatch, event):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    rc = n3memory.cmd_hook_submit()
    return rc, out.getvalue()


def rows():
    c = get_connection(n3memory.DB_PATH)
    try:
        return [dict(r) for r in c.execute("SELECT * FROM memories ORDER BY rowid")]
    except Exception:  # no table yet: nothing was saved
        return []
    finally:
        c.close()


class TestChunkText:
    def test_short_text_single_record(self):
        assert p.chunk_text("short") == ["short"]

    def test_long_text_multiple_chunks(self):
        chunks = p.chunk_text(("文章です。" * 200))
        assert len(chunks) > 1 and all(len(c) <= 400 for c in chunks)

    def test_prefixes_numbered(self):
        assert p.add_chunk_prefixes(["a", "b", "c"], "user") == ["[user 1/3] a", "[user 2/3] b", "[user 3/3] c"]

    def test_single_chunk_no_number(self):
        assert p.add_chunk_prefixes(["a"], "claude") == ["[claude] a"]

    def test_paragraph_split(self):
        text = ("a" * 250) + "\n\n" + ("b" * 250)
        chunks = p.chunk_text(text)
        assert len(chunks) == 2 and chunks[0] == "a" * 250 and chunks[1].endswith("b" * 250)

    def test_hard_window_fallback(self):
        text = "x" * 1000
        chunks = p.chunk_text(text)
        assert len(chunks) > 2 and all(len(c) <= 400 for c in chunks)
        assert set("".join(chunks)) == {"x"}


class TestStripImages:
    def test_plain_text_unchanged(self):
        assert n3memory._strip_images("hello") == "hello"

    def test_base64_image_stripped(self):
        payload = [{"type": "text", "text": "look"}, {"type": "image", "source": {"data": "AAAA"}}]
        assert n3memory._strip_images(payload) == "look"

    def test_image_only_payload_returns_empty(self):
        assert n3memory._strip_images([{"type": "image", "source": {"data": "AAAA"}}]) == ""


class TestExtractText:
    def test_plain_string(self):
        assert n3memory._extract_text("hi") == "hi"

    def test_multimodal_json_list(self):
        s = json.dumps([{"type": "text", "text": "A"}, {"type": "image"}])
        assert n3memory._extract_text(s) == "A"

    def test_image_only_empty(self):
        assert n3memory._extract_text(json.dumps([{"type": "image"}])) == ""

    def test_empty_input(self):
        assert n3memory._extract_text("") == "" and n3memory._extract_text(None) == ""

    def test_json_text_is_kept_as_typed(self):
        for t in ("[1, 2, 3]", '["apple", "banana"]', "[]", '[{"id": 1}]'):
            assert n3memory._extract_text(t) == t


class TestCompleteRecording:
    def test_short_claude_response_saved(self, monkeypatch, fake_embeddings):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "last_assistant_message": "OK"})))
        assert n3memory.cmd_save_claude_turn() == 0
        assert [r["content"] for r in rows()] == ["[claude] OK"]

    def test_short_user_message_saved(self, monkeypatch, fake_embeddings):
        run_hook_submit(monkeypatch, {"session_id": "s", "prompt": "hello"})
        assert [r["content"] for r in rows()] == ["[user] hello"]

    def test_skip_pattern_abolished(self, monkeypatch, fake_embeddings):
        for w in ("ok", "yes", "thanks"):
            run_hook_submit(monkeypatch, {"session_id": "s", "prompt": w})
        assert [r["content"] for r in rows()] == ["[user] ok", "[user] yes", "[user] thanks"]

    def test_code_block_replaced_in_purify(self):
        assert p.purify_text("x\n```\ncode\n```") == "x\n[code omitted]"

    def test_inline_code_preserved_in_purify(self):
        assert p.purify_text("use `x`") == "use `x`"

    def test_turn_ids_pair_user_and_reply(self, monkeypatch, fake_embeddings):
        run_hook_submit(monkeypatch, {"session_id": "s", "prompt": "question one"})
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "last_assistant_message": "answer one"})))
        n3memory.cmd_save_claude_turn()
        r = rows()
        assert r[0]["turn_id"] == r[1]["turn_id"] and r[0]["turn_id"]
        run_hook_submit(monkeypatch, {"session_id": "s", "prompt": "question two"})
        assert rows()[2]["turn_id"] != r[0]["turn_id"]

    def test_long_message_fully_saved(self, monkeypatch, fake_embeddings):
        text = "".join(f"文{i}です。" for i in range(300))
        run_hook_submit(monkeypatch, {"session_id": "s", "prompt": text})
        recs = rows()
        assert len(recs) > 3 and recs[0]["content"].startswith("[user 1/")
        joined = "".join(r["content"].split("] ", 1)[1] for r in recs)
        for i in (0, 150, 299):
            assert f"文{i}です。" in joined

    def test_image_only_prompt_still_writes_turn_id(self, monkeypatch, fake_embeddings):
        run_hook_submit(monkeypatch, {"session_id": "s", "prompt": [{"type": "image"}]})
        assert rows() == [] and n3memory.exclusion.read_turn_id(n3memory.MEMORY_DIR, "s")

    def test_output_has_recalled_context(self, monkeypatch, fake_embeddings):
        rc, out = run_hook_submit(monkeypatch, {"session_id": "s", "prompt": "hello"})
        assert rc == 0 and out.startswith("# Recalled Memory Context")


class TestStopIdempotency:
    def test_no_import_added(self, tmp_path, monkeypatch):
        proj = tmp_path / "proj"
        (proj / ".claude").mkdir(parents=True)
        (proj / ".claude" / "CLAUDE.md").write_text("# mine\n", encoding="utf-8")
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(proj))
        assert n3memory.cmd_stop() == 0
        assert (proj / ".claude" / "CLAUDE.md").read_text(encoding="utf-8") == "# mine\n"

    def test_rules_file_created(self, tmp_path, monkeypatch):
        proj = tmp_path / "proj"
        proj.mkdir()
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(proj))
        n3memory.cmd_stop()
        text = (proj / ".claude" / "rules" / "n3mc-behavior.md").read_text(encoding="utf-8")
        assert text.startswith("<!-- n3mc-behavior v3 -->\n") and "## Weak Matches" in text
        assert not (proj / ".claude" / "CLAUDE.md").exists()

    def test_home_folder_untouched(self, isolated_home, monkeypatch):
        home = isolated_home["user"]
        (home / ".claude").mkdir(exist_ok=True)
        keep = home / ".claude" / "CLAUDE.md"
        keep.write_bytes(b"@x\r\nkeep\r\n")
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(home))
        n3memory.cmd_stop()
        assert keep.read_bytes() == b"@x\r\nkeep\r\n" and not (home / ".claude" / "rules").exists()

    def test_project_dir_from_environment(self, tmp_path, monkeypatch):
        proj, other = tmp_path / "proj", tmp_path / "other"
        proj.mkdir(), other.mkdir()
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(proj))
        monkeypatch.chdir(other)
        n3memory.cmd_stop()
        assert (proj / ".claude" / "rules" / "n3mc-behavior.md").exists() and not (other / ".claude").exists()
        monkeypatch.delenv("CLAUDE_PROJECT_DIR")
        n3memory.cmd_stop()
        assert (other / ".claude" / "rules" / "n3mc-behavior.md").exists()
