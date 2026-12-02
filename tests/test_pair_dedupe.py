"""No chunk twice (pair_dedupe_enabled) and the newest record's values in a collapsed row (step 5)."""
from n3memorycore.core import processor


def _row(i, content, score, filter_score=None):
    return {"id": "id%d" % i, "content": content, "score": score, "filter_score": filter_score or score,
            "timestamp": "2026-01-01T00:00:00+00:00"}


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
