"""N3MemoryCore main module: CLI, resident FastAPI server, hook helpers."""
import os as _os
import sys as _sys

if __name__ == "__main__":
    # Safe import path. Started as `python -m <package>.<module>`, Python has put the current folder
    # first on sys.path, so a file there named like a module imported below would run inside this
    # program. Drop that entry, unless this package itself lives in the current folder (a source
    # checkout run in place). Nothing else may be imported before this block.
    try:
        _cwd = _os.path.normcase(_os.path.abspath(_os.getcwd()))
        _pkg_parent = _os.path.normcase(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
        if _sys.path and _os.path.normcase(_os.path.abspath(_sys.path[0])) == _cwd and _pkg_parent != _cwd:
            del _sys.path[0]
    except Exception:  # noqa: BLE001
        pass

import argparse  # noqa: E402
import contextlib  # noqa: E402
import datetime  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import pathlib  # noqa: E402
import re  # noqa: E402
import shlex  # noqa: E402
import shutil  # noqa: E402
import sqlite3  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import sysconfig  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402
import uuid  # noqa: E402

from . import exclusion  # noqa: E402
from .paths import (  # noqa: E402
    HOME_DIR, MEMORY_DIR, DB_PATH, PID_FILE, AUDIT_LOG, CONFIG_FILE, NOTICES_FILE, append_audit_line,
    claude_paths, SERVER_LOG, SERVER_START_FAILED, TURN_ID_FILE, python_cmd, CONTEXT_FILE,
)
from .core.database import (  # noqa: E402
    get_connection, init_db, migrate_schema, insert_memory, insert_memory_once,
    check_exact_duplicate, search_vector, find_unindexed_memories,
    strip_fts_punctuation, serialize_vector, fts_index_text, bigram_text,
    get_meta, set_meta, delete_meta, vec_table_dim,
    count_memories, get_all_memories, get_memories_by_turn_id,
    FTS_TEXT_RULES, _FTS_PUNCT_RE, fts_row_text, fts_bigram_row_text, new_id, now_iso,
    BUSY_TIMEOUT_SECONDS,
)
from .core.processor import (  # noqa: E402
    embed_passage, embed_passages, cosine_sim_from_l2, hybrid_search,
    chunk_text, add_chunk_prefixes, purify_text, render_memory_context,
    render_placeholder, sanitize_surrogates, set_embed_model, _fmt_saved, NO_RESULTS,
    DEFAULT_CONFIG,
)
from .core import processor  # noqa: E402

try:  # noqa: SIM105
    import psutil
except ImportError:  # pragma: no cover - psutil is a required dependency
    psutil = None

__all__ = ["main"]

# ---------------------------------------------------------------- constants

HEALTH_TIMEOUT = 5
POST_TIMEOUT = 30
WAIT_STARTING_SECONDS = 60
SHUTDOWN_WAIT_SECONDS = 15
START_FAILED_RETRY_SECONDS = 300
SERVER_LOG_MAX_BYTES = 1024 * 1024
AUDIT_ROTATE_BYTES = 50 * 1024 * 1024
HOOK_TIMEOUT_SECONDS = 120
HOOK_SAVE_BUDGET_SECONDS = 60   # after this, a hook writes the remaining chunks without an embedding
AGENT_NAME = "claude-code"
PROCESS_SESSION_ID = str(uuid.uuid4())
_PROCESS_START = time.monotonic()

_SYSTEM_PROMPT_PREFIXES = exclusion.SYSTEM_PROMPT_PREFIXES
_extract_text = exclusion.extract_text
_strip_images = exclusion.strip_images

_FOREIGN_SERVER_ROOT = None
_SERVER_STATE = {}        # per-process memo of ensure_server
_QUICK_CHECK_DONE = {"v": False}
_PROJECT = {"name": None}

_INT_KEYS = {"context_max_chars", "server_port", "search_result_limit", "pair_top_n", "pair_max_chars", "search_query_max_chars",
             "version_min_chars", "min_results", "kw_only_min_terms", "top_matches_max",
             "version_prefix_chars", "top_matches_session_max"}
_UNCHECKED_KEYS = {"owner_id", "local_id", "connect_server_port", "connect_server_root"}
_UNIT_KEYS = {"min_score", "vector_min_cos", "relative_min_score_ratio", "version_sim_threshold", "reply_sim_alpha",
              "reply_sim_floor", "weak_related_bonus", "cross_lang_min_cos", "semantic_rescue_min_cos",
              "semantic_rescue_margin", "cross_lang_margin", "kw_coverage_power", "version_short_sim"}


# ---------------------------------------------------------------- audit log / notices

def _audit(record):
    """Append one JSONL record to audit.log. Never raises."""
    try:
        append_audit_line(AUDIT_LOG, json.dumps(record, ensure_ascii=True))
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: audit.log could not be written ({type(e).__name__}: {e})", file=sys.stderr)


def _atomic_write_text(path, text):
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=os.path.basename(path) + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(tmp)
        raise


@contextlib.contextmanager
def _file_lock(path, wait=2.0, stale=10.0, step=0.02):
    """Exclusive-create lock file. If it cannot be taken in time, run without it (a hook must not hang)."""
    deadline = time.monotonic() + wait
    held = False
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            held = True
            break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(path) > stale:
                    os.remove(path)
                    continue
            except OSError:
                pass
        except OSError:
            break
        if time.monotonic() >= deadline:
            break
        time.sleep(step)
    try:
        yield held
    finally:
        if held:
            with contextlib.suppress(OSError):
                os.remove(path)


def _read_notices():
    try:
        with open(NOTICES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_notices(data):
    _atomic_write_text(NOTICES_FILE, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def _notify(key, message):
    """A notice that needs a human: stderr, audit.log (once), notices.json (shown once a day)."""
    print(f"N3MC notice: {message}", file=sys.stderr)
    try:
        with _file_lock(NOTICES_FILE + ".lock"):
            data = _read_notices()
            cur = data.get(key)
            if isinstance(cur, dict) and cur.get("message") == message:
                return
            data[key] = {"message": message, "last_shown": None}
            _write_notices(data)
        _audit({"ts": now_iso(), "hook": "notice", "key": key, "message": message})
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: notice could not be recorded ({type(e).__name__}: {e})", file=sys.stderr)


def _clear_notice(key):
    try:
        if not os.path.exists(NOTICES_FILE):
            return
        with _file_lock(NOTICES_FILE + ".lock"):
            data = _read_notices()
            if key in data:
                del data[key]
                _write_notices(data)
    except Exception:  # noqa: BLE001
        pass


def _take_notices():
    """The messages that are due (never shown, or shown 24 hours ago); marks them as shown now."""
    due = []
    try:
        if not os.path.exists(NOTICES_FILE):
            return due
        with _file_lock(NOTICES_FILE + ".lock"):
            data = _read_notices()
            now = time.time()
            changed = False
            for key in sorted(data):
                entry = data[key]
                if not isinstance(entry, dict) or not isinstance(entry.get("message"), str):
                    continue
                last = entry.get("last_shown")
                if isinstance(last, bool) or not isinstance(last, (int, float)):
                    last = None
                if last is None or now - last >= 86400:
                    due.append(entry["message"])
                    entry["last_shown"] = now
                    changed = True
            if changed:
                _write_notices(data)
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: notices could not be read ({type(e).__name__}: {e})", file=sys.stderr)
    return due


# ---------------------------------------------------------------- config.json

_CONFIG_RAW = {"bytes": None}


def _config_value_ok(key, value):
    if key in _UNCHECKED_KEYS or key not in DEFAULT_CONFIG:
        return True
    default = DEFAULT_CONFIG[key]
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, str):
        return isinstance(value, str)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        return False
    if key in _INT_KEYS and not isinstance(value, int):
        return False
    if key == "server_port":
        return 1 <= value <= 65535
    if key == "search_result_limit":
        return 1 <= value <= 1365
    if key in ("pair_top_n", "pair_max_chars", "search_query_max_chars", "version_min_chars"):
        return value >= 1
    if key in ("min_results", "kw_only_min_terms", "top_matches_max", "version_prefix_chars", "top_matches_session_max"):
        return value >= 0
    if key == "context_max_chars":
        return 2000 <= value <= 10000
    if key in ("half_life_days", "reply_sim_span"):
        return value > 0
    if key == "bm25_min_threshold":
        return value >= 0
    if key in _UNIT_KEYS:
        return 0 <= value <= 1
    return True


def _decode_config(raw):
    """config.json as text. Windows editors and PowerShell may write a BOM (UTF-8) or UTF-16: read those too."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def _read_config_file():
    """(object, raw bytes). A file made a moment ago may still be empty (exclusive create, then write)."""
    attempts = 1
    try:
        if time.time() - os.path.getmtime(CONFIG_FILE) <= 2:
            attempts = 20
    except OSError:
        pass
    last = None
    for i in range(attempts):
        try:
            with open(CONFIG_FILE, "rb") as f:
                raw = f.read()
            return json.loads(_decode_config(raw)), raw
        except (OSError, ValueError) as e:  # UnicodeDecodeError is a ValueError
            last = e
            if i + 1 < attempts:
                time.sleep(0.05)
    raise last


def _recover_id(column):
    """The most frequent value of an ID column in the existing DB, or None."""
    if column not in ("owner_id", "local_id") or not os.path.exists(DB_PATH):
        return None
    try:
        c = sqlite3.connect(DB_PATH, timeout=BUSY_TIMEOUT_SECONDS)
        try:
            row = c.execute(
                f"SELECT {column} FROM memories WHERE {column} IS NOT NULL GROUP BY {column} "
                f"ORDER BY COUNT(*) DESC LIMIT 1"
            ).fetchone()
        finally:
            c.close()
        return row[0] if row else None
    except sqlite3.Error:
        return None


def _load_config():
    """The effective settings. Never overwrites a config.json it cannot read."""
    os.makedirs(MEMORY_DIR, exist_ok=True)
    if not os.path.exists(CONFIG_FILE):
        cfg = {"owner_id": str(uuid.uuid4()), "local_id": str(uuid.uuid4()), **DEFAULT_CONFIG}
        data = json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"
        try:
            with open(CONFIG_FILE, "x", encoding="utf-8") as f:
                f.write(data)
            _CONFIG_RAW["bytes"] = data.encode("utf-8")
            return dict(cfg)
        except FileExistsError:
            pass
    try:
        obj, raw = _read_config_file()
        if not isinstance(obj, dict):
            raise ValueError("the top level is not a JSON object")
    except (OSError, ValueError) as e:
        reason = str(e) if str(e) == "the top level is not a JSON object" else f"{type(e).__name__}: {e}"
        _notify("config_unreadable",
                f"{CONFIG_FILE} cannot be read ({reason}). N3MC runs with default settings and did not change "
                f"the file. Fix the file; the notice disappears once it can be read.")
        cfg = {**DEFAULT_CONFIG,
               "owner_id": _recover_id("owner_id") or str(uuid.uuid4()),
               "local_id": _recover_id("local_id") or str(uuid.uuid4())}
        try:
            with open(CONFIG_FILE, "rb") as f:
                _CONFIG_RAW["bytes"] = f.read()
        except OSError:
            _CONFIG_RAW["bytes"] = b""
        return cfg
    _clear_notice("config_unreadable")

    def _needs_fill(o):
        return (any(not isinstance(o.get(k), str) or not o.get(k) for k in ("owner_id", "local_id"))
                or any(k not in o for k in DEFAULT_CONFIG))

    if _needs_fill(obj):
        with _file_lock(os.path.join(MEMORY_DIR, "config.lock"), wait=10.0, stale=10.0, step=0.05):
            try:
                obj2, raw2 = _read_config_file()
                if not isinstance(obj2, dict):
                    obj2, raw2 = obj, raw
            except (OSError, ValueError):
                obj2, raw2 = obj, raw
            changed = False
            for k in ("owner_id", "local_id"):
                if not isinstance(obj2.get(k), str) or not obj2.get(k):
                    obj2[k] = _recover_id(k) or str(uuid.uuid4())
                    changed = True
            for k, v in DEFAULT_CONFIG.items():
                if k not in obj2:
                    obj2[k] = v
                    changed = True
            if changed:
                text = json.dumps(obj2, indent=2, ensure_ascii=False) + "\n"
                _atomic_write_text(CONFIG_FILE, text)
                raw2 = text.encode("utf-8")
            obj, raw = obj2, raw2
    _CONFIG_RAW["bytes"] = raw
    cfg = dict(DEFAULT_CONFIG)
    cfg["owner_id"] = obj["owner_id"]
    cfg["local_id"] = obj["local_id"]
    bad = []
    for k, v in obj.items():
        if k in ("owner_id", "local_id"):
            continue
        if k in DEFAULT_CONFIG and not _config_value_ok(k, v):
            bad.append(k)
        else:
            cfg[k] = v
    if bad:
        _notify("config_type",
                f"{CONFIG_FILE}: these settings have a wrong type or a value out of range and were ignored "
                f"(the defaults are used): {', '.join(sorted(bad))}. Write numbers without quotes.")
    else:
        _clear_notice("config_type")
    return cfg


# ---------------------------------------------------------------- code version, HTTP helpers

def compute_code_version(config_bytes=None):
    """First 16 hex digits of a SHA-256 over every .py of the package and the content of config.json."""
    h = hashlib.sha256()
    pkg = os.path.dirname(os.path.abspath(__file__))
    files = []
    for root, dirs, names in os.walk(pkg):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for n in names:
            if n.endswith(".py"):
                full = os.path.join(root, n)
                files.append((pathlib.Path(os.path.relpath(full, pkg)).as_posix(), full))
    for rel, full in sorted(files):
        h.update(rel.encode("utf-8") + b"\0")
        with open(full, "rb") as f:
            h.update(f.read())
        h.update(b"\0")
    if config_bytes is None:
        try:
            with open(CONFIG_FILE, "rb") as f:
                config_bytes = f.read()
        except OSError:
            config_bytes = b""
    try:
        canonical = json.dumps(json.loads(_decode_config(config_bytes)), sort_keys=True).encode("utf-8")
    except ValueError:
        canonical = config_bytes
    h.update(canonical)
    return h.hexdigest()[:16]


class HttpFailure(Exception):
    """The server answered with an error status."""

    def __init__(self, status, detail=""):
        super().__init__(f"HTTP {status}: {detail}")
        self.status = status
        self.detail = detail


def _request(method, port, path, body=None, timeout=POST_TIMEOUT):
    """One request to 127.0.0.1:<port>. No proxy, no Origin header."""
    url = f"http://127.0.0.1:{port}{path}"
    data = None
    headers = {"Host": f"127.0.0.1:{port}"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as resp:
            payload = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            raw = e.read().decode("utf-8", "replace")
            try:
                detail = json.loads(raw).get("detail", raw)
            except (ValueError, AttributeError):
                detail = raw
        except Exception:  # noqa: BLE001
            pass
        raise HttpFailure(e.code, detail) from None
    return json.loads(payload) if payload else {}


def _post(path, body, port=None, timeout=POST_TIMEOUT):
    return _request("POST", port or _server_port(), path, body, timeout)


def _get(path, port=None, timeout=HEALTH_TIMEOUT):
    return _request("GET", port or _server_port(), path, None, timeout)


_PORT = {"v": None}


def _server_port():
    if _PORT["v"] is None:
        cfg = _load_config()
        _PORT["v"] = cfg["server_port"]
    return _PORT["v"]


def _norm_path(p):
    return os.path.normcase(os.path.abspath(os.path.expanduser(p)))


# ---------------------------------------------------------------- DB: checked connection, quarantine

def _is_corruption_error(e):
    if not isinstance(e, sqlite3.DatabaseError) or isinstance(e, sqlite3.OperationalError):
        return False
    msg = str(e).lower()
    return "file is not a database" in msg or "malformed" in msg


def _sidecars():
    return [DB_PATH + "-wal", DB_PATH + "-shm"]


def _hold_name(sidecar):
    return sidecar + ".n3mc-hold"


def _pending_file():
    return DB_PATH + ".quarantine-pending"


def _make_holds():
    """Before opening the DB: keep the -wal/-shm (a non-database main file makes SQLite delete them)."""
    for sc in _sidecars():
        hold = _hold_name(sc)
        if not os.path.exists(sc) or os.path.exists(hold):
            continue
        try:
            os.link(sc, hold)
            continue
        except FileExistsError:
            continue
        except OSError:
            pass
        tmp = f"{hold}.{uuid.uuid4().hex}.tmp"
        try:
            with open(sc, "rb") as src, open(tmp, "wb") as dst:
                shutil.copyfileobj(src, dst)
            if os.path.exists(hold):
                os.remove(tmp)
            else:
                os.replace(tmp, hold)
        except OSError:
            with contextlib.suppress(OSError):
                os.remove(tmp)


def _drop_holds():
    if os.path.exists(_pending_file()):
        return
    for sc in _sidecars():
        with contextlib.suppress(OSError):
            os.remove(_hold_name(sc))


def _unique_backup_name():
    stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    base = f"{DB_PATH}.corrupt-{stamp}"
    cand, n = base + ".bak", 1
    while os.path.exists(cand):
        n += 1
        cand = f"{base}-{n}.bak"
    return cand


def _move_sidecars_next_to(backup):
    """Move the -wal/-shm (or their holds) next to the backup. Returns an error text or None."""
    for sc in _sidecars():
        suffix = sc[len(DB_PATH):]
        src = sc if os.path.exists(sc) else (_hold_name(sc) if os.path.exists(_hold_name(sc)) else None)
        if src is None:
            continue
        dst = backup + suffix
        try:
            os.replace(src, dst)
        except OSError as e:
            return f"could not move {src} to {dst}: {e}"
    return None


def _quarantine_db():
    backup = _unique_backup_name()
    _atomic_write_text(_pending_file(), json.dumps({"backup": backup}))
    try:
        os.replace(DB_PATH, backup)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(_pending_file())
        raise
    err = _move_sidecars_next_to(backup)
    if err:
        _notify("db_quarantine_incomplete",
                f"The memory DB failed its integrity check and was set aside as {backup}, but its -wal/-shm "
                f"files could not be moved next to it ({err}). A new DB is not opened until they are moved.")
        raise RuntimeError(f"db quarantine incomplete: {err}")
    _finish_quarantine(backup)


def _finish_quarantine(backup):
    for sc in _sidecars():
        with contextlib.suppress(OSError):
            os.remove(_hold_name(sc))
    with contextlib.suppress(OSError):
        os.remove(_pending_file())
    _clear_notice("db_quarantine_incomplete")
    _notify("db_corrupt",
            f"The memory DB failed its integrity check and was set aside as {backup}. A new empty DB is in use. "
            f"To recover records: sqlite3 {backup} .recover | sqlite3 recovered.db")
    print(f"N3MC: the memory DB is damaged and was set aside as {backup}. A new empty DB is in use.", file=sys.stderr)


def _finish_pending_quarantine():
    pend = _pending_file()
    if not os.path.exists(pend):
        return
    try:
        with open(pend, "r", encoding="utf-8") as f:
            backup = json.load(f)["backup"]
    except (OSError, ValueError, KeyError):
        with contextlib.suppress(OSError):
            os.remove(pend)
        return
    if os.path.exists(DB_PATH) and not os.path.exists(backup):
        with contextlib.suppress(OSError):
            os.remove(pend)
        return
    err = _move_sidecars_next_to(backup)
    if err:
        _notify("db_quarantine_incomplete",
                f"The memory DB was set aside as {backup}, but its -wal/-shm files could not be moved next to it "
                f"({err}). A new DB is not opened until they are moved.")
        raise RuntimeError(f"db quarantine incomplete: {err}")
    _finish_quarantine(backup)


def _connect_checked(pragma=None):
    """Open DB_PATH, run PRAGMA <pragma> if given; a damaged DB is set aside and a new empty one is opened."""
    _finish_pending_quarantine()
    for attempt in range(2):
        _make_holds()
        conn = None
        try:
            conn = get_connection(DB_PATH)
            if pragma:
                row = conn.execute(f"PRAGMA {pragma}").fetchone()
                if row is not None and row[0] != "ok":
                    conn.close()
                    conn = None
                    raise sqlite3.DatabaseError("database disk image is malformed")
            _drop_holds()
            return conn
        except sqlite3.DatabaseError as e:
            if conn is not None:
                with contextlib.suppress(Exception):
                    conn.close()
            if attempt == 0 and _is_corruption_error(e):
                _quarantine_db()
                continue
            raise
    raise RuntimeError("could not open the memory DB")  # pragma: no cover


def _open_db():
    """A per-call connection for the commands that read or write the DB directly."""
    conn = _connect_checked()
    return conn


# ---------------------------------------------------------------- time bounds (--since / --until)

def _parse_time_bound(value, is_until=False):
    """A date or an ISO 8601 date-time as a UTC ISO string, in the format the DB stores. ValueError if unreadable."""
    s = (value or "").strip()
    if not s:
        raise ValueError("empty")
    date_only = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", s))
    t = s.replace("Z", "+00:00").replace("z", "+00:00")
    if " " in t and "T" not in t:
        t = t.replace(" ", "T", 1)
    dt = datetime.datetime.fromisoformat(t)
    if date_only and is_until:
        dt = dt.replace(hour=23, minute=59, second=59, microsecond=999999)
    utc = datetime.timezone.utc
    try:
        if dt.tzinfo is None:
            try:
                out = dt.astimezone().astimezone(utc)
            except (OSError, OverflowError, ValueError):
                out = dt.replace(tzinfo=utc)
        else:
            out = dt.astimezone(utc)
    except (OverflowError, ValueError):
        if dt.year <= 1:
            return "0001-01-01T00:00:00+00:00"
        return "9999-12-31T23:59:59.999999+00:00"
    return out.isoformat()


def _resolve_bounds(since, until):
    """(since_iso, until_iso, error text or None)."""
    s_iso = u_iso = None
    if since:
        try:
            s_iso = _parse_time_bound(since, False)
        except ValueError:
            return None, None, f"--since: cannot read {since!r} (use 2026-11-13 or 2026-11-13T09:00)"
    if until:
        try:
            u_iso = _parse_time_bound(until, True)
        except ValueError:
            return None, None, f"--until: cannot read {until!r} (use 2026-11-13 or 2026-11-13T09:00)"
    if s_iso and u_iso and s_iso > u_iso:
        return None, None, "--since is later than --until"
    return s_iso, u_iso, None


# ---------------------------------------------------------------- server: health, start, stop

def _health(port=None, timeout=HEALTH_TIMEOUT):
    try:
        h = _get("/health", port=port, timeout=timeout)
        return h if isinstance(h, dict) else None
    except (HttpFailure, urllib.error.URLError, OSError, ValueError):
        return None


def _health_decision(health):
    """'ok' | 'stale' | 'foreign' | 'legacy' | 'none'"""
    if not health:
        return "none"
    root = health.get("root")
    if root is None:
        return "legacy"
    if _norm_path(root) != _norm_path(HOME_DIR):
        return "foreign"
    if health.get("code_version") != compute_code_version():
        return "stale"
    return "ok"


def _request_shutdown(port=None):
    try:
        _post("/shutdown", {"root": HOME_DIR}, port=port, timeout=HEALTH_TIMEOUT)
        return True
    except (HttpFailure, urllib.error.URLError, OSError, ValueError):
        return False


def _listening_pid(port):
    if psutil is None:
        return None
    try:
        for c in psutil.net_connections(kind="tcp"):
            if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port and c.pid:
                return c.pid
    except Exception:  # noqa: BLE001
        pass
    return None


def _is_own_server_process(pid=None, port=None, health=None):
    """True only when the process is this folder's `--run-server` (command line and N3MC_HOME agree)."""
    if psutil is None:
        return False
    try:
        if pid is None and health:
            pid = health.get("pid")
        if pid is None and port is not None:
            pid = _listening_pid(port)
        if pid is None:
            return False
        proc = psutil.Process(int(pid))
        cmd = proc.cmdline()
        if "n3memorycore.n3memory" not in cmd or "--run-server" not in cmd:
            return False
        home = proc.environ().get("N3MC_HOME")
        if not home:
            home = os.path.join(os.path.expanduser("~"), ".n3mc")
        return _norm_path(home) == _norm_path(HOME_DIR)
    except Exception:  # noqa: BLE001
        return False


def _read_pid_file():
    """(pid or None, state, age seconds). state: 'missing' | 'empty' | 'ok'."""
    try:
        age = max(0.0, time.time() - os.path.getmtime(PID_FILE))
    except OSError:
        return None, "missing", 0.0
    try:
        with open(PID_FILE, "r", encoding="utf-8") as f:
            text = f.read().strip()
        return int(text), "ok", age
    except (OSError, ValueError):
        return None, "empty", age


def _remove_pid_file(only_if_pid=None):
    try:
        if only_if_pid is not None:
            pid, state, _age = _read_pid_file()
            if state == "ok" and pid != only_if_pid:
                return
        os.remove(PID_FILE)
    except OSError:
        pass


def _pid_file_process_starting():
    """Is the process named in the PID file this folder's server, still starting (or running)?"""
    pid, state, age = _read_pid_file()
    if state == "missing":
        return False, None
    if state == "empty":
        return age < WAIT_STARTING_SECONDS, None
    if psutil is None:
        return age < WAIT_STARTING_SECONDS, pid
    try:
        alive = psutil.pid_exists(pid)
    except Exception:  # noqa: BLE001
        alive = False
    if alive and _is_own_server_process(pid=pid):
        return True, pid
    return False, pid


def _server_cwd():
    """The data folder; a source checkout run in place must stay where the package is."""
    try:
        cwd = os.path.normcase(os.path.abspath(os.getcwd()))
        pkg_parent = os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if pkg_parent == cwd:
            return os.getcwd()
    except Exception:  # noqa: BLE001
        pass
    os.makedirs(HOME_DIR, exist_ok=True)
    return HOME_DIR


def _notify_port_conflict(port, root):
    global _FOREIGN_SERVER_ROOT
    _FOREIGN_SERVER_ROOT = root
    _notify("port_conflict",
            f"Port {port} is used by the N3MC server of another folder ({root}). Memories of this folder "
            f"({HOME_DIR}) are saved directly and not searched until the port is free. Give each N3MC folder its "
            f"own server_port in its config.json.")


def _clear_server_notices():
    for k in ("stale_server", "port_conflict", "server_start_failed"):
        _clear_notice(k)


def _wait_for_health(port, seconds=WAIT_STARTING_SECONDS, proc=None):
    """Poll /health for up to `seconds` (a clock, not a count). Returns (health or None, exit code or None)."""
    deadline = time.monotonic() + seconds
    for _ in range(120):
        if proc is not None:
            rc = proc.poll()
            if rc is not None:
                return None, rc
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        h = _health(port, timeout=min(HEALTH_TIMEOUT, remaining))
        if h:
            return h, None
        time.sleep(min(0.5, max(0.0, deadline - time.monotonic())))
    return None, None


def _use_answering_server(h, port):
    """Decide with a /health answer from a server we waited for or started."""
    d = _health_decision(h)
    if d in ("ok", "stale"):
        _clear_server_notices()
        with contextlib.suppress(OSError):
            os.remove(SERVER_START_FAILED)
        return True
    _notify_port_conflict(port, (h or {}).get("root") or "(unknown: the server did not report its folder)")
    return False


def _wait_for_starting(cfg, port):
    h, _rc = _wait_for_health(port, WAIT_STARTING_SECONDS)
    if h:
        return _use_answering_server(h, port)
    return False


def _start_failed_recently():
    try:
        return time.time() - os.path.getmtime(SERVER_START_FAILED) < START_FAILED_RETRY_SECONDS
    except OSError:
        return False


def _start_server(cfg, port):
    """Start `python -m n3memorycore.n3memory --run-server`, detached. True when it answers."""
    if _start_failed_recently():
        return False
    os.makedirs(MEMORY_DIR, exist_ok=True)
    try:
        fd = os.open(PID_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
    except FileExistsError:
        return _wait_for_starting(cfg, port)
    try:
        try:
            if os.path.getsize(SERVER_LOG) > SERVER_LOG_MAX_BYTES:
                open(SERVER_LOG, "wb").close()
        except OSError:
            pass
        log = open(SERVER_LOG, "ab")
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        else:
            kwargs["start_new_session"] = True
        env = dict(os.environ)
        env["N3MC_HOME"] = os.path.abspath(HOME_DIR)
        proc = subprocess.Popen(
            [*python_cmd(), "-m", "n3memorycore.n3memory", "--run-server"],
            stderr=log, stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            cwd=_server_cwd(), env=env, **kwargs,
        )
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: the memory server could not be started ({type(e).__name__}: {e})", file=sys.stderr)
        _remove_pid_file()
        return False
    try:
        with open(PID_FILE, "w", encoding="utf-8") as f:
            f.write(str(proc.pid))
    except OSError:
        pass
    h, rc = _wait_for_health(port, WAIT_STARTING_SECONDS, proc=proc)
    if rc is not None:
        _notify("server_start_failed",
                f"The N3MC memory server could not start (exit code {rc}). See {SERVER_LOG} for the reason.")
        with contextlib.suppress(OSError):
            with open(SERVER_START_FAILED, "w", encoding="utf-8") as f:
                f.write(now_iso())
        _remove_pid_file(only_if_pid=proc.pid)
        return False
    if h:
        return _use_answering_server(h, port)
    return False


def _stop_server_on_other_port(pid, port):
    """The server was started on another port (server_port was edited): shut it down so the new one can start."""
    if psutil is None or pid is None:
        return False
    try:
        ports = set()
        proc = psutil.Process(pid)
        conns = proc.net_connections(kind="tcp") if hasattr(proc, "net_connections") else proc.connections(kind="tcp")
        for c in conns:
            if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port != port:
                ports.add(c.laddr.port)
    except Exception:  # noqa: BLE001
        return False
    stopped = False
    for p in sorted(ports):
        h = _health(p)
        if h and h.get("root") and _norm_path(h["root"]) == _norm_path(HOME_DIR):
            if _request_shutdown(p):
                deadline = time.monotonic() + SHUTDOWN_WAIT_SECONDS
                while time.monotonic() < deadline:
                    try:
                        if not psutil.pid_exists(pid):
                            break
                    except Exception:  # noqa: BLE001
                        break
                    time.sleep(0.3)
                stopped = True
    if stopped:
        _remove_pid_file(only_if_pid=pid)
    return stopped


def _stop_stale_server(health, cfg, port):
    """Stop this folder's old server. Never by the PID file's number alone. True when it is gone."""
    accepted = _request_shutdown(port)
    if not accepted and health and health.get("root") is None:
        # a v1.3.x server has no /shutdown: verify with psutil, then end it
        if _is_own_server_process(health=health, port=port):
            try:
                proc = psutil.Process(int(health.get("pid") or _listening_pid(port)))
                proc.terminate()
                try:
                    proc.wait(5)
                except Exception:  # noqa: BLE001
                    proc.kill()
                accepted = True
            except Exception:  # noqa: BLE001
                accepted = False
    if not accepted:
        return False
    deadline = time.monotonic() + SHUTDOWN_WAIT_SECONDS
    while True:
        if _health(port) is None:
            _remove_pid_file(only_if_pid=(health or {}).get("pid"))
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.3)


def _no_server_path(cfg, port):
    starting, pid = _pid_file_process_starting()
    if starting:
        if pid is not None and _stop_server_on_other_port(pid, port):
            return _start_server(cfg, port)
        return _wait_for_starting(cfg, port)
    _remove_pid_file()
    return _start_server(cfg, port)


def _handle_health(h, cfg, port):
    d = _health_decision(h)
    if d == "ok":
        _clear_server_notices()
        return True
    if d == "stale":
        if _stop_stale_server(h, cfg, port):
            return _start_server(cfg, port)
        h2 = _health(port)
        d2 = _health_decision(h2)
        if d2 == "none":
            return _no_server_path(cfg, port)
        if d2 == "ok":
            return True
        _notify("stale_server",
                "The old N3MC server could not be stopped. Another N3MC folder may be using the same server_port. "
                "Check server_port in each folder's config.json and restart it by hand.")
        return True  # the same DB: keep using it
    if d == "foreign":
        _notify_port_conflict(port, h.get("root"))
        return False
    if d == "legacy":
        if _is_own_server_process(health=h, port=port) and _stop_stale_server(h, cfg, port):
            return _start_server(cfg, port)
        _notify_port_conflict(port, "(unknown: the server did not report its folder)")
        return False
    return _no_server_path(cfg, port)


def ensure_server(cfg=None):
    """True when this folder's server answers (started or replaced if needed)."""
    global _FOREIGN_SERVER_ROOT
    cfg = cfg or _load_config()
    port = cfg["server_port"]
    _PORT["v"] = port
    _FOREIGN_SERVER_ROOT = None
    return _handle_health(_health(port), cfg, port)


def _server_ready(cfg):
    if "ready" not in _SERVER_STATE:
        _SERVER_STATE["ready"] = bool(ensure_server(cfg))
    return _SERVER_STATE["ready"]


def _unavailable_reason(cfg):
    if _FOREIGN_SERVER_ROOT is not None:
        return f"another N3MC folder's server is using port {cfg['server_port']}"
    if _start_failed_recently():
        return f"the memory server could not start; see {SERVER_LOG}"
    return "the memory server is still starting"


# ---------------------------------------------------------------- connecting to another N3MC server on this PC

def _connection_mode(cfg):
    """('standalone', None) or ('connected', (port, root)). A half-set or invalid pair stays standalone."""
    p, r = cfg.get("connect_server_port"), cfg.get("connect_server_root")
    if p is None and r is None:
        _clear_notice("connection_incomplete")
        return "standalone", None
    valid_p = isinstance(p, int) and not isinstance(p, bool) and 1 <= p <= 65535
    valid_r = isinstance(r, str) and os.path.isabs(r)
    if valid_p and valid_r and _norm_path(r) != _norm_path(HOME_DIR):
        _clear_notice("connection_incomplete")
        return "connected", (p, r)
    _notify("connection_incomplete",
            "connect_server_port and connect_server_root must both be set to valid values to share another N3MC "
            "server's memory. This folder keeps its own memory until then.")
    return "standalone", None


def _target(cfg):
    """Where this command's searches and saves go (memoised for the process)."""
    if "target" in _SERVER_STATE:
        return _SERVER_STATE["target"]
    mode, info = _connection_mode(cfg)
    if mode == "standalone":
        t = {"mode": "standalone"}
    else:
        port, root = info
        h = _health(port)
        ok = bool(h and h.get("root") and _norm_path(h["root"]) == _norm_path(root))
        t = {"mode": "connected", "port": port, "root": root, "ok": ok}
        if ok:
            _clear_notice("shared_server_unavailable")
        else:
            _notify("shared_server_unavailable",
                    f"The N3MC server set in connect_server_port/connect_server_root ({root}, port {port}) is not "
                    f"answering or belongs to another folder. This turn was neither searched nor saved; it is kept "
                    f"only in audit.log.")
            print(f"N3MC: the connected N3MC server ({root}, port {port}) is not available", file=sys.stderr)
    _SERVER_STATE["target"] = t
    return t


_CONNECTED_REFUSAL = ("This command works on this folder's own memory; it is not available while "
                      "connect_server_port and connect_server_root are set.")


def _project_name(folder):
    """The Git top-level folder's name for the project folder, or the folder's own name."""
    if not folder:
        return None
    folder = os.path.abspath(folder)
    try:
        out = subprocess.run(["git", "-C", folder, "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True, timeout=2)
        top = out.stdout.strip()
        if out.returncode == 0 and top:
            return os.path.basename(os.path.normpath(top)) or None
    except Exception:  # noqa: BLE001
        pass
    return os.path.basename(os.path.normpath(folder)) or None


# ---------------------------------------------------------------- saving

def _fatal_save_warning():
    print("⚠️ 物理保存に失敗。現在の記憶は失われる可能性があります。", file=sys.stderr)


def _buffer_direct(content, agent_name=None, turn_id=None, session_id=None, cfg=None, local_id=None):
    """Write straight to SQLite without an embedding (the next --repair adds it). Returns 'ok'/'skipped'/'failed'."""
    cfg = cfg or _load_config()
    content = purify_text(content)
    if not content or not content.strip():
        return "skipped"
    try:
        pragma = None if _QUICK_CHECK_DONE["v"] else "quick_check"
        conn = _connect_checked(pragma)
        _QUICK_CHECK_DONE["v"] = True
        try:
            init_db(conn)
            if check_exact_duplicate(conn, content, turn_id=turn_id):
                _clear_notice("save_failed")
                return "skipped"
            before = count_memories(conn)
            rowid = insert_memory_once(
                conn, new_id(), content, now_iso(), cfg["owner_id"], None, local_id or cfg["local_id"],
                agent_name, session_id or PROCESS_SESSION_ID, turn_id=turn_id,
            )
            if rowid is not None and count_memories(conn) <= before:
                raise RuntimeError("record count did not change after INSERT")
        finally:
            conn.close()
    except Exception as e:  # noqa: BLE001
        _fatal_save_warning()
        print(f"N3MC: direct save failed ({type(e).__name__}: {e})", file=sys.stderr)
        _notify("save_failed",
                f"A record could not be saved ({type(e).__name__}: {e}). Current memories may be lost; if it "
                f"happens again, check that no other program holds the memory database.")
        return "failed"
    _clear_notice("save_failed")
    return "skipped" if rowid is None else "ok"


def _save_record(content, agent_name=None, turn_id=None, session_id=None, cfg=None):
    """Save one record through the server; fall back to a direct write. Returns the status."""
    cfg = cfg or _load_config()
    body = {"content": content, "agent_name": agent_name, "turn_id": turn_id,
            "session_id": session_id or PROCESS_SESSION_ID, "local_id": cfg["local_id"]}
    tgt = _target(cfg)
    if tgt["mode"] == "connected":
        if not tgt["ok"]:
            return "unavailable"
        if _PROJECT["name"]:
            body["project"] = _PROJECT["name"]
        try:
            r = _post("/buffer", body, port=tgt["port"])
            if isinstance(r, dict) and r.get("status") in ("ok", "skipped"):
                return r["status"]
            return "failed"
        except (HttpFailure, urllib.error.URLError, OSError, ValueError) as e:
            print(f"N3MC: saving to the connected server failed ({type(e).__name__}: {e})", file=sys.stderr)
            return "failed"
    if _server_ready(cfg):
        try:
            r = _post("/buffer", body, port=cfg["server_port"])
            if isinstance(r, dict) and r.get("status") in ("ok", "skipped"):
                _clear_notice("save_failed")
                return r["status"]
        except (HttpFailure, urllib.error.URLError, OSError, ValueError) as e:
            print(f"N3MC: the memory server did not accept the record ({type(e).__name__}: {e}); saving directly",
                  file=sys.stderr)
    return _buffer_direct(content, agent_name, turn_id, session_id, cfg)


# ---------------------------------------------------------------- repair (one-off migrations + missing indexes)

class RepairStopped(Exception):
    def __init__(self, count, error):
        super().__init__(f"repair stopped after {count} record(s): {error}")
        self.count = count


def _fts_replace(conn, table, rowid, text):
    conn.execute(f"DELETE FROM {table} WHERE rowid = ?", (rowid,))
    conn.execute(f"INSERT INTO {table}(rowid, content) VALUES (?, ?)", (rowid, text))


def _check_embed_meta(conn, cfg):
    """Record which model made the stored vectors; announce (or clear) a mismatch with config.json."""
    configured = cfg["embed_model"]
    if get_meta(conn, "embed_model") is None:
        has_vectors = conn.execute("SELECT 1 FROM memories_vec LIMIT 1").fetchone() is not None
        model = configured
        if has_vectors:
            try:
                with open(os.path.join(MEMORY_DIR, "vec_model.txt"), "r", encoding="utf-8") as f:
                    text = f.read().strip()
                if text:
                    model = text
            except OSError:
                pass
        set_meta(conn, "embed_model", model, commit=False)
        set_meta(conn, "embed_dim", vec_table_dim(conn) or "", commit=False)
        set_meta(conn, "embed_model_at", now_iso(), commit=False)
        conn.commit()
    recorded = get_meta(conn, "embed_model")
    if recorded != configured:
        n = count_memories(conn)
        _notify("embed_model_mismatch",
                f"The stored vectors were made with {recorded}, but config.json sets embed_model to {configured}. "
                f"Search quality is degraded until they are re-made: run n3mc --reembed (it re-embeds all {n} "
                f"records with {configured}), or set embed_model back to {recorded}.")
    else:
        _clear_notice("embed_model_mismatch")


def _repair(conn, cfg, max_records=None):
    """Returns the number of records actually changed. max_records is one shared budget of rows read."""
    budget = float("inf") if max_records is None else max(0, int(max_records))
    changed = 0
    _check_embed_meta(conn, cfg)

    # 1. FTS punctuation cleaning (once)
    if get_meta(conn, "fts_punct_cleaned") is None and budget > 0:
        cursor = int(get_meta(conn, "fts_punct_cursor") or 0)
        while budget > 0:
            n = int(min(200, budget))
            rows = conn.execute(
                "SELECT f.rowid AS rowid, f.content AS fts_content, m.content AS content "
                "FROM memories_fts f JOIN memories m ON m.rowid = f.rowid WHERE f.rowid > ? "
                "ORDER BY f.rowid LIMIT ?", (cursor, n)).fetchall()
            for r in rows:
                if _FTS_PUNCT_RE.search(r["fts_content"] or ""):
                    _fts_replace(conn, "memories_fts", r["rowid"], fts_row_text(r["content"]))
                    changed += 1
            if rows:
                cursor = rows[-1]["rowid"]
                set_meta(conn, "fts_punct_cursor", cursor, commit=False)
            budget -= len(rows)
            if len(rows) < n:
                set_meta(conn, "fts_punct_cleaned", 1, commit=False)
                delete_meta(conn, "fts_punct_cursor", commit=False)
                conn.commit()
                break
            conn.commit()
        conn.commit()

    # 2. rebuild the FTS texts when the rule changed (once per rule version)
    if get_meta(conn, "fts_text_rules") != FTS_TEXT_RULES and budget > 0:
        cursor = int(get_meta(conn, "fts_text_cursor") or 0)
        while budget > 0:
            n = int(min(200, budget))
            rows = conn.execute("SELECT rowid, content FROM memories WHERE rowid > ? ORDER BY rowid LIMIT ?",
                                (cursor, n)).fetchall()
            for r in rows:
                rowid = r["rowid"]
                did = False
                for table, new in (("memories_fts", fts_row_text(r["content"])),
                                   ("memories_fts_bi", fts_bigram_row_text(r["content"]))):
                    old = conn.execute(f"SELECT content FROM {table} WHERE rowid = ?", (rowid,)).fetchone()
                    if old is None or old["content"] != new:
                        _fts_replace(conn, table, rowid, new)
                        did = True
                changed += 1 if did else 0
            if rows:
                cursor = rows[-1]["rowid"]
                set_meta(conn, "fts_text_cursor", cursor, commit=False)
            budget -= len(rows)
            if len(rows) < n:
                set_meta(conn, "fts_text_rules", FTS_TEXT_RULES, commit=False)
                delete_meta(conn, "fts_text_cursor", commit=False)
                conn.commit()
                break
            conn.commit()
        conn.commit()

    # 3. bigram index for records saved before the table existed (once)
    if get_meta(conn, "fts_bigram") is None and budget > 0:
        while budget > 0:
            n = int(min(200, budget))
            rows = conn.execute(
                "SELECT m.rowid AS rowid, m.content AS content FROM memories m "
                "WHERE m.rowid NOT IN (SELECT rowid FROM memories_fts_bi) ORDER BY m.rowid LIMIT ?", (n,)).fetchall()
            for r in rows:
                _fts_replace(conn, "memories_fts_bi", r["rowid"], fts_bigram_row_text(r["content"]))
                changed += 1
            budget -= len(rows)
            conn.commit()
            if len(rows) < n:
                set_meta(conn, "fts_bigram", 1)
                break

    # 4. missing vectors / FTS rows
    while budget > 0:
        n = int(min(200, budget))
        if conn.in_transaction:
            conn.commit()
        rows = find_unindexed_memories(conn, n)
        if not rows:
            break
        need = [r for r in rows if not r["has_vec"]]
        vecs = {}
        if need:
            try:
                embs = embed_passages([r["content"] for r in need])
                vecs = {r["rowid"]: e for r, e in zip(need, embs)}
            except Exception as e:  # noqa: BLE001
                print(f"N3MC: embeddings are not available now ({type(e).__name__}: {e})", file=sys.stderr)
        fixed = 0
        try:
            conn.execute("BEGIN IMMEDIATE")
            for r in rows:
                rowid = r["rowid"]
                cur = conn.execute("SELECT id, content FROM memories WHERE rowid = ?", (rowid,)).fetchone()
                if cur is None or cur["id"] != r["id"] or cur["content"] != r["content"]:
                    continue
                did = False
                if rowid in vecs and conn.execute("SELECT 1 FROM memories_vec WHERE rowid = ?", (rowid,)).fetchone() is None:
                    conn.execute("INSERT INTO memories_vec(rowid, embedding) VALUES (?, ?)",
                                 (rowid, serialize_vector(vecs[rowid])))
                    did = True
                if conn.execute("SELECT 1 FROM memories_fts WHERE rowid = ?", (rowid,)).fetchone() is None:
                    conn.execute("INSERT INTO memories_fts(rowid, content) VALUES (?, ?)", (rowid, fts_row_text(cur["content"])))
                    did = True
                if conn.execute("SELECT 1 FROM memories_fts_bi WHERE rowid = ?", (rowid,)).fetchone() is None:
                    conn.execute("INSERT INTO memories_fts_bi(rowid, content) VALUES (?, ?)",
                                 (rowid, fts_bigram_row_text(cur["content"])))
                    did = True
                fixed += 1 if did else 0
            conn.commit()
        except Exception as e:  # noqa: BLE001
            conn.rollback()
            raise RepairStopped(changed, e) from e
        changed += fixed
        budget -= len(rows)
        if fixed == 0:
            break
    return changed


# ---------------------------------------------------------------- the resident server

SERVER_SESSION_ID = str(uuid.uuid4())
_PUBLIC_FIELDS = ("id", "content", "score", "timestamp", "turn_id", "weak", "agent_name", "session_id",
                  "filter_score", "cos_sim", "keyword_relevance")


def _public_result(data):
    rows = [{k: r.get(k) for k in _PUBLIC_FIELDS} for r in data.get("results", [])]
    return {"results": rows, "pairs": data.get("pairs", {}), "pairs_omitted": data.get("pairs_omitted", {})}


def _schedule_exit():
    """End the server a moment after /shutdown has answered."""
    def _bye():
        try:
            pid, state, _age = _read_pid_file()
            if state == "ok" and pid == os.getpid():
                os.remove(PID_FILE)
        except OSError:
            pass
        os._exit(0)

    t = threading.Timer(0.3, _bye)
    t.daemon = True
    t.start()


def create_app(cfg=None):
    from contextlib import asynccontextmanager
    from typing import Optional

    from fastapi import FastAPI
    from fastapi.responses import JSONResponse
    from pydantic import BaseModel

    cfg = cfg or _load_config()
    set_embed_model(cfg.get("embed_model"))
    state = {"db_ready": False}

    class BufferBody(BaseModel):
        content: str = ""
        agent_name: Optional[str] = None
        local_id: Optional[str] = None
        session_id: Optional[str] = None
        turn_id: Optional[str] = None

    class SearchBody(BaseModel):
        query: str = ""
        session_id: Optional[str] = None
        since: Optional[str] = None
        until: Optional[str] = None

    class RepairBody(BaseModel):
        max_records: Optional[int] = None

    class ShutdownBody(BaseModel):
        root: str = ""

    def ready_db():
        conn = _connect_checked()
        if not state["db_ready"]:
            init_db(conn)
            state["db_ready"] = True
        return conn

    @asynccontextmanager
    async def lifespan(app):
        try:
            conn = _connect_checked("integrity_check")
            init_db(conn)
            conn.close()
            state["db_ready"] = True
        except Exception as e:  # noqa: BLE001
            print(f"N3MC: the memory DB could not be checked at startup ({type(e).__name__}: {e})", file=sys.stderr)
        yield

    app = FastAPI(lifespan=lifespan)
    app.state.cfg = cfg
    app.state.port = cfg["server_port"]
    app.state.code_version = compute_code_version(_CONFIG_RAW["bytes"])

    @app.middleware("http")
    async def guard(request, call_next):
        host = request.headers.get("host", "")
        port = app.state.port
        if "origin" in request.headers or host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return JSONResponse({"detail": "forbidden"}, status_code=403)
        return await call_next(request)

    @app.get("/health")
    def health():
        return {"status": "ok", "root": HOME_DIR, "code_version": app.state.code_version, "pid": os.getpid()}

    @app.post("/buffer")
    def buffer(body: BufferBody):
        content = purify_text(body.content or "")
        if not content.strip():
            return {"status": "skipped", "count": 0, "reason": "empty"}
        conn = None
        try:
            conn = ready_db()
            if check_exact_duplicate(conn, content, turn_id=body.turn_id):
                return {"status": "skipped", "count": 0, "reason": "exact_duplicate"}
            emb = None
            try:
                emb = embed_passage(content)
            except Exception as e:  # noqa: BLE001
                print(f"N3MC: embedding failed, saving without a vector ({type(e).__name__}: {e})", file=sys.stderr)
            before = count_memories(conn)
            rowid = insert_memory_once(
                conn, new_id(), content, now_iso(), cfg["owner_id"], emb, body.local_id or cfg["local_id"],
                body.agent_name, body.session_id or SERVER_SESSION_ID, turn_id=body.turn_id)
            if rowid is None:
                return {"status": "skipped", "count": 0, "reason": "exact_duplicate"}
            if count_memories(conn) <= before:
                return {"status": "error", "message": "record count did not change after INSERT"}
            return {"status": "ok", "count": 1}
        except Exception as e:  # noqa: BLE001
            _fatal_save_warning()
            return JSONResponse({"status": "error", "message": f"{type(e).__name__}: {e}"}, status_code=500)
        finally:
            if conn is not None:
                conn.close()

    @app.post("/search")
    def search(body: SearchBody):
        since, until, err = _resolve_bounds(body.since, body.until)
        if err:
            return JSONResponse({"detail": err}, status_code=400)
        conn = None
        try:
            conn = ready_db()
            data = hybrid_search(conn, body.query, cfg, session_id=body.session_id, since=since, until=until)
            return _public_result(data)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"status": "error", "message": f"{type(e).__name__}: {e}"}, status_code=500)
        finally:
            if conn is not None:
                conn.close()

    @app.post("/repair")
    def repair(body: Optional[RepairBody] = None):
        conn = None
        try:
            conn = ready_db()
            count = _repair(conn, cfg, body.max_records if body else None)
            return {"status": "ok", "count": count}
        except RepairStopped as e:
            return JSONResponse({"detail": str(e)}, status_code=500)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"detail": f"repair stopped after 0 record(s): {type(e).__name__}: {e}"}, status_code=500)
        finally:
            if conn is not None:
                conn.close()

    @app.get("/list")
    def list_records():
        conn = None
        try:
            conn = ready_db()
            recs = [{"id": r["id"], "content": r["content"], "timestamp": r["timestamp"], "agent_name": r["agent_name"]}
                    for r in get_all_memories(conn)]
            return {"records": recs, "total": len(recs)}
        finally:
            if conn is not None:
                conn.close()

    @app.post("/shutdown")
    def shutdown(body: ShutdownBody):
        if not body.root or _norm_path(body.root) != _norm_path(HOME_DIR):
            return JSONResponse({"detail": "root mismatch"}, status_code=403)
        _schedule_exit()
        return {"status": "ok"}

    @app.delete("/delete/{memory_id}")
    def delete_pro(memory_id: str):
        return JSONResponse({"detail": "Pro feature"}, status_code=403)

    @app.post("/gc")
    def gc_pro():
        return JSONResponse({"detail": "Pro feature"}, status_code=403)

    @app.post("/import")
    def import_pro():
        return JSONResponse({"detail": "Pro feature"}, status_code=403)

    return app


def run_server():
    cfg = _load_config()
    host = cfg["bind_host"]
    if host != "127.0.0.1":
        print(f"N3MC WARNING: bind_host is {host}. The server has no authentication; keep 127.0.0.1.", file=sys.stderr)
    os.makedirs(MEMORY_DIR, exist_ok=True)
    with open(PID_FILE, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    set_embed_model(cfg["embed_model"])
    try:
        embed_passage("warm-up")
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: the embedding model could not be loaded ({type(e).__name__}: {e})", file=sys.stderr)
    try:
        import uvicorn

        uvicorn.run(create_app(cfg), host=host, port=cfg["server_port"], log_level="error")
    finally:
        _remove_pid_file(only_if_pid=os.getpid())


# ---------------------------------------------------------------- --reembed

def cmd_reembed():
    cfg = _load_config()
    if _connection_mode(cfg)[0] == "connected":
        print(_CONNECTED_REFUSAL, file=sys.stderr)
        return 1
    port = cfg["server_port"]
    h = _health(port)
    if h and h.get("root") and _norm_path(h["root"]) == _norm_path(HOME_DIR):
        _request_shutdown(port)
        deadline = time.monotonic() + SHUTDOWN_WAIT_SECONDS
        while time.monotonic() < deadline and _health(port) is not None:
            time.sleep(0.3)
        if _health(port) is not None:
            print("N3MC: --reembed: the memory server of this folder could not be stopped, so nothing was "
                  "changed. Stop it (end the process whose command line has n3memorycore.n3memory --run-server) "
                  "and run --reembed again.", file=sys.stderr)
            return 1
    model = cfg["embed_model"]
    set_embed_model(model)
    try:
        probe = embed_passage("probe")
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: --reembed: the model {model} could not be loaded ({type(e).__name__}: {e})", file=sys.stderr)
        return 1
    conn = _connect_checked()
    try:
        init_db(conn)
        dim = vec_table_dim(conn)
        if dim is not None and len(probe) != dim:
            print(f'N3MC: --reembed: {model} makes {len(probe)}-dimensional vectors but memories_vec has {dim}; '
                  f'a different dimension needs the manual procedure in §3 "Embeddings".', file=sys.stderr)
            return 1
        if get_meta(conn, "reembed_model") == model:
            cursor = int(get_meta(conn, "reembed_cursor") or 0)
        else:
            cursor = 0
            set_meta(conn, "reembed_model", model, commit=False)
            set_meta(conn, "reembed_cursor", 0)
        total = count_memories(conn)
        while True:
            rows = conn.execute("SELECT rowid, content FROM memories WHERE rowid > ? ORDER BY rowid LIMIT 200",
                                (cursor,)).fetchall()
            if not rows:
                break
            embs = embed_passages([r["content"] for r in rows])
            if conn.in_transaction:
                conn.commit()
            conn.execute("BEGIN IMMEDIATE")
            try:
                for r, e in zip(rows, embs):
                    conn.execute("DELETE FROM memories_vec WHERE rowid = ?", (r["rowid"],))
                    conn.execute("INSERT INTO memories_vec(rowid, embedding) VALUES (?, ?)", (r["rowid"], serialize_vector(e)))
                cursor = rows[-1]["rowid"]
                set_meta(conn, "reembed_cursor", cursor, commit=False)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            done = conn.execute("SELECT COUNT(*) AS c FROM memories WHERE rowid <= ?", (cursor,)).fetchone()["c"]
            print(f"Re-embedded {done} / {total}", file=sys.stderr)
        set_meta(conn, "embed_model", model, commit=False)
        set_meta(conn, "embed_dim", len(probe), commit=False)
        set_meta(conn, "embed_model_at", now_iso(), commit=False)
        delete_meta(conn, "reembed_model", commit=False)
        delete_meta(conn, "reembed_cursor", commit=False)
        conn.commit()
    finally:
        conn.close()
    _clear_notice("embed_model_mismatch")
    print(f"Re-embedded {total} record(s) with {model}.")
    return 0


# ---------------------------------------------------------------- searching / saving whole messages

def _search_text(query, session_id, since, until, cfg, dedupe=False, extra_notices=None, max_chars=None):
    """The `# Recalled Memory Context` text for a query (a placeholder when the search cannot run)."""
    def placeholder(text):
        return render_placeholder(text, (extra_notices or []) + _take_notices())

    q = (query or "").strip()
    if not q:
        return placeholder(NO_RESULTS)
    q = q[: int(cfg["search_query_max_chars"])]
    body = {"query": q}
    if session_id:
        body["session_id"] = session_id
    if since:
        body["since"] = since
    if until:
        body["until"] = until
    tgt = _target(cfg)
    try:
        if tgt["mode"] == "connected":
            if not tgt["ok"]:
                return placeholder("_(memory search unavailable: the connected N3MC server is not available)_")
            data = _post("/search", body, port=tgt["port"])
        else:
            if not _server_ready(cfg):
                return placeholder(f"_(memory search unavailable: {_unavailable_reason(cfg)})_")
            data = _post("/search", body, port=cfg["server_port"])
    except (HttpFailure, urllib.error.URLError, OSError, ValueError) as e:
        return placeholder(f"_(memory search unavailable: {type(e).__name__}: {e})_")
    return render_memory_context(q, data, (extra_notices or []) + _take_notices(), dedupe_pairs=dedupe,
                                 max_chars=max_chars)


def _elapsed_seconds():
    """Seconds since this process started (the hook's own clock)."""
    return time.monotonic() - _PROCESS_START


def _save_chunks(role, text, turn_id, session_id, cfg):
    """Purify the whole message, split it, and save every chunk as [role] / [role i/N] (hooks only).

    Once HOOK_SAVE_BUDGET_SECONDS have passed since the process started, the remaining chunks are written
    straight to SQLite without an embedding, so that a very long message does not run into the hook's
    time limit; the per-turn repair adds their vectors later. In connected mode this folder's DB is not
    used, so the chunks keep going to the connected server."""
    body = purify_text(text or "")
    chunks = chunk_text(body)
    if not chunks:
        return []
    connected = _connection_mode(cfg)[0] == "connected"
    statuses, direct = [], 0
    for rec in add_chunk_prefixes(chunks, role):
        if not connected and _elapsed_seconds() > HOOK_SAVE_BUDGET_SECONDS:
            statuses.append(_buffer_direct(rec, AGENT_NAME, turn_id, session_id, cfg))
            direct += 1
        else:
            statuses.append(_save_record(rec, AGENT_NAME, turn_id, session_id, cfg))
    if direct:
        print(f"N3MC: {direct} of {len(statuses)} chunk(s) were written without an embedding to stay within the "
              f"hook's time limit; the next turns add their vectors.", file=sys.stderr)
    return statuses


def _session_arg(session_id):
    return session_id or None


# ---------------------------------------------------------------- previous reply from the transcript

def _user_row_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [p.get("text") for p in content
                 if isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str)]
        return "\n".join(parts) if parts else None
    return None


def _real_prompt_text(text):
    """The user's own sentence of a user row, or None when the row is not a real prompt."""
    if text is None:
        return None
    s = text.lstrip()
    if s.startswith("[Request interrupted by user") or s.startswith("<command-") or s.startswith("<local-command-"):
        return None
    if s.startswith("<system-reminder>"):
        rest = exclusion.strip_leading_reminders(text)
        if rest == text or not rest.strip():
            return None
        s2 = rest.lstrip()
        if s2.startswith(_SYSTEM_PROMPT_PREFIXES):
            return None
        return rest
    if s.startswith(_SYSTEM_PROMPT_PREFIXES):
        return None
    return text


def _read_prev_reply(transcript_path, current_text):
    """The last text block of the last reply before the current prompt (None when there is none)."""
    def note(reason):
        _audit({"ts": now_iso(), "hook": "UserPromptSubmit", "stage": "transcript_unreadable", "reason": reason})
        return None

    if not transcript_path:
        return note("no transcript_path")
    try:
        size = os.path.getsize(transcript_path)
        with open(transcript_path, "rb") as f:
            start = max(0, size - 5 * 1024 * 1024)
            f.seek(start)
            data = f.read()
        lines = data.split(b"\n")
        if start > 0 and lines:
            lines = lines[1:]
    except OSError as e:
        return note(f"{type(e).__name__}")
    first = True
    for raw in reversed(lines):
        raw = raw[:-1] if raw.endswith(b"\r") else raw
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw.decode("utf-8"))
        except ValueError:
            continue
        if not isinstance(obj, dict) or obj.get("isSidechain") is True:
            continue
        kind = obj.get("type")
        if kind not in ("user", "assistant"):
            continue
        if obj.get("isMeta") is True:
            continue
        msg = obj.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        is_first, first = first, False
        if kind == "user":
            real = _real_prompt_text(_user_row_text(content))
            if real is None:
                continue
            if is_first and real.strip() == (current_text or "").strip():
                continue
            return None
        if isinstance(content, str):
            if content.strip():
                return content
            continue
        if isinstance(content, list):
            texts = [p.get("text") for p in content
                     if isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str)
                     and p.get("text").strip()]
            if texts:
                return texts[-1]
    return None


def _reply_already_saved(reply, session_id, tgt):
    """True when this folder's DB already holds the first record the reply would produce, in the same session.

    Used only when the session has no turn_id file: the Stop hook may have saved the reply under its own
    turn_id. When the DB cannot be read (or in connected mode) the answer is False: a duplicate is better
    than a loss."""
    if not session_id or tgt.get("mode") != "standalone" or not os.path.exists(DB_PATH):
        return False
    chunks = chunk_text(purify_text(reply or ""))
    if not chunks:
        return False
    first = purify_text(add_chunk_prefixes(chunks, "claude")[0])
    try:
        conn = sqlite3.connect(DB_PATH, timeout=5)
        try:
            row = conn.execute("SELECT 1 FROM memories WHERE session_id = ? AND content = ? LIMIT 1",
                               (session_id, first)).fetchone()
        finally:
            conn.close()
    except sqlite3.Error:
        return False
    return row is not None


# ---------------------------------------------------------------- hook commands

def _project_folder(event):
    folder = (event or {}).get("cwd") if isinstance(event, dict) else None
    return folder or os.environ.get("CLAUDE_PROJECT_DIR") or None


def _is_system_input(raw_text):
    """True for input the user did not type (and for a reminder block with nothing after it)."""
    user_text = exclusion.strip_leading_reminders(raw_text)
    if raw_text.lstrip().startswith("<system-reminder>"):
        if user_text == raw_text or not user_text.strip():
            return True
    return user_text.lstrip().startswith(_SYSTEM_PROMPT_PREFIXES)


def cmd_hook_submit():
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except ValueError:
        event = {"prompt": raw}
    if not isinstance(event, dict):
        event = {"prompt": str(event)}
    event = sanitize_surrogates(event)
    cfg = _load_config()
    session_id = event.get("session_id") or ""
    sid = _session_arg(session_id)

    user_text = exclusion.user_prompt_text(event)
    if (exclusion.is_save_refusal(user_text) or exclusion.has_credential(user_text)
            or exclusion.event_has_credential(event)):
        info = exclusion.record_exclusion(MEMORY_DIR, session_id)
        notices = [exclusion.EXCLUDED_NOTICE]
        if not (info["turn_id_written"] and info["marker_written"]):
            _audit({"ts": now_iso(), "hook": "UserPromptSubmit", "stage": "exclusion_write_failed",
                    "turn_id_written": info["turn_id_written"], "marker_written": info["marker_written"],
                    "previous_turn_marked": info["previous_turn_marked"]})
        if not (info["turn_id_written"] or info["marker_written"]):
            notices.append(exclusion.EXCLUSION_UNRECORDED_NOTICE)
        sys.stdout.write(render_placeholder(NO_RESULTS, notices))
        return 0

    raw_prompt = exclusion.extract_text(event.get("prompt") if event.get("prompt") is not None else event.get("message"))
    if _is_system_input(raw_prompt):
        _audit({"ts": now_iso(), "hook": "UserPromptSubmit", "stage": "skipped", "reason": "system_prompt"})
        sys.stdout.write("# Recalled Memory Context\n\n" + NO_RESULTS + "\n")
        return 0

    _PROJECT["name"] = None
    tgt = _target(cfg)
    if tgt["mode"] == "connected":
        _PROJECT["name"] = _project_name(_project_folder(event))

    # Step 1: repair (one batch per turn), this folder's own server only
    if tgt["mode"] == "standalone" and _server_ready(cfg):
        try:
            r = _post("/repair", {"max_records": 200}, port=cfg["server_port"])
            if isinstance(r, dict) and r.get("count"):
                print(f"N3MC: Repaired {r['count']} record(s)", file=sys.stderr)
        except (HttpFailure, urllib.error.URLError, OSError, ValueError) as e:
            print(f"N3MC: repair failed ({type(e).__name__}: {e})", file=sys.stderr)

    # Step 2: the previous reply (Stop may not have saved it)
    extra_notices = []
    try:
        prev_turn = exclusion.read_turn_id(MEMORY_DIR, session_id)
        prev_text = None
        if event.get("last_assistant_message") is not None:
            prev_text = exclusion.extract_text(event.get("last_assistant_message"))
        else:
            prev_text = _read_prev_reply(event.get("transcript_path"), user_text)
        if prev_text and prev_text.strip():
            # the same rule as Stop and the entry point (the empty turn_id's marker counts too)
            if exclusion.reply_excluded(MEMORY_DIR, session_id, prev_text):
                extra_notices.append(exclusion.PREV_REPLY_NOTICE)
            elif prev_turn or not _reply_already_saved(prev_text, sid, tgt):
                _save_chunks("claude", prev_text, prev_turn or str(uuid.uuid4()), sid, cfg)
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: saving the previous reply failed ({type(e).__name__}: {e})", file=sys.stderr)

    # Step 3: search (an error here must not stop Step 4)
    try:
        out = _search_text(user_text, sid, None, None, cfg, dedupe=bool(cfg["pair_dedupe_enabled"]),
                           extra_notices=extra_notices, max_chars=cfg["context_max_chars"])
    except Exception as e:  # noqa: BLE001
        out = render_placeholder(f"_(memory search unavailable: {type(e).__name__})_")
    sys.stdout.write(sanitize_surrogates(out))
    sys.stdout.flush()

    # Step 4: the user's message, under a new turn_id (also for an image-only prompt)
    turn_id = str(uuid.uuid4())
    try:
        exclusion.write_turn_id(MEMORY_DIR, session_id, turn_id)
    except OSError as e:
        print(f"N3MC: turn_id could not be written ({type(e).__name__}: {e})", file=sys.stderr)
    if user_text.strip():
        try:
            _save_chunks("user", user_text, turn_id, sid, cfg)
        except Exception as e:  # noqa: BLE001
            print(f"N3MC: saving the message failed ({type(e).__name__}: {e})", file=sys.stderr)
            return 1
    return 0


def cmd_save_claude_turn():
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except ValueError:
        return 0
    if not isinstance(event, dict):
        return 0
    event = sanitize_surrogates(event)
    session_id = event.get("session_id") or ""
    turn_id = exclusion.read_turn_id(MEMORY_DIR, session_id)  # before anything slow: a new prompt rewrites it
    reply = exclusion.extract_text(event.get("last_assistant_message"))
    if exclusion.is_turn_excluded(MEMORY_DIR, session_id, turn_id) or exclusion.text_excluded(reply):
        return 0
    if not reply or not reply.strip():
        return 0
    cfg = _load_config()
    _PROJECT["name"] = None
    if _target(cfg)["mode"] == "connected":
        _PROJECT["name"] = _project_name(_project_folder(event))
    _save_chunks("claude", reply, turn_id or str(uuid.uuid4()), _session_arg(session_id), cfg)
    return 0


# ---------------------------------------------------------------- --stop: rules file, memory_context.md clean-up

_BEHAVIOR_MD_MARK = "<!-- n3mc-behavior v5 -->"
_KNOWN_BEHAVIOR_MD_HASHES = {"ade0a59b94f59f9a", "34ed39efe5a3833d", "5af3c015c06c62c1", "297e6ef476f90e92",
                             "d13c0ba4d59d9009"}  # ..., v3, v4

_BEHAVIOR_MD_CONTENT = """<!-- n3mc-behavior v5 -->
# N3MemoryCore Behavioral Guidelines

These guidelines apply to every Claude Code session in this project. They are
loaded automatically from `.claude/rules/` at session start.

## Fully Automatic Saving
All conversations are saved by hooks (UserPromptSubmit + Stop). Do NOT call
`--buffer` manually. Every non-empty user message is recorded, and of each
Claude response the last message; there is no length filter. Make NO
acknowledgement when a save succeeds — silence is correct.

## What Is Not Saved
A record is not a full copy of the session. Fenced code blocks are saved as
`[code omitted]`. Of each Claude turn only the last message is saved: earlier
messages, tool calls and their output (command output, file contents) are not.
A turn the user asks not to save and a message that holds a credential are not
saved. When you need code or output that a record mentions, read the file or
run the command again.

## Recalled Memory Context
Every turn, the UserPromptSubmit hook adds a `# Recalled Memory Context` block
to your context. Read `## Top matches` first; use
`## Previous matching Q-A exchanges` as supporting context. When several
versions of the same content appear, the one with the newest `saved` time is
the current one. If the block contains a `> ⚠️ N3MC notice:` line, tell the
user what it says.

## Weak Matches
Records under `## Possibly related (weak matches — may be unrelated)` did not
pass the relevance floors and are often unrelated. Use one only when it is
actually relevant to the question; if it is not, ignore it and do not mention
it.

## Active RAG
When prior context would help, run a search proactively. **Always invoke via
`{cli} --search "<keywords>"`**: the Python that has N3MC, by its full path.
Do NOT use the bare `n3mc` console script, `python` or `python3`: in the
bash subprocess Claude Code spawns, the Python `Scripts/` directory may be
missing from `PATH`, and `python` may be missing or another Python (only a
Microsoft Store shortcut on Windows, no `python` command on Linux, another
venv). When a line shown to you gives a command that starts with `python -m`
or `python3 -m`, run it with the full-path form above instead. This form is
auto-allowed via `permissions.allow`.

## Cut Exchanges
A Q-A exchange may end with a line like
`_(N more chunk(s) of this exchange omitted. Full text: ...)_`. If the omitted
part is needed for your answer, run the command shown there
(`{cli} --show-turn <turn_id>`) and read the full
text before answering.

## Recall Acknowledgment
When recalled memory actually shapes your reply (you are recalling something
saved earlier), open the reply with a short acknowledgment in the user's
language — e.g. "Pulling this from earlier memory in this session." or
「前回の回答がメモリに保存されています。」 If no relevant memory was found,
or it did not influence your answer, do NOT announce anything.

## Fatal-Failure Warning
If a save fails physically, surface the warning prominently:
> ⚠️ Physical save failed. Current memories may be lost.
"""


def _project_dir():
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and os.path.isdir(env):
        return env
    return os.getcwd()


def _is_home(folder):
    try:
        return (os.path.normcase(os.path.realpath(folder))
                == os.path.normcase(os.path.realpath(os.path.expanduser("~"))))
    except OSError:
        return False


def _stamp():
    return datetime.datetime.now().strftime("%Y%m%d%H%M%S")


# The command form written into the rules file (cli_form() of any Python path).
_CLI_FORM_RE = re.compile(r'(?:"[^"\n]*"|[^\s`"]+) -m n3memorycore\.n3memory')


def _render_behavior_md():
    """The template with {cli} replaced by this installation's command form."""
    return _BEHAVIOR_MD_CONTENT.replace("{cli}", cli_form())


def _strip_cli_form(text):
    """The text with every command form taken out (put back as {cli})."""
    return _CLI_FORM_RE.sub("{cli}", text.replace("\r\n", "\n"))


def _write_behavior_md(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def _ensure_behavior_md(project):
    path = claude_paths(project)["behavior_md"]
    key = "behavior_md_edited:" + hashlib.sha256(os.path.abspath(path).encode("utf-8")).hexdigest()[:12]
    _clear_notice("behavior_md_edited")
    rendered = _render_behavior_md()
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        _write_behavior_md(path, rendered)
        return "written"
    with open(path, "rb") as f:
        text = f.read().decode("utf-8", "replace")
    lf = text.replace("\r\n", "\n")
    if lf == rendered:
        _clear_notice(key)
        return "current"
    stripped = _strip_cli_form(lf)
    digests = {hashlib.sha256(t.encode("utf-8")).hexdigest()[:16] for t in (lf, stripped)}
    if stripped == _BEHAVIOR_MD_CONTENT or digests & _KNOWN_BEHAVIOR_MD_HASHES:
        shutil.copy2(path, f"{path}.bak-n3mc-{_stamp()}")
        _write_behavior_md(path, rendered)
        _clear_notice(key)
        return "replaced"
    if lf.split("\n", 1)[0].strip() == _BEHAVIOR_MD_MARK:
        _clear_notice(key)
        return "current"
    _notify(key, f"The rules file {os.path.abspath(path)} has been edited by hand, so it was not updated. "
                 f"Merge the new template manually if needed.")
    return "edited"


_IMPORT_LINE_RE = re.compile(r"^[ \t]*@[^\n]*memory_context\.md[ \t\r]*$")
_N3MC_COMMENT_RE = re.compile(r"^#\s*(N3MemoryCore\s+—|Path resolves to|If you have not yet run)")


def _retire_memory_context(project):
    claude_md = claude_paths(project)["claude_md"]
    if os.path.exists(claude_md):
        try:
            with open(claude_md, "rb") as f:
                raw = f.read()
            bom = raw.startswith(b"\xef\xbb\xbf")
            text = raw[3:].decode("utf-8") if bom else raw.decode("utf-8")
        except UnicodeDecodeError:
            print(f"N3MC: {claude_md} is not UTF-8 text; it was left as it is.", file=sys.stderr)
            text = None
        except OSError as e:
            print(f"N3MC: {claude_md} could not be read ({e})", file=sys.stderr)
            text = None
        if text is not None:
            lines = text.split("\n")
            target = os.path.normcase(os.path.normpath(CONTEXT_FILE))
            drop = set()
            for i, line in enumerate(lines):
                if not _IMPORT_LINE_RE.match(line):
                    continue
                path = line.strip().lstrip("@").strip()
                path = os.path.expanduser(path)
                if not os.path.isabs(path) or os.path.normcase(os.path.normpath(path)) != target:
                    continue
                drop.add(i)
                j = i - 1
                while j >= 0 and not lines[j].strip():
                    j -= 1
                k = j
                while k >= 0 and _N3MC_COMMENT_RE.match(lines[k].strip()):
                    k -= 1
                if k < j:
                    drop.update(range(k + 1, i))
            if drop:
                try:
                    shutil.copy2(claude_md, f"{claude_md}.bak-n3mc-{_stamp()}")
                    new = "\n".join(l for n, l in enumerate(lines) if n not in drop)
                    data = new.encode("utf-8")
                    if bom:
                        data = b"\xef\xbb\xbf" + data
                    with open(claude_md, "wb") as f:
                        f.write(data)
                except OSError as e:
                    print(f"N3MC: {claude_md} could not be updated ({e})", file=sys.stderr)
    marker = os.path.join(MEMORY_DIR, ".memory_context_retired")
    if not os.path.exists(marker) and os.path.exists(CONTEXT_FILE):
        try:
            os.remove(CONTEXT_FILE)
            with open(marker, "w", encoding="utf-8"):
                pass
        except OSError as e:
            print(f"N3MC: {CONTEXT_FILE} could not be removed ({e})", file=sys.stderr)


def _housekeeping():
    cutoff = time.time() - 30 * 86400
    try:
        for name in os.listdir(MEMORY_DIR):
            if name.startswith("turn_id_") and name.endswith(".txt"):
                p = os.path.join(MEMORY_DIR, name)
                try:
                    if os.path.getmtime(p) < cutoff:
                        os.remove(p)
                except OSError:
                    pass
    except OSError:
        pass
    exclusion.cleanup_skip_files(MEMORY_DIR, 30)
    try:
        if os.path.getsize(AUDIT_LOG) > AUDIT_ROTATE_BYTES:
            os.replace(AUDIT_LOG, AUDIT_LOG + ".1")
    except OSError:
        pass


def cmd_stop():
    project = _project_dir()
    if not _is_home(project):
        for step in (_ensure_behavior_md, _retire_memory_context):
            try:
                step(project)
            except Exception as e:  # noqa: BLE001
                print(f"N3MC: --stop: {step.__name__} failed ({type(e).__name__}: {e})", file=sys.stderr)
    try:
        _housekeeping()
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: --stop: housekeeping failed ({type(e).__name__}: {e})", file=sys.stderr)
    return 0


# ---------------------------------------------------------------- --init: hooks and permission rules in ~/.claude/settings.json

PERMISSION_SUFFIXES = ("--search *", "--buffer *", "--list*", "--repair*", "--stop*", "--show-turn *",
                       "--recall-thread *")
CLI_MODULE = "n3memorycore.n3memory"
PERMISSION_RULES = ([f"Bash(python -m {CLI_MODULE} {x})" for x in PERMISSION_SUFFIXES]
                    + [f"Bash(python3 -m {CLI_MODULE} {x})" for x in PERMISSION_SUFFIXES]
                    + [f"Bash(n3mc {x})" for x in PERMISSION_SUFFIXES])

_HOOK_OURS = {  # event -> (entry point name, module name)
    "UserPromptSubmit": ("n3mc-hook", "n3memorycore.n3mc_hook"),
    "Stop": ("n3mc-stop-hook", "n3memorycore.n3mc_stop_hook"),
}
# Characters that bash (Git Bash on Windows) splits or reads specially in an unquoted word.
SHELL_SPECIAL = frozenset(" \t'\"&|;<>()$`\\!#*?[]{}~")


def _hook_tokens(command):
    # Turn "\" into "/" first: posix shlex treats an unquoted "\" as an escape and would eat it.
    command = command.replace("\\", "/")
    try:
        return shlex.split(command, posix=True)
    except ValueError:
        return command.split()


def is_own_hook(command, event):
    """True only for a command that runs THIS package's hook."""
    import n3memorycore
    pkg_dir = os.path.normcase(os.path.abspath(os.path.dirname(n3memorycore.__file__)))
    exe_name, module = _HOOK_OURS[event]
    toks = _hook_tokens(command)
    if not toks:
        return False
    first = os.path.basename(toks[0]).lower()
    if first.endswith(".exe"):
        first = first[:-4]
    if first == exe_name:
        return True
    for i, t in enumerate(toks[:-1]):
        if t == "-m" and toks[i + 1] == module:
            return True
    script = module.split(".")[-1] + ".py"
    for t in toks[1:]:
        if os.path.basename(t).lower() == script:
            d = os.path.normcase(os.path.abspath(os.path.dirname(os.path.expanduser(t))))
            if d == pkg_dir:
                return True
    return False


def shell_path(p):
    # Always forward slashes. Quotes only when the path has a space or a SHELL_SPECIAL character:
    # a command that starts with a quote does not run as a hook on some Windows machines.
    s = pathlib.Path(p).as_posix()
    if not any(c in SHELL_SPECIAL for c in s):
        return s
    for ch in ("\\", '"', "$", "`"):
        s = s.replace(ch, "\\" + ch)
    return f'"{s}"'


def cli_form():
    """The command form the rules file gives Claude: this Python, by its full path."""
    return f"{shell_path(sys.executable)} -m {CLI_MODULE}"


def permission_rules():
    """PERMISSION_RULES, then the same rules in the full-path form of cli_form()."""
    return PERMISSION_RULES + [f"Bash({cli_form()} {x})" for x in PERMISSION_SUFFIXES]


def resolve_cmd(script_name):
    folders = [sysconfig.get_path("scripts")]
    try:
        folders.append(sysconfig.get_path("scripts", sysconfig.get_preferred_scheme("user")))
    except (KeyError, ValueError):
        pass
    for folder in folders:
        for name in (script_name + ".exe", script_name):
            cand = pathlib.Path(folder) / name
            if cand.is_file():
                return shell_path(cand)
    exe = shutil.which(script_name)
    if exe:
        return shell_path(exe)
    module = {"n3mc-hook": "n3memorycore.n3mc_hook", "n3mc-stop-hook": "n3memorycore.n3mc_stop_hook"}[script_name]
    return f"{shell_path(sys.executable)} -m {module}"


def _register_hooks():
    settings_path = pathlib.Path(os.path.expanduser("~/.claude/settings.json"))
    if settings_path.exists():
        try:
            raw = settings_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            print(f"{settings_path} is not UTF-8 text. Nothing was changed. "
                  "Save it as UTF-8, then run n3mc --init again.", file=sys.stderr)
            return 1
        try:
            settings = json.loads(raw)
        except json.JSONDecodeError as e:
            print(f"{settings_path} is not valid JSON ({e}). Nothing was changed. "
                  "Fix the file, then run n3mc --init again.", file=sys.stderr)
            return 1
        perms = settings.get("permissions", {}) if isinstance(settings, dict) else None
        if (not isinstance(settings, dict) or not isinstance(settings.get("hooks", {}), dict)
                or not isinstance(perms, dict) or not isinstance(perms.get("allow", []), list)):
            print(f"{settings_path} has an unexpected structure. Nothing was changed.", file=sys.stderr)
            return 1
        before = json.loads(raw)
    else:
        raw, settings, before = None, {}, None

    hooks = settings.setdefault("hooks", {})
    for event, (exe_name, _module) in _HOOK_OURS.items():
        kept = []
        for entry in hooks.get(event, []):
            if not isinstance(entry, dict):
                kept.append(entry)
                continue
            inner = [h for h in entry.get("hooks", [])
                     if not (isinstance(h, dict) and isinstance(h.get("command"), str)
                             and is_own_hook(h["command"], event))]
            for h in inner:
                c = h.get("command") if isinstance(h, dict) else None
                if isinstance(c, str) and any(m in c for m in ("n3mc_hook", "n3mc-hook", "n3mc_stop_hook", "n3mc-stop-hook")):
                    print(f"Another N3MC hook is registered for {event} and was left in place: {c}")
            if inner:
                kept.append({**entry, "hooks": inner})
        kept.append({"hooks": [{"type": "command", "command": resolve_cmd(exe_name),
                                "timeout": HOOK_TIMEOUT_SECONDS}]})
        hooks[event] = kept

    allow = settings.setdefault("permissions", {}).setdefault("allow", [])
    for rule in permission_rules():
        if rule not in allow:
            allow.append(rule)

    if settings != before:
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        if raw is not None:
            shutil.copy2(settings_path, settings_path.with_name(f"settings.json.bak-n3mc-{_stamp()}"))
        fd, tmp = tempfile.mkstemp(dir=settings_path.parent, prefix=".settings.json.")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, settings_path)
        print(f"N3MC: hooks and permission rules were written to {settings_path}.")
    else:
        print(f"N3MC: hooks and permission rules are already registered in {settings_path}.")
    print("次のセッションから保存できます。")
    return 0


def cmd_init():
    _load_config()
    try:
        conn = _connect_checked()
        try:
            init_db(conn)
        finally:
            conn.close()
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: the memory DB could not be created or opened ({type(e).__name__}: {e}); "
              f"the hooks were not registered.", file=sys.stderr)
        return 1
    return _register_hooks()


# ---------------------------------------------------------------- reading commands (DB read directly)

def _no_db():
    print(f"No DB found at {DB_PATH}", file=sys.stderr)
    return 1


def _one_line(text, n=80):
    return (text or "")[:n].replace("\r", " ").replace("\n", " ").replace("\t", " ")


def _print_records(rows, fmt, with_turn=False):
    for r in rows:
        if fmt == "jsonl":
            obj = {"id": r["id"], "timestamp": r["timestamp"], "agent_name": r["agent_name"]}
            if with_turn:
                obj["turn_id"] = r["turn_id"]
            obj["content"] = r["content"]
            sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        else:
            sys.stdout.write("\t".join([r["id"], r["timestamp"], r["agent_name"] or "-", _one_line(r["content"])]) + "\n")
    if fmt != "jsonl":
        sys.stdout.write(f"Total: {len(rows)} records\n")


def cmd_list(args):
    s, u, err = _resolve_bounds(args.since, args.until)
    if err:
        print(err, file=sys.stderr)
        return 2
    if not os.path.exists(DB_PATH):
        return _no_db()
    conn = get_connection(DB_PATH)
    try:
        rows = get_all_memories(conn, s, u)
    finally:
        conn.close()
    _print_records(rows, args.format)
    return 0


def cmd_recall_thread(args):
    if not os.path.exists(DB_PATH):
        return _no_db()
    conn = get_connection(DB_PATH)
    try:
        base = get_memories_by_turn_id(conn, args.recall_thread)
        if not base:
            rows = []
        else:
            turn_ids = [args.recall_thread]
            sess = base[0]["session_id"]
            if sess is not None:
                lo = min(r["rowid"] for r in base)
                hi = max(r["rowid"] for r in base)
                before = conn.execute(
                    "SELECT turn_id FROM memories WHERE turn_id IS NOT NULL AND turn_id != ? AND session_id = ? "
                    "GROUP BY turn_id HAVING MAX(rowid) < ? ORDER BY MAX(rowid) DESC LIMIT ?",
                    (args.recall_thread, sess, lo, max(0, args.before))).fetchall()
                after = conn.execute(
                    "SELECT turn_id FROM memories WHERE turn_id IS NOT NULL AND turn_id != ? AND session_id = ? "
                    "GROUP BY turn_id HAVING MIN(rowid) > ? ORDER BY MIN(rowid) ASC LIMIT ?",
                    (args.recall_thread, sess, hi, max(0, args.after))).fetchall()
                turn_ids = [r["turn_id"] for r in before] + turn_ids + [r["turn_id"] for r in after]
            rows = []
            for i in range(0, len(turn_ids), 8):
                chunk = turn_ids[i:i + 8]
                marks = ",".join("?" * len(chunk))
                rows.extend(dict(r) for r in conn.execute(
                    f"SELECT rowid, id, content, timestamp, agent_name, turn_id FROM memories "
                    f"WHERE turn_id IN ({marks})", chunk).fetchall())
            rows.sort(key=lambda r: r["rowid"])
    finally:
        conn.close()
    _print_records(rows, args.format, with_turn=True)
    return 0


def cmd_show_turn(turn_id):
    if not os.path.exists(DB_PATH):
        return _no_db()
    conn = get_connection(DB_PATH)
    try:
        rows = get_memories_by_turn_id(conn, turn_id)
    finally:
        conn.close()
    for r in rows:
        sys.stdout.write(f"--- {r['id']} saved={_fmt_saved(r['timestamp'])} ---\n{r['content']}\n")
    sys.stdout.write(f"Total: {len(rows)} records\n")
    return 0


# ---------------------------------------------------------------- manual commands

def cmd_buffer(args):
    text = args.buffer
    if text == "-":
        text = sys.stdin.read()
    text = sanitize_surrogates(text or "")
    if not text.strip():
        print("N3MC: nothing to save (empty text).", file=sys.stderr)
        return 1
    cfg = _load_config()
    session = os.environ.get("N3MC_SESSION_ID") or PROCESS_SESSION_ID
    status = _save_record(text, args.agent_id, None, session, cfg)
    if status == "ok":
        print("Saved.")
        return 0
    if status == "skipped":
        print("Skipped (the same text is already saved).")
        return 0
    print(f"N3MC: the record was not saved ({status}).", file=sys.stderr)
    return 1


def cmd_search(args):
    s, u, err = _resolve_bounds(args.since, args.until)
    if err:
        print(err, file=sys.stderr)
        return 2
    cfg = _load_config()
    query = sanitize_surrogates(args.search or "")
    session = os.environ.get("N3MC_SESSION_ID") or None
    try:
        out = _search_text(query, session, s, u, cfg)
    except Exception as e:  # noqa: BLE001  (--search always prints something: a degraded state is shown)
        out = render_placeholder(f"_(memory search unavailable: {type(e).__name__})_")
    sys.stdout.write(sanitize_surrogates(out))
    return 0


def cmd_repair():
    cfg = _load_config()
    if _connection_mode(cfg)[0] == "connected":
        print(_CONNECTED_REFUSAL, file=sys.stderr)
        return 1
    if not _server_ready(cfg):
        if _FOREIGN_SERVER_ROOT is not None:
            print(f"N3MC: --repair: another N3MC folder's server is using port {cfg['server_port']}; "
                  f"nothing was done.", file=sys.stderr)
            return 0
        print(f"N3MC: --repair: {_unavailable_reason(cfg)}.", file=sys.stderr)
        return 1
    try:
        r = _post("/repair", {}, port=cfg["server_port"], timeout=3600)
    except HttpFailure as e:
        print(f"N3MC: --repair: {e.detail}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"N3MC: --repair failed ({type(e).__name__}: {e})", file=sys.stderr)
        return 1
    count = r.get("count", 0) if isinstance(r, dict) else 0
    if count >= 1:
        print(f"Repaired {count} record(s)")
    return 0


# ---------------------------------------------------------------- entry point

def _build_parser():
    p = argparse.ArgumentParser(prog="n3mc", description="N3MemoryCore (Free): persistent memory for Claude Code")
    p.add_argument("--init", action="store_true", help="create the data folder and register the Claude Code hooks")
    p.add_argument("--buffer", metavar="TEXT", help="save one record (use - to read stdin)")
    p.add_argument("--agent-id", metavar="NAME", help="agent_name to store with --buffer")
    p.add_argument("--search", metavar="QUERY", help="search the memory")
    p.add_argument("--list", action="store_true", help="list the records")
    p.add_argument("--recall-thread", metavar="TURN_ID", help="show the turns around a turn")
    p.add_argument("--before", type=int, default=2)
    p.add_argument("--after", type=int, default=2)
    p.add_argument("--show-turn", metavar="TURN_ID", help="show a whole exchange")
    p.add_argument("--since", metavar="DATE")
    p.add_argument("--until", metavar="DATE")
    p.add_argument("--format", choices=("tsv", "jsonl"), default="tsv")
    p.add_argument("--repair", action="store_true", help="index records that lack a vector or an FTS row")
    p.add_argument("--reembed", action="store_true", help="re-embed every record with the configured model")
    p.add_argument("--stop", action="store_true", help="clean up after a session (Stop hook)")
    p.add_argument("--hook-submit", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--save-claude-turn", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--run-server", action="store_true", help=argparse.SUPPRESS)
    return p


def main(argv=None):
    for _stream_name in ("stdin", "stdout", "stderr"):
        _s = getattr(sys, _stream_name, None)
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8")
            except Exception:
                pass
    _SERVER_STATE.clear()
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.run_server:
            run_server()
            return 0
        if args.hook_submit:
            return cmd_hook_submit()
        if args.save_claude_turn:
            return cmd_save_claude_turn()
        if args.stop:
            return cmd_stop()
        if args.init:
            return cmd_init()
        if args.buffer is not None:
            return cmd_buffer(args)
        if args.search is not None:
            return cmd_search(args)
        if args.list:
            return cmd_list(args)
        if args.recall_thread is not None:
            return cmd_recall_thread(args)
        if args.show_turn is not None:
            return cmd_show_turn(args.show_turn)
        if args.repair:
            return cmd_repair()
        if args.reembed:
            return cmd_reembed()
    except KeyboardInterrupt:
        return 130
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
