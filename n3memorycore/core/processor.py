"""Processing layer: embeddings, ranking, text purification and chunking, search shaping and rendering."""

import contextlib
import math
import re
import sys
import time
from datetime import datetime, timezone

from .database import (
    check_exact_duplicate,  # noqa: F401  (re-exported for callers that import it from here)
    count_memories,
    deserialize_vector,  # noqa: F401
    fts_index_text,
    get_memories_by_turn_id,
    get_vector,
    bigram_terms,
    bigram_text,
    fts_terms,
    search_fts,
    search_fts_bigram,
    search_vector,
    strip_fts_punctuation,
    _bigram_words,
    _FTS_PUNCT_RE,
    _FTS_CTRL_RE,
    _CJK_CHAR_RE,
    _time_clause,
)

DEFAULT_EMBED_MODEL = "intfloat/multilingual-e5-base"
MODEL_RETRY_SECONDS = 60
NO_RESULTS = "_No relevant memories found._"

DEFAULT_CONFIG = {
    "bind_host": "127.0.0.1",
    "server_port": 18520,
    "connect_server_port": None,
    "connect_server_root": None,
    "embed_model": DEFAULT_EMBED_MODEL,
    "half_life_days": 90,
    "bm25_min_threshold": 0.1,
    "search_result_limit": 20,
    "min_score": 0.2,
    "search_query_max_chars": 2000,
    "vector_min_cos": 0.82,  # the specification has 0.85 (see SPEC_SEARCH_SETTINGS)
    "relative_min_score_ratio": 0.6,
    "min_results": 3,
    "pair_top_n": 3,
    "pair_max_chars": 3000,
    "version_order_enabled": True,
    "version_sim_threshold": 0.98,
    "version_min_chars": 100,
    "reply_sim_rerank_enabled": False,
    "reply_sim_alpha": 0.3,
    "reply_sim_floor": 0.80,
    "reply_sim_span": 0.15,
    "weak_related_bonus": 0.025,
    "pair_dedupe_enabled": True,
    "context_max_chars": 9500,
    # Search improvements (CPU only, not in the specification). SPEC_SEARCH_SETTINGS turns them off.
    "fts_stopwords": True,
    "kw_only_min_terms": 3,
    "top_matches_max": 5,
    "top_matches_session_max": 2,
    "cross_lang_min_cos": 0.80,
    "semantic_rescue_min_cos": 0.80,
    "semantic_rescue_margin": 0.02,
    "cross_lang_margin": 0.01,
    "cross_lang_vector_only": True,
    "kw_coverage_power": 0.5,
    "version_short_sim": 0.92,
    "version_prefix_chars": 6,
}

# Writing these into config.json gives the search of the specification back.
SPEC_SEARCH_SETTINGS = {
    "vector_min_cos": 0.85,
    "fts_stopwords": False,
    "kw_only_min_terms": 0,
    "top_matches_max": 0,
    "top_matches_session_max": 0,
    "cross_lang_min_cos": 0,
    "semantic_rescue_min_cos": 0,
    "cross_lang_vector_only": False,
    "kw_coverage_power": 0,
    "version_short_sim": 0,
}


# ---------------------------------------------------------------- embedding model

_MODEL = None
_MODEL_NAME = None
_EMBED_MODEL_NAME = DEFAULT_EMBED_MODEL
_LAST_LOAD_FAILURE = None  # (monotonic time, message)


def set_embed_model(name):
    """Set the model used when get_model() is called without a name (the config.json embed_model)."""
    global _EMBED_MODEL_NAME
    if name:
        _EMBED_MODEL_NAME = name


def _load_model(name):
    from sentence_transformers import SentenceTransformer

    with contextlib.redirect_stdout(sys.stderr):
        try:
            return SentenceTransformer(name)
        except Exception as first:  # noqa: BLE001
            try:
                from huggingface_hub import snapshot_download

                path = snapshot_download(name, local_files_only=True)
                return SentenceTransformer(path)
            except Exception:  # noqa: BLE001
                raise first


def get_model(name=None):
    global _MODEL, _MODEL_NAME, _LAST_LOAD_FAILURE
    name = name or _EMBED_MODEL_NAME
    if _MODEL is not None and _MODEL_NAME == name:
        return _MODEL
    if _LAST_LOAD_FAILURE is not None and time.monotonic() - _LAST_LOAD_FAILURE[0] < MODEL_RETRY_SECONDS:
        raise RuntimeError(f"embedding model unavailable ({_LAST_LOAD_FAILURE[1]}); not retrying yet")
    try:
        _MODEL = _load_model(name)
        _MODEL_NAME = name
        _LAST_LOAD_FAILURE = None
        return _MODEL
    except Exception as e:  # noqa: BLE001
        msg = f"{type(e).__name__}: {e}"
        _LAST_LOAD_FAILURE = (time.monotonic(), msg)
        print(f"N3MC: the embedding model {name} could not be loaded ({msg})", file=sys.stderr)
        raise


def _encode(texts):
    model = get_model()
    vecs = model.encode(texts, normalize_embeddings=True)
    return [[float(x) for x in v] for v in vecs]


def embed_passage(text):
    return _encode(["passage: " + text])[0]


def embed_passages(texts):
    return _encode(["passage: " + t for t in texts])


def embed_query(text):
    return _encode(["query: " + text])[0]


# ---------------------------------------------------------------- ranking math

def cosine_sim_from_l2(l2_distance):
    return max(0.0, 1.0 - (l2_distance ** 2) / 2.0)


def compute_time_decay(ts, half_life_days, now=None):
    try:
        dt = datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return 1.0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    days = max(0.0, (now - dt).total_seconds() / 86400.0)
    return 2.0 ** (-days / half_life_days)


def keyword_relevance(bm25, max_abs, threshold, small_db=False):
    value = -bm25
    if small_db:
        if max_abs <= 0:
            return 0.0
        return max(0.0, min(1.0, value / max_abs))
    if abs(bm25) < threshold:
        return 0.0
    return max(0.0, min(1.0, value / max(1.0, max_abs)))


def b_session(record_session, current_session):
    if current_session is not None and record_session == current_session:
        return 1.0
    return 0.6


def combined_score(cos_sim, keyword_rel, time_decay, bias_session):
    filter_score = cos_sim * 0.7 + keyword_rel * 0.3
    return filter_score * time_decay * bias_session, filter_score


# ---------------------------------------------------------------- text: surrogates, purify, chunk

def sanitize_surrogates(obj):
    if isinstance(obj, str):
        try:
            obj.encode("utf-8")
            return obj
        except UnicodeEncodeError:
            return obj.encode("utf-16", "surrogatepass").decode("utf-16", "ignore")
    if isinstance(obj, dict):
        return {sanitize_surrogates(k): sanitize_surrogates(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_surrogates(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(sanitize_surrogates(v) for v in obj)
    return obj


_OPEN_FENCE_RE = re.compile(r"^ {0,3}(`{3,})[^`]*$")
_CLOSE_FENCE_RE = re.compile(r"^[ \t]*(`{3,})[ \t\r]*$")


def purify_text(text):
    """Replace closed multi-line fenced code blocks with [code omitted]. Inline code and unclosed fences stay."""
    text = sanitize_surrogates(text)
    if not text or "```" not in text:
        return text
    lines = text.split("\n")
    out = []
    i = 0
    # Smallest fence length already known to have no closing line further on. A later opening fence
    # at least that long cannot close either, so it is not searched again (keeps the work linear).
    no_close_from = None
    while i < len(lines):
        m = _OPEN_FENCE_RE.match(lines[i])
        if m:
            n = len(m.group(1))
            if no_close_from is None or n < no_close_from:
                j = i + 1
                while j < len(lines):
                    c = _CLOSE_FENCE_RE.match(lines[j])
                    if c and len(c.group(1)) >= n:
                        break
                    j += 1
                if j < len(lines):
                    out.append("[code omitted]")
                    i = j + 1
                    continue
                no_close_from = n
        out.append(lines[i])
        i += 1
    return "\n".join(out)


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|(?<=[。！？])")


def _hard_windows(s, max_chars, overlap):
    step = max(1, max_chars - overlap)
    wins, i = [], 0
    while True:
        wins.append(s[i:i + max_chars])
        if i + max_chars >= len(s):
            break
        i += step
    return wins


def _is_ascii_word_char(ch):
    return ch.isascii() and (ch.isalnum() or ch == "_")


def _overlap_tail(cur, n):
    """The last ``n`` characters of ``cur``; when that cut falls inside an ASCII word, the tail starts after
    its first whitespace instead (spec 5.1 "the overlap starts at a word"). A tail without whitespace is kept."""
    if n <= 0:
        return ""
    tail = cur[-n:]
    if len(cur) > n and _is_ascii_word_char(cur[-n - 1]) and _is_ascii_word_char(tail[0]):
        for i, ch in enumerate(tail):
            if ch.isspace():
                return tail[i:].lstrip()
    return tail


def chunk_text(text, max_chars=400, overlap=40):
    """Split into chunks of at most max_chars (paragraph, then sentence, then hard window), with overlap."""
    if text is None or not text.strip():
        return []
    if len(text) <= max_chars:
        return [text]
    units = []  # (text, separator before it, continues a hard-window sequence)
    for para in (p.strip() for p in re.split(r"\n\s*\n", text)):
        if not para:
            continue
        if len(para) <= max_chars:
            units.append((para, "\n\n", False))
            continue
        first = True
        for sent in (s for s in _SENTENCE_SPLIT_RE.split(para) if s and s.strip()):
            sep = "\n\n" if first else " "
            first = False
            if len(sent) <= max_chars:
                units.append((sent, sep, False))
            else:
                for wi, w in enumerate(_hard_windows(sent, max_chars, overlap)):
                    units.append((w, sep if wi == 0 else "", wi > 0))
    chunks, cur = [], None
    for piece, sep, cont in units:
        if cur is None:
            cur = piece
            continue
        if not cont and len(cur) + len(sep) + len(piece) <= max_chars:
            cur += sep + piece
            continue
        chunks.append(cur)
        if cont:
            cur = piece
        else:
            tail = _overlap_tail(chunks[-1], min(overlap, max_chars - len(sep) - len(piece)))
            cur = (tail + sep + piece) if tail else piece
    if cur is not None:
        chunks.append(cur)
    return chunks


def add_chunk_prefixes(chunks, role):
    n = len(chunks)
    if n == 1:
        return [f"[{role}] {chunks[0]}"]
    return [f"[{role} {i}/{n}] {c}" for i, c in enumerate(chunks, 1)]


# ---------------------------------------------------------------- search

def _query_terms(text):
    cleaned = _FTS_PUNCT_RE.sub(" ", _FTS_CTRL_RE.sub(" ", text or ""))
    terms, seen = [], set()
    for w in _bigram_words(cleaned):
        if len(w) < 2 and not _CJK_CHAR_RE.search(w):
            continue
        if w not in seen:
            seen.add(w)
            terms.append(w)
    return terms


def _sort_key(row):
    return (row["score"], row["timestamp"], row["id"])


def _make_row(rec, cos, kw, cfg, session_id, cross_script=False):
    td = compute_time_decay(rec["timestamp"], cfg["half_life_days"])
    bs = b_session(rec.get("session_id"), session_id)
    score, filter_score = combined_score(cos, kw, td, bs)
    if cross_script and cfg.get("cross_lang_vector_only") and cos > filter_score:
        # the keyword channel cannot match a record written in the other script: score it by the vector alone
        filter_score = cos
        score = filter_score * td * bs
    row = dict(rec)
    row.pop("distance", None)
    row.pop("bm25", None)
    row.update(score=score, filter_score=filter_score, cos_sim=cos, keyword_relevance=kw, weak=False)
    return row


def _keyword_scores(conn, query, limit, since, until, threshold, stopwords=False):
    """rowid -> (record, keyword_relevance) from the two FTS tables (each normalised by its own maximum)."""
    out = {}
    small = count_memories(conn) <= 2
    for fn in (search_fts, search_fts_bigram):
        try:
            hits = fn(conn, query, limit=limit, since=since, until=until, stopwords=stopwords)
        except Exception as e:  # noqa: BLE001
            print(f"N3MC: keyword search failed ({type(e).__name__}: {e})", file=sys.stderr)
            continue
        if not hits:
            continue
        max_abs = max(-h["bm25"] for h in hits)
        for h in hits:
            rel = keyword_relevance(h["bm25"], max_abs, threshold, small)
            prev = out.get(h["rowid"])
            if prev is None or rel > prev[1]:
                out[h["rowid"]] = (h, rel)
    return out


_CJK_LETTER_RE = re.compile("[぀-ヿ㐀-鿿가-힯]")
_ROLE_PREFIX_RE = re.compile(r"^\[(?:user|claude)(?: \d+/\d+)?\] ")


def _is_cjk_text(text):
    """True when CJK characters are a fifth or more of the letters (role prefix left out)."""
    body = _ROLE_PREFIX_RE.sub("", text or "")
    letters = [ch for ch in body if ch.isalpha()]
    if not letters:
        return False
    return sum(1 for ch in letters if _CJK_LETTER_RE.match(ch)) * 5 >= len(letters)


def _matched_terms(content, terms):
    """How many distinct question terms (trigram terms, bigram terms) occur in the record."""
    tri, bi = terms
    body = fts_index_text(content)
    low = strip_fts_punctuation(body).lower()
    toks = set(bigram_text(body).lower().split())
    hit = {t.lower() for t in tri if t.lower() in low}
    hit |= {t.lower() for t in bi if t.lower() in toks}
    return len(hit)


def _special_vector_rows(vec_hits, query, cfg):
    """Rows below vector_min_cos that still count as vector matches (search improvements, not in the spec).

    cross_lang_min_cos: the best vector hit written in the other script (CJK or not); e5 gives a question
    and a record in different languages a lower cosine than a same-language pair.
    semantic_rescue_min_cos / _margin: the closest exchange, when it beats every other exchange by the
    margin. A question with an answer usually has one exchange clearly ahead; for a question without
    one, the nearest records lie close together."""
    vmin = cfg["vector_min_cos"]
    out = set()
    cross_floor = float(cfg.get("cross_lang_min_cos") or 0)
    if cross_floor and vec_hits:
        q_cjk = _is_cjk_text(query)
        other = {}
        for rid, (rec, c) in vec_hits.items():
            if _is_cjk_text(rec["content"]) == q_cjk:
                continue
            key = rec.get("turn_id") or ("row", rid)
            if key not in other or c > other[key][0]:
                other[key] = (c, rid)
        ranked = sorted(other.values(), reverse=True)
        if ranked:
            c_top, rid_top = ranked[0]
            runner_up = ranked[1][0] if len(ranked) > 1 else 0.0
            if vmin > c_top >= cross_floor and c_top - runner_up >= float(cfg.get("cross_lang_margin") or 0):
                out.add(rid_top)
    rescue_floor = float(cfg.get("semantic_rescue_min_cos") or 0)
    if rescue_floor and vec_hits:
        best = {}
        for rid, (rec, c) in vec_hits.items():
            key = rec.get("turn_id") or ("row", rid)
            if key not in best or c > best[key][0]:
                best[key] = (c, rid)
        ranked = sorted(best.values(), reverse=True)
        top_c, top_rid = ranked[0]
        second = ranked[1][0] if len(ranked) > 1 else 0.0
        if vmin > top_c >= rescue_floor and top_c - second >= float(cfg.get("semantic_rescue_margin") or 0):
            out.add(top_rid)
    return out


def _turn_rep_vector(conn, turn_id, min_chars):
    rows = conn.execute(
        "SELECT rowid, content FROM memories WHERE turn_id = ? AND content LIKE '[claude%' ORDER BY rowid", (turn_id,)
    ).fetchall()
    for r in rows:
        if len(r["content"]) >= min_chars:
            return get_vector(conn, r["rowid"])
    return None


def _turn_first_key(conn, turn_id):
    r = conn.execute("SELECT timestamp, id FROM memories WHERE turn_id = ? ORDER BY rowid LIMIT 1", (turn_id,)).fetchone()
    return (r["timestamp"], r["id"]) if r else ("", "")


def _turn_first_reply(conn, turn_id):
    """(vector, text without the role prefix, length of the stored chunk) of the first [claude] chunk, or None."""
    r = conn.execute(
        "SELECT rowid, content FROM memories WHERE turn_id = ? AND content LIKE '[claude%' ORDER BY rowid LIMIT 1",
        (turn_id,)).fetchone()
    if r is None:
        return None
    v = get_vector(conn, r["rowid"])
    return None if v is None else (v, _ROLE_PREFIX_RE.sub("", r["content"]), len(r["content"]))


def _common_prefix(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return a[:n]


def _short_versions(conn, turns, query, cfg):
    """Pairs of turns whose replies restate the same subject in the same words (a short value update).

    Replies too short for version_min_chars are compared by their first chunk: a cosine of at least
    version_short_sim, and the same opening of at least version_prefix_chars characters that holds a
    term of the question (so that a shared phrase such as an acknowledgement does not count)."""
    sim = float(cfg.get("version_short_sim") or 0)
    min_prefix = int(cfg.get("version_prefix_chars") or 0)
    min_chars = int(cfg.get("version_min_chars") or 0)
    if not sim or not min_prefix or not query:
        return []
    qterms = [t.lower() for t in _query_terms(query) if len(t) >= 2]
    firsts = {}
    for t in turns:
        f = _turn_first_reply(conn, t)
        if f is not None:
            firsts[t] = f
    keys = list(firsts)
    out = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            (va, ta, la), (vb, tb, lb) = firsts[keys[i]], firsts[keys[j]]
            if la >= min_chars and lb >= min_chars:
                continue  # long replies are compared by _turn_rep_vector at version_sim_threshold only
            if sum(x * y for x, y in zip(va, vb)) < sim:
                continue
            prefix = _common_prefix(ta, tb).strip()
            if len(prefix) >= min_prefix and any(q in prefix.lower() for q in qterms):
                out.append((keys[i], keys[j]))
    return out


def _order_versions_newest_first(conn, results, cfg, query=None):
    turns = []
    for r in results:
        t = r.get("turn_id")
        if t and t not in turns:
            turns.append(t)
    reps = {}
    for t in turns:
        v = _turn_rep_vector(conn, t, cfg["version_min_chars"])
        if v is not None:
            reps[t] = v
    pairs = _short_versions(conn, turns, query, cfg)
    for a, b in pairs:
        for t in (a, b):
            if t not in reps:
                reps[t] = None
    keys = list(reps)
    parent = {t: t for t in keys}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = reps[keys[i]], reps[keys[j]]
            if a is not None and b is not None and sum(x * y for x, y in zip(a, b)) >= cfg["version_sim_threshold"]:
                parent[find(keys[i])] = find(keys[j])
    for a, b in pairs:
        parent[find(a)] = find(b)
    groups = {}
    for t in keys:
        groups.setdefault(find(t), []).append(t)
    gid = 0
    for members in groups.values():
        if len(members) < 2:
            continue
        gid += 1
        member_set = set(members)
        positions = [i for i, r in enumerate(results) if r.get("turn_id") in member_set]
        ordered_turns = sorted(members, key=lambda t: _turn_first_key(conn, t), reverse=True)
        new_rows = []
        for t in ordered_turns:
            new_rows.extend(r for r in results if r.get("turn_id") == t)
        old = [results[p] for p in positions]
        for p, new_row, old_row in zip(positions, new_rows, old):
            moved = dict(new_row)
            moved["score"] = old_row["score"]
            moved["filter_score"] = old_row["filter_score"]
            moved["_version_group"] = gid
            results[p] = moved
    return results


def _rerank_by_reply(conn, results, qvec, cfg):
    try:
        if qvec is None or not results:
            return results
        top = max(r["score"] for r in results) or 1.0
        cache = {}
        new = []
        for r in results:
            t = r.get("turn_id")
            bonus = 0.0
            if t:
                if t not in cache:
                    vecs = []
                    for x in conn.execute(
                        "SELECT rowid FROM memories WHERE turn_id = ? AND content LIKE '[claude%'", (t,)
                    ).fetchall():
                        v = get_vector(conn, x["rowid"])
                        if v is not None:
                            vecs.append(v)
                    if vecs:
                        mean = [sum(c) / len(vecs) for c in zip(*vecs)]
                        nm = math.sqrt(sum(c * c for c in mean)) or 1.0
                        nq = math.sqrt(sum(c * c for c in qvec)) or 1.0
                        cache[t] = sum(a * b for a, b in zip(mean, qvec)) / (nm * nq)
                    else:
                        cache[t] = None
                if cache[t] is not None:
                    bonus = max(0.0, (cache[t] - cfg["reply_sim_floor"]) / cfg["reply_sim_span"])
            a = cfg["reply_sim_alpha"]
            row = dict(r)
            row["score"] = (1 - a) * r["score"] / top + a * bonus
            new.append(row)
        new.sort(key=_sort_key, reverse=True)
        return new
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: reply rerank skipped ({type(e).__name__}: {e})", file=sys.stderr)
        return results


_RANK_FIELDS = ("score", "filter_score", "cos_sim", "keyword_relevance", "_version_group")


# Answered exchanges. A reply is cut into parts at runs of 。!！?？, at line breaks and at an ASCII "."
# followed by white space ("1.5" stays whole); a part ends with a question when its last character, after
# trailing white space, closing brackets and quotes, is ? or ？ ("!?" and "?!" count as questions).
_ROLE_PREFIX_RE = re.compile(r"^\[[^\]]*\]\s*")
_PART_SPLIT_RE = re.compile(r"(?<=[。!！?？])(?![。!！?？)）」』】〕\]}\"'”’》〉])|\n|(?<=\.)\s")
_PART_TRAIL = " \t\r\n\u3000)）」』】〕]}\"'”’》〉"


def _strip_role(content):
    return _ROLE_PREFIX_RE.sub("", content or "", count=1).strip()


def _ends_with_question(part):
    s = part.rstrip(_PART_TRAIL)
    if not s:
        return False
    if s[-1] in "?？":
        return True
    return s[-1] in "!！" and len(s) >= 2 and s[-2] in "?？"


def _is_question_row(content):
    return (content or "").startswith("[user") and _ends_with_question(_strip_role(content))


def reply_tier(reply):
    """1: a reply whose end is not a question. 2: it ends with a question, but an earlier part does not.
    3: no reply, or every part of it ends with a question (a pure counter-question)."""
    parts = [p.strip() for p in _PART_SPLIT_RE.split(reply or "") if p and p.strip()]
    if not parts:
        return 3
    if not _ends_with_question(parts[-1]):
        return 1
    return 3 if all(_ends_with_question(p) for p in parts) else 2


def _reply_tiers(conn, turn_ids, since=None, until=None):
    """One SQL for the candidates' exchanges, in the search's own period: the [claude rows of each turn in
    rowid order, prefixes removed and joined."""
    texts = {t: [] for t in turn_ids}
    parts, params = _time_clause(since, until)
    extra = "".join(" AND " + p for p in parts)
    tids = list(turn_ids)
    for i in range(0, len(tids), 500):
        chunk = tids[i:i + 500]
        q = ",".join("?" * len(chunk))
        for row in conn.execute(f"SELECT m.turn_id, m.content FROM memories m WHERE m.turn_id IN ({q}) "
                                f"AND m.content LIKE '[claude%'{extra} ORDER BY m.rowid", chunk + params):
            texts[row[0]].append(_strip_role(row[1]))
    return {t: reply_tier("\n".join(v)) for t, v in texts.items()}


def _answered_choice(conn, results, query, since, until):
    """Returns ({question content: id of the representative row}, kept rows, moved rows). Rule 1: rows of the
    same question (a [user row ending with a question) are represented by the newest exchange of the lowest
    tier. Rule 2: a question identical to the search query whose exchanges are all of tier 3 is no basis for
    an answer: the rows of those exchanges move to the weak candidates."""
    q = (query or "").strip()
    groups = {}
    for r in results:
        if r.get("turn_id") and _is_question_row(r["content"]):
            groups.setdefault(r["content"], []).append(r)
    asked = {c for c in groups if _strip_role(c) == q}
    todo = {c: rows for c, rows in groups.items() if len(rows) >= 2 or c in asked}
    if not todo:
        return {}, results, []
    tiers = _reply_tiers(conn, {r["turn_id"] for rows in todo.values() for r in rows}, since, until)
    rep, drop = {}, set()
    for c, rows in todo.items():
        best = min(tiers.get(r["turn_id"], 3) for r in rows)
        if c in asked:
            drop.update(r["turn_id"] for r in rows if tiers.get(r["turn_id"], 3) == 3)
            if best == 3:
                continue
        rep[c] = max((r for r in rows if tiers.get(r["turn_id"], 3) == best),
                     key=lambda r: (r["timestamp"], r["id"]))["id"]
    return (rep, [r for r in results if r.get("turn_id") not in drop],
            [r for r in results if r.get("turn_id") in drop])


def _collapse_identical_content(results, rep=None):
    rep = rep or {}
    kept, by_content = [], {}
    for r in results:
        k = by_content.get(r["content"])
        if k is None:
            row = dict(r)
            by_content[r["content"]] = row
            kept.append(row)
            continue
        if r["content"] in rep:
            better = r["id"] == rep[r["content"]]
        else:
            better = (r["timestamp"], r["id"]) > (k["timestamp"], k["id"])
        if better:
            for field, value in r.items():
                if field not in _RANK_FIELDS:
                    k[field] = value
    return kept


def _cap_per_turn(results, limit=None, cap=2, session_id=None, session_cap=0):
    """At most `cap` rows per turn_id and `limit` rows in all, in the order given. With `session_id`
    and `session_cap` (> 0), the rows of that session take at most `session_cap` places while rows of
    other sessions can fill them; places still free afterwards go to the further rows of that session."""
    limit = len(results) if limit is None else limit
    counts, chosen, held = {}, set(), []
    in_session = 0

    def take(i, r):
        t = r.get("turn_id")
        if t:
            if counts.get(t, 0) >= cap:
                return
            counts[t] = counts.get(t, 0) + 1
        chosen.add(i)

    for i, r in enumerate(results):
        if len(chosen) >= limit:
            break
        t = r.get("turn_id")
        if t and counts.get(t, 0) >= cap:
            continue
        if session_id and session_cap > 0 and r.get("session_id") == session_id:
            if in_session >= session_cap:
                held.append((i, r))
                continue
            in_session += 1
        take(i, r)
    for i, r in held:
        if len(chosen) >= limit:
            break
        take(i, r)
    return [r for i, r in enumerate(results) if i in chosen]


def _weak_bonuses(results, pool, query, cfg):
    bonus = cfg["weak_related_bonus"]
    if not bonus or not pool:
        return {}
    seeds, seen_turns = [], set()
    for r in results[:3]:
        t = r.get("turn_id")
        if t and t not in seen_turns:
            seen_turns.add(t)
            seeds.append(r)
    if len(seeds) < 2:
        return {}

    def words(text):
        return set(_query_terms(strip_fts_punctuation(fts_index_text(text).lower())))

    counts = {}
    for s in seeds:
        for w in words(s["content"]):
            counts[w] = counts.get(w, 0) + 1
    qterms = {t.lower() for t in _query_terms(query)}
    related = {w for w, c in counts.items() if c >= 2 and w not in qterms}
    if not related:
        return {}
    rows = list(results) + list(pool)
    row_words = [words(r["content"]) & related for r in rows]
    n = len(rows)
    df = {}
    for ws in row_words:
        for w in ws:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items() if d <= n / 4}
    out = {}
    for r, ws in zip(rows[len(results):], row_words[len(results):]):
        vals = sorted((idf[w] for w in ws if w in idf), reverse=True)[:2]
        if vals:
            out[r["rowid"]] = bonus * sum(vals)
    return out


def _refill_weak(results, pool, query, cfg):
    need = min(cfg["min_results"], cfg["search_result_limit"]) - len(results)
    if cfg["min_results"] <= 0 or need <= 0 or not pool:
        return results
    in_results = {r["rowid"] for r in results}
    candidates = {}
    for c in pool:
        if c["rowid"] in in_results or c["filter_score"] < 1e-6:
            continue
        prev = candidates.get(c["rowid"])
        if prev is None or c["filter_score"] > prev["filter_score"]:
            candidates[c["rowid"]] = c
    cands = list(candidates.values())
    bonuses = _weak_bonuses(results, cands, query, cfg)
    cands.sort(key=lambda c: (c["filter_score"] + bonuses.get(c["rowid"], 0.0), c["timestamp"], c["id"]), reverse=True)
    out = list(results)
    contents = {r["content"] for r in out}
    turn_counts = {}
    for r in out:
        if r.get("turn_id"):
            turn_counts[r["turn_id"]] = turn_counts.get(r["turn_id"], 0) + 1
    for c in cands:
        if len(out) - len(results) >= need:
            break
        if c["content"] in contents:
            continue
        t = c.get("turn_id")
        if t and turn_counts.get(t, 0) >= 2:
            continue
        row = dict(c)
        row["weak"] = True
        row["_weak"] = True
        out.append(row)
        contents.add(c["content"])
        if t:
            turn_counts[t] = turn_counts.get(t, 0) + 1
    return out


def _select_pairs(conn, results, cfg):
    pairs, omitted, total = {}, {}, 0
    turns = []
    for r in results:
        if r.get("weak"):
            continue
        t = r.get("turn_id")
        if t and t not in turns:
            turns.append(t)
        if len(turns) >= cfg["pair_top_n"]:
            break
    for t in turns:
        sibs = get_memories_by_turn_id(conn, t)
        taken = []
        stopped = False
        for idx, s in enumerate(sibs):
            if total + len(s["content"]) > cfg["pair_max_chars"]:
                omitted[t] = len(sibs) - idx
                stopped = True
                break
            total += len(s["content"])
            taken.append({"id": s["id"], "content": s["content"], "timestamp": s["timestamp"]})
        if taken:
            pairs[t] = taken
        if stopped:
            break
    return pairs, omitted


def hybrid_search(conn, query, cfg, session_id=None, since=None, until=None):
    cfg = {**DEFAULT_CONFIG, **(cfg or {})}
    empty = {"results": [], "pairs": {}, "pairs_omitted": {}}
    query = (query or "")[: int(cfg["search_query_max_chars"])]
    if not query.strip():
        return empty
    limit = int(cfg["search_result_limit"])
    k = min(3 * limit, 4095)

    qvec = None
    try:
        qvec = embed_query(query)
    except Exception as e:  # noqa: BLE001
        print(f"Warning: vector search degraded (embed_query failed: {e})", file=sys.stderr)

    vec_hits = {}
    if qvec is not None:
        try:
            for h in search_vector(conn, qvec, k, since=since, until=until):
                vec_hits[h["rowid"]] = (h, cosine_sim_from_l2(h["distance"]))
        except Exception as e:  # noqa: BLE001
            print(f"N3MC: vector search failed ({type(e).__name__}: {e})", file=sys.stderr)
    stop = bool(cfg.get("fts_stopwords"))
    kw_hits = _keyword_scores(conn, query, k, since, until, cfg["bm25_min_threshold"], stopwords=stop)
    special = _special_vector_rows(vec_hits, query, cfg)
    # kw_only_min_terms (not in the specification; 0 or 1 = off): a row found only by the keywords goes
    # to Top matches only when it holds that many distinct question terms; otherwise it can still be weak.
    min_terms = int(cfg.get("kw_only_min_terms") or 0)
    q_terms = (fts_terms(query, stop), bigram_terms(query, stop)) if min_terms > 1 else None
    if q_terms:
        # a question of fewer terms than min_terms needs all of its terms, not more than it has
        min_terms = min(min_terms, len({t.lower() for t in q_terms[0]} | {t.lower() for t in q_terms[1]}))
        if min_terms <= 1:
            q_terms = None

    q_cjk = _is_cjk_text(query)
    cov_power = float(cfg.get("kw_coverage_power") or 0)
    all_terms = (fts_terms(query, stop), bigram_terms(query, stop)) if cov_power else None
    n_all = len({t.lower() for t in all_terms[0]} | {t.lower() for t in all_terms[1]}) if all_terms else 0
    main, pool = [], []
    for rowid in set(vec_hits) | set(kw_hits):
        rec = (vec_hits.get(rowid) or kw_hits.get(rowid))[0]
        real_cos = vec_hits[rowid][1] if rowid in vec_hits else 0.0
        kw = kw_hits[rowid][1] if rowid in kw_hits else 0.0
        if kw and n_all and rowid in vec_hits and (real_cos >= cfg["vector_min_cos"] or rowid in special):
            # a vector match: the keyword relevance is relative to the best keyword hit, so weigh it by the
            # share of the question's terms that the record holds; one common word is not a keyword match
            kw *= (_matched_terms(rec["content"], all_terms) / n_all) ** cov_power
        if rowid in vec_hits and real_cos < cfg["vector_min_cos"] and rowid not in special:
            pool.append(_make_row(rec, real_cos, kw, cfg, session_id))
            cos = 0.0
            if rowid not in kw_hits:
                continue
            if q_terms and _matched_terms(rec["content"], q_terms) < min_terms:
                continue
        elif rowid not in vec_hits and q_terms and _matched_terms(rec["content"], q_terms) < min_terms:
            pool.append(_make_row(rec, real_cos, kw, cfg, session_id))
            continue
        else:
            cos = real_cos
        row = _make_row(rec, cos, kw, cfg, session_id, cross_script=_is_cjk_text(rec["content"]) != q_cjk)
        if row["filter_score"] < cfg["min_score"]:
            pool.append(_make_row(rec, real_cos, kw, cfg, session_id))
            continue
        main.append(row)
    main.sort(key=_sort_key, reverse=True)

    if cfg["reply_sim_rerank_enabled"]:
        main = _rerank_by_reply(conn, main, qvec, cfg)
    if cfg["version_order_enabled"]:
        try:
            main = _order_versions_newest_first(conn, main, cfg, query)
        except Exception as e:  # noqa: BLE001
            print(f"N3MC: version ordering skipped ({type(e).__name__}: {e})", file=sys.stderr)

    if main:
        top = max(r["filter_score"] for r in main)
        threshold = cfg["relative_min_score_ratio"] * top
        kept = []
        for r in main:
            if r["filter_score"] < threshold and "_version_group" not in r:
                pool.append(r)
            else:
                kept.append(r)
        main = kept

    # answered exchanges of the same question (read in the search's own period)
    rep_rows = {}
    if main:
        rep_rows, main, moved = _answered_choice(conn, main, query, since, until)
        pool.extend(moved)
    main = _collapse_identical_content(main, rep_rows)
    strong_cap = min(limit, int(cfg.get("top_matches_max") or 0) or limit)
    # top_matches_session_max (not in the specification; 0 = none): the rows of the current session are
    # already in Claude's context, so they take at most this many Top matches places and the other
    # sessions fill the rest; places they leave free go back to the current session.
    main = _cap_per_turn(main, strong_cap, session_id=session_id,
                         session_cap=int(cfg.get("top_matches_session_max") or 0))
    results = _refill_weak(main, pool, query, cfg)
    pairs, omitted = _select_pairs(conn, results, cfg)
    return {"results": results, "pairs": pairs, "pairs_omitted": omitted}


# ---------------------------------------------------------------- rendering

def _fmt_saved(ts):
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local = dt.astimezone()
        return f"{local.strftime('%Y-%m-%d %H:%M')} (UTC{local.strftime('%z')})"
    except (TypeError, ValueError, OSError, OverflowError):
        return str(ts)


def _notice_lines(notices):
    lines = []
    for n in notices or []:
        lines.append(f"> ⚠️ N3MC notice: {n}")
    if lines:
        lines.append("")
    return lines


def render_placeholder(text, notices=None):
    lines = ["# Recalled Memory Context", ""]
    lines.extend(_notice_lines(notices))
    lines.append(text)
    return "\n".join(lines) + "\n"


def _hit_heading(n, r):
    agent = r.get("agent_name") or "-"
    head = f"## [{n}] score={r['score']:.4f} saved={_fmt_saved(r['timestamp'])} {agent}"
    if r.get("turn_id"):
        head += f" turn={r['turn_id']}"
    return head


CONTEXT_CUT_LINE = "_(cut here to keep this block within the context limit.)_"
QUERY_LINE_MAX_CHARS = 2000


def context_size(text):
    """UTF-16 code units plus one per newline (a Windows pipe may turn LF into CR LF)."""
    return len(text.encode("utf-16-le")) // 2 + text.count("\n")


def _render_block(query, strong, weak, pairs, omitted, results, notices, dedupe_pairs, n_dropped=0, drop_pairs=0):
    out = ["# Recalled Memory Context", f"Search query: {query}", ""]
    out.extend(_notice_lines(notices))
    shown = {}
    n = 0
    if strong:
        out.append("## Top matches (use these to answer the question)")
        out.append("")
        out.append("_If several versions of the same content appear, the one with the newest `saved` time is the current one._")
        out.append("")
        for r in strong:
            n += 1
            shown[r["id"]] = n
            out.append(_hit_heading(n, r))
            out.append(r["content"])
            out.append("")
        if n_dropped:
            out.append(f"_({n_dropped} lower-ranked match(es) omitted to keep this block within the context limit.)_")
            out.append("")
    else:
        out.append(NO_RESULTS)
        out.append("")
    if weak:
        out.append("## Possibly related (weak matches — may be unrelated)")
        out.append("")
        for r in weak:
            n += 1
            out.append(_hit_heading(n, r))
            out.append(r["content"])
            out.append("")
    turn_ids = list(pairs) + [t for t in omitted if t not in pairs]
    if drop_pairs:
        turn_ids = turn_ids[:max(0, len(turn_ids) - drop_pairs)]
    if turn_ids:
        out.append("## Previous matching Q-A exchanges (supplementary context)")
        out.append("")
        for t in turn_ids:
            rows = pairs.get(t, [])
            if rows:
                saved = rows[0]["timestamp"]
            else:
                saved = min((r["timestamp"] for r in results if r.get("turn_id") == t), default="")
            out.append(f"### turn_id: {t} saved={_fmt_saved(saved)}")
            for row in rows:
                if dedupe_pairs and row["id"] in shown:
                    out.append(f"_(shown above as [{shown[row['id']]}])_")
                else:
                    out.append(row["content"])
            if omitted.get(t):
                out.append(
                    f"_({omitted[t]} more chunk(s) of this exchange omitted. Full text: "
                    f"`python -m n3memorycore.n3memory --show-turn {t}`)_"
                )
            out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def _fit_prefix(text, budget):
    """The longest prefix of text whose context_size is at most budget."""
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if context_size(text[:mid]) <= budget:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo]


def render_memory_context(query, data, notices=None, dedupe_pairs=False, max_chars=None):
    """The `# Recalled Memory Context` text. With max_chars (the hook), it is shortened until
    context_size(text) + 2 <= max_chars: lowest-ranked Top matches (keeping 3), then the last Q-A
    exchanges, then the query line, then the text itself is cut."""
    results = data.get("results", [])
    pairs = data.get("pairs", {}) or {}
    omitted = data.get("pairs_omitted", {}) or {}
    strong = [r for r in results if not r.get("weak")]
    weak = [r for r in results if r.get("weak")]
    q = query
    if max_chars is None:
        return _render_block(q, strong, weak, pairs, omitted, results, notices, dedupe_pairs)
    if len(q) > QUERY_LINE_MAX_CHARS:
        q = q[:QUERY_LINE_MAX_CHARS] + "…"

    def fits(text):
        return context_size(text) + 2 <= max_chars

    kept, dropped = list(strong), 0
    text = _render_block(q, kept, weak, pairs, omitted, results, notices, dedupe_pairs)
    if fits(text):
        return text
    while len(kept) > 3:
        kept.pop()
        dropped += 1
        text = _render_block(q, kept, weak, pairs, omitted, results, notices, dedupe_pairs, n_dropped=dropped)
        if fits(text):
            return text
    for k in range(1, len(pairs) + len([t for t in omitted if t not in pairs]) + 1):
        text = _render_block(q, kept, weak, pairs, omitted, results, notices, dedupe_pairs, n_dropped=dropped, drop_pairs=k)
        if fits(text):
            return text
    base = _render_block(q, kept, weak, pairs, omitted, results, notices, dedupe_pairs, n_dropped=dropped,
                         drop_pairs=len(pairs) + len([t for t in omitted if t not in pairs]))
    # shorten the query line: the longest prefix of the query plus "…" that makes the whole block fit
    lo, hi, best = 0, len(q), None
    while lo <= hi:
        mid = (lo + hi) // 2
        trial = _render_block(q[:mid] + "…", kept, weak, pairs, omitted, results, notices, dedupe_pairs, n_dropped=dropped,
                              drop_pairs=len(pairs) + len([t for t in omitted if t not in pairs]))
        if fits(trial):
            best, lo = trial, mid + 1
        else:
            hi = mid - 1
    if best is not None and len(q) > 0:
        return best
    tail = "\n\n" + CONTEXT_CUT_LINE + "\n"
    head = _fit_prefix(base.rstrip(), max_chars - 2 - context_size(tail))
    return head.rstrip() + tail
