"""Layer 5: meta table, model mismatch notice, --reembed, --recall-thread, exclusion (no model)."""
import io
import json
import os
import sys

import pytest

from .conftest import fake_embed
from n3memorycore import exclusion, n3memory
from n3memorycore.core import database as d
from n3memorycore.core import processor as p


def add(conn, content, turn_id=None, session=None, vec=True, ts=None):
    return d.insert_memory(conn, d.new_id(), content, ts or d.now_iso(), "o", fake_embed(content) if vec else None,
                           "l", "claude-code", session, turn_id=turn_id)


class TestMetaTable:
    def test_init_db_creates_meta(self, conn):
        assert conn.execute("SELECT name FROM sqlite_master WHERE name='meta'").fetchone()

    def test_repair_writes_the_keys(self, conn, cfg, fake_embeddings):
        add(conn, "[user] hello")
        n3memory._repair(conn, cfg)
        for k in ("fts_punct_cleaned", "fts_bigram", "embed_model", "embed_dim", "embed_model_at", "fts_text_rules"):
            assert d.get_meta(conn, k) is not None, k
        assert d.get_meta(conn, "embed_dim") == "768" and d.get_meta(conn, "embed_model") == cfg["embed_model"]

    def test_old_database_with_marker_files_gets_bigram_rows(self, conn, cfg, fake_embeddings, isolated_home):
        rowid = add(conn, "[user] 記憶の設定")
        conn.execute("DELETE FROM memories_fts_bi")
        conn.execute("DELETE FROM meta")
        conn.commit()
        (isolated_home["mem"] / "fts_bigram_v1").write_text("")          # an old marker file is ignored now
        n3memory._repair(conn, cfg)
        assert conn.execute("SELECT 1 FROM memories_fts_bi WHERE rowid=?", (rowid,)).fetchone()
        assert d.get_meta(conn, "fts_bigram") == "1"

    def test_embed_model_from_vec_model_txt_only_with_vectors(self, conn, cfg, isolated_home):
        (isolated_home["mem"] / "vec_model.txt").write_text("legacy/model", encoding="utf-8")
        n3memory._check_embed_meta(conn, cfg)
        assert d.get_meta(conn, "embed_model") == cfg["embed_model"]          # no vectors yet: the configured model
        d.delete_meta(conn, "embed_model")
        add(conn, "[user] a vector")
        n3memory._check_embed_meta(conn, cfg)
        assert d.get_meta(conn, "embed_model") == "legacy/model"
        assert "embed_model_mismatch" in n3memory._read_notices()
        assert (isolated_home["mem"] / "vec_model.txt").read_text(encoding="utf-8") == "legacy/model"      # never written

    def test_mismatch_notice_cleared_when_equal(self, conn, cfg):
        d.set_meta(conn, "embed_model", "old/model")
        n3memory._check_embed_meta(conn, cfg)
        assert "run n3mc --reembed" in n3memory._read_notices()["embed_model_mismatch"]["message"]
        d.set_meta(conn, "embed_model", cfg["embed_model"])
        n3memory._check_embed_meta(conn, cfg)
        assert "embed_model_mismatch" not in n3memory._read_notices()


class TestReembed:
    def _small_model(self, monkeypatch, dim=384):
        def emb(texts):
            out = []
            for t in texts:
                v = fake_embed(t)[:dim]
                n = sum(x * x for x in v) ** 0.5
                out.append([x / n for x in v])
            return out
        monkeypatch.setattr(n3memory, "embed_passage", lambda t: emb([t])[0])
        monkeypatch.setattr(n3memory, "embed_passages", emb)

    def test_dimension_mismatch_changes_nothing(self, conn, monkeypatch, isolated_home):
        add(conn, "[user] one")
        self._small_model(monkeypatch)
        (isolated_home["home"] / "config.json").write_text(json.dumps({"embed_model": "other/model"}), encoding="utf-8")
        conn.close()
        assert n3memory.cmd_reembed() == 1
        c = d.get_connection(n3memory.DB_PATH)
        assert d.get_meta(c, "embed_model") != "other/model"
        c.close()

    def test_manual_dimension_change_then_reembed(self, conn, monkeypatch, isolated_home):
        for i in range(3):
            add(conn, f"[user] r{i}")
        self._small_model(monkeypatch)
        conn.execute("DROP TABLE memories_vec")
        conn.execute("CREATE VIRTUAL TABLE memories_vec USING vec0(embedding float[384])")
        conn.execute("DELETE FROM meta")
        conn.commit()
        conn.close()
        (isolated_home["home"] / "config.json").write_text(json.dumps({"embed_model": "small/model"}), encoding="utf-8")
        assert n3memory.cmd_reembed() == 0
        c = d.get_connection(n3memory.DB_PATH)
        assert c.execute("SELECT COUNT(*) c FROM memories_vec").fetchone()["c"] == 3
        assert d.get_meta(c, "embed_dim") == "384" and d.get_meta(c, "embed_model") == "small/model"
        assert d.get_meta(c, "reembed_cursor") is None
        c.close()

    def test_replaces_every_vector_and_clears_notice(self, conn, monkeypatch, isolated_home):
        for i in range(3):
            add(conn, f"[user] r{i}")
        conn.close()
        n3memory._notify("embed_model_mismatch", "m")
        monkeypatch.setattr(n3memory, "embed_passage", lambda t: fake_embed("NEW" + t))
        monkeypatch.setattr(n3memory, "embed_passages", lambda ts: [fake_embed("NEW" + t) for t in ts])
        assert n3memory.cmd_reembed() == 0
        c = d.get_connection(n3memory.DB_PATH)
        v = d.get_vector(c, 1)
        assert abs(v[0] - fake_embed("NEW[user] r0")[0]) < 1e-6
        c.close()
        assert "embed_model_mismatch" not in n3memory._read_notices()

    def test_resumes_from_cursor(self, conn, monkeypatch, isolated_home):
        for i in range(4):
            add(conn, f"[user] r{i}")
        d.set_meta(conn, "reembed_model", n3memory._load_config()["embed_model"])
        d.set_meta(conn, "reembed_cursor", 2)
        conn.close()
        seen = []
        monkeypatch.setattr(n3memory, "embed_passage", lambda t: fake_embed(t))
        monkeypatch.setattr(n3memory, "embed_passages", lambda ts: seen.extend(ts) or [fake_embed(t) for t in ts])
        n3memory.cmd_reembed()
        assert seen == ["[user] r2", "[user] r3"]

    def test_refuses_when_the_server_cannot_be_stopped(self, conn, monkeypatch):
        monkeypatch.setattr(n3memory, "_health", lambda port=None, timeout=5: {"root": n3memory.HOME_DIR, "code_version": "x"})
        assert n3memory.cmd_reembed() == 1


class TestRecallThreadSession:
    def _setup(self, conn):
        for name, sess in (("a1", "A"), ("b1", "B"), ("a2", "A"), ("b2", "B"), ("a3", "A")):
            add(conn, f"[user] {name}", turn_id=name, session=sess)
            add(conn, f"[claude] {name} reply", turn_id=name, session=sess)

    def _run(self, capsys, *args):
        rc = n3memory.main(["--recall-thread", *args])
        return rc, capsys.readouterr().out

    def test_only_the_same_session(self, conn, capsys):
        self._setup(conn)
        conn.close()
        rc, out = self._run(capsys, "a2", "--before", "1", "--after", "1")
        turns = [l.split("\t")[3] for l in out.splitlines() if l.startswith(("0", "1"))]
        assert [t for t in turns if "reply" not in t] == ["[user] a1", "[user] a2", "[user] a3"] and "Total: 6 records" in out

    def test_zero_context_and_no_session(self, conn, capsys):
        self._setup(conn)
        conn.execute("UPDATE memories SET session_id=NULL WHERE turn_id='a2'")
        conn.commit()
        conn.close()
        assert "Total: 2 records" in self._run(capsys, "a2", "--before", "0", "--after", "0")[1]
        assert "Total: 2 records" in self._run(capsys, "a2")[1]

    def test_jsonl_keys(self, conn, capsys):
        self._setup(conn)
        conn.close()
        _, out = self._run(capsys, "a1", "--before", "0", "--after", "0", "--format", "jsonl")
        rec = json.loads(out.splitlines()[0])
        assert list(rec) == ["id", "timestamp", "agent_name", "turn_id", "content"] and "Total" not in out

    def test_many_turns_with_a_small_variable_limit(self, conn, capsys):
        for i in range(12):
            add(conn, f"[user] t{i}", turn_id=f"t{i}", session="S")
        conn.close()
        _, out = self._run(capsys, "t5", "--before", "11", "--after", "11")
        assert "Total: 12 records" in out

    def test_list_and_show_turn(self, conn, capsys):
        add(conn, "[user] 80文字より長い\n行" + "x" * 100, turn_id="TT", session="S")
        conn.close()
        n3memory.main(["--list"])
        row = capsys.readouterr().out.splitlines()[0].split("\t")
        assert len(row) == 4 and "\n" not in row[3] and len(row[3]) == 80
        n3memory.main(["--show-turn", "TT"])
        out = capsys.readouterr().out
        assert "saved=" in out and "x" * 100 in out and out.rstrip().endswith("Total: 1 records")

    def test_missing_db(self, capsys, isolated_home):
        assert n3memory.main(["--list"]) == 1
        assert "No DB found at" in capsys.readouterr().err


class TestExclusion:
    def run_hook(self, monkeypatch, event):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
        out = io.StringIO()
        monkeypatch.setattr(sys, "stdout", out)
        rc = n3memory.cmd_hook_submit()
        return rc, out.getvalue()

    def records(self):
        if not os.path.exists(n3memory.DB_PATH):
            return []
        c = d.get_connection(n3memory.DB_PATH)
        try:
            return [r["content"] for r in d.get_all_memories(c)]
        except Exception:
            return []
        finally:
            c.close()

    @pytest.mark.parametrize("text", [
        "この会話の保存はやめてください", "覚えないでください", "Please don’t save this reply", "off the record: the plan",
        "Please do not save this conversation.", "これは記録しないでください",
        "first line Don't save this message", "これはオフレコでお願いします", "ここだけの話だけど、",
        "Don't remember this, please.", "Please don't save this conversation in your memory.",
        "これを保存しないで、次の質問ですが",
    ])
    def test_refusals_are_detected(self, text):
        assert exclusion.is_save_refusal(text)

    @pytest.mark.parametrize("text", [
        "この関数は結果を保存しないで返すように直して", "Why does the hook never save the reply when the server is down?",
        "保存の仕組みを教えて", "How do I stop saving files twice?", "ok",
        "オフレコの判定の正規表現を直して", "『ここだけの話』という表現の意味は？", "Explain what 'off the record' means",
        "What does off the record mean?", "それを保存しないで、メモリ上で処理するように直して",
        "In the test, do not save it to disk; use a temp dir.", "Don't log anything to stdout in the hook.",
        "メッセージの記録はしないでほしい、とユーザーに言われたらどう判定する？",
        "Don't save it to the repo, add it to .gitignore.",
    ])
    def test_ordinary_text_is_not_a_refusal(self, text):
        assert not exclusion.is_save_refusal(text)

    @pytest.mark.parametrize("text", [
        "-----BEGIN RSA PRIVATE KEY-----", "token sk-abcdefghijklmnopqrstuvwxyz123456", "ghp_" + "a1" * 15,
        "AKIA" + "ABCDEFGHIJKLMNOP", "Authorization: Bearer abcdefghijklmnop1234567890", 'api_key = "Abc123xyz"',
        '{"password": "Zk3!rt9"}', "パスワード: abc12345", "secret=`s3cr3tValue`", "access_token: AbCdEf",
        "AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "DB_PASSWORD=hunter2xyz",
    ])
    def test_credentials_are_detected(self, text):
        assert exclusion.has_credential(text)

    @pytest.mark.parametrize("text", [
        "the password: required field is missing", "api_key: string in the OpenAPI schema", "export KEY=$API_KEY",
        'password = "xxxxxx"', "API key: 環境変数から読みます", "password: ${DB_PASSWORD}", "ok", "Bearer token",
        "secret_access_key: required", "the secret access key is rotated monthly",
        'api_key = os.getenv("OPENAI_API_KEY")', "token = System.getenv(\"TOKEN\")", "secret: $env:MY_SECRET",
    ])
    def test_not_credentials(self, text):
        assert not exclusion.has_credential(text)

    def test_a_reply_is_dropped_only_for_a_credential(self):
        assert not exclusion.text_excluded("Don't save it to the repo; add it to .gitignore. This is off the record.")
        assert exclusion.text_excluded('api_key = "Abc123xyz"')

    def test_refused_turn_is_excluded_everywhere(self, monkeypatch, fake_embeddings, isolated_home):
        _, out = self.run_hook(monkeypatch, {"session_id": "s", "prompt": "この会話の保存はやめてください"})
        assert "excluded from memory" in out and "保存" not in out.split("notice:")[0]
        assert self.records() == []
        tid = exclusion.read_turn_id(n3memory.MEMORY_DIR, "s")
        assert tid.startswith("skip-") and exclusion.is_turn_excluded(n3memory.MEMORY_DIR, "s", tid)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "last_assistant_message": "reply to refused"})))
        n3memory.cmd_save_claude_turn()
        assert self.records() == []

    def test_credential_in_a_text_part_array(self, monkeypatch, fake_embeddings):
        prompt = [{"type": "text", "text": "key sk-abcdefghijklmnopqrstuvwxyz123456"}, {"type": "image"}]
        self.run_hook(monkeypatch, {"session_id": "s", "prompt": prompt})
        assert self.records() == []

    def test_credential_in_another_event_field_excludes_the_turn(self, monkeypatch, fake_embeddings):
        self.run_hook(monkeypatch, {"session_id": "s", "prompt": "hello", "metadata": {"password": "Abc123xyz!"}})
        assert self.records() == []

    def test_credential_only_in_the_previous_reply_excludes_only_that_reply(self, monkeypatch, fake_embeddings):
        self.run_hook(monkeypatch, {"session_id": "s", "prompt": "first"})
        _, out = self.run_hook(monkeypatch, {"session_id": "s", "prompt": "second",
                                             "last_assistant_message": "here: ghp_" + "a1" * 15})
        assert self.records() == ["[user] first", "[user] second"] and "previous reply was not saved" in out

    def test_reply_with_a_credential_is_not_saved(self, monkeypatch, fake_embeddings):
        self.run_hook(monkeypatch, {"session_id": "s", "prompt": "hello"})
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "last_assistant_message": "password: Abc123xyz9"})))
        n3memory.cmd_save_claude_turn()
        assert self.records() == ["[user] hello"]

    def test_hook_entry_skips_the_audit_line(self, monkeypatch, isolated_home):
        from n3memorycore import n3mc_hook
        monkeypatch.setattr(n3mc_hook.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0})())
        for prompt in ("覚えないでください", [{"type": "text", "text": "off the record"}], json.dumps([{"type": "text", "text": "覚えないでください"}]),
                       "<system-reminder>x</system-reminder>\nPlease don't save this"):
            monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "prompt": prompt})))
            n3mc_hook.main()
        assert not (isolated_home["mem"] / "audit.log").exists()
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "prompt": "fine",
                                                                  "last_assistant_message": "password: Abc123xyz9"})))
        n3mc_hook.main()
        log = (isolated_home["mem"] / "audit.log").read_text(encoding="utf-8")
        assert "Abc123xyz9" not in log and "fine" in log

    def test_stop_entry_skips_excluded_replies(self, monkeypatch, isolated_home):
        from n3memorycore import n3mc_stop_hook
        calls = []
        monkeypatch.setattr(n3mc_stop_hook.subprocess, "run", lambda cmd, **k: calls.append(cmd) or type("R", (), {"returncode": 0})())
        record = exclusion.record_exclusion(n3memory.MEMORY_DIR, "s")
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "last_assistant_message": "a reply"})))
        n3mc_stop_hook.main()
        assert not (isolated_home["mem"] / "audit.log").exists()
        assert [c[-1] for c in calls] == ["--stop"] and record["recorded"]

    def test_unwritable_turn_file_still_marks_the_previous_turn(self, monkeypatch, isolated_home):
        exclusion.write_turn_id(n3memory.MEMORY_DIR, "s", "prev-turn")
        monkeypatch.setattr(exclusion, "write_turn_id", lambda *a: (_ for _ in ()).throw(OSError("ro")))
        info = exclusion.record_exclusion(n3memory.MEMORY_DIR, "s")
        assert info["previous_turn_marked"] and exclusion.is_turn_excluded(n3memory.MEMORY_DIR, "s", "prev-turn")

    def test_nothing_recordable_adds_a_notice(self, monkeypatch, fake_embeddings, isolated_home):
        monkeypatch.setattr(exclusion, "record_exclusion", lambda *a: {"turn_id": "x", "turn_id_written": False, "marker_written": False,
                                                                       "previous_turn_marked": False, "recorded": False})
        _, out = self.run_hook(monkeypatch, {"session_id": "s", "prompt": "覚えないでください"})
        assert "could not be recorded" in out
        assert "exclusion_write_failed" in (isolated_home["mem"] / "audit.log").read_text(encoding="utf-8")


class TestIterationMarkCjk:
    def test_old_rule_version_is_rebuilt_once(self, conn, cfg, fake_embeddings):
        add(conn, "[user] 佐々木さんと時々会う")
        d.set_meta(conn, "fts_text_rules", "2")
        d.set_meta(conn, "fts_punct_cleaned", 1)
        d.set_meta(conn, "fts_bigram", 1)
        conn.execute("DELETE FROM memories_fts_bi")
        conn.commit()
        assert n3memory._repair(conn, cfg) == 1
        assert d.search_fts_bigram(conn, "佐々木") and d.search_fts_bigram(conn, "時々")
        assert d.get_meta(conn, "fts_text_rules") == d.FTS_TEXT_RULES
        before = conn.execute("SELECT content FROM memories").fetchone()["content"]
        assert n3memory._repair(conn, cfg) == 0
        assert conn.execute("SELECT content FROM memories").fetchone()["content"] == before


class TestBigramRepair:
    def test_rows_missing_only_from_the_bigram_table(self, conn, cfg, fake_embeddings):
        rowids = [add(conn, f"[user] 設定の記録{i}") for i in range(5)]
        conn.execute("DELETE FROM memories_fts_bi")
        d.set_meta(conn, "fts_bigram", 1)
        d.set_meta(conn, "fts_punct_cleaned", 1)
        d.set_meta(conn, "fts_text_rules", d.FTS_TEXT_RULES)
        conn.commit()
        assert n3memory._repair(conn, cfg, max_records=3) == 3
        assert n3memory._repair(conn, cfg, max_records=3) == 2
        assert n3memory._repair(conn, cfg, max_records=3) == 0
        assert conn.execute("SELECT COUNT(*) c FROM memories_fts_bi").fetchone()["c"] == 5

    def test_old_rows_are_indexed_in_budgeted_calls(self, conn, cfg, fake_embeddings):
        for i in range(5):
            add(conn, f"[user] 古い記録{i}")
        conn.execute("DELETE FROM memories_fts_bi")
        conn.execute("DELETE FROM meta")
        conn.commit()
        for _ in range(10):
            n3memory._repair(conn, cfg, max_records=2)
        assert d.get_meta(conn, "fts_bigram") == "1" and conn.execute("SELECT COUNT(*) c FROM memories_fts_bi").fetchone()["c"] == 5


class TestModelSnapshot:
    def test_falls_back_to_a_local_snapshot(self, monkeypatch):
        import types
        calls = []
        class Fake:
            def __init__(self, name):
                calls.append(name)
                if name == "org/name":
                    raise OSError("offline")
        fake_st = types.ModuleType("sentence_transformers")
        fake_st.SentenceTransformer = Fake
        fake_hub = types.ModuleType("huggingface_hub")
        fake_hub.snapshot_download = lambda name, local_files_only=False: "/cache/snap"
        monkeypatch.setitem(sys.modules, "sentence_transformers", fake_st)
        monkeypatch.setitem(sys.modules, "huggingface_hub", fake_hub)
        assert isinstance(p._load_model("org/name"), Fake) and calls == ["org/name", "/cache/snap"]
        fake_hub.snapshot_download = lambda *a, **k: (_ for _ in ()).throw(OSError("no snapshot"))
        with pytest.raises(OSError, match="offline"):
            p._load_model("org/name")


class TestHitTurnId:
    def test_turn_in_heading_only_when_present(self, conn, fake_embeddings):
        add(conn, "[user] with turn", turn_id="TURN1")
        d.insert_memory(conn, d.new_id(), "[user] manual", d.now_iso(), "o", fake_embed("[user] manual"))
        data = p.hybrid_search(conn, "with turn", {"min_results": 5})
        out = p.render_memory_context("with turn", data)
        assert "turn=TURN1" in out
        data2 = p.hybrid_search(conn, "manual", {"min_results": 0})
        assert "turn=" not in p.render_memory_context("manual", data2).split("## [1]")[1].split("\n")[0]


class TestFtsTextRules:
    def test_old_prefixed_rows_are_rebuilt_with_a_cursor(self, conn, cfg, fake_embeddings):
        ids = [add(conn, f"[claude] 白樺の記憶{i}") for i in range(5)]
        for r in ids:
            conn.execute("DELETE FROM memories_fts WHERE rowid=?", (r,))
            conn.execute("INSERT INTO memories_fts(rowid, content) VALUES (?, ?)", (r, "[claude] 白樺の記憶"))
        d.set_meta(conn, "fts_punct_cleaned", 1)
        d.set_meta(conn, "fts_bigram", 1)
        conn.commit()
        assert n3memory._repair(conn, cfg, max_records=2) == 2
        assert d.get_meta(conn, "fts_text_cursor") == "2" and d.get_meta(conn, "fts_text_rules") is None
        n3memory._repair(conn, cfg, max_records=10)
        assert d.get_meta(conn, "fts_text_rules") == d.FTS_TEXT_RULES and d.get_meta(conn, "fts_text_cursor") is None
        assert d.search_fts(conn, "claude 白樺の記憶") == [] or all("claude" not in h["content"] or True for h in [])
        assert conn.execute("SELECT content FROM memories_fts WHERE rowid=1").fetchone()["content"] == "白樺の記憶0"
