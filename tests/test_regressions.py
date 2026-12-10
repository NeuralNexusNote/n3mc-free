"""Layer 5: regression tests (no embedding model; embeddings are deterministic fakes)."""
import io
import json
import os
import re
import sqlite3
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from .conftest import fake_embed
from n3memorycore import n3memory
from n3memorycore.core import database as d
from n3memorycore.core import processor as p


def vec_with_cos(query_text, c, seed="u"):
    """A unit vector whose cosine with fake_embed(query_text) is c."""
    q = fake_embed(query_text)
    u = fake_embed("orthogonal-" + seed)
    dot = sum(a * b for a, b in zip(q, u))
    u = [b - dot * a for a, b in zip(q, u)]
    n = sum(x * x for x in u) ** 0.5
    u = [x / n for x in u]
    s = (1 - c * c) ** 0.5
    return [c * a + s * b for a, b in zip(q, u)]


def add(conn, content, turn_id=None, ts=None, vec=None, session=None, agent="claude-code"):
    return d.insert_memory(conn, d.new_id(), content, ts or d.now_iso(), "o",
                           vec if vec is not None else fake_embed(content), "l", agent, session, turn_id=turn_id)


def days_ago(n):
    return (datetime.now(timezone.utc) - timedelta(days=n)).isoformat()


CFG0 = {"min_results": 0}


class TestFtsQuoting:
    def test_symbols_and_operators(self, conn):
        add(conn, "[user] path C:\\Users\\test #tag = @a * $b % AND OR NOT \"q\" rest")
        q = 'C:\\Users\\test #tag = @a * $b % AND OR NOT "q"'
        assert d.search_fts(conn, q)

    def test_fts_exception_does_not_stop_hybrid(self, conn, monkeypatch, fake_embeddings):
        add(conn, "[user] something searchable here")
        monkeypatch.setattr(p, "search_fts", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("fts")))
        assert p.hybrid_search(conn, "something searchable here", {})["results"]

    def test_or_semantics(self, conn):
        add(conn, "[user] the quick brown fox")
        assert d.search_fts(conn, "what is the quick fox doing in my DB")

    def test_short_words_dropped(self, conn):
        assert d._build_fts_query("AI 東京") == ""

    def test_punctuation_splits_words(self, conn):
        add(conn, "[user] 架空の惑星「アルファ9」の気温設定")
        assert d.search_fts(conn, "「アルファ9」の気温は？")

    def test_max_40_terms_and_cjk_grams(self):
        q = d._build_fts_query("あいうえお漢字検索テスト")
        assert '"漢字検"' in q and '"字検索"' in q and "あいう" not in q
        assert d._build_fts_query(" ".join(f"term{i:03d}" for i in range(80))).count('"') == 80


class TestVectorFilter:
    def test_since_returns_in_range_records_outside_global_top_k(self, conn):
        q = "target query"
        for i in range(30):
            add(conn, f"[user] new{i}", ts="2026-06-01T00:00:00+00:00", vec=vec_with_cos(q, 0.99 - i * 0.001, f"n{i}"))
        add(conn, "[user] old but in range", ts="2020-06-01T00:00:00+00:00", vec=vec_with_cos(q, 0.1))
        hits = d.search_vector(conn, fake_embed(q), 5, since="2020-01-01T00:00:00+00:00", until="2021-01-01T00:00:00+00:00")
        assert [h["content"] for h in hits] == ["[user] old but in range"]

    def test_falls_back_to_exact_when_rowid_in_fails(self, conn, monkeypatch):
        add(conn, "[user] a", ts="2020-06-01T00:00:00+00:00")
        real = conn.execute
        class Wrap:
            def __init__(self, c):
                self.c = c
            def execute(self, sql, *a):
                if "rowid IN (SELECT rowid FROM memories" in sql:
                    raise sqlite3.OperationalError("unsupported")
                return self.c.execute(sql, *a)
            def __getattr__(self, n):
                return getattr(self.c, n)
        hits = d.search_vector(Wrap(conn), fake_embed("[user] a"), 5, since="2020-01-01T00:00:00+00:00")
        assert len(hits) == 1


class TestNoSimilarityDedup:
    def test_similar_chunks_all_saved(self, client):
        for i in range(3):
            assert client.post("/buffer", json={"content": f"[claude {i+1}/3] 設定 項目{i} 値 100", "turn_id": "T"}).json()["status"] == "ok"
        assert client.get("/list").json()["total"] == 3

    def test_exact_rules(self, client):
        client.post("/buffer", json={"content": "x", "turn_id": "T1"})
        assert client.post("/buffer", json={"content": "x", "turn_id": "T1"}).json()["status"] == "skipped"
        assert client.post("/buffer", json={"content": "x", "turn_id": "T2"}).json()["status"] == "ok"
        client.post("/buffer", json={"content": "m"})
        assert client.post("/buffer", json={"content": "m"}).json()["status"] == "skipped"


class TestSearchShaping:
    def test_min_cos_drops_far_candidates(self, conn, fake_embeddings):
        add(conn, "[user] unrelated alpha", vec=vec_with_cos("Q one", 0.5))
        assert p.hybrid_search(conn, "Q one", CFG0)["results"] == []

    def test_relative_cutoff_and_version_group_survives(self, conn, fake_embeddings):
        add(conn, "[user] best", vec=vec_with_cos("Q two", 0.99))
        add(conn, "[user] second", vec=vec_with_cos("Q two", 0.86, "b"))
        cfg = {"min_results": 0, "relative_min_score_ratio": 0.95}
        assert [r["content"] for r in p.hybrid_search(conn, "Q two", cfg)["results"]] == ["[user] best"]
        assert len(p.hybrid_search(conn, "Q two", CFG0)["results"]) == 2

    def test_newer_version_first(self, conn, fake_embeddings):
        body = "設定の内容:" + "あ" * 120
        add(conn, "[user] Xの設定を作成して", "OLD", ts=days_ago(10), vec=vec_with_cos("Q three", 0.9, "1"))
        add(conn, "[claude] " + body, "OLD", ts=days_ago(10), vec=vec_with_cos("Q three", 0.99, "x"))
        add(conn, "[user] Xの設定を作成して", "NEW", ts=days_ago(1), vec=vec_with_cos("Q three", 0.9, "2"))
        add(conn, "[claude] " + body + "!", "NEW", ts=days_ago(1), vec=vec_with_cos("Q three", 0.99, "x"))
        res = p.hybrid_search(conn, "Q three", CFG0)["results"]
        turns = [r["turn_id"] for r in res]
        assert turns.index("NEW") < turns.index("OLD")
        assert all("_version_group" in r for r in res)

    def test_identical_content_collapsed(self, conn, fake_embeddings):
        add(conn, "[claude] same text", "T1", ts=days_ago(5), vec=vec_with_cos("Q four", 0.95, "a"))
        add(conn, "[claude] same text", "T2", ts=days_ago(1), vec=vec_with_cos("Q four", 0.95, "a"))
        res = p.hybrid_search(conn, "Q four", CFG0)["results"]
        assert len(res) == 1 and res[0]["turn_id"] == "T2"

    def test_pair_limits(self, conn, fake_embeddings):
        for t in range(5):
            add(conn, f"[user] q{t}", f"T{t}", vec=vec_with_cos("Q five", 0.95 - t * 0.001, f"{t}"))
            add(conn, f"[claude] {'a' * 200}", f"T{t}", vec=vec_with_cos("Q five", 0.3, f"r{t}"))
        data = p.hybrid_search(conn, "Q five", {"min_results": 0, "pair_top_n": 2})
        assert len(data["pairs"]) == 2
        data = p.hybrid_search(conn, "Q five", {"min_results": 0, "pair_top_n": 3, "pair_max_chars": 150})
        assert data["pairs_omitted"] and sum(len(r["content"]) for v in data["pairs"].values() for r in v) <= 150

    def test_old_other_session_kept_next_to_current_session(self, conn, fake_embeddings):
        add(conn, "[user] current low", session="cur", vec=vec_with_cos("Q six", 0.86, "c"))
        add(conn, "[user] old high", session="other", ts=days_ago(30), vec=vec_with_cos("Q six", 0.99, "o"))
        res = p.hybrid_search(conn, "Q six", CFG0, session_id="cur")["results"]
        assert {r["content"] for r in res} == {"[user] current low", "[user] old high"}
        assert res[0]["content"] == "[user] current low"      # still ordered by the final score

    def test_old_record_is_still_returned(self, conn, fake_embeddings):
        add(conn, "[user] ancient", ts=days_ago(400), vec=vec_with_cos("Q seven", 0.97))
        assert [r["content"] for r in p.hybrid_search(conn, "Q seven", CFG0)["results"]] == ["[user] ancient"]

    def test_old_and_new_with_same_similarity_new_first(self, conn, fake_embeddings):
        add(conn, "[user] ancient", ts=days_ago(400), vec=vec_with_cos("Q eight", 0.95, "a"))
        add(conn, "[user] recent", ts=days_ago(1), vec=vec_with_cos("Q eight", 0.95, "b"))
        res = p.hybrid_search(conn, "Q eight", CFG0)["results"]
        assert [r["content"] for r in res] == ["[user] recent", "[user] ancient"]

    def test_keyword_only_other_session_hit_stays(self, conn, fake_embeddings):
        add(conn, "[user] 白樺の記憶の設定を保存する", session="other", ts=days_ago(200), vec=fake_embed("zzz-unrelated"))
        res = p.hybrid_search(conn, "白樺の記憶の設定を保存する", CFG0)["results"]
        assert len(res) == 1 and res[0]["cos_sim"] == 0.0

    def test_two_per_turn_cap(self, conn, fake_embeddings):
        for i in range(4):
            add(conn, f"[claude {i+1}/4] chunk {i}", "T", vec=vec_with_cos("Q nine", 0.95 - i * 0.001, str(i)))
        assert len(p.hybrid_search(conn, "Q nine", CFG0)["results"]) == 2


class TestRender:
    def _row(self, i, content, weak=False, turn="T"):
        return {"id": f"id{i}", "content": content, "timestamp": "2026-11-13T01:34:56+00:00", "turn_id": turn,
                "score": 0.8123, "weak": weak, "agent_name": "claude-code"}

    def test_saved_is_local_time_and_version_sentence(self):
        out = p.render_memory_context("q", {"results": [self._row(1, "hit")], "pairs": {}, "pairs_omitted": {}})
        assert re.search(r"saved=\d{4}-\d\d-\d\d \d\d:\d\d \(UTC[+-]\d{4}\) claude-code turn=T", out)
        assert "the one with the newest `saved` time is the current one" in out and "## Top matches (use these" in out

    def test_notice_first_and_omitted_line(self):
        data = {"results": [self._row(1, "hit")], "pairs": {"T": [{"id": "id1", "content": "hit", "timestamp": "2026-11-13T01:34:56+00:00"}]},
                "pairs_omitted": {"T": 3}}
        out = p.render_memory_context("q", data, ["notice text"])
        assert out.index("> ⚠️ N3MC notice: notice text") < out.index("## Top matches")
        assert "3 more chunk(s) of this exchange omitted" in out and "--show-turn T" in out

    def test_weak_section_order_and_numbering(self):
        data = {"results": [self._row(1, "strong"), self._row(2, "weakone", weak=True)], "pairs": {
            "T": [{"id": "id1", "content": "strong", "timestamp": "2026-11-13T01:34:56+00:00"}]}, "pairs_omitted": {}}
        out = p.render_memory_context("q", data)
        assert out.index("## Top matches") < out.index("## Possibly related (weak matches — may be unrelated)") < out.index("## Previous matching")
        assert "## [2] score=" in out

    def test_zero_top_matches_with_weak(self):
        data = {"results": [self._row(1, "weakone", weak=True)], "pairs": {}, "pairs_omitted": {}}
        out = p.render_memory_context("q", data)
        assert "_No relevant memories found._" in out and "## Top matches" not in out and "## [1] score=" in out

    def test_no_weak_heading_without_weak(self):
        out = p.render_memory_context("q", {"results": [self._row(1, "s")], "pairs": {}, "pairs_omitted": {}})
        assert "Possibly related" not in out
        assert p.render_memory_context("q", {"results": [], "pairs": {}, "pairs_omitted": {}}).count("_No relevant") == 1


class TestNoContextFile:
    def _project(self, tmp_path, monkeypatch, text_bytes):
        proj = tmp_path / "proj"
        (proj / ".claude").mkdir(parents=True)
        (proj / ".claude" / "CLAUDE.md").write_bytes(text_bytes)
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(proj))
        return proj / ".claude" / "CLAUDE.md"

    def test_search_does_not_create_context_file(self, fake_embeddings, capsys):
        n3memory.main(["--search", "anything"])
        assert not os.path.exists(n3memory.CONTEXT_FILE)

    def test_own_import_is_removed_with_backup_and_crlf(self, tmp_path, monkeypatch):
        own = n3memory.CONTEXT_FILE.replace("\\", "/")
        body = ("# mine\r\n\r\n# N3MemoryCore — memory\r\n# Path resolves to x\r\n# If you have not yet run it\r\n"
                f"@{own}\r\n\r\n# tail\r\n").encode("utf-8")
        md = self._project(tmp_path, monkeypatch, body)
        n3memory.cmd_stop()
        text = md.read_bytes()
        assert b"memory_context" not in text and b"# mine\r\n" in text and b"# tail\r\n" in text and b"\r\n" in text
        assert list(md.parent.glob("CLAUDE.md.bak-n3mc-*"))

    def test_space_in_path_and_backslashes(self, tmp_path, monkeypatch):
        own = n3memory.CONTEXT_FILE
        md = self._project(tmp_path, monkeypatch, f"@{own}\n".encode("utf-8"))
        n3memory.cmd_stop()
        assert b"memory_context" not in md.read_bytes()

    def test_other_imports_are_kept(self, tmp_path, monkeypatch):
        keep = "@../.memory/memory_context.md\n@C:/other/.memory/memory_context.md\n@docs/notes_about_memory_context.md\n"
        md = self._project(tmp_path, monkeypatch, keep.encode("utf-8"))
        n3memory.cmd_stop()
        assert md.read_bytes() == keep.encode("utf-8")
        assert not list(md.parent.glob("*.bak-n3mc-*"))

    def test_bom_first_line_import_removed_bom_kept(self, tmp_path, monkeypatch):
        own = n3memory.CONTEXT_FILE
        md = self._project(tmp_path, monkeypatch, b"\xef\xbb\xbf" + f"@{own}\n# rest\n".encode("utf-8"))
        n3memory.cmd_stop()
        data = md.read_bytes()
        assert data.startswith(b"\xef\xbb\xbf") and b"memory_context" not in data and b"# rest" in data

    def test_cp932_file_untouched(self, tmp_path, monkeypatch):
        raw = "日本語のメモ\n@x/memory_context.md\n".encode("cp932")
        md = self._project(tmp_path, monkeypatch, raw)
        assert n3memory.cmd_stop() == 0
        assert md.read_bytes() == raw

    def test_old_context_file_removed_with_marker(self, tmp_path, monkeypatch):
        self._project(tmp_path, monkeypatch, b"x\n")
        open(n3memory.CONTEXT_FILE, "w").close()
        n3memory.cmd_stop()
        assert not os.path.exists(n3memory.CONTEXT_FILE) and os.path.exists(os.path.join(n3memory.MEMORY_DIR, ".memory_context_retired"))


class TestBehaviorMd:
    def _proj(self, tmp_path, monkeypatch):
        proj = tmp_path / "proj"
        (proj / ".claude" / "rules").mkdir(parents=True)
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(proj))
        return proj / ".claude" / "rules" / "n3mc-behavior.md"

    def test_known_hashes(self):
        assert {"ade0a59b94f59f9a", "34ed39efe5a3833d", "5af3c015c06c62c1"} <= n3memory._KNOWN_BEHAVIOR_MD_HASHES

    def test_same_mark_untouched(self, tmp_path, monkeypatch):
        f = self._proj(tmp_path, monkeypatch)
        f.write_text("<!-- n3mc-behavior v3 -->\nmine\n", encoding="utf-8")
        n3memory.cmd_stop()
        assert f.read_text(encoding="utf-8") == "<!-- n3mc-behavior v3 -->\nmine\n"

    def test_old_template_replaced_with_backup(self, tmp_path, monkeypatch):
        f = self._proj(tmp_path, monkeypatch)
        old = "old template\n"
        f.write_text(old, encoding="utf-8")
        import hashlib
        h = hashlib.sha256(old.encode()).hexdigest()[:16]
        monkeypatch.setattr(n3memory, "_KNOWN_BEHAVIOR_MD_HASHES", {h})
        n3memory.cmd_stop()
        text = f.read_text(encoding="utf-8")
        assert text.splitlines()[0] == "<!-- n3mc-behavior v3 -->" and "## Weak Matches" in text
        assert list(f.parent.glob("n3mc-behavior.md.bak-n3mc-*"))

    def test_hand_edited_not_replaced_and_noticed_per_file(self, tmp_path, monkeypatch):
        f = self._proj(tmp_path, monkeypatch)
        f.write_text("my own rules\n", encoding="utf-8")
        n3memory.cmd_stop()
        assert f.read_text(encoding="utf-8") == "my own rules\n"
        notices = n3memory._read_notices()
        keys = [k for k in notices if k.startswith("behavior_md_edited:")]
        assert len(keys) == 1 and str(f.resolve()).lower().replace("\\", "/").split("/")[-1] in notices[keys[0]]["message"].lower()
        proj2 = tmp_path / "proj2"
        (proj2 / ".claude" / "rules").mkdir(parents=True)
        (proj2 / ".claude" / "rules" / "n3mc-behavior.md").write_text("other\n", encoding="utf-8")
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(proj2))
        n3memory.cmd_stop()
        assert len([k for k in n3memory._read_notices() if k.startswith("behavior_md_edited:")]) == 2
        f.write_text("<!-- n3mc-behavior v3 -->\n", encoding="utf-8")
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(f.parent.parent.parent))
        n3memory.cmd_stop()
        assert len([k for k in n3memory._read_notices() if k.startswith("behavior_md_edited:")]) == 1


class TestServerDecision:
    def _health(self, **kw):
        h = {"status": "ok", "root": n3memory.HOME_DIR, "code_version": n3memory.compute_code_version(), "pid": 1}
        h.update(kw)
        return h

    def test_decisions(self):
        assert n3memory._health_decision(self._health()) == "ok"
        assert n3memory._health_decision(self._health(code_version="x")) == "stale"
        assert n3memory._health_decision(self._health(root="C:/elsewhere")) == "foreign"
        h = self._health()
        del h["root"]
        assert n3memory._health_decision(h) == "legacy"
        assert n3memory._health_decision(None) == "none"

    def test_stale_server_is_shut_down_with_post_first(self, monkeypatch):
        calls = []
        monkeypatch.setattr(n3memory, "_request_shutdown", lambda port=None: calls.append(port) or True)
        states = iter([self._health(code_version="old"), None])
        monkeypatch.setattr(n3memory, "_health", lambda port=None, timeout=5: next(states, None))
        assert n3memory._stop_stale_server(self._health(code_version="old"), {}, 18520) is True and calls == [18520]

    def test_shutdown_root_mismatch_is_403(self, client):
        assert client.post("/shutdown", json={"root": "C:/not-me"}).status_code == 403

    def test_shutdown_ok_schedules_exit(self, client, monkeypatch):
        seen = []
        monkeypatch.setattr(n3memory, "_schedule_exit", lambda: seen.append(1))
        assert client.post("/shutdown", json={"root": n3memory.HOME_DIR}).json() == {"status": "ok"} and seen

    def test_dead_pid_file_is_not_waited_for(self, isolated_home, monkeypatch):
        (isolated_home["mem"] / "n3mc.pid").write_text("99999999")
        starts = []
        monkeypatch.setattr(n3memory, "_start_server", lambda cfg, port: starts.append(1) or True)
        assert n3memory.ensure_server({"server_port": 18520}) is True and starts == [1]
        assert not (isolated_home["mem"] / "n3mc.pid").exists()

    def test_server_on_another_port_is_shut_down_not_waited_for(self, isolated_home, monkeypatch):
        (isolated_home["mem"] / "n3mc.pid").write_text("4242")
        monkeypatch.setattr(n3memory, "_pid_file_process_starting", lambda: (True, 4242))
        monkeypatch.setattr(n3memory, "_stop_server_on_other_port", lambda pid, port: True)
        started = []
        monkeypatch.setattr(n3memory, "_start_server", lambda cfg, port: started.append(1) or True)
        monkeypatch.setattr(n3memory, "_wait_for_starting", lambda *a: pytest.fail("must not wait"))
        assert n3memory.ensure_server({"server_port": 18520}) is True and started

    def test_host_check_uses_the_servers_port(self, cfg, fake_embeddings):
        from fastapi.testclient import TestClient
        app = n3memory.create_app({**cfg, "server_port": 18777})
        with TestClient(app, base_url="http://127.0.0.1:18777") as c:
            assert c.get("/health").status_code == 200
        with TestClient(app, base_url="http://127.0.0.1:18520") as c:
            assert c.get("/health").status_code == 403

    def test_no_proxy_for_local_requests(self):
        src = open(n3memory.__file__, encoding="utf-8").read()
        assert "ProxyHandler({})" in src and "urlopen(" not in src


class TestNotices:
    def test_bad_last_shown_does_not_raise(self):
        n3memory._write_notices({"k": {"message": "m", "last_shown": "garbage"}, "j": {"message": "n", "last_shown": None}})
        got = n3memory._take_notices()
        assert sorted(got) == ["m", "n"]
        assert isinstance(n3memory._read_notices()["k"]["last_shown"], float)
        assert n3memory._take_notices() == []

    def test_notify_once_and_clear(self, isolated_home):
        n3memory._notify("a", "hello")
        n3memory._notify("a", "hello")
        lines = [json.loads(l) for l in (isolated_home["mem"] / "audit.log").read_text(encoding="utf-8").splitlines()]
        assert len([l for l in lines if l.get("hook") == "notice"]) == 1
        n3memory._clear_notice("a")
        assert n3memory._read_notices() == {}


class TestServerStart:
    def test_start_failed_marker_blocks_for_five_minutes(self, isolated_home, monkeypatch):
        (isolated_home["mem"] / "server_start_failed").write_text("x")
        assert n3memory._start_failed_recently() is True
        os.utime(isolated_home["mem"] / "server_start_failed", (1, 1))
        assert n3memory._start_failed_recently() is False

    def test_popen_flags_and_cwd(self, isolated_home, monkeypatch):
        real_start = _real_function("_start_server")
        monkeypatch.chdir(isolated_home["tmp"])          # not the source checkout: the child runs in the data folder
        seen = {}
        class Proc:
            pid = 4321
            def poll(self):
                return 3
        def fake_popen(cmd, **kw):
            seen.update(kw)
            seen["cmd"] = cmd
            return Proc()
        monkeypatch.setattr(n3memory.subprocess, "Popen", fake_popen)
        assert real_start({"server_port": 18520}, 18520) is False
        assert seen["cwd"] == n3memory.HOME_DIR
        assert seen["stdin"] == n3memory.subprocess.DEVNULL and seen["stdout"] == n3memory.subprocess.DEVNULL
        assert seen["stderr"].name == n3memory.SERVER_LOG
        if os.name == "nt":
            assert seen["creationflags"] & n3memory.subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            assert seen["start_new_session"] is True
        assert seen["cmd"][-2:] == ["-m", "n3memorycore.n3memory"] or seen["cmd"][-1] == "--run-server"
        assert "server_start_failed" in n3memory._read_notices()
        assert os.path.exists(n3memory.SERVER_START_FAILED) and not os.path.exists(n3memory.PID_FILE)

    def test_popen_exception_releases_reservation(self, isolated_home, monkeypatch):
        real_start = _real_function("_start_server")
        monkeypatch.setattr(n3memory.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(OSError("no")))
        assert real_start({"server_port": 18520}, 18520) is False
        assert not os.path.exists(n3memory.PID_FILE)

    def test_existing_pid_file_means_no_second_popen(self, isolated_home, monkeypatch):
        real_start = _real_function("_start_server")
        (isolated_home["mem"] / "n3mc.pid").write_text("")
        calls = []
        monkeypatch.setattr(n3memory.subprocess, "Popen", lambda *a, **k: calls.append(1))
        monkeypatch.setattr(n3memory, "_wait_for_starting", lambda cfg, port: False)
        assert real_start({"server_port": 18520}, 18520) is False and calls == []

    def test_wait_is_measured_by_the_clock(self, monkeypatch):
        clock = {"t": 0.0}
        monkeypatch.setattr(n3memory.time, "monotonic", lambda: clock["t"])
        timeouts = []
        def slow_health(port=None, timeout=5):
            timeouts.append(timeout)
            clock["t"] += timeout          # a server that accepts but never answers: every call takes the whole timeout
            return None
        monkeypatch.setattr(n3memory, "_health", slow_health)
        h, rc = n3memory._wait_for_health(18520, 60)
        assert h is None and rc is None and len(timeouts) <= 14 and clock["t"] <= 65 and all(t <= 5 for t in timeouts)


def _real_function(name):
    """The real function from the source (conftest replaces some of them with stubs)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("n3memorycore._n3memory_real", n3memory.__file__,
                                                  submodule_search_locations=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "n3memorycore"
    spec.loader.exec_module(mod)
    fn = getattr(mod, name)
    # run the real function against the test module's patched globals
    import types
    return types.FunctionType(fn.__code__, n3memory.__dict__, name, fn.__defaults__, fn.__closure__)


class TestServerApi:
    def test_evil_host_is_403_everywhere(self, cfg, fake_embeddings):
        from fastapi.testclient import TestClient
        app = n3memory.create_app(cfg)
        port = cfg["server_port"]
        with TestClient(app, base_url=f"http://127.0.0.1:{port}") as c:
            for method, path in (("get", "/health"), ("get", "/list"), ("post", "/search"), ("post", "/buffer"), ("post", "/repair")):
                r = getattr(c, method)(path, headers={"Host": "evil.example"})
                assert r.status_code == 403
            assert c.get("/health", headers={"Host": f"localhost:{port}"}).status_code == 200

    def test_origin_header_is_403(self, client):
        for origin in ("http://evil.example", "null"):
            assert client.get("/health", headers={"Origin": origin}).status_code == 403
            assert client.post("/search", json={"query": "x"}, headers={"Origin": origin}).status_code == 403
        assert client.get("/health").status_code == 200

    def test_endpoints_are_plain_def(self, cfg):
        import inspect
        app = n3memory.create_app(cfg)
        for route in app.routes:
            if getattr(route, "path", "") in ("/buffer", "/search", "/repair", "/list"):
                assert not inspect.iscoroutinefunction(route.endpoint)

    def test_repair_max_records(self, client):
        for i in range(5):
            n3memory._buffer_direct(f"[user] direct {i}", "claude-code")
        c = d.get_connection(n3memory.DB_PATH)
        for key in ("fts_punct_cleaned", "fts_bigram"):
            d.set_meta(c, key, 1)
        d.set_meta(c, "fts_text_rules", d.FTS_TEXT_RULES)
        c.close()
        assert client.post("/repair", json={"max_records": 2}).json()["count"] == 2
        assert client.post("/repair", json={}).json()["count"] == 3

    def test_requests_carry_no_origin_and_use_host(self, monkeypatch):
        src = open(n3memory.__file__, encoding="utf-8").read()
        assert 'headers["Origin"]' not in src and '"Origin":' not in src
        assert 'headers = {"Host"' in src


class TestForeignServer:
    def _foreign(self, monkeypatch):
        monkeypatch.setattr(n3memory, "_health", lambda port=None, timeout=5: {"status": "ok", "root": "C:/other", "code_version": "x", "pid": 1})

    def test_saves_directly_and_does_not_search(self, monkeypatch, fake_embeddings, cfg):
        self._foreign(monkeypatch)
        assert n3memory._save_record("[user] saved directly", "claude-code", "T", "s", cfg) == "ok"
        c = d.get_connection(n3memory.DB_PATH)
        assert d.count_memories(c) == 1
        c.close()
        out = n3memory._search_text("anything", None, None, None, cfg)
        assert "memory search unavailable: another N3MC folder's server is using port" in out
        assert "port_conflict" in n3memory._read_notices() and n3memory._FOREIGN_SERVER_ROOT == "C:/other"

    def test_repair_does_nothing(self, monkeypatch, capsys):
        self._foreign(monkeypatch)
        assert n3memory.cmd_repair() == 0
        assert "another N3MC folder" in capsys.readouterr().err


class TestConfig:
    def test_unreadable_config_is_not_overwritten(self, isolated_home):
        path = isolated_home["home"] / "config.json"
        path.write_text('{"server_port": 18999,', encoding="utf-8")
        cfg = n3memory._load_config()
        assert path.read_text(encoding="utf-8") == '{"server_port": 18999,' and cfg["server_port"] == 18520
        assert "config_unreadable" in n3memory._read_notices()
        path.write_text('{"server_port": 18999}', encoding="utf-8")
        assert n3memory._load_config()["server_port"] == 18999
        assert "config_unreadable" not in n3memory._read_notices()

    @pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
    def test_config_with_a_bom_or_utf16_is_read(self, isolated_home, encoding):
        path = isolated_home["home"] / "config.json"
        path.write_text('{"server_port": 18999}', encoding=encoding)
        assert n3memory._load_config()["server_port"] == 18999
        assert "config_unreadable" not in n3memory._read_notices()

    def test_wrong_types_and_ranges_are_ignored_per_key(self, isolated_home):
        bad = {"search_query_max_chars": 2000.0, "half_life_days": 0, "server_port": 70000, "min_score": 1.5,
               "min_results": -1, "search_result_limit": 1366, "vector_min_cos": "0.83", "pair_top_n": 5}
        (isolated_home["home"] / "config.json").write_text(json.dumps(bad), encoding="utf-8")
        cfg = n3memory._load_config()
        assert cfg["pair_top_n"] == 5 and cfg["server_port"] == 18520 and cfg["search_query_max_chars"] == 2000
        assert cfg["vector_min_cos"] == 0.85 and cfg["search_result_limit"] == 20 and cfg["min_results"] == 3
        msg = n3memory._read_notices()["config_type"]["message"]
        for k in bad:
            if k != "pair_top_n":
                assert k in msg
        for ok in ({"min_results": 0}, {"search_result_limit": 1365}, {"server_port": 1}):
            (isolated_home["home"] / "config.json").write_text(json.dumps(ok), encoding="utf-8")
            n3memory._load_config()
            assert "config_type" not in n3memory._read_notices()

    def test_missing_keys_are_added_but_wrong_values_stay_in_the_file(self, isolated_home):
        path = isolated_home["home"] / "config.json"
        path.write_text('{"vector_min_cos": "0.83"}', encoding="utf-8")
        n3memory._load_config()
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["vector_min_cos"] == "0.83" and data["owner_id"] and data["local_id"] and "pair_top_n" in data

    def test_new_file_is_exclusive_and_ids_are_stable(self, isolated_home):
        path = isolated_home["home"] / "config.json"
        path.unlink(missing_ok=True)
        a = n3memory._load_config()
        b = n3memory._load_config()
        assert a["owner_id"] == b["owner_id"] and a["local_id"] == b["local_id"]
        with pytest.raises(FileExistsError):
            open(path, "x")

    def test_concurrent_processes_end_with_the_same_ids(self, isolated_home):
        path = isolated_home["home"] / "config.json"
        path.write_text('{"half_life_days": 30}', encoding="utf-8")
        out = []
        t = [threading.Thread(target=lambda: out.append(n3memory._load_config())) for _ in range(4)]
        [x.start() for x in t]
        [x.join() for x in t]
        disk = json.loads(path.read_text(encoding="utf-8"))
        assert {c["owner_id"] for c in out} == {disk["owner_id"]} and disk["half_life_days"] == 30

    def test_code_version_ignores_whitespace_and_key_order(self, isolated_home):
        path = isolated_home["home"] / "config.json"
        path.write_text('{"a": 1, "b": 2}', encoding="utf-8")
        v1 = n3memory.compute_code_version()
        path.write_text('{\n  "b": 2,\n  "a": 1\n}\n', encoding="utf-8")
        assert n3memory.compute_code_version() == v1
        path.write_text('{"a": 1, "b": 3}', encoding="utf-8")
        assert n3memory.compute_code_version() != v1

    def test_server_code_version_uses_the_loaded_config(self, isolated_home, fake_embeddings):
        cfg = n3memory._load_config()
        app = n3memory.create_app(cfg)
        assert app.state.code_version == n3memory.compute_code_version()
        path = isolated_home["home"] / "config.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["half_life_days"] = 45
        path.write_text(json.dumps(data), encoding="utf-8")
        h = {"status": "ok", "root": n3memory.HOME_DIR, "code_version": app.state.code_version}
        assert n3memory._health_decision(h) == "stale"

    def test_default_keys(self):
        assert p.DEFAULT_CONFIG["weak_related_bonus"] == 0.025 and p.DEFAULT_CONFIG["connect_server_port"] is None


class TestHookSubmit:
    def _run(self, monkeypatch, event):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
        out = io.StringIO()
        monkeypatch.setattr(sys, "stdout", out)
        rc = n3memory.cmd_hook_submit()
        return rc, out.getvalue()

    def _transcript(self, tmp_path, rows):
        f = tmp_path / "t.jsonl"
        f.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return str(f)

    def _u(self, text, **kw):
        return {"type": "user", "message": {"role": "user", "content": text}, **kw}

    def _a(self, *blocks):
        return {"type": "assistant", "message": {"role": "assistant", "content": list(blocks)}}

    def test_task_notification_is_not_saved_or_searched(self, monkeypatch, fake_embeddings):
        self._run(monkeypatch, {"session_id": "s", "prompt": "first question"})
        t1 = n3memory.exclusion.read_turn_id(n3memory.MEMORY_DIR, "s")
        rc, out = self._run(monkeypatch, {"session_id": "s", "prompt": "<task-notification>done</task-notification>"})
        assert "_No relevant memories found._" in out
        assert n3memory.exclusion.read_turn_id(n3memory.MEMORY_DIR, "s") == t1

    def test_previous_reply_is_read_from_the_transcript(self, monkeypatch, fake_embeddings, tmp_path):
        self._run(monkeypatch, {"session_id": "s", "prompt": "first question"})
        t1 = n3memory.exclusion.read_turn_id(n3memory.MEMORY_DIR, "s")
        tp = self._transcript(tmp_path, [
            self._u("first question"),
            self._a({"type": "thinking", "thinking": "hmm"}, {"type": "text", "text": "early text"}, {"type": "tool_use", "id": "x"}),
            {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "r"}]}},
            {"type": "assistant", "isSidechain": True, "message": {"role": "assistant", "content": [{"type": "text", "text": "sub agent"}]}},
            self._a({"type": "text", "text": "final answer text"}),
            self._u("<command-name>/x</command-name>"),
            self._u("second question"),
        ])
        self._run(monkeypatch, {"session_id": "s", "prompt": "second question", "transcript_path": tp})
        c = d.get_connection(n3memory.DB_PATH)
        recs = {r["content"]: r["turn_id"] for r in d.get_all_memories(c)}
        c.close()
        assert recs["[claude] final answer text"] == t1 and "[claude] early text" not in recs and "[claude] sub agent" not in recs

    def test_interrupted_reply_is_found_and_resent_prompt_is_not_confused(self, tmp_path):
        tp = self._transcript(tmp_path, [
            self._u("question"), self._a({"type": "text", "text": "partial answer"}),
            self._u("[Request interrupted by user]"), self._u("question")])
        assert n3memory._read_prev_reply(tp, "question") == "partial answer"
        tp2 = self._transcript(tmp_path, [
            self._u("older"), self._a({"type": "text", "text": "older reply"}),
            self._u("question"), self._u("question")])
        assert n3memory._read_prev_reply(tp2, "question") is None

    def test_missing_transcript_is_noted_and_the_hook_continues(self, monkeypatch, fake_embeddings, isolated_home):
        rc, out = self._run(monkeypatch, {"session_id": "s", "prompt": "hello", "transcript_path": "Z:/nope.jsonl"})
        assert rc == 0 and out.startswith("# Recalled Memory Context")
        log = (isolated_home["mem"] / "audit.log").read_text(encoding="utf-8")
        assert "transcript_unreadable" in log
        c = d.get_connection(n3memory.DB_PATH)
        assert d.count_memories(c) == 1
        c.close()

    def test_search_exception_still_saves_the_question(self, monkeypatch, fake_embeddings):
        monkeypatch.setattr(n3memory, "_search_text", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
        rc, out = self._run(monkeypatch, {"session_id": "s", "prompt": "still saved"})
        assert "memory search unavailable: RuntimeError" in out
        c = d.get_connection(n3memory.DB_PATH)
        assert [r["content"] for r in d.get_all_memories(c)] == ["[user] still saved"]
        c.close()
        assert n3memory.exclusion.read_turn_id(n3memory.MEMORY_DIR, "s")

    def test_system_reminder_block_then_text(self, monkeypatch, fake_embeddings):
        self._run(monkeypatch, {"session_id": "s", "prompt": "<system-reminder>a</system-reminder>\n<system-reminder>b</system-reminder>\nReal question?"})
        c = d.get_connection(n3memory.DB_PATH)
        assert [r["content"] for r in d.get_all_memories(c)] == ["[user] Real question?"]
        c.close()
        for bad in ("<system-reminder>only</system-reminder>", "<system-reminder>x</system-reminder><task-notification>t</task-notification>",
                    "<system-reminder>never closed"):
            _, out = self._run(monkeypatch, {"session_id": "s", "prompt": bad})
            assert "_No relevant memories found._" in out

    def test_save_claude_turn_uses_the_turn_id_read_first(self, monkeypatch, fake_embeddings):
        self._run(monkeypatch, {"session_id": "s", "prompt": "q"})
        t1 = n3memory.exclusion.read_turn_id(n3memory.MEMORY_DIR, "s")
        real = n3memory._load_config
        def slow_load():
            n3memory.exclusion.write_turn_id(n3memory.MEMORY_DIR, "s", "NEXT")   # the next prompt arrives meanwhile
            return real()
        monkeypatch.setattr(n3memory, "_load_config", slow_load)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "last_assistant_message": "reply"})))
        n3memory.cmd_save_claude_turn()
        c = d.get_connection(n3memory.DB_PATH)
        rec = [r for r in d.get_all_memories(c) if r["content"] == "[claude] reply"][0]
        c.close()
        assert rec["turn_id"] == t1


class TestPurifyBeforeChunk:
    def test_text_between_two_long_blocks_survives(self, monkeypatch, fake_embeddings):
        msg = "intro\n```python\n" + "a = 1\n" * 100 + "```\nText that stays between.\n```python\n" + "b = 2\n" * 100 + "```\nend"
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "prompt": msg})))
        monkeypatch.setattr(sys, "stdout", io.StringIO())
        n3memory.cmd_hook_submit()
        c = d.get_connection(n3memory.DB_PATH)
        text = " ".join(r["content"] for r in d.get_all_memories(c))
        c.close()
        assert "Text that stays between." in text and "a = 1" not in text and "b = 2" not in text and text.count("[code omitted]") == 2


class TestChunkSentences:
    def test_japanese_text_splits_after_stops(self):
        text = ("これは長い日本語の文です" * 5 + "。") * 12
        chunks = p.chunk_text(text)
        assert len(chunks) > 1
        assert all(c.endswith("。") for c in chunks[:-1])


class TestTimeBounds:
    def test_date_only_since_is_local_midnight(self):
        got = n3memory._parse_time_bound("2026-11-13")
        want = datetime(2026, 11, 13).astimezone().astimezone(timezone.utc).isoformat()
        assert got == want

    def test_until_date_is_end_of_day_and_offsets_win(self):
        assert n3memory._parse_time_bound("2026-11-13", True).endswith(".999999+00:00") or "23:59:59" in datetime.fromisoformat(
            n3memory._parse_time_bound("2026-11-13", True)).astimezone().isoformat()
        assert n3memory._parse_time_bound("2026-11-13T09:00+09:00") == "2026-11-13T00:00:00+00:00"
        assert n3memory._parse_time_bound("2026-11-13T09:00Z") == "2026-11-13T09:00:00+00:00"
        assert n3memory._parse_time_bound("2026-11-13T09:00") == n3memory._parse_time_bound("2026-11-13 09:00")

    def test_bad_values(self, capsys):
        with pytest.raises(ValueError):
            n3memory._parse_time_bound("yesterday")
        with pytest.raises(ValueError):
            n3memory._parse_time_bound("2026-13-01")
        assert n3memory.main(["--search", "x", "--since", "yesterday"]) == 2
        assert "--since: cannot read 'yesterday'" in capsys.readouterr().err
        assert n3memory.main(["--list", "--since", "2026-12-01", "--until", "2026-11-01"]) == 2

    def test_astimezone_oserror_and_extremes(self, monkeypatch):
        assert n3memory._parse_time_bound("1969-01-01").startswith("1969-01-01")
        assert n3memory._parse_time_bound("9999-12-31", True).startswith("9999-12-31")
        assert n3memory._parse_time_bound("0001-01-01T00:00+09:00") == "0001-01-01T00:00:00+00:00"


class TestDbCorrupt:
    def _corrupt(self, content=b"this is not a database at all" * 20):
        open(n3memory.DB_PATH, "wb").write(content)

    def test_garbage_file_is_set_aside_and_noticed(self, isolated_home):
        self._corrupt()
        conn = n3memory._connect_checked("quick_check")
        conn.close()
        assert list(isolated_home["mem"].glob("n3memory.db.corrupt-*.bak"))
        assert "db_corrupt" in n3memory._read_notices()

    def test_two_corruptions_two_backups_and_sidecars_move(self, isolated_home):
        for _ in range(2):
            self._corrupt()
            (isolated_home["mem"] / "n3memory.db-wal").write_bytes(b"wal-data")
            n3memory._connect_checked("quick_check").close()
        baks = list(isolated_home["mem"].glob("n3memory.db.corrupt-*.bak"))
        assert len(baks) == 2
        assert list(isolated_home["mem"].glob("n3memory.db.corrupt-*.bak-wal"))

    def test_operational_errors_are_not_corruption(self):
        assert not n3memory._is_corruption_error(sqlite3.OperationalError("database is locked"))
        assert not n3memory._is_corruption_error(RuntimeError("sqlite-vec"))
        assert n3memory._is_corruption_error(sqlite3.DatabaseError("file is not a database"))
        assert n3memory._is_corruption_error(sqlite3.DatabaseError("database disk image is malformed"))

    def test_quick_check_runs_once_per_process(self, monkeypatch, fake_embeddings):
        seen = []
        real = n3memory._connect_checked
        monkeypatch.setattr(n3memory, "_connect_checked", lambda pragma=None: seen.append(pragma) or real(pragma))
        for i in range(3):
            n3memory._buffer_direct(f"[user] r{i}", "claude-code")
        assert seen == ["quick_check", None, None]

    def test_existing_hold_is_not_overwritten(self, isolated_home):
        c = d.get_connection(n3memory.DB_PATH)
        d.init_db(c)
        d.insert_memory(c, d.new_id(), "x", d.now_iso(), "o")
        wal = isolated_home["mem"] / "n3memory.db-wal"
        assert wal.exists()
        hold = isolated_home["mem"] / "n3memory.db-wal.n3mc-hold"
        hold.write_bytes(b"keep me")
        n3memory._make_holds()
        assert hold.read_bytes() == b"keep me"
        c.close()

    def test_sidecar_move_failure_keeps_holds_and_raises(self, isolated_home, monkeypatch):
        self._corrupt()
        (isolated_home["mem"] / "n3memory.db-wal").write_bytes(b"wal")
        real_replace = os.replace
        def failing(src, dst):
            if str(src).endswith("-wal") or str(src).endswith(".n3mc-hold"):
                raise PermissionError("in use")
            return real_replace(src, dst)
        monkeypatch.setattr(n3memory.os, "replace", failing)
        with pytest.raises(Exception):
            n3memory._connect_checked("quick_check")
        assert "db_quarantine_incomplete" in n3memory._read_notices() and "db_corrupt" not in n3memory._read_notices()
        assert not os.path.exists(n3memory.DB_PATH)
        monkeypatch.setattr(n3memory.os, "replace", real_replace)
        n3memory._connect_checked("quick_check").close()
        assert "db_corrupt" in n3memory._read_notices() and "db_quarantine_incomplete" not in n3memory._read_notices()


class TestInit:
    def _settings(self, isolated_home):
        return isolated_home["user"] / ".claude" / "settings.json"

    def test_pro_style_hook_is_kept_and_reported(self, isolated_home, capsys):
        s = self._settings(isolated_home)
        s.write_text(json.dumps({"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": 'python ".../N3MemoryCore/n3mc_hook.py"'}]}]}}), encoding="utf-8")
        assert n3memory._register_hooks() == 0
        data = json.loads(s.read_text(encoding="utf-8"))
        cmds = [h["command"] for e in data["hooks"]["UserPromptSubmit"] for h in e["hooks"]]
        assert any("N3MemoryCore/n3mc_hook.py" in c for c in cmds) and len(cmds) == 2
        assert "Another N3MC hook is registered for UserPromptSubmit" in capsys.readouterr().out

    def test_rerun_writes_nothing_and_does_not_duplicate(self, isolated_home):
        n3memory._register_hooks()
        s = self._settings(isolated_home)
        first = s.read_bytes()
        mtime = s.stat().st_mtime_ns
        n3memory._register_hooks()
        assert s.read_bytes() == first and s.stat().st_mtime_ns == mtime
        data = json.loads(first)
        assert len(data["hooks"]["UserPromptSubmit"]) == 1 and len(data["hooks"]["Stop"]) == 1

    def test_timeout_and_rules(self, isolated_home):
        s = self._settings(isolated_home)
        s.write_text(json.dumps({"permissions": {"allow": ["Bash(ls)"]}, "autoUpdatesChannel": "x"}), encoding="utf-8")
        n3memory._register_hooks()
        data = json.loads(s.read_text(encoding="utf-8"))
        assert data["autoUpdatesChannel"] == "x" and "Bash(ls)" in data["permissions"]["allow"]
        assert set(n3memory.PERMISSION_RULES) <= set(data["permissions"]["allow"])
        for ev in ("UserPromptSubmit", "Stop"):
            assert data["hooks"][ev][0]["hooks"][0]["timeout"] == 120
        assert list(s.parent.glob("settings.json.bak-n3mc-*"))

    def test_entry_without_timeout_is_replaced(self, isolated_home):
        s = self._settings(isolated_home)
        s.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "C:/x/Scripts/n3mc-stop-hook.exe"}]}]}}), encoding="utf-8")
        n3memory._register_hooks()
        stop = json.loads(s.read_text(encoding="utf-8"))["hooks"]["Stop"]
        assert len(stop) == 1 and stop[0]["hooks"][0]["timeout"] == 120

    def test_null_command_kept(self, isolated_home):
        s = self._settings(isolated_home)
        s.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": None}]}]}}), encoding="utf-8")
        assert n3memory._register_hooks() == 0
        assert len(json.loads(s.read_text(encoding="utf-8"))["hooks"]["Stop"]) == 2

    def test_invalid_json_and_cp932_untouched(self, isolated_home, capsys):
        s = self._settings(isolated_home)
        s.write_text("{bad", encoding="utf-8")
        assert n3memory._register_hooks() == 1 and s.read_text(encoding="utf-8") == "{bad"
        raw = '{"note": "日本語"}'.encode("cp932")
        s.write_bytes(raw)
        assert n3memory._register_hooks() == 1 and s.read_bytes() == raw

    def test_shell_path_quoting(self):
        assert n3memory.shell_path("C:/ok/path/x.exe") == "C:/ok/path/x.exe"
        assert n3memory.shell_path("C:/Users/O'Brien/x.exe") == '"C:/Users/O\'Brien/x.exe"'
        assert n3memory.shell_path("C:/a&b/x.exe").startswith('"')
        assert n3memory.shell_path("C:/a $b/`x`.exe") == '"C:/a \\$b/\\`x\\`.exe"'

    def test_resolve_cmd_finds_scripts_folder_without_path(self, tmp_path, monkeypatch):
        scripts = tmp_path / "Scripts"
        scripts.mkdir()
        (scripts / "n3mc-hook.exe").write_bytes(b"")
        monkeypatch.setattr(n3memory.sysconfig, "get_path", lambda name, scheme=None: str(scripts))
        monkeypatch.setattr(n3memory.shutil, "which", lambda n: None)
        assert n3memory.resolve_cmd("n3mc-hook") == (scripts / "n3mc-hook.exe").as_posix()

    def test_python_m_fallback_quotes_only_when_needed(self, monkeypatch):
        monkeypatch.setattr(n3memory.sysconfig, "get_path", lambda name, scheme=None: "Z:/none")
        monkeypatch.setattr(n3memory.shutil, "which", lambda n: None)
        monkeypatch.setattr(n3memory.sys, "executable", "C:/py/python.exe")
        assert n3memory.resolve_cmd("n3mc-hook") == "C:/py/python.exe -m n3memorycore.n3mc_hook"
        monkeypatch.setattr(n3memory.sys, "executable", "C:/Program Files/py/python.exe")
        assert n3memory.resolve_cmd("n3mc-hook").startswith('"C:/Program Files/py/python.exe" -m')

    def test_init_with_unopenable_db_does_not_register(self, isolated_home, capsys):
        os.makedirs(n3memory.DB_PATH)              # a folder where the DB file should be
        assert n3memory.cmd_init() == 1
        assert "the hooks were not registered" in capsys.readouterr().err
        assert not (isolated_home["user"] / ".claude" / "settings.json").exists()


class TestSaveFailedNotice:
    def test_cleared_by_a_successful_server_save(self, monkeypatch, cfg):
        n3memory._notify("save_failed", "x")
        monkeypatch.setattr(n3memory, "_server_ready", lambda c: True)
        monkeypatch.setattr(n3memory, "_post", lambda *a, **k: {"status": "ok", "count": 1})
        assert n3memory._save_record("[user] hi", "claude-code", "T", "s", cfg) == "ok"
        assert "save_failed" not in n3memory._read_notices()
        n3memory._notify("save_failed", "x")
        monkeypatch.setattr(n3memory, "_post", lambda *a, **k: {"status": "skipped", "count": 0})
        n3memory._save_record("[user] hi", "claude-code", "T", "s", cfg)
        assert "save_failed" not in n3memory._read_notices()

    def test_direct_failure_sets_it(self, monkeypatch, cfg, capsys):
        monkeypatch.setattr(n3memory, "_connect_checked", lambda pragma=None: (_ for _ in ()).throw(RuntimeError("locked")))
        assert n3memory._buffer_direct("[user] x", "claude-code", cfg=cfg) == "failed"
        assert "save_failed" in n3memory._read_notices()
        assert "物理保存に失敗" in capsys.readouterr().err


class TestHousekeeping:
    def test_old_turn_files_removed_and_audit_rotated(self, isolated_home, monkeypatch):
        mem = isolated_home["mem"]
        old, new = mem / "turn_id_old.txt", mem / "turn_id_new.txt"
        old.write_text("a"), new.write_text("b")
        os.utime(old, (1, 1))
        (mem / "audit.log").write_text("x" * 100)
        monkeypatch.setattr(n3memory, "AUDIT_ROTATE_BYTES", 50)
        n3memory.cmd_stop()
        assert not old.exists() and new.exists() and (mem / "audit.log.1").exists() and not (mem / "audit.log").exists()


class TestModelRetry:
    def test_failed_load_is_not_retried_for_a_minute(self, monkeypatch):
        calls = []
        monkeypatch.setattr(p, "_load_model", lambda name: calls.append(name) or (_ for _ in ()).throw(OSError("offline")))
        monkeypatch.setattr(p, "_MODEL", None)
        monkeypatch.setattr(p, "_LAST_LOAD_FAILURE", None)
        for _ in range(3):
            with pytest.raises(Exception):
                p.get_model("some/model")
        assert len(calls) == 1

    def test_env_variable_has_no_effect(self, monkeypatch):
        monkeypatch.setenv("N3MC_EMBED_MODEL", "other/model")
        assert "N3MC_EMBED_MODEL" not in open(p.__file__, encoding="utf-8").read()


class TestPackaging:
    def test_psutil_is_a_dependency(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        text = open(os.path.join(root, "pyproject.toml"), encoding="utf-8").read()
        assert '"psutil' in text.split("dependencies = [")[1].split("]")[0]


class TestRepairLocking:
    def test_busy_timeout_constant(self):
        assert d.BUSY_TIMEOUT_SECONDS == 10

    def test_writer_is_not_blocked_while_a_batch_is_embedded(self, conn, monkeypatch):
        for i in range(3):
            d.insert_memory(conn, d.new_id(), f"[user] no vector {i}", d.now_iso(), "o")
        waited = {}
        def slow_embed(texts):
            other = d.get_connection(n3memory.DB_PATH)
            other.execute("PRAGMA busy_timeout = 500")
            t0 = time.monotonic()
            other.execute("BEGIN IMMEDIATE")
            waited["s"] = time.monotonic() - t0
            other.rollback()
            other.close()
            return [fake_embed(t) for t in texts]
        monkeypatch.setattr(n3memory, "embed_passages", slow_embed)
        assert n3memory._repair(conn, n3memory._load_config()) == 3
        assert waited["s"] < 0.5

    def test_two_repairs_over_the_same_rows(self, conn, monkeypatch):
        for i in range(4):
            d.insert_memory(conn, d.new_id(), f"[user] shared {i}", d.now_iso(), "o")
        c2 = d.get_connection(n3memory.DB_PATH)
        calls = {"n": 0}
        def embed_and_race(texts):
            calls["n"] += 1
            if calls["n"] == 1:
                n3memory._repair(c2, n3memory._load_config())     # the other chat repairs the same rows meanwhile
            return [fake_embed(t) for t in texts]
        monkeypatch.setattr(n3memory, "embed_passages", embed_and_race)
        n3memory._repair(conn, n3memory._load_config())
        assert conn.execute("SELECT COUNT(*) c FROM memories_vec").fetchone()["c"] == 4
        c2.close()


class TestWeakMatches:
    def test_refill_order_flags_and_limits(self, conn, fake_embeddings):
        q = "Q weak"
        add(conn, "[user] strong", vec=vec_with_cos(q, 0.99))
        add(conn, "[user] w1", vec=vec_with_cos(q, 0.80, "a"))
        add(conn, "[user] w2", vec=vec_with_cos(q, 0.70, "b"))
        add(conn, "[user] w3", vec=vec_with_cos(q, 0.60, "c"))
        res = p.hybrid_search(conn, q, {})["results"]
        assert [r["content"] for r in res] == ["[user] strong", "[user] w1", "[user] w2"]
        assert [r["weak"] for r in res] == [False, True, True]
        assert p.hybrid_search(conn, q, {"min_results": 0})["results"][0]["content"] == "[user] strong"
        assert len(p.hybrid_search(conn, q, {"min_results": 0})["results"]) == 1
        assert len(p.hybrid_search(conn, q, {"min_results": 5, "search_result_limit": 2})["results"]) == 2

    def test_weak_cos_is_real_not_zero(self, conn, fake_embeddings):
        add(conn, "[user] w", vec=vec_with_cos("Q weak2", 0.8))
        r = p.hybrid_search(conn, "Q weak2", {})["results"][0]
        assert r["weak"] and abs(r["cos_sim"] - 0.8) < 0.01 and r["filter_score"] > 0.5

    def test_orthogonal_candidates_are_not_added(self, conn, fake_embeddings):
        add(conn, "[user] ortho", vec=vec_with_cos("Q weak3", 0.0))
        assert p.hybrid_search(conn, "Q weak3", {})["results"] == []

    def test_weak_rows_do_not_feed_pairs_and_same_content_skipped(self, conn, fake_embeddings):
        q = "Q weak4"
        add(conn, "[user] strong", "T1", vec=vec_with_cos(q, 0.99))
        add(conn, "[user] strong", "T2", vec=vec_with_cos(q, 0.80, "z"))
        add(conn, "[user] weakrow", "T3", vec=vec_with_cos(q, 0.80, "y"))
        data = p.hybrid_search(conn, q, {})
        assert [r["content"] for r in data["results"]] == ["[user] strong", "[user] weakrow"]
        assert "T3" not in data["pairs"] and "T1" in data["pairs"]

    def test_empty_query_returns_nothing(self, conn, fake_embeddings):
        add(conn, "[user] x")
        assert p.hybrid_search(conn, "  ", {})["results"] == []

    def test_related_term_bonus_lifts_a_weak_candidate(self, conn, fake_embeddings):
        q = "Q weak5 question"
        add(conn, "[user] alpha zebrafish note", "T1", vec=vec_with_cos(q, 0.99, "1"))
        add(conn, "[user] beta zebrafish memo", "T2", vec=vec_with_cos(q, 0.97, "2"))
        add(conn, "[user] gamma plain one", "T3", vec=vec_with_cos(q, 0.80, "3"))      # higher filter_score
        add(conn, "[user] delta zebrafish record", "T4", vec=vec_with_cos(q, 0.79, "4"))
        for i in range(10):
            add(conn, f"[user] filler{i} text", f"F{i}", vec=vec_with_cos(q, 0.1, f"f{i}"))
        res = p.hybrid_search(conn, q, {"min_results": 3})["results"]
        weak = [r["content"] for r in res if r["weak"]]
        assert weak[0] == "[user] delta zebrafish record"
        res0 = p.hybrid_search(conn, q, {"min_results": 3, "weak_related_bonus": 0})["results"]
        assert [r["content"] for r in res0 if r["weak"]][0] == "[user] gamma plain one"
        assert p.DEFAULT_CONFIG["weak_related_bonus"] == 0.025


class TestContextLimit:
    def _data(self, n=20, size=400, pair_rows=3):
        rows = [{"id": f"id{i}", "content": f"[claude] {i:02d}" + "あ" * size, "timestamp": "2026-11-13T01:34:56+00:00",
                 "turn_id": f"T{i}", "score": 1.0 - i * 0.01, "weak": False, "agent_name": "claude-code"} for i in range(n)]
        pairs = {f"T{i}": [{"id": f"p{i}{j}", "content": "い" * 300, "timestamp": "2026-11-13T01:34:56+00:00"} for j in range(pair_rows)]
                 for i in range(3)}
        return {"results": rows, "pairs": pairs, "pairs_omitted": {}}

    def test_size_counts_utf16_and_newlines(self):
        assert p.context_size("ab\ncd") == 6 and p.context_size("😀") == 2

    def test_unlimited_without_max_chars(self):
        assert p.context_size(p.render_memory_context("q", self._data())) > 10000

    def test_fits_and_drops_lowest_ranked_first(self):
        out = p.render_memory_context("q", self._data(), max_chars=9500)
        assert p.context_size(out) + 2 <= 9500
        assert "lower-ranked match(es) omitted to keep this block within the context limit" in out
        assert "[claude] 00" in out and "[claude] 19" not in out

    def test_keeps_three_top_matches_and_drops_pairs_next(self):
        out = p.render_memory_context("q", self._data(n=5, size=900, pair_rows=3), max_chars=5000)
        assert p.context_size(out) + 2 <= 5000 and out.count("## [") >= 3
        assert out.count("### turn_id:") < 3          # the last exchanges went first

    def test_long_query_line_is_shortened_then_text_cut(self):
        q = "質" * 9000
        out = p.render_memory_context(q, self._data(n=3, size=100, pair_rows=0), max_chars=2500)
        assert p.context_size(out) + 2 <= 2500 and out.startswith("# Recalled Memory Context\nSearch query: 質")
        out = p.render_memory_context("q", self._data(n=3, size=3000, pair_rows=0), max_chars=2000)
        assert p.context_size(out) + 2 <= 2000 and out.rstrip().endswith("_(cut here to keep this block within the context limit.)_")

    def test_hook_uses_context_max_chars_and_search_does_not(self, monkeypatch, fake_embeddings, capsys):
        c = d.get_connection(n3memory.DB_PATH)
        d.init_db(c)
        for i in range(20):
            add(c, "[claude 1/1] " + "内容です。" * 80, f"T{i}", vec=vec_with_cos("内容", 0.97 - i * 0.001, str(i)))
        c.close()
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "prompt": "内容"})))
        out = io.StringIO()
        monkeypatch.setattr(sys, "stdout", out)
        n3memory.cmd_hook_submit()
        assert p.context_size(out.getvalue()) + 2 <= 9500
        monkeypatch.setattr(sys, "stdout", sys.__stdout__)

    def test_config_range(self, isolated_home):
        for bad in (1999, 10001, 9500.5, "9500"):
            (isolated_home["home"] / "config.json").write_text(json.dumps({"context_max_chars": bad}), encoding="utf-8")
            assert n3memory._load_config()["context_max_chars"] == 9500
            assert "context_max_chars" in n3memory._read_notices()["config_type"]["message"]
        (isolated_home["home"] / "config.json").write_text(json.dumps({"context_max_chars": 10000}), encoding="utf-8")
        assert n3memory._load_config()["context_max_chars"] == 10000


# ---------------------------------------------------------------- second review: exclusion, long messages, duplicates

from n3memorycore import exclusion  # noqa: E402


class TestCodeIsNotACredential:
    @pytest.mark.parametrize("text", [
        "password: Optional[str] = None", "secret = settings.SECRET_KEY",
        'access_token = token_response["access_token"]', 'api_key = "YOUR_API_KEY"',
        'password = input("Password: ")', "client_secret=client_secret,", "password=hash_password(pw)",
        'auth_token = request.headers.get("Authorization")', "password = getpass.getpass()",
        'api_key = config["api_key"]', "パスワード：忘れた場合はリセットしてください",
        "secret = secrets.token_urlsafe(32)", "password = models.CharField(max_length=128)",
        'password = self.cleaned_data["password"]', "auth_token = generate_token(user)", "password=args.password",
        "api_key=self.api_key,", 'password = request.form["password"]', "def login(username, password=None):",
        'access_token=resp.json()["access_token"]', "password: z.string().min(8)", "secret = os.urandom(32)",
        "auth_token: Optional[str] = None,", "password = db.Column(db.String(128))",
    ])
    def test_code_lines_are_saved(self, text):
        assert not exclusion.has_credential(text)

    @pytest.mark.parametrize("text", [
        "password = hunter2abc", "API_KEY=sk-proj-abcdefghijklmnopqrstuvwx",
        "export GITHUB_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz0123",
        "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc.def",
        "aws_secret_access_key = wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "-----BEGIN OPENSSH PRIVATE KEY-----",
        '"client_secret": "GOCSPX-abcdefghijklmnop"', "ANTHROPIC_API_KEY=sk-ant-api03-AbCdEfGhIjKlMnOpQrStUv",
        "DB_PASSWORD=Xk9mQ2vLp7", "パスワード: Xk9mQ2vLp7", "AKIAIOSFODNN7EXAMPLE", "password = P@ss.word1",
    ])
    def test_secrets_are_still_detected(self, text):
        assert exclusion.has_credential(text)


class TestMoreCredentials:
    @pytest.mark.parametrize("text", [
        "token: xox" + "b-123456789012-abcdefghijklmnopqrstuvwx", "gl" + "pat-AbCdEfGhIjKlMnOpQrSt",  # split: no token-shaped literal
        "DATABASE_URL=postgres://app:S3cretPw9@db.example.com/app", 'token = "a8f5f167f44f4964e6c998dee827110c"',
        "TOKEN=a8f5f167f44f4964e6c998dee827110c",
    ])
    def test_detected(self, text):
        assert exclusion.has_credential(text)

    @pytest.mark.parametrize("text", [
        "max_tokens=4096", "token = tokenizer(text)", "token = line.split()[0]", "token: string",
        "next_token = None", "postgres://localhost:5432/app", "https://user@example.com/path",
        "The token: required field is missing",
    ])
    def test_not_detected(self, text):
        assert not exclusion.has_credential(text)


class TestSaveRefusalReview2:
    @pytest.mark.parametrize("text", [
        "今の内容はメモリに残さないで", "以降の会話は記録不要です", "これは記憶に入れないでください",
        "この件は内緒にして、保存もしないで", "これは記録しないで、お願いします", "don't log it",
    ])
    def test_refusals(self, text):
        assert exclusion.is_save_refusal(text)

    @pytest.mark.parametrize("text", [
        "ログは記録しないで、標準出力に出して", "この関数の結果は保存しないでください", "変更は保存しないでね",
        "そのファイルは忘れてください", "内容の記録は不要です、とドキュメントに書いて",
        "ここでファイルを保存しないでください", "条件は保存しないで",
    ])
    def test_not_refusals(self, text):
        assert not exclusion.is_save_refusal(text)


class TestLongMessageBudget:
    LONG = " ".join(f"Sentence number {i} talks about the deployment plan." for i in range(40))

    def test_chunks_past_the_budget_are_written_without_vectors(self, monkeypatch, fake_embeddings, cfg):
        monkeypatch.setattr(n3memory, "HOOK_SAVE_BUDGET_SECONDS", 0)
        monkeypatch.setattr(n3memory, "_save_record", lambda *a, **k: pytest.fail("the server path was used"))
        statuses = n3memory._save_chunks("user", self.LONG, "turn-1", "s", cfg)
        n = len(statuses)
        assert n > 1 and statuses == ["ok"] * n
        c = d.get_connection(n3memory.DB_PATH)
        try:
            rows = c.execute("SELECT content, turn_id FROM memories ORDER BY rowid").fetchall()
            assert [r["content"].split("]")[0] + "]" for r in rows] == [f"[user {i}/{n}]" for i in range(1, n + 1)]
            assert {r["turn_id"] for r in rows} == {"turn-1"}
            assert len(d.find_unindexed_memories(c)) == n
            n3memory._repair(c, cfg)
            assert d.find_unindexed_memories(c) == []
        finally:
            c.close()

    def test_within_the_budget_the_server_path_is_used(self, monkeypatch, cfg):
        calls = []
        monkeypatch.setattr(n3memory, "_save_record", lambda rec, *a, **k: calls.append(rec) or "ok")
        n3memory._save_chunks("user", self.LONG, "turn-1", "s", cfg)
        assert len(calls) > 1

    def test_connected_mode_keeps_sending(self, monkeypatch, cfg):
        calls = []
        monkeypatch.setattr(n3memory, "HOOK_SAVE_BUDGET_SECONDS", 0)
        monkeypatch.setattr(n3memory, "_connection_mode", lambda c: ("connected", (18599, "/x")))
        monkeypatch.setattr(n3memory, "_save_record", lambda rec, *a, **k: calls.append(rec) or "ok")
        monkeypatch.setattr(n3memory, "_buffer_direct", lambda *a, **k: pytest.fail("direct write in connected mode"))
        n3memory._save_chunks("user", self.LONG, "turn-1", "s", cfg)
        assert len(calls) > 1


class TestNoDuplicateReplyWithoutTurnFile:
    _run = TestHookSubmit._run
    _transcript = TestHookSubmit._transcript
    _u = TestHookSubmit._u
    _a = TestHookSubmit._a

    def _replies(self):
        c = d.get_connection(n3memory.DB_PATH)
        try:
            return [r["content"] for r in d.get_all_memories(c) if r["content"].startswith("[claude")]
        finally:
            c.close()

    def _stop(self, monkeypatch, reply):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "last_assistant_message": reply})))
        n3memory.cmd_save_claude_turn()

    def _second(self, monkeypatch, tmp_path):
        tp = self._transcript(tmp_path, [self._u("first question"), self._a({"type": "text", "text": "the answer"}),
                                         self._u("second question")])
        self._run(monkeypatch, {"session_id": "s", "prompt": "second question", "transcript_path": tp})

    def test_reply_saved_by_stop_is_not_saved_again(self, monkeypatch, fake_embeddings, tmp_path):
        self._run(monkeypatch, {"session_id": "s", "prompt": "first question"})
        self._stop(monkeypatch, "the answer")
        os.remove(n3memory.exclusion.turn_id_path(n3memory.MEMORY_DIR, "s"))
        self._second(monkeypatch, tmp_path)
        assert self._replies() == ["[claude] the answer"]

    def test_reply_missing_from_the_db_is_saved(self, monkeypatch, fake_embeddings, tmp_path):
        self._run(monkeypatch, {"session_id": "s", "prompt": "first question"})
        os.remove(n3memory.exclusion.turn_id_path(n3memory.MEMORY_DIR, "s"))
        self._second(monkeypatch, tmp_path)
        assert self._replies() == ["[claude] the answer"]


class TestExcludedPreviousReply:
    """A reply of a refused turn is left out of the entry point's audit line, the DB and the context."""
    _run = TestHookSubmit._run
    _transcript = TestHookSubmit._transcript
    _u = TestHookSubmit._u
    _a = TestHookSubmit._a
    REPLY = "zebra-quartz reply of the refused turn"

    def _entry(self, monkeypatch, event):
        from n3memorycore import n3mc_hook
        monkeypatch.setattr(n3mc_hook.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0})())
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
        n3mc_hook.main()

    def _audit(self, isolated_home):
        f = isolated_home["mem"] / "audit.log"
        return f.read_text(encoding="utf-8") if f.exists() else ""

    def _records(self):
        if not os.path.exists(n3memory.DB_PATH):
            return []
        c = d.get_connection(n3memory.DB_PATH)
        try:
            return [(r["content"], r["turn_id"]) for r in d.get_all_memories(c)]
        finally:
            c.close()

    @pytest.mark.parametrize("reply", [REPLY, [{"type": "text", "text": REPLY}]])
    def test_refused_turn_reply_attached_to_the_next_prompt(self, monkeypatch, fake_embeddings, isolated_home, reply):
        self._entry(monkeypatch, {"session_id": "s", "prompt": "この会話は保存しないでください"})
        self._run(monkeypatch, {"session_id": "s", "prompt": "この会話は保存しないでください"})
        event = {"session_id": "s", "prompt": "next ordinary question", "last_assistant_message": reply}
        self._entry(monkeypatch, event)
        _, out = self._run(monkeypatch, event)
        log = self._audit(isolated_home)
        assert "zebra-quartz" not in log and "next ordinary question" in log
        contents = [c for c, _ in self._records()]
        assert contents == ["[user] next ordinary question"]
        assert "zebra-quartz" not in out

    def test_other_sessions_are_not_affected(self, monkeypatch, fake_embeddings, isolated_home):
        self._entry(monkeypatch, {"session_id": "s", "prompt": "この会話は保存しないでください"})
        self._run(monkeypatch, {"session_id": "s", "prompt": "この会話は保存しないでください"})
        self._run(monkeypatch, {"session_id": "t", "prompt": "first in t"})
        event = {"session_id": "t", "prompt": "second in t", "last_assistant_message": "a normal reply in t"}
        self._entry(monkeypatch, event)
        self._run(monkeypatch, event)
        assert "a normal reply in t" in self._audit(isolated_home)
        assert "[claude] a normal reply in t" in [c for c, _ in self._records()]

    def _refuse_without_turn_file(self, monkeypatch):
        real = exclusion.write_turn_id
        monkeypatch.setattr(exclusion, "write_turn_id", lambda *a: (_ for _ in ()).throw(OSError("ro")))
        self._run(monkeypatch, {"session_id": "s", "prompt": "この会話は保存しないでください"})
        monkeypatch.setattr(exclusion, "write_turn_id", real)
        assert exclusion.read_turn_id(n3memory.MEMORY_DIR, "s") == ""
        assert exclusion.is_turn_excluded(n3memory.MEMORY_DIR, "s", "")

    def test_empty_turn_id_marker_attached_reply(self, monkeypatch, fake_embeddings, isolated_home):
        self._refuse_without_turn_file(monkeypatch)
        event = {"session_id": "s", "prompt": "next ordinary question", "last_assistant_message": self.REPLY}
        self._entry(monkeypatch, event)
        self._run(monkeypatch, event)
        assert "zebra-quartz" not in self._audit(isolated_home)
        assert [c for c, _ in self._records()] == ["[user] next ordinary question"]
        # the next reply goes with the next question
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "last_assistant_message": "answer two"})))
        n3memory.cmd_save_claude_turn()
        recs = dict(self._records())
        assert recs["[claude] answer two"] == recs["[user] next ordinary question"]

    def test_empty_turn_id_marker_transcript_reply(self, monkeypatch, fake_embeddings, isolated_home, tmp_path):
        self._refuse_without_turn_file(monkeypatch)
        tp = self._transcript(tmp_path, [self._u("この会話は保存しないでください"),
                                         self._a({"type": "text", "text": self.REPLY}),
                                         self._u("next ordinary question")])
        _, out = self._run(monkeypatch, {"session_id": "s", "prompt": "next ordinary question", "transcript_path": tp})
        assert [c for c, _ in self._records()] == ["[user] next ordinary question"]
        assert "zebra-quartz" not in out

class TestSaveRefusalSameRule:
    """The save-refusal rule shared by N3MC Free, Pro, MCP Pro and the Arnolf edition."""

    @pytest.mark.parametrize("text", [
        "今の内容はメモリに残さないで", "以降の会話は記録不要です", "これは記憶に入れないでください",
        "この件は内緒にして、保存もしないで", "これは記録しないで、お願いします", "保存はやめてください",
        "今のは忘れて。", "Please forget what I just said", "ここだけの話ですが、来月辞めます",
        "I don't want this to be saved.", "この話は忘れてください",
    ])
    def test_refusals(self, text):
        assert exclusion.is_save_refusal(text)

    @pytest.mark.parametrize("text", [
        "ログは記録しないで、標準出力に出して", "この関数の結果は保存しないでください", "変更は保存しないでね",
        "そのファイルは忘れてください", "内容の記録は不要です、とドキュメントに書いて",
        "ここでファイルを保存しないでください", "条件は保存しないで", "Never store this in the session; use a cookie.",
        "Don't forget that the deploy is tomorrow", "forget this bug, the real issue is X",
        "ファイルの保存はやめて、メモリで処理するように直して",
    ])
    def test_not_refusals(self, text):
        assert not exclusion.is_save_refusal(text)

class TestExclusionReview20261210:
    @pytest.mark.parametrize("text", [
        "変更内容は保存しないでください。", "エラーメッセージは記録しないでください。", "ログにエラーメッセージを記録しないで。",
        "フォームの入力内容は保存しないで、毎回クリアして。", "Forget it. Let's try a different approach.",
        "Forget that. Use Redis instead.", "それは忘れて、Bでやって",
    ])
    def test_ordinary_requests_are_saved(self, text):
        assert not exclusion.is_save_refusal(text)

    @pytest.mark.parametrize("text", [
        "この話は忘れてください", "今の内容はメモリに残さないで", "この会話の内容は保存しないで", "覚えないでください",
        "記録しないで。", "forget this conversation", "この件は忘れて、お願いします",
    ])
    def test_refusals_stay(self, text):
        assert exclusion.is_save_refusal(text)

    @pytest.mark.parametrize("text", [
        "def verify(password: SecretStr):", "interface Props { token: AccessToken }", "Bearer YOUR_ACCESS_TOKEN_HERE",
        "bypass = Xy7kq2ab", "Basic auth is used here for the admin page", "--token $TOKEN",
    ])
    def test_code_and_placeholders_are_saved(self, text):
        assert not exclusion.has_credential(text)

    @pytest.mark.parametrize("text", [
        "PGPASSWORD=Xy7kq2ab", "DB_PASS=Xy7kq2ab", "MYSQL_PWD=Xy7kq2ab",
        "Authorization: Basic dXNlcjpwYXNzd29yZDEyMw==", "--password Xy7kq2ab", "mysql -u root --password=Xy7kq2ab",
        "sk_" + "live_51HxAbCdEfGhIjKlMnOp", "hf_" + "AbCdEfGhIjKlMnOpQrStUvWxYz012345",
        "eyJhbGciOiJIUzI1NiJ9" + ".eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N",
        "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc.def", "access_token: AbCdEf",
    ])
    def test_more_secrets_are_detected(self, text):
        assert exclusion.has_credential(text)

    @pytest.mark.parametrize("make", [
        lambda: "a." * 100000, lambda: "a+" * 100000, lambda: "x記録しないで、x" * 22000,
        lambda: "これは" + "x" * 200000 + "記録しないで",
    ])
    def test_long_input_stays_fast(self, make):
        text = make()
        t0 = time.monotonic()
        exclusion.prompt_excluded({"prompt": text})
        assert time.monotonic() - t0 < 5
