"""Layer 5: answered exchanges of the same question. A later counter-question does not hide the stored
answer, and a question identical to the search whose exchanges are all counter-questions is no basis."""
import random

import pytest

from .conftest import fake_embed
from n3memorycore.core import database as d
from n3memorycore.core import processor as p

Q = "青空展示の整理番号は？"


def _near(q, cos, seed):
    rng = random.Random(seed)
    u = [rng.random() - 0.5 for _ in q]
    dot = sum(a * b for a, b in zip(u, q))
    u = [a - dot * b for a, b in zip(u, q)]
    n = sum(a * a for a in u) ** 0.5
    v = [cos * b + (1 - cos * cos) ** 0.5 * a / n for a, b in zip(u, q)]
    n = sum(a * a for a in v) ** 0.5
    return [a / n for a in v]


def _add(conn, content, turn, ts, vec):
    d.insert_memory(conn, d.new_id(), content, ts, "o", vec, "l", "claude-code", "s-" + turn, turn_id=turn)


def _exchange(conn, turn, q, a, day, chunks=None, seed=0):
    _add(conn, "[user] " + q, turn, f"2026-12-1{day}T10:00:00+00:00", fake_embed(q))
    for k, c in enumerate(chunks or ([] if a is None else ["[claude] " + a])):
        _add(conn, c, turn, f"2026-12-1{day}T10:00:0{k + 1}+00:00", _near(fake_embed(Q), 0.5, seed * 10 + k))


def _cfg(**kw):
    c = {"vector_min_cos": 0.0, "min_score": 0.0, "relative_min_score_ratio": 0.0}
    c.update(kw)
    return c


def _normal(r):
    return [x for x in r["results"] if not x.get("weak")]


def _turns(r):
    return list(dict.fromkeys(x.get("turn_id") for x in _normal(r)))


@pytest.mark.parametrize("reply,tier", [
    ("45", 1), ("Friday", 1), ("120名です。ほかに確認しますか？", 2), ("120名です\nほかに確認しますか？", 2),
    ("1. 本館ですか？", 2), ("確認します。どのホールですか？", 2), ("どこの\nホールですか？", 2),
    ("どの件ですか？", 3), ("本館ですか？\n別館ですか？", 3), ("1.5倍ですか？", 3), ("", 3), (None, 3),
    ("本館ですか？」", 3), ("本当ですか?!", 3), ("「どこ？」と聞かれました。", 1), ("Which one do you mean?", 3),
])
def test_reply_tier(reply, tier):
    assert p.reply_tier(reply) == tier


def test_counter_question_does_not_hide_the_stored_answer(conn, fake_embeddings):
    _exchange(conn, "g", Q, "45", 1)
    _exchange(conn, "f", Q, "どの件ですか？", 6, seed=1)
    r = p.hybrid_search(conn, Q, _cfg())
    q_rows = [x for x in _normal(r) if x["content"] == "[user] " + Q]
    assert q_rows and q_rows[0]["turn_id"] == "g"
    assert "f" not in _turns(r) and "f" not in r["pairs"]
    assert "[claude] 45" in [x["content"] for x in r["pairs"]["g"]]


def test_newer_answer_wins_over_older_answer(conn, fake_embeddings):
    _exchange(conn, "g", Q, "45", 1)
    _exchange(conn, "h", Q, "46", 2, seed=1)
    _exchange(conn, "f", Q, "どの件ですか？", 3, seed=2)
    r = p.hybrid_search(conn, Q, _cfg())
    assert [x for x in _normal(r) if x["content"] == "[user] " + Q][0]["turn_id"] == "h"


def test_only_counter_questions_are_no_basis(conn, fake_embeddings):
    _exchange(conn, "f", Q, "どの件ですか？", 1)
    _exchange(conn, "n", Q, None, 2)
    _exchange(conn, "x", "日和ホールの定員は？", "85名", 3, seed=1)
    r = p.hybrid_search(conn, Q, _cfg())
    assert "f" not in _turns(r) and "n" not in _turns(r)
    assert "f" not in r["pairs"] and "n" not in r["pairs"]


def test_history_search_still_finds_the_question(conn, fake_embeddings):
    _exchange(conn, "f", Q, "どの件ですか？", 1)
    r = p.hybrid_search(conn, "前に青空展示の整理番号について何を質問した？", _cfg())
    assert "[user] " + Q in [x["content"] for x in _normal(r)]


def test_identical_non_question_still_collapses_to_newest(conn, fake_embeddings):
    _exchange(conn, "a", "お願いします", "了解しました。", 1)
    _exchange(conn, "b", "お願いします", "どれですか？", 2, seed=1)
    r = p.hybrid_search(conn, "お願いします", _cfg())
    rows = [x for x in _normal(r) if x["content"] == "[user] お願いします"]
    assert len(rows) == 1 and rows[0]["turn_id"] == "b"


def test_split_reply_is_judged_by_its_end(conn, fake_embeddings):
    _exchange(conn, "s", Q, None, 1, chunks=["[claude 1/2] どの件ですか？", "[claude 2/2] 45番です。"])
    r = p.hybrid_search(conn, Q, _cfg())
    assert "s" in _turns(r)
    assert p._reply_tiers(conn, ["s"]) == {"s": 1}


def test_period_limits_the_reply_that_is_read(conn, fake_embeddings):
    _exchange(conn, "g", Q, None, 1, chunks=["[claude] 45"])
    assert p._reply_tiers(conn, ["g"], since="2026-12-11T10:00:02+00:00") == {"g": 3}
