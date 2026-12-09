"""Pair de-duplication in the rendering and the collapse of identical content."""
from .conftest import fake_embed
from n3memorycore.core import database as d
from n3memorycore.core import processor as p


def _row(i, content, turn, ts):
    return {"id": i, "rowid": int(i[-1]), "content": content, "timestamp": ts, "turn_id": turn, "score": 0.9, "weak": False,
            "agent_name": "claude-code", "session_id": "s", "filter_score": 0.9, "cos_sim": 0.9, "keyword_relevance": 0.0}


def test_pairs_are_not_repeated_when_dedupe_is_on():
    data = {"results": [_row("id1", "[user 1/2] hit", "T", "2026-01-01T00:00:00+00:00")],
            "pairs": {"T": [{"id": "id1", "content": "[user 1/2] hit", "timestamp": "2026-01-01T00:00:00+00:00"},
                            {"id": "id9", "content": "[claude] other", "timestamp": "2026-01-01T00:00:01+00:00"}]},
            "pairs_omitted": {}}
    on = p.render_memory_context("q", data, dedupe_pairs=True)
    off = p.render_memory_context("q", data, dedupe_pairs=False)
    assert "_(shown above as [1])_" in on and on.count("[user 1/2] hit") == 1 and "[claude] other" in on
    assert off.count("[user 1/2] hit") == 2 and "shown above" not in off


def test_collapse_keeps_newer_identity_and_upper_rank_values():
    older = {"id": "a", "rowid": 1, "content": "same", "timestamp": "2026-01-01T00:00:00+00:00", "turn_id": "T1",
             "session_id": "s1", "agent_name": "x", "score": 0.9, "filter_score": 0.8, "cos_sim": 0.7, "keyword_relevance": 0.1}
    newer = {"id": "b", "rowid": 2, "content": "same", "timestamp": "2026-02-01T00:00:00+00:00", "turn_id": "T2",
             "session_id": "s2", "agent_name": "y", "score": 0.5, "filter_score": 0.4, "cos_sim": 0.3, "keyword_relevance": 0.0}
    out = p._collapse_identical_content([older, newer])
    assert len(out) == 1
    r = out[0]
    assert (r["id"], r["turn_id"], r["session_id"], r["agent_name"], r["rowid"]) == ("b", "T2", "s2", "y", 2)
    assert (r["score"], r["filter_score"], r["cos_sim"], r["keyword_relevance"]) == (0.9, 0.8, 0.7, 0.1)
