"""Layer 2: ranking math, purify, chunking, embedding model."""
from datetime import datetime, timedelta, timezone

import pytest

from n3memorycore.core import processor as p


class TestCosineSim:
    def test_identical_vectors(self):
        assert p.cosine_sim_from_l2(0.0) == 1.0

    def test_orthogonal_vectors(self):
        assert abs(p.cosine_sim_from_l2(2 ** 0.5)) < 1e-9

    def test_negative_clamped(self):
        assert p.cosine_sim_from_l2(2.0) == 0.0

    def test_midpoint(self):
        assert abs(p.cosine_sim_from_l2(1.0) - 0.5) < 1e-9


class TestTimeDecay:
    def test_current_time_is_one(self):
        now = datetime.now(timezone.utc)
        assert abs(p.compute_time_decay(now.isoformat(), 90, now) - 1.0) < 1e-9

    def test_half_life(self):
        now = datetime.now(timezone.utc)
        ts = (now - timedelta(days=90)).isoformat()
        assert abs(p.compute_time_decay(ts, 90, now) - 0.5) < 1e-6

    def test_floor_value(self):
        now = datetime.now(timezone.utc)
        ts = (now - timedelta(days=3650)).isoformat()
        assert 0 < p.compute_time_decay(ts, 90, now) < 1e-10

    def test_bad_timestamp_returns_one(self):
        assert p.compute_time_decay("garbage", 90) == 1.0


class TestKeywordRelevance:
    def test_below_threshold_is_zero(self):
        assert p.keyword_relevance(-0.05, 5.0, 0.1) == 0.0

    def test_full_relevance(self):
        assert p.keyword_relevance(-4.0, 4.0, 0.1) == 1.0

    def test_partial_relevance(self):
        assert abs(p.keyword_relevance(-2.0, 4.0, 0.1) - 0.5) < 1e-9

    def test_zero_max(self):
        assert abs(p.keyword_relevance(-0.5, 0.5, 0.1) - 0.5) < 1e-9
        assert p.keyword_relevance(-0.5, 0.0, 0.1, small_db=True) == 0.0

    def test_small_db_exception(self):
        assert p.keyword_relevance(-2e-6, 2e-6, 0.1, small_db=True) == 1.0


class TestPurification:
    def test_code_block_replaced(self):
        assert p.purify_text("a\n```python\nprint(1)\n```\nb") == "a\n[code omitted]\nb"

    def test_inline_code_preserved(self):
        assert p.purify_text("use `x = 1` here") == "use `x = 1` here"

    def test_multiple_blocks_replaced(self):
        out = p.purify_text("```\na\n```\nmid\n```\nb\n```")
        assert out == "[code omitted]\nmid\n[code omitted]"

    def test_no_code_block_unchanged(self):
        assert p.purify_text("plain text") == "plain text"

    def test_many_unclosed_fences_stay_fast(self):
        import time
        src = "```a\n" * 50000
        t = time.perf_counter()
        assert p.purify_text(src) == src
        assert time.perf_counter() - t < 2.0

    def test_longer_unclosed_fence_after_shorter_one_still_closes(self):
        src = "````x\nprose\n```y\ncode\n```\nend"
        assert p.purify_text(src) == "````x\nprose\n[code omitted]\nend"

    def test_backticks_in_prose_are_not_a_fence(self):
        src = "To start a block type ``` then the language\nSome explanation that matters.\n```python\nprint(1)\n```\nAfter."
        assert p.purify_text(src) == ("To start a block type ``` then the language\nSome explanation that matters.\n"
                                      "[code omitted]\nAfter.")

    def test_backticks_inside_code_do_not_close(self):
        src = 'First:\n```python\nprint("```")\n```\nText between the blocks.\n```python\ny = 2\n```\nEnd.'
        assert p.purify_text(src) == "First:\n[code omitted]\nText between the blocks.\n[code omitted]\nEnd."
        assert p.purify_text("x\n````\n```\ninner\n```\n````\ny") == "x\n[code omitted]\ny"

    def test_unclosed_fence_untouched(self):
        assert p.purify_text("a\n```python\nnever closed") == "a\n```python\nnever closed"


class TestEmbedding:
    def test_passage_embedding_shape(self):
        assert len(p.embed_passage("hello")) == 768

    def test_query_embedding_shape(self):
        assert len(p.embed_query("hello")) == 768

    def test_same_text_similar(self):
        a, b = p.embed_passage("東京は日本の首都です"), p.embed_query("日本の首都は東京")
        assert sum(x * y for x, y in zip(a, b)) > 0.85


class TestRefresh:
    def test_exact_duplicate_not_inserted(self, conn):
        from n3memorycore import n3memory
        from n3memorycore.core import database as d
        d.insert_memory(conn, d.new_id(), "same", d.now_iso(), "o")
        assert d.insert_memory_once(conn, d.new_id(), "same", d.now_iso(), "o") is None

    def test_near_identical_not_duplicate(self, conn):
        from n3memorycore.core import database as d
        d.insert_memory(conn, d.new_id(), "same.", d.now_iso(), "o")
        assert d.insert_memory_once(conn, d.new_id(), "same!", d.now_iso(), "o") is not None


class TestBiasScoring:
    def test_session_match(self):
        assert p.b_session("s", "s") == 1.0

    def test_session_mismatch_lower(self):
        assert p.b_session("a", "b") == 0.6 and p.b_session(None, "b") == 0.6 and p.b_session("a", None) == 0.6

    def test_full_score_formula(self):
        score, fs = p.combined_score(1.0, 0.5, 0.5, 0.6)
        assert abs(fs - (0.7 + 0.15)) < 1e-9 and abs(score - fs * 0.5 * 0.6) < 1e-9
