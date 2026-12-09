"""Layer 5: search shaping, Japanese FTS, bigram index, system inputs, reply rerank (no model)."""
import io
import json
import sys

import pytest

from .conftest import fake_embed
from n3memorycore import n3memory
from n3memorycore.core import database as d
from n3memorycore.core import processor as p


def add(conn, content, turn_id=None, ts=None, vec=None, session=None, agent="claude-code"):
    return d.insert_memory(conn, d.new_id(), content, ts or d.now_iso(), "o",
                           vec if vec is not None else fake_embed(content), "l", agent, session, turn_id=turn_id)


class TestJapaneseFts:
    def test_sentence_without_spaces_hits(self, conn):
        add(conn, "[user] 今日の天気はとても良い晴れでした")
        assert d.search_fts(conn, "天気はどうですか今日の天気")

    def test_hiragana_only_trigrams_dropped(self):
        q = d._build_fts_query("してください")
        assert q == ""

    def test_symbols_and_two_chars_do_not_raise(self, conn):
        add(conn, "[user] 記憶の設定")
        for q in ("!!!???", "東京", "AI", "\\ / # = @", ""):
            d.search_fts(conn, q)
            d.search_fts_bigram(conn, q)


class TestBigramIndex:
    def test_bigram_text(self):
        assert d.bigram_text("N3MCの設定") == "N3MC の設 設定"

    def test_two_char_words_hit(self, conn, fake_embeddings):
        add(conn, "[user] 記憶の保存について PR も見る")
        assert d.search_fts_bigram(conn, "記憶")
        assert d.search_fts_bigram(conn, "PR")
        res = p.hybrid_search(conn, "記憶", {})
        assert any("記憶" in r["content"] for r in res["results"])

    def test_bigram_failure_keeps_trigram(self, conn, monkeypatch, fake_embeddings):
        add(conn, "[user] the quick brown fox")
        def boom(*a, **k):
            raise RuntimeError("bi")
        monkeypatch.setattr(p, "search_fts_bigram", boom)
        assert p.hybrid_search(conn, "quick brown fox", {})["results"]

    def test_delete_removes_bigram_rows(self, conn):
        mid = d.new_id()
        d.insert_memory(conn, mid, "[user] 記憶の設定", d.now_iso(), "o")
        d.delete_memory(conn, mid)
        assert conn.execute("SELECT COUNT(*) c FROM memories_fts_bi").fetchone()["c"] == 0


class TestSystemInputs:
    def _run(self, monkeypatch, prompt):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s", "prompt": prompt})))
        out = io.StringIO()
        monkeypatch.setattr(sys, "stdout", out)
        n3memory.cmd_hook_submit()
        return out.getvalue()

    def test_system_inputs_are_skipped(self, monkeypatch, fake_embeddings):
        for prompt in ("<agent-message from=x>done</agent-message>", "<system-reminder>only</system-reminder>",
                       "<task-notification>x</task-notification>"):
            out = self._run(monkeypatch, prompt)
            assert "_No relevant memories found._" in out
        assert n3memory.exclusion.read_turn_id(n3memory.MEMORY_DIR, "s") == ""

    def test_user_question_starting_like_markup_is_kept(self, monkeypatch, fake_embeddings):
        self._run(monkeypatch, "<div>how do I center this?</div>")
        self._run(monkeypatch, "<agent-message>what is this tag?</agent-message>")
        c = d.get_connection(n3memory.DB_PATH)
        assert d.count_memories(c) == 2
        c.close()

    def test_reminder_block_then_user_text_is_saved_without_the_block(self, monkeypatch, fake_embeddings):
        self._run(monkeypatch, "<system-reminder>ctx</system-reminder>\nWhat is the plan?")
        c = d.get_connection(n3memory.DB_PATH)
        assert [r["content"] for r in d.get_all_memories(c)] == ["[user] What is the plan?"]
        c.close()


class TestReplyRerank:
    def _setup(self, conn):
        q = "how do I configure the server port"
        # turn A: question wording close to the query, reply unrelated; turn B: other wording, reply close
        add(conn, "[user] " + q, "A", vec=fake_embed(q))
        add(conn, "[claude] unrelated cooking", "A", vec=fake_embed("cooking"))
        add(conn, "[user] something else entirely", "B", vec=fake_embed(q + " x"))
        add(conn, "[claude] set the port in config", "B", vec=fake_embed(q))
        return q

    def test_off_by_default(self, conn, fake_embeddings):
        q = self._setup(conn)
        assert p.DEFAULT_CONFIG["reply_sim_rerank_enabled"] is False
        res = p.hybrid_search(conn, q, {})["results"]
        assert res[0]["turn_id"] == "A"

    def test_on_moves_close_reply_up(self, conn, fake_embeddings):
        q = self._setup(conn)
        res = p.hybrid_search(conn, q, {"reply_sim_rerank_enabled": True, "reply_sim_alpha": 0.9,
                                        "vector_min_cos": 0.0, "relative_min_score_ratio": 0.0})["results"]
        assert res[0]["turn_id"] == "B"

    def test_db_error_returns_input(self, conn):
        rows = [{"score": 1.0, "turn_id": "T", "timestamp": "x", "id": "1"}]
        class Boom:
            def execute(self, *a, **k):
                raise RuntimeError("x")
        assert p._rerank_by_reply(Boom(), rows, [0.1] * 768, p.DEFAULT_CONFIG) == rows


class TestRolePrefixNotIndexed:
    def test_prefix_words_not_searchable(self, conn):
        add(conn, "[claude] 白樺の記憶の設定です", "T")
        add(conn, "[user] 設定ファイルの場所は?", "T2")
        add(conn, "[claude] 次のコマンドを実行します\n[code omitted]", "T3")
        for fn in (d.search_fts, d.search_fts_bigram):
            assert fn(conn, "claude") == [] and fn(conn, "user") == []
            assert fn(conn, "code") == [] and fn(conn, "omitted") == []
        hits = d.search_fts(conn, "Claude Code の設定")
        assert [h["content"] for h in hits] == ["[claude] 白樺の記憶の設定です"]

    def test_user_typed_brackets_remain(self, conn):
        add(conn, "[user] see [Alpha-9] and a [claude] tag in the middle")
        assert d.search_fts(conn, "Alpha-9")
        assert d.search_fts(conn, "claude tag")
