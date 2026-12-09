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


class TestSessionCap:
    def _add(self, conn, n, session, cos=0.9, axis0=10):
        for i in range(n):
            d.insert_memory(conn, d.new_id(), f"[claude] {session} record {i}", d.now_iso(), "o",
                            _vec(cos - i * 0.001, axis0 + i), session_id=session, turn_id=f"{session}{i}")

    def test_current_session_takes_at_most_two_places(self, conn, monkeypatch):
        monkeypatch.setattr(p, "embed_query", lambda text: _unit(0))
        self._add(conn, 4, "S", 0.95, 10)
        self._add(conn, 3, "O", 0.90, 50)
        got = [r["session_id"] for r in p.hybrid_search(conn, "zzzz", {}, session_id="S")["results"] if not r.get("weak")]
        assert got.count("S") == 2 and got.count("O") == 3

    def test_free_places_go_back_to_the_current_session(self, conn, monkeypatch):
        monkeypatch.setattr(p, "embed_query", lambda text: _unit(0))
        self._add(conn, 4, "S", 0.95, 10)
        self._add(conn, 1, "O", 0.90, 50)
        got = [r["session_id"] for r in p.hybrid_search(conn, "zzzz", {}, session_id="S")["results"] if not r.get("weak")]
        assert got.count("S") == 4 and got.count("O") == 1

    def test_no_cap_without_a_session_or_in_the_spec(self, conn, monkeypatch):
        monkeypatch.setattr(p, "embed_query", lambda text: _unit(0))
        self._add(conn, 4, "S", 0.95, 10)
        self._add(conn, 3, "O", 0.90, 50)
        none = [r["session_id"] for r in p.hybrid_search(conn, "zzzz", {})["results"] if not r.get("weak")]
        assert none.count("S") == 4
        spec = [r["session_id"] for r in p.hybrid_search(conn, "zzzz", _spec(), session_id="S")["results"] if not r.get("weak")]
        assert spec.count("S") == 4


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
        add("[claude] 料金プランは 3 つです。", 0.79, "b")
        assert _strong(p.hybrid_search(conn, "When is shipping free?", {})) == ["[claude] 送料は 5,000 円以上の注文で無料です。"]
        assert _strong(p.hybrid_search(conn, "When is shipping free?", _spec())) == []

    def test_close_rows_in_the_other_language_take_nothing(self, db):
        conn, add = db
        add("[claude] 送料は 5,000 円以上の注文で無料です。", 0.805, "a")
        add("[claude] 料金プランは 3 つです。", 0.80, "b")
        assert _strong(p.hybrid_search(conn, "When is shipping free?", {})) == []


class TestCrossLanguageScore:
    def test_a_row_in_the_other_script_is_scored_by_the_vector_alone(self, db):
        conn, add = db
        add("[claude] Passwords need at least 12 characters.", 0.835, "a")
        add("[user] DB の文字コード", 0.829, "b")
        res = p.hybrid_search(conn, "パスワードは何文字以上？", {})
        assert _strong(res)[0] == "[claude] Passwords need at least 12 characters."
        row = next(r for r in res["results"] if r["turn_id"] == "a")
        assert abs(row["filter_score"] - 0.835) < 1e-6

    def test_spec_settings_keep_the_mixed_score(self, db):
        conn, add = db
        add("[claude] Passwords need at least 12 characters.", 0.86, "a")
        res = p.hybrid_search(conn, "パスワードは何文字以上？", _spec())
        row = next(r for r in res["results"] if r["turn_id"] == "a")
        assert abs(row["filter_score"] - 0.86 * 0.7) < 1e-6


class TestKeywordCoverage:
    def test_one_shared_word_does_not_give_the_full_keyword_score(self, db):
        conn, add = db
        add("[claude] The deploy region is Tokyo and the deploy window is Friday night.", 0.86, "a")
        add("[claude] The region of the logo was cropped.", 0.86, "b")
        res = p.hybrid_search(conn, "deploy region Tokyo", {})
        off = p.hybrid_search(conn, "deploy region Tokyo", {"kw_coverage_power": 0})
        kw = {r["turn_id"]: r["keyword_relevance"] for r in res["results"]}
        kw_off = {r["turn_id"]: r["keyword_relevance"] for r in off["results"]}
        assert kw["a"] == pytest.approx(kw_off["a"])  # it holds every term
        assert kw["b"] == pytest.approx(kw_off["b"] * (1 / 3) ** 0.5)  # one term of three
        assert _strong(res)[0].startswith("[claude] The deploy region")

    def test_keyword_only_rows_are_not_weighed(self, db):
        conn, add = db
        add("[claude] 見出しのフォントは Noto Serif JP にしました。", 0.5, "a")
        for i in range(10):
            add(f"[claude] Note {i}: the weekly report was filed.", 0.3, f"n{i}")
        res = p.hybrid_search(conn, "見出しのフォントは何？ Noto", {"kw_only_min_terms": 0})
        row = next(r for r in res["results"] if r["turn_id"] == "a")
        assert row["keyword_relevance"] == 1.0


class TestShortVersions:
    def _add_turn(self, conn, user, reply, cos, turn, ts):
        d.insert_memory(conn, d.new_id(), user, ts, "o", _vec(cos, 300 + len(turn) + ord(turn[-1])), turn_id=turn)
        d.insert_memory(conn, d.new_id(), reply, ts, "o", _vec(cos, 400 + ord(turn[-1])), turn_id=turn)

    def test_a_short_value_update_comes_first(self, conn, monkeypatch):
        monkeypatch.setattr(p, "embed_query", lambda text: _unit(0))
        rep = _vec(0.9, 500)
        monkeypatch.setattr(p, "get_vector", lambda c, rowid: rep)
        self._add_turn(conn, "[user] ログの保存期間は？", "[claude] ログの保存期間は 400 日にします。", 0.88, "old", "2026-01-01T00:00:00+00:00")
        self._add_turn(conn, "[user] 保存期間を変えたい", "[claude] ログの保存期間は 400 日から 3 年に変更しました。", 0.84, "new", "2026-01-01T00:01:00+00:00")
        res = p.hybrid_search(conn, "ログは何日残す？", {})
        order = [r["turn_id"] for r in res["results"] if not r.get("weak")]
        assert order[0] == "new" and "old" in order

    def test_an_opening_without_a_question_term_is_not_a_version(self, conn, monkeypatch):
        monkeypatch.setattr(p, "embed_query", lambda text: _unit(0))
        rep = _vec(0.9, 500)
        monkeypatch.setattr(p, "get_vector", lambda c, rowid: rep)
        self._add_turn(conn, "[user] 札幌店の営業時間", "[claude] 了解しました。札幌店は 8 時から 19 時です。", 0.86, "sap", "2026-01-01T00:00:00+00:00")
        self._add_turn(conn, "[user] 福岡店の営業時間", "[claude] 了解しました。福岡店は 7 時から 20 時です。", 0.85, "fuk", "2026-01-01T00:01:00+00:00")
        res = p.hybrid_search(conn, "札幌店は何時まで？", {})
        order = [r["turn_id"] for r in res["results"] if not r.get("weak")]
        assert order[0] == "sap"


class TestConfig:
    def test_spec_settings_are_valid_config_values(self):
        for k, v in p.SPEC_SEARCH_SETTINGS.items():
            assert n3memory._config_value_ok(k, v), k

    @pytest.mark.parametrize("key,value", [("top_matches_max", -1), ("kw_only_min_terms", 2.5),
                                           ("semantic_rescue_min_cos", 1.5), ("fts_stopwords", "yes"),
                                           ("cross_lang_margin", -0.1), ("cross_lang_vector_only", 1),
                                           ("kw_coverage_power", 2), ("version_short_sim", 1.5),
                                           ("version_prefix_chars", 2.5), ("top_matches_session_max", -1)])
    def test_wrong_values_are_ignored(self, key, value):
        assert not n3memory._config_value_ok(key, value)
