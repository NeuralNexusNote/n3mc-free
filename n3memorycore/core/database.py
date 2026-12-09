"""Database layer: schema, CRUD, PRAGMA settings, migrations, FTS helpers (SQLite + FTS5 + sqlite-vec)."""

import os
import re
import sqlite3
import struct
from datetime import datetime, timezone

from uuid_extensions import uuid7

BUSY_TIMEOUT_SECONDS = 10
EMBED_DIM = 768
# Version of the rule that builds the text of the two FTS tables (see fts_index_text).
FTS_TEXT_RULES = "3"

_FTS_PUNCT_RE = re.compile(
    "[「」『』【】（）()\\[\\]{}<>〈〉《》・、。,.!！?？;；:：\\-―─…'\"“”‘’]"
)
_FTS_ROLE_PREFIX_RE = re.compile(r"^\[(?:user|claude)(?: \d+/\d+)?\] ?")
_FTS_MAX_TERMS = 40
_FTS_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")
_CJK_CHARS = "々-〇぀-ヿ㐀-鿿豈-﫿가-힯"
_CJK_CHAR_RE = re.compile("[" + _CJK_CHARS + "]")
_CJK_RUN_RE = re.compile("[" + _CJK_CHARS + "]+")
_HIRAGANA_ONLY_RE = re.compile("^[぀-ゟー]+$")

_MEMORY_COLUMNS = "m.rowid AS rowid, m.id, m.content, m.timestamp, m.owner_id, m.local_id, m.agent_name, m.session_id, m.turn_id"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid7())


# ---------------------------------------------------------------- text helpers

def strip_fts_punctuation(text: str) -> str:
    cleaned = _FTS_PUNCT_RE.sub("", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def fts_index_text(content: str) -> str:
    """The text of a record as the FTS tables should see it: without N3MC's own words."""
    return _FTS_ROLE_PREFIX_RE.sub("", content, count=1).replace("[code omitted]", " ")


# English function words (articles, pronouns, auxiliaries, question words, ...). They are in most English
# records, so a question made of them matched almost everything ("Who is the CEO of the company?" filled
# Top matches with unrelated rows through `the` / `of` / `is`). Dropped from the keyword terms when
# config "fts_stopwords" is true (a search improvement, not in the specification).
EN_STOPWORDS = frozenset("""
a an the and or but if of to in on at by for with from as into onto about over under than then
so too very just is are was were be been being am do does did done have has had having it its
this that these those there here what which who whom whose when where why how i we you he she
they me us our ours your yours my mine their theirs his her hers them not no can could should
would will shall may might must also any some all each such only own same other more most
get got please tell know let lets
""".split())


def _drop_stopwords(terms):
    kept = [t for t in terms if t.lower() not in EN_STOPWORDS]
    return kept or terms  # a question made only of function words is searched as typed


def fts_terms(query: str, stopwords: bool = False) -> list:
    """The trigram search terms of the question (in order, de-duplicated, at most 40)."""
    terms, seen = [], set()
    for word in _FTS_PUNCT_RE.sub(" ", _FTS_CTRL_RE.sub(" ", query or "")).split():
        if len(word) > 3 and _CJK_CHAR_RE.search(word):
            grams = [word[i:i + 3] for i in range(len(word) - 2)]
            grams = [g for g in grams if not _HIRAGANA_ONLY_RE.match(g)]
        elif len(word) >= 3:
            grams = [word]
        else:
            grams = []
        for g in grams:
            if g not in seen:
                seen.add(g)
                terms.append(g)
    if stopwords:
        terms = _drop_stopwords(terms)
    return terms[:_FTS_MAX_TERMS]


def _build_fts_query(query: str, stopwords: bool = False) -> str:
    terms = fts_terms(query, stopwords)
    if not terms:
        return ""
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in terms)


def _bigram_words(text: str):
    """Words for the bigram index: CJK runs as overlapping 2-character pieces, the rest as they are."""
    out = []
    for token in text.split():
        pos = 0
        for m in _CJK_RUN_RE.finditer(token):
            if m.start() > pos:
                out.append(token[pos:m.start()])
            run = m.group()
            if len(run) == 1:
                out.append(run)
            else:
                out.extend(run[i:i + 2] for i in range(len(run) - 1))
            pos = m.end()
        if pos < len(token):
            out.append(token[pos:])
    return out


def bigram_text(text: str) -> str:
    return " ".join(_bigram_words(strip_fts_punctuation(text)))


def bigram_terms(query: str, stopwords: bool = False) -> list:
    """The bigram-index search terms of the question (in order, de-duplicated, at most 40)."""
    cleaned = _FTS_PUNCT_RE.sub(" ", _FTS_CTRL_RE.sub(" ", query or ""))
    terms, seen = [], set()
    for w in _bigram_words(cleaned):
        if len(w) < 2 and not _CJK_CHAR_RE.search(w):
            continue
        if w not in seen:
            seen.add(w)
            terms.append(w)
    kept = [t for t in terms if not _HIRAGANA_ONLY_RE.match(t)]
    if kept:
        terms = kept
    if stopwords:
        terms = _drop_stopwords(terms)
    return terms[:_FTS_MAX_TERMS]


def build_bigram_query(query: str, stopwords: bool = False) -> str:
    terms = bigram_terms(query, stopwords)
    if not terms:
        return ""
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in terms)


def fts_row_text(content: str) -> str:
    return strip_fts_punctuation(fts_index_text(content))


def fts_bigram_row_text(content: str) -> str:
    return bigram_text(fts_index_text(content))


# ---------------------------------------------------------------- vectors

def serialize_vector(vec) -> bytes:
    values = [float(x) for x in vec]
    return struct.pack(f"{len(values)}f", *values)


def deserialize_vector(blob) -> list:
    n = len(blob) // 4
    return list(struct.unpack(f"{n}f", bytes(blob)))


# ---------------------------------------------------------------- connection

def _load_vec_extension(conn):
    """Load sqlite-vec. Loading it twice on one connection is harmless."""
    try:
        import sqlite_vec
    except ImportError as e:
        raise RuntimeError("sqlite-vec is not installed. Recovery: pip install sqlite-vec") from e
    try:
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
    except Exception as e:  # noqa: BLE001
        msg = str(e).lower()
        if "already" in msg or "duplicate" in msg:
            return
        raise RuntimeError(f"sqlite-vec could not be loaded ({type(e).__name__}: {e}). Recovery: pip install sqlite-vec") from e
    finally:
        try:
            conn.enable_load_extension(False)
        except Exception:  # noqa: BLE001
            pass


def get_connection(db_path: str):
    parent = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=BUSY_TIMEOUT_SECONDS)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA synchronous = FULL")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA wal_autocheckpoint = 1000")
    except Exception:
        conn.close()
        raise
    try:
        _load_vec_extension(conn)
    except Exception:
        conn.close()
        raise
    return conn


def _row_to_dict(row) -> dict:
    return {k: row[k] for k in row.keys()}


# ---------------------------------------------------------------- schema

def init_db(conn):
    _load_vec_extension(conn)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS memories (
            id TEXT PRIMARY KEY,
            content TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            local_id TEXT,
            agent_name TEXT,
            session_id TEXT,
            turn_id TEXT
        )"""
    )
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(content, tokenize='trigram')")
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts_bi USING fts5(content, tokenize='unicode61')")
    conn.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS memories_vec USING vec0(embedding float[{EMBED_DIM}])")
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.commit()
    migrate_schema(conn)


def migrate_schema(conn):
    """Idempotent: add missing columns, switch an old FTS tokenizer to trigram, create the bigram table."""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(memories)").fetchall()}
    for name in ("local_id", "agent_name", "session_id", "turn_id"):
        if name not in cols:
            conn.execute(f"ALTER TABLE memories ADD COLUMN {name} TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_turn_id ON memories(turn_id)")
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts_bi USING fts5(content, tokenize='unicode61')")
    row = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'memories_fts'").fetchone()
    if row is None:
        conn.execute("CREATE VIRTUAL TABLE memories_fts USING fts5(content, tokenize='trigram')")
    elif row["sql"] and "trigram" not in row["sql"].lower():
        conn.execute("DROP TABLE memories_fts")
        conn.execute("CREATE VIRTUAL TABLE memories_fts USING fts5(content, tokenize='trigram')")
        for r in conn.execute("SELECT rowid, content FROM memories").fetchall():
            conn.execute("INSERT INTO memories_fts(rowid, content) VALUES (?, ?)", (r["rowid"], fts_row_text(r["content"])))
    conn.commit()


def vec_table_dim(conn):
    """The dimension of memories_vec, read from the table itself (None if there is no such table)."""
    row = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'memories_vec'").fetchone()
    if not row or not row["sql"]:
        return None
    m = re.search(r"float\[(\d+)\]", row["sql"])
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- meta

def get_meta(conn, key):
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_meta(conn, key, value, commit=True):
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, str(value)))
    if commit:
        conn.commit()


def delete_meta(conn, key, commit=True):
    conn.execute("DELETE FROM meta WHERE key = ?", (key,))
    if commit:
        conn.commit()


# ---------------------------------------------------------------- write

def _insert_rows(conn, id, content, timestamp, owner_id, embedding, local_id, agent_name, session_id, turn_id):
    cur = conn.execute(
        "INSERT INTO memories(id, content, timestamp, owner_id, local_id, agent_name, session_id, turn_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (id, content, timestamp, owner_id, local_id, agent_name, session_id, turn_id),
    )
    rowid = cur.lastrowid
    conn.execute("INSERT INTO memories_fts(rowid, content) VALUES (?, ?)", (rowid, fts_row_text(content)))
    conn.execute("INSERT INTO memories_fts_bi(rowid, content) VALUES (?, ?)", (rowid, fts_bigram_row_text(content)))
    if embedding is not None:
        conn.execute(
            "INSERT INTO memories_vec(rowid, embedding) VALUES (?, ?)", (rowid, serialize_vector(embedding))
        )
    return rowid


def insert_memory(conn, id, content, timestamp, owner_id, embedding=None, local_id=None, agent_name=None,
                  session_id=None, *, turn_id=None):
    """INSERT and COMMIT at once (immediate physical save). Returns the rowid."""
    try:
        rowid = _insert_rows(conn, id, content, timestamp, owner_id, embedding, local_id, agent_name, session_id, turn_id)
        conn.commit()
        return rowid
    except Exception:
        conn.rollback()
        raise


def insert_memory_once(conn, id, content, timestamp, owner_id, embedding=None, local_id=None, agent_name=None,
                       session_id=None, *, turn_id=None):
    """Write only if the same text is not already there (checked again inside the write lock).
    Returns the rowid, or None when it was a duplicate."""
    if conn.in_transaction:
        conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        if check_exact_duplicate(conn, content, turn_id=turn_id):
            conn.rollback()
            return None
        rowid = _insert_rows(conn, id, content, timestamp, owner_id, embedding, local_id, agent_name, session_id, turn_id)
        conn.commit()
        return rowid
    except Exception:
        conn.rollback()
        raise


def delete_memory(conn, memory_id) -> bool:
    row = conn.execute("SELECT rowid FROM memories WHERE id = ?", (memory_id,)).fetchone()
    if row is None:
        return False
    rowid = row["rowid"]
    _load_vec_extension(conn)
    try:
        conn.execute("DELETE FROM memories_fts WHERE rowid = ?", (rowid,))
        conn.execute("DELETE FROM memories_fts_bi WHERE rowid = ?", (rowid,))
        conn.execute("DELETE FROM memories_vec WHERE rowid = ?", (rowid,))
        conn.execute("DELETE FROM memories WHERE rowid = ?", (rowid,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return True


# ---------------------------------------------------------------- read

def check_exact_duplicate(conn, content, turn_id=None) -> bool:
    if turn_id:
        row = conn.execute("SELECT 1 FROM memories WHERE content = ? AND turn_id = ? LIMIT 1", (content, turn_id)).fetchone()
    else:
        row = conn.execute("SELECT 1 FROM memories WHERE content = ? LIMIT 1", (content,)).fetchone()
    return row is not None


def count_memories(conn) -> int:
    return conn.execute("SELECT COUNT(*) AS c FROM memories").fetchone()["c"]


def _time_clause(since, until, col="m.timestamp"):
    parts, params = [], []
    if since:
        parts.append(f"{col} >= ?")
        params.append(since)
    if until:
        parts.append(f"{col} <= ?")
        params.append(until)
    return parts, params


def get_all_memories(conn, since=None, until=None) -> list:
    parts, params = _time_clause(since, until)
    where = ("WHERE " + " AND ".join(parts)) if parts else ""
    rows = conn.execute(f"SELECT {_MEMORY_COLUMNS} FROM memories m {where} ORDER BY m.rowid", params).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_memories_by_turn_id(conn, turn_id) -> list:
    rows = conn.execute(
        f"SELECT {_MEMORY_COLUMNS} FROM memories m WHERE m.turn_id = ? "
        "ORDER BY CASE WHEN m.content LIKE '[user%' THEN 0 WHEN m.content LIKE '[claude%' THEN 1 ELSE 2 END, m.rowid",
        (turn_id,),
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_vector(conn, rowid):
    row = conn.execute("SELECT embedding FROM memories_vec WHERE rowid = ?", (rowid,)).fetchone()
    if row is None or row["embedding"] is None:
        return None
    return deserialize_vector(row["embedding"])


def find_unindexed_memories(conn, limit=200) -> list:
    """Records missing from memories_vec, memories_fts or memories_fts_bi (NOT IN, not a LEFT JOIN)."""
    rows = conn.execute(
        f"""SELECT {_MEMORY_COLUMNS},
                   (m.rowid IN (SELECT rowid FROM memories_vec)) AS has_vec,
                   (m.rowid IN (SELECT rowid FROM memories_fts)) AS has_fts,
                   (m.rowid IN (SELECT rowid FROM memories_fts_bi)) AS has_bi
            FROM memories m
            WHERE m.rowid NOT IN (SELECT rowid FROM memories_vec)
               OR m.rowid NOT IN (SELECT rowid FROM memories_fts)
               OR m.rowid NOT IN (SELECT rowid FROM memories_fts_bi)
            ORDER BY m.rowid LIMIT ?""",
        (limit,),
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


def _fetch_by_rowids(conn, distances: dict) -> list:
    if not distances:
        return []
    rowids = list(distances)
    out = []
    for i in range(0, len(rowids), 500):
        chunk = rowids[i:i + 500]
        marks = ",".join("?" * len(chunk))
        rows = conn.execute(f"SELECT {_MEMORY_COLUMNS} FROM memories m WHERE m.rowid IN ({marks})", chunk).fetchall()
        for r in rows:
            d = _row_to_dict(r)
            d["distance"] = distances[d["rowid"]]
            out.append(d)
    out.sort(key=lambda d: d["distance"])
    return out


def _search_vector_exact(conn, query_vec, k, since=None, until=None) -> list:
    """Brute force: the distance to every (filtered) row. Used when KNN with rowid IN is not available."""
    parts, params = _time_clause(since, until)
    where = ("WHERE " + " AND ".join(parts)) if parts else ""
    rows = conn.execute(
        f"SELECT m.rowid AS rowid, vec_distance_l2(v.embedding, ?) AS distance "
        f"FROM memories_vec v JOIN memories m ON m.rowid = v.rowid {where} ORDER BY distance LIMIT ?",
        [serialize_vector(query_vec), *params, k],
    ).fetchall()
    return _fetch_by_rowids(conn, {r["rowid"]: r["distance"] for r in rows})


def search_vector(conn, query_vec, k, since=None, until=None) -> list:
    """KNN over memories_vec. With since/until, the KNN runs over the filtered rowids only."""
    blob = serialize_vector(query_vec)
    parts, params = _time_clause(since, until, col="timestamp")
    if parts:
        sql = ("SELECT rowid, distance FROM memories_vec WHERE embedding MATCH ? AND k = ? "
               "AND rowid IN (SELECT rowid FROM memories WHERE " + " AND ".join(parts) + ")")
        try:
            rows = conn.execute(sql, [blob, k, *params]).fetchall()
        except sqlite3.OperationalError:
            return _search_vector_exact(conn, query_vec, k, since, until)
    else:
        rows = conn.execute(
            "SELECT rowid, distance FROM memories_vec WHERE embedding MATCH ? AND k = ?", (blob, k)
        ).fetchall()
    return _fetch_by_rowids(conn, {r["rowid"]: r["distance"] for r in rows})


def _search_fts_table(conn, table, match, limit, since, until) -> list:
    if not match:
        return []
    parts, params = _time_clause(since, until)
    extra = (" AND " + " AND ".join(parts)) if parts else ""
    rows = conn.execute(
        f"SELECT {_MEMORY_COLUMNS}, bm25({table}) AS bm25 FROM {table} JOIN memories m ON m.rowid = {table}.rowid "
        f"WHERE {table} MATCH ?{extra} ORDER BY bm25 LIMIT ?",
        [match, *params, limit],
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


def search_fts(conn, query, limit=100, since=None, until=None, stopwords=False) -> list:
    return _search_fts_table(conn, "memories_fts", _build_fts_query(query, stopwords), limit, since, until)


def search_fts_bigram(conn, query, limit=100, since=None, until=None, stopwords=False) -> list:
    return _search_fts_table(conn, "memories_fts_bi", build_bigram_query(query, stopwords), limit, since, until)
