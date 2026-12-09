"""Search improvements on by default (CPU only, not in the specification).

They keep records that are only related to a question out of Top matches (the "answer" rows) when the
asked fact is not stored, and SPEC_SEARCH_SETTINGS in config.json gives the search of the specification."""
import math

import pytest

from n3memorycore import n3memory
from n3memorycore.core import database as d
from n3memorycore.core import processor as p

pytestmark = pytest.mark.search_improvements

DIM = 768


def _unit(i):
    v = [0.0] * DIM
    v[i] = 1.0
    return v


def _vec(cos, axis):
    """A unit vector whose cosine with the query vector (axis 0) is `cos`."""
    v = [0.0] * DIM
    v[0] = cos
    v[axis] = math.sqrt(max(0.0, 1 - cos * cos))
    return v


@pytest.fixture
def db(conn, monkeypatch):
    monkeypatch.setattr(p, "embed_query", lambda text: _unit(0))
    state = {"axis": 1}

    def add(content, cos, turn):
        state["axis"] += 1
        d.insert_memory(conn, d.new_id(), content, d.now_iso(), "o", _vec(cos, state["axis"]), turn_id=turn)

    return conn, add


def _strong(res):
    return [r["content"] for r in res["results"] if not r.get("weak")]


def _spec(**kw):
    return {**p.SPEC_SEARCH_SETTINGS, **kw}


class TestStopwords:
    def test_function_words_are_not_keyword_terms(self):
        assert d.fts_terms("Who is the CEO of the company?", stopwords=True) == ["CEO", "company"]
        assert "the" in [t.lower() for t in d.fts_terms("Who is the CEO of the company?")]

    def test_a_question_of_function_words_only_is_searched_as_typed(self):
        assert d.fts_terms("Who is it?", stopwords=True) == d.fts_terms("Who is it?")

    def test_function_words_alone_give_no_top_match(self, db):
        conn, add = db
        add("[claude] The Android release was rolled out to 20 percent of the users.", 0.5, "t1")
        q = "Who is the CEO of the company?"
        assert _strong(p.hybrid_search(conn, q, {})) == []
        assert _strong(p.hybrid_search(conn, q, _spec())) != []


class TestKeywordOnlyRows:
    def test_a_row_with_one_question_term_is_only_weak(self, db):
        conn, add = db
        add("[claude] The staging environment is at staging.example.com.", 0.5, "t1")
        res = p.hybrid_search(conn, "What is the Sentry DSN for staging?", {})
        assert _strong(res) == [] and any(r.get("weak") for r in res["results"])

    def test_a_row_with_three_question_terms_stays(self, db):
        conn, add = db
        add("[claude] The Sentry DSN for staging is kept in the vault.", 0.5, "t1")
        assert _strong(p.hybrid_search(conn, "What is the Sentry DSN for staging?", {})) != []

    def test_a_one_term_question_takes_the_row_that_holds_it(self, db):
        conn, add = db
        add("[claude] The order number is 9464.", 0.5, "t1")
        add("[claude] The order was shipped on Monday.", 0.5, "t2")
        add("[claude] Orders are packed in the warehouse.", 0.5, "t3")
        for i in range(10):
            add(f"[claude] Note {i}: the weekly report was filed.", 0.3, f"n{i}")
        res = p.hybrid_search(conn, "9464", {})
        assert _strong(res) == ["[claude] The order number is 9464."]

    def test_a_two_term_question_needs_both_terms(self, db):
        conn, add = db
        add("[claude] Invoice 9464 was paid.", 0.5, "t1")
        add("[claude] Invoice 7731 is open.", 0.5, "t2")
        for i in range(10):
            add(f"[claude] Note {i}: the weekly report was filed.", 0.3, f"n{i}")
        assert _strong(p.hybrid_search(conn, "invoice 9464", {})) == ["[claude] Invoice 9464 was paid."]


class TestTopMatchesCap:
    def test_at_most_five_top_matches(self, db):
        conn, add = db
        for i in range(8):
            add(f"[claude] record {i}", 0.9, f"t{i}")
        assert len(_strong(p.hybrid_search(conn, "zzzz", {}))) == 5
        assert len(_strong(p.hybrid_search(conn, "zzzz", _spec()))) == 8


class TestVectorRescue:
    def test_the_clearly_closest_exchange_is_taken(self, db):
        conn, add = db
        add("[claude] closest", 0.81, "a")
        add("[claude] other", 0.78, "b")
        assert _strong(p.hybrid_search(conn, "zzzz", {})) == ["[claude] closest"]
        assert _strong(p.hybrid_search(conn, "zzzz", _spec())) == []

    def test_close_runners_up_take_nothing(self, db):
        conn, add = db
        add("[claude] closest", 0.81, "a")
        add("[claude] other", 0.80, "b")
        assert _strong(p.hybrid_search(conn, "zzzz", {})) == []

    def test_the_best_row_in_the_other_language_is_taken(self, db):
        conn, add = db
        add("[claude] 送料は 5,000 円以上の注文で無料です。", 0.805, "a")
        add("[claude] 料金プランは 3 つです。", 0.80, "b")
        assert _strong(p.hybrid_search(conn, "When is shipping free?", {})) == ["[claude] 送料は 5,000 円以上の注文で無料です。"]
        assert _strong(p.hybrid_search(conn, "When is shipping free?", _spec())) == []


class TestConfig:
    def test_spec_settings_are_valid_config_values(self):
        for k, v in p.SPEC_SEARCH_SETTINGS.items():
            assert n3memory._config_value_ok(k, v), k

    @pytest.mark.parametrize("key,value", [("top_matches_max", -1), ("kw_only_min_terms", 2.5),
                                           ("semantic_rescue_min_cos", 1.5), ("fts_stopwords", "yes")])
    def test_wrong_values_are_ignored(self, key, value):
        assert not n3memory._config_value_ok(key, value)
