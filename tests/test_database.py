"""Layer 1: the database layer (schema, CRUD, FTS, vector search)."""
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from .conftest import fake_embed
from n3memorycore.core import database as d


def _add(conn, content, ts=None, turn_id=None, embed=True, session_id=None):
    return d.insert_memory(conn, d.new_id(), content, ts or d.now_iso(), "owner",
                           fake_embed(content) if embed else None, "local", "claude-code", session_id,
                           turn_id=turn_id)


class TestSchema:
    def test_tables_created(self, conn):
        names = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master")}
        assert {"memories", "memories_fts", "memories_fts_bi", "memories_vec", "meta"} <= names

    def test_migrate_idempotent(self, conn):
        d.migrate_schema(conn)
        d.migrate_schema(conn)

    def test_add_missing_columns(self, tmp_path):
        c = sqlite3.connect(tmp_path / "old.db")
        c.row_factory = sqlite3.Row
        c.execute("CREATE TABLE memories (id TEXT PRIMARY KEY, content TEXT NOT NULL, timestamp TEXT NOT NULL, owner_id TEXT NOT NULL)")
        d.migrate_schema(c)
        cols = {r["name"] for r in c.execute("PRAGMA table_info(memories)")}
        assert {"local_id", "agent_name", "session_id", "turn_id"} <= cols

    def test_fts_tokenizer_is_trigram(self, conn):
        sql = conn.execute("SELECT sql FROM sqlite_master WHERE name='memories_fts'").fetchone()["sql"]
        assert "trigram" in sql and "content=" not in sql

    def test_migrate_tokenizer_to_trigram(self, tmp_path):
        c = d.get_connection(str(tmp_path / "t.db"))
        d.init_db(c)
        _add(c, "[user] 架空の惑星アルファの気温")
        c.execute("DROP TABLE memories_fts")
        c.execute("CREATE VIRTUAL TABLE memories_fts USING fts5(content, tokenize='porter unicode61')")
        d.migrate_schema(c)
        assert "trigram" in c.execute("SELECT sql FROM sqlite_master WHERE name='memories_fts'").fetchone()["sql"]
        assert d.search_fts(c, "アルファの気温")


class TestInsertAndRetrieve:
    def test_insert_count(self, conn):
        _add(conn, "[user] hello world")
        assert d.count_memories(conn) == 1

    def test_three_table_consistency(self, conn):
        rowid = _add(conn, "[user] hello world")
        for t in ("memories_fts", "memories_fts_bi", "memories_vec"):
            assert conn.execute(f"SELECT 1 FROM {t} WHERE rowid=?", (rowid,)).fetchone()

    def test_insert_without_embedding(self, conn):
        rowid = _add(conn, "[user] hello", embed=False)
        assert conn.execute("SELECT 1 FROM memories_vec WHERE rowid=?", (rowid,)).fetchone() is None
        assert [r["rowid"] for r in d.find_unindexed_memories(conn)] == [rowid]

    def test_rowid_returned(self, conn):
        assert _add(conn, "a b c") == 1 and _add(conn, "d e f") == 2


class TestDelete:
    def test_delete_three_tables(self, conn):
        mid = d.new_id()
        rowid = d.insert_memory(conn, mid, "[user] 記憶の設定", d.now_iso(), "o", fake_embed("x"))
        assert d.delete_memory(conn, mid)
        for t in ("memories", "memories_fts", "memories_fts_bi", "memories_vec"):
            assert conn.execute(f"SELECT 1 FROM {t} WHERE rowid=?", (rowid,)).fetchone() is None

    def test_delete_nonexistent(self, conn):
        assert d.delete_memory(conn, "nope") is False


class TestDedup:
    def test_exact_duplicate_detected(self, conn):
        _add(conn, "same", turn_id="t1")
        assert d.check_exact_duplicate(conn, "same", turn_id="t1")
        assert d.check_exact_duplicate(conn, "same")
        assert not d.check_exact_duplicate(conn, "same", turn_id="t2")

    def test_no_false_positive(self, conn):
        _add(conn, "same")
        assert not d.check_exact_duplicate(conn, "same!")


class TestUnindexed:
    def test_vec_missing_detected(self, conn):
        _add(conn, "no vector", embed=False)
        assert len(d.find_unindexed_memories(conn)) == 1

    def test_all_indexed(self, conn):
        _add(conn, "indexed")
        assert d.find_unindexed_memories(conn) == []


class TestFTS:
    def test_punctuation_removal(self):
        assert d.strip_fts_punctuation("架空の惑星「アルファ9」の気温設定") == "架空の惑星アルファ9の気温設定"

    def test_short_query_skipped(self, conn):
        _add(conn, "[user] AI と 東京")
        assert d._build_fts_query("AI 東京") == ""
        assert d.search_fts(conn, "AI 東京") == []

    def test_basic_search(self, conn):
        _add(conn, "[user] the quick brown fox jumps")
        assert d.search_fts(conn, "what does the quick fox do")

    def test_punctuation_tolerance(self, conn):
        _add(conn, "[user] 架空の惑星「アルファ9」の気温設定")
        assert d.search_fts(conn, "アルファ9の気温")

    def test_max_terms_limit(self):
        q = d._build_fts_query(" ".join(f"word{i:03d}" for i in range(100)))
        assert q.count(" OR ") + 1 == 40

    def test_symbols_do_not_raise(self, conn):
        _add(conn, "[user] path C:\\Users\\test tag")
        d.search_fts(conn, 'C:\\Users\\test #tag = @a * $b % AND OR NOT "q"')


class TestVectorSearch:
    def test_vector_search_results(self, conn):
        _add(conn, "alpha")
        _add(conn, "beta")
        hits = d.search_vector(conn, fake_embed("alpha"), 5)
        assert hits[0]["content"] == "alpha" and hits[0]["distance"] < 1e-3

    def test_empty_db_vector_search(self, conn):
        assert d.search_vector(conn, fake_embed("x"), 5) == []


class TestRetentionAndRange:
    def test_old_records_retained(self, conn):
        old = (datetime.now(timezone.utc) - timedelta(days=4000)).isoformat()
        _add(conn, "ancient", ts=old)
        assert d.count_memories(conn) == 1

    def test_no_gc_decrements_count(self, conn):
        _add(conn, "a1")
        _add(conn, "a2")
        assert d.count_memories(conn) == 2

    def test_since_filter_excludes_old(self, conn):
        _add(conn, "old record", ts="2020-01-01T00:00:00+00:00")
        _add(conn, "new record", ts="2026-01-01T00:00:00+00:00")
        hits = d.search_vector(conn, fake_embed("old record"), 5, since="2025-01-01T00:00:00+00:00")
        assert [h["content"] for h in hits] == ["new record"]

    def test_until_filter_excludes_new(self, conn):
        _add(conn, "old record", ts="2020-01-01T00:00:00+00:00")
        _add(conn, "new record", ts="2026-01-01T00:00:00+00:00")
        assert [r["content"] for r in d.get_all_memories(conn, until="2021-01-01T00:00:00+00:00")] == ["old record"]


class TestSerialization:
    def test_roundtrip(self):
        v = fake_embed("x")
        back = d.deserialize_vector(d.serialize_vector(v))
        assert len(back) == 768 and abs(back[0] - v[0]) < 1e-6
