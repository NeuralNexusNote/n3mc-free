"""Cross-encoder rerank (CPU only, not in the specification): order only, safe on any failure, off = specification."""
import pytest

from n3memorycore import n3memory
from n3memorycore.core import processor
from n3memorycore.core.database import insert_memory_once
from tests.conftest import basis, use_model, FakeModel, vec_with_cos, ts_days_ago


class FakeReranker:
    """predict() gives each text the number written in SCORES (default 0)."""

    def __init__(self, scores):
        self.scores = scores
        self.calls = []

    def predict(self, pairs, batch_size=16):
        self.calls.append(list(pairs))
        return [self.scores.get(t, 0.0) for _q, t in pairs]


def _row(i, content, score, filter_score=None):
    return {"id": "id%d" % i, "content": content, "score": score, "filter_score": filter_score or score,
            "timestamp": "2026-01-01T00:00:00+00:00"}


def test_rerank_moves_the_best_match_up(monkeypatch):
    rr = FakeReranker({"alpha text": 0.1, "beta text": 0.9, "gamma text": 0.2})
    monkeypatch.setattr(processor, "get_reranker", lambda: rr)
    rows = [_row(1, "[user] alpha text", 1.0), _row(2, "[claude 2/3] beta text", 0.8), _row(3, "gamma text", 0.7)]
    out = processor._rerank_by_cross_encoder(rows, "q", {"rerank_alpha": 0.6, "rerank_query_chars": 300})
    assert [r["id"] for r in out] == ["id2", "id1", "id3"]
    # the cross-encoder reads the text without its role prefix, and the scores shown are not changed
    assert [t for _q, t in rr.calls[0]] == ["alpha text", "beta text", "gamma text"]
    assert {r["id"]: r["score"] for r in out} == {"id1": 1.0, "id2": 0.8, "id3": 0.7}


def test_alpha_zero_keeps_the_original_order(monkeypatch):
    rr = FakeReranker({"b": 5.0})
    monkeypatch.setattr(processor, "get_reranker", lambda: rr)
    rows = [_row(1, "a", 1.0), _row(2, "b", 0.5)]
    out = processor._rerank_by_cross_encoder(rows, "q", {"rerank_alpha": 0.0, "rerank_query_chars": 300})
    assert [r["id"] for r in out] == ["id1", "id2"]


def test_a_failure_keeps_the_rows_as_they_were(monkeypatch, capsys):
    def boom():
        raise OSError("no model")
    monkeypatch.setattr(processor, "get_reranker", boom)
    rows = [_row(1, "a", 1.0), _row(2, "b", 0.5)]
    out = processor._rerank_by_cross_encoder(rows, "q", {})
    assert out is rows
    assert "rerank skipped" in capsys.readouterr().err


def test_unavailable_model_is_silent(monkeypatch, capsys):
    rows = [_row(1, "a", 1.0), _row(2, "b", 0.5)]
    assert processor._rerank_by_cross_encoder(rows, "q", {}) is rows       # conftest: unavailable
    assert capsys.readouterr().err == ""


def test_long_query_keeps_first_and_last_halves():
    q = "a" * 400 + "b" * 400
    out = processor.rerank_query_text(q, 300)
    assert out.startswith("a" * 150) and out.endswith("b" * 150) and len(out) < 400
    assert processor.rerank_query_text("short", 300) == "short"


def test_hybrid_search_uses_the_rerank_and_off_is_the_specification(conn, monkeypatch):
    texts = {"[user] first topic": basis(0), "[user] second topic": vec_with_cos(0.9)}
    use_model(monkeypatch, FakeModel(mapping={"query: topic": basis(0), **{"passage: " + k: v for k, v in texts.items()}}))
    for i, (t, v) in enumerate(texts.items()):
        insert_memory_once(conn, "id%d" % i, t, ts_days_ago(0), "o", embedding=v, turn_id="t%d" % i)
    rr = FakeReranker({"second topic": 10.0})
    monkeypatch.setattr(processor, "get_reranker", lambda: rr)
    base = {"vector_min_cos": 0.5, "min_score": 0.0, "kw_only_min_terms": 0, "fts_stopwords": False}
    on = processor.hybrid_search(conn, "topic", {**base, "rerank_enabled": True, "rerank_alpha": 0.9},
                                 query_vec=basis(0))
    off = processor.hybrid_search(conn, "topic", {**base, "rerank_enabled": False}, query_vec=basis(0))
    assert [r["content"] for r in off["results"]][0] == "[user] first topic"
    assert [r["content"] for r in on["results"]][0] == "[user] second topic"
    assert len(rr.calls) == 1


def test_config_defaults_and_spec_settings():
    d = n3memorycore_defaults()
    assert d["rerank_enabled"] is True and d["rerank_model"] == processor.DEFAULT_RERANK_MODEL
    assert n3memory.SPEC_SEARCH_SETTINGS["rerank_enabled"] is False
    assert n3memory._config_value_ok("rerank_alpha", 0.5) and not n3memory._config_value_ok("rerank_alpha", 1.5)
    assert not n3memory._config_value_ok("rerank_candidates", 1)
    assert not n3memory._config_value_ok("rerank_enabled", "yes")


def n3memorycore_defaults():
    return dict(n3memory.DEFAULT_CONFIG)
