"""Cross-encoder rerank (§5 step 5b), no evidence for a fact question (step 6b), no chunk twice (pair_dedupe_enabled),
and the newest record's values in a collapsed row (step 5)."""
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
    assert {r["id"]: r["rerank_score"] for r in out} == {"id1": 0.1, "id2": 0.9, "id3": 0.2}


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
    assert "rerank_enabled" not in n3memory.SPEC_SEARCH_SETTINGS       # the rerank is part of the specification
    assert d["evidence_gate_enabled"] is True and d["evidence_min_rerank"] == 0.1
    assert d["evidence_min_rerank_latin"] == 0.02 and d["pair_dedupe_enabled"] is True
    assert not n3memory._config_value_ok("evidence_min_rerank", 1.5)
    assert n3memory._config_value_ok("rerank_alpha", 0.5) and not n3memory._config_value_ok("rerank_alpha", 1.5)
    assert not n3memory._config_value_ok("rerank_candidates", 1)
    assert not n3memory._config_value_ok("rerank_enabled", "yes")


def n3memorycore_defaults():
    return dict(n3memory.DEFAULT_CONFIG)


# --- step 6b: a fact question that no row answers ------------------------------------------------------------

@pytest.mark.parametrize("q", ["次の会議はいつ？", "担当は誰ですか", "サーバーのポート番号は", "予算はいくら",
                               "When is the meeting?", "how many records are there", "どれが正しい？", "何日に決めた"])
def test_fact_questions(q):
    assert processor.is_fact_question(q)


@pytest.mark.parametrize("q", ["いつか直したい", "どこかで見た", "何か案をください", "何度も失敗する",
                               "などのファイルを直して", "この設定を表示して", "", "いつ" * 70])
def test_not_fact_questions(q):
    assert not processor.is_fact_question(q)


def test_evidence_floor_by_script():
    cfg = {"evidence_min_rerank": 0.1, "evidence_min_rerank_latin": 0.02}
    assert processor.evidence_floor("会議はいつ", cfg) == 0.1
    assert processor.evidence_floor("ｶｲｷﾞ when", cfg) == 0.1          # half-width katakana counts
    assert processor.evidence_floor("when is the meeting", cfg) == 0.02


def _two_rows(conn, monkeypatch):
    texts = {"[user] 会議の資料を作った": basis(0), "[claude] 資料の構成を決めた": vec_with_cos(0.9)}
    use_model(monkeypatch, FakeModel(mapping={"query: 会議はいつ": basis(0),
                                              **{"passage: " + k: v for k, v in texts.items()}}))
    for i, (t, v) in enumerate(texts.items()):
        insert_memory_once(conn, "id%d" % i, t, ts_days_ago(0), "o", embedding=v, turn_id="t%d" % i)
    return {"vector_min_cos": 0.5, "min_score": 0.0, "kw_only_min_terms": 0, "fts_stopwords": False,
            "min_results": 3, "rerank_enabled": True}


def test_no_evidence_moves_the_rows_to_weak(conn, monkeypatch):
    cfg = _two_rows(conn, monkeypatch)
    monkeypatch.setattr(processor, "get_reranker", lambda: FakeReranker({}))      # every row scores 0
    out = processor.hybrid_search(conn, "会議はいつ", cfg, query_vec=basis(0))
    assert out.get("no_evidence") is True
    assert out["results"] and all(r["weak"] for r in out["results"])
    assert out["pairs"] == {}
    text = processor.render_memory_context("会議はいつ", out)
    assert processor.NO_EVIDENCE_NOTE in text and "## Top matches" not in text
    assert "## Possibly related" in text


def test_a_row_above_the_floor_keeps_the_top_matches(conn, monkeypatch):
    cfg = _two_rows(conn, monkeypatch)
    monkeypatch.setattr(processor, "get_reranker", lambda: FakeReranker({"資料の構成を決めた": 0.5}))
    out = processor.hybrid_search(conn, "会議はいつ", cfg, query_vec=basis(0))
    assert "no_evidence" not in out and any(not r["weak"] for r in out["results"])


def test_no_judgement_when_off_failed_or_not_a_fact_question(conn, monkeypatch):
    cfg = _two_rows(conn, monkeypatch)
    monkeypatch.setattr(processor, "get_reranker", lambda: FakeReranker({}))
    assert "no_evidence" not in processor.hybrid_search(conn, "会議はいつ", dict(cfg, evidence_gate_enabled=False),
                                                        query_vec=basis(0))
    assert "no_evidence" not in processor.hybrid_search(conn, "会議はいつ", dict(cfg, rerank_enabled=False),
                                                        query_vec=basis(0))
    assert "no_evidence" not in processor.hybrid_search(conn, "会議の資料を表示して", cfg, query_vec=basis(0))
    monkeypatch.setattr(processor, "get_reranker", lambda: (_ for _ in ()).throw(OSError("boom")))
    assert "no_evidence" not in processor.hybrid_search(conn, "会議はいつ", cfg, query_vec=basis(0))


def test_a_single_row_is_scored_by_the_gate(monkeypatch):
    rr = FakeReranker({"答え": 0.05})
    monkeypatch.setattr(processor, "get_reranker", lambda: rr)
    rows = [_row(1, "[user] 答え", 1.0)]
    assert processor._no_evidence(rows, "いつ？", {"rerank_enabled": True})
    assert rows[0]["rerank_score"] == 0.05 and len(rr.calls) == 1
    assert not processor._no_evidence([_row(1, "[user] 答え", 1.0)], "when?", {"rerank_enabled": True})  # 0.02


# --- pair_dedupe_enabled ---------------------------------------------------------------------------------------

def test_a_top_match_chunk_is_not_printed_again_in_the_exchange():
    data = {"results": [dict(_row(1, "[user] question", 1.0), turn_id="t1", weak=False)],
            "pairs": {"t1": [{"id": "id1", "content": "[user] question", "timestamp": "2026-01-01T00:00:00+00:00"},
                             {"id": "id9", "content": "[claude] answer", "timestamp": "2026-01-01T00:00:00+00:00"}]}}
    on = processor.render_memory_context("q", data, dedupe_pairs=True)
    off = processor.render_memory_context("q", data)
    assert on.count("[user] question") == 1 and "_(shown above as [1])_" in on and "[claude] answer" in on
    assert off.count("[user] question") == 2


# --- step 5: the collapsed row carries the newest record's values -----------------------------------------------

def test_collapsed_row_takes_every_value_from_the_newest_record():
    old = {"id": "a", "content": "same", "timestamp": "2026-01-01T00:00:00+00:00", "turn_id": "t1",
           "session_id": "s1", "agent_name": "x", "rowid": 1, "score": 0.9, "filter_score": 0.8, "cos_sim": 0.9,
           "keyword_relevance": 0.1}
    new = {"id": "b", "content": "same", "timestamp": "2026-02-01T00:00:00+00:00", "turn_id": "t2",
           "session_id": "s2", "agent_name": "y", "rowid": 2, "score": 0.5, "filter_score": 0.4, "cos_sim": 0.5,
           "keyword_relevance": 0.0}
    out = processor._collapse_identical_content([old, new])
    assert len(out) == 1
    r = out[0]
    assert (r["id"], r["turn_id"], r["session_id"], r["agent_name"], r["rowid"]) == ("b", "t2", "s2", "y", 2)
    assert (r["score"], r["filter_score"], r["cos_sim"], r["keyword_relevance"]) == (0.9, 0.8, 0.9, 0.1)
