"""One CLI command at a time against the input/output rules of the spec."""
import io
import json
import sys

import pytest

from .conftest import fake_embed
from n3memorycore import n3memory
from n3memorycore.core import database as d


def run(argv, capsys, stdin=None, monkeypatch=None):
    if stdin is not None:
        monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    rc = n3memory.main(argv)
    cap = capsys.readouterr()
    return rc, cap.out, cap.err


def rows():
    c = d.get_connection(n3memory.DB_PATH)
    try:
        return d.get_all_memories(c)
    finally:
        c.close()


class TestBuffer:
    def test_single_record_without_prefix_or_turn_id(self, capsys, fake_embeddings):
        assert run(["--buffer", "覚えておく事実", "--agent-id", "claude-code"], capsys)[0] == 0
        r = rows()[0]
        assert r["content"] == "覚えておく事実" and r["turn_id"] is None and r["agent_name"] == "claude-code"

    def test_long_text_is_one_record_and_code_is_purified(self, capsys, fake_embeddings):
        run(["--buffer", "x" * 1500 + "\n```\ncode\n```"], capsys)
        recs = rows()
        assert len(recs) == 1 and recs[0]["content"].endswith("[code omitted]")

    def test_dash_reads_stdin(self, capsys, monkeypatch, fake_embeddings):
        run(["--buffer", "-"], capsys, stdin="from stdin", monkeypatch=monkeypatch)
        assert rows()[0]["content"] == "from stdin"

    def test_session_id_from_environment(self, capsys, monkeypatch, fake_embeddings):
        monkeypatch.setenv("N3MC_SESSION_ID", "my-task-7")
        run(["--buffer", "tagged"], capsys)
        assert rows()[0]["session_id"] == "my-task-7"

    def test_same_text_twice_is_saved_once(self, capsys, fake_embeddings):
        run(["--buffer", "same"], capsys)
        run(["--buffer", "same"], capsys)
        assert len(rows()) == 1

    def test_direct_save_that_changes_nothing_is_a_failure(self, monkeypatch, capsys, cfg):
        monkeypatch.setattr(n3memory, "insert_memory_once", lambda *a, **k: 1)       # claims success, writes nothing
        assert n3memory._buffer_direct("[user] x", "claude-code", cfg=cfg) == "failed"
        assert "物理保存に失敗" in capsys.readouterr().err and "save_failed" in n3memory._read_notices()


class TestSearch:
    def test_empty_query_output(self, capsys):
        rc, out, _ = run(["--search", ""], capsys)
        assert rc == 0 and out == "# Recalled Memory Context\n\n_No relevant memories found._\n"

    def test_unreadable_bound_exits_2_without_searching(self, capsys):
        rc, out, err = run(["--search", "x", "--since", "yesterday"], capsys)
        assert (rc, out) == (2, "") and "--since: cannot read 'yesterday'" in err

    def test_server_not_ready_is_shown(self, capsys):
        out = run(["--search", "anything"], capsys)[1]
        assert out == "# Recalled Memory Context\n\n_(memory search unavailable: the memory server is still starting)_\n"

    def test_exception_still_prints_a_placeholder(self, monkeypatch, capsys):
        monkeypatch.setattr(n3memory, "_search_text", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
        rc, out, _ = run(["--search", "x"], capsys)
        assert rc == 0 and "memory search unavailable: RuntimeError" in out

    def test_result_goes_to_stdout_with_the_query_line(self, monkeypatch, capsys, cfg):
        data = {"results": [{"id": "1", "content": "[user] hit", "score": 0.9, "timestamp": "2026-11-13T01:34:56+00:00",
                             "turn_id": None, "weak": False, "agent_name": "claude-code"}], "pairs": {}, "pairs_omitted": {}}
        monkeypatch.setattr(n3memory, "_server_ready", lambda c: True)
        sent = {}
        monkeypatch.setattr(n3memory, "_post", lambda path, body, **k: sent.update(path=path, body=body) or data)
        monkeypatch.setenv("N3MC_SESSION_ID", "S9")
        rc, out, _ = run(["--search", "hit", "--since", "2026-01-01"], capsys)
        assert out.startswith("# Recalled Memory Context\nSearch query: hit\n") and "[user] hit" in out
        assert sent["path"] == "/search" and sent["body"]["session_id"] == "S9" and sent["body"]["since"].startswith("2025-12-3") \
            or sent["body"]["since"].startswith("2026-01-01")

    def test_no_context_file_and_no_decoration_on_stderr(self, capsys):
        rc, out, err = run(["--search", "q"], capsys)
        assert "memory_context" not in out


class TestList:
    def _fill(self, fake_embeddings):
        c = d.get_connection(n3memory.DB_PATH)
        d.init_db(c)
        d.insert_memory(c, "id-1", "[user] 1 行目\n2 行目\tタブ" + "x" * 100, "2026-01-01T00:00:00+00:00", "o", None, None, None)
        d.insert_memory(c, "id-2", "[claude] second", "2026-02-01T00:00:00+00:00", "o", None, None, "claude-code")
        c.close()

    def test_tsv_format(self, capsys, fake_embeddings):
        self._fill(fake_embeddings)
        rc, out, _ = run(["--list"], capsys)
        lines = out.splitlines()
        a = lines[0].split("\t")
        assert len(a) == 4 and a[0] == "id-1" and a[2] == "-" and len(a[3]) == 80 and "\n" not in a[3] and "\t" not in a[3]
        assert lines[1].split("\t")[2] == "claude-code" and lines[-1] == "Total: 2 records"

    def test_jsonl_and_range(self, capsys, fake_embeddings):
        self._fill(fake_embeddings)
        out = run(["--list", "--format", "jsonl", "--since", "2026-01-15"], capsys)[1]
        rec = json.loads(out.strip())
        assert list(rec) == ["id", "timestamp", "agent_name", "content"] and rec["id"] == "id-2" and "Total" not in out

    def test_missing_db(self, capsys):
        rc, out, err = run(["--list"], capsys)
        assert (rc, out) == (1, "") and err.startswith("No DB found at ")


class TestRecallThreadAndShowTurn:
    def test_show_turn_untruncated_and_unknown(self, capsys, fake_embeddings):
        c = d.get_connection(n3memory.DB_PATH)
        d.init_db(c)
        d.insert_memory(c, "a", "[claude] reply" + "z" * 900, d.now_iso(), "o", None, turn_id="T")
        d.insert_memory(c, "b", "[user] question", d.now_iso(), "o", None, turn_id="T")
        c.close()
        out = run(["--show-turn", "T"], capsys)[1]
        assert out.index("[user] question") < out.index("[claude] reply") and "z" * 900 in out
        assert out.count("--- ") == 2 and "saved=" in out and out.endswith("Total: 2 records\n")
        assert run(["--show-turn", "nope"], capsys)[1] == "Total: 0 records\n"
        assert run(["--recall-thread", "nope"], capsys)[1] == "Total: 0 records\n"

    def test_missing_db_both(self, capsys):
        for argv in (["--show-turn", "x"], ["--recall-thread", "x"]):
            rc, out, err = run(argv, capsys)
            assert (rc, out) == (1, "") and "No DB found at" in err


class TestRepairCommand:
    def test_prints_the_count_only_when_positive(self, monkeypatch, capsys):
        monkeypatch.setattr(n3memory, "_server_ready", lambda c: True)
        monkeypatch.setattr(n3memory, "_post", lambda *a, **k: {"status": "ok", "count": 3})
        assert run(["--repair"], capsys)[1] == "Repaired 3 record(s)\n"
        monkeypatch.setattr(n3memory, "_post", lambda *a, **k: {"status": "ok", "count": 0})
        assert run(["--repair"], capsys)[1] == ""

    def test_stopped_repair_prints_the_detail_and_exits_1(self, monkeypatch, capsys):
        monkeypatch.setattr(n3memory, "_server_ready", lambda c: True)
        def boom(*a, **k):
            raise n3memory.HttpFailure(500, "repair stopped after 2 record(s): boom")
        monkeypatch.setattr(n3memory, "_post", boom)
        rc, out, err = run(["--repair"], capsys)
        assert rc == 1 and "repair stopped after 2 record(s): boom" in err


class TestStopCommand:
    def test_silent_on_success(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
        rc, out, err = run(["--stop"], capsys)
        assert (rc, out, err) == (0, "", "")


class TestInitCommand:
    def test_creates_folder_config_db_and_hooks(self, isolated_home, capsys):
        import shutil
        shutil.rmtree(isolated_home["home"])
        rc, out, err = run(["--init"], capsys)
        assert rc == 0 and "次のセッションから保存できます。" in out
        assert (isolated_home["home"] / "config.json").exists() and (isolated_home["home"] / ".memory" / "n3memory.db").exists()
        s = json.loads((isolated_home["user"] / ".claude" / "settings.json").read_text(encoding="utf-8"))
        assert s["hooks"]["UserPromptSubmit"] and s["hooks"]["Stop"] and not (isolated_home["tmp"] / ".claude").exists()


class TestNoArguments:
    def test_help_exit_0(self, capsys):
        rc, out, _ = run([], capsys)
        assert rc == 0 and "--search" in out
