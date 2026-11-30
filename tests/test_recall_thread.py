"""--recall-thread returns only the origin's own session (interleaved sessions, old DBs, variable limit)."""
import json
import sqlite3

from n3memorycore import n3memory
from tests.conftest import add, run_cli


def _ids(out):
    return [json.loads(l)["turn_id"] for l in out.splitlines() if l.startswith("{")]


def _interleave(conn):
    for t in ("a1", "b1", "a2", "b2", "a3"):
        add(conn, f"q {t}", session_id=t[0].upper(), turn_id=t)
        add(conn, f"r {t}", session_id=t[0].upper(), turn_id=t)
    conn.commit()


def test_other_session_not_mixed(conn, monkeypatch, capsys):
    _interleave(conn)
    rc, out, _ = run_cli(monkeypatch, capsys, n3memory.cmd_recall_thread, None, "a2", 1, 1, "jsonl")
    turns = _ids(out)
    assert rc == 0
    assert turns == ["a1", "a1", "a2", "a2", "a3", "a3"]


def test_count_limits_same_session_turns(conn, monkeypatch, capsys):
    _interleave(conn)
    _, out, _ = run_cli(monkeypatch, capsys, n3memory.cmd_recall_thread, None, "a3", 1, 0, "jsonl")
    assert _ids(out) == ["a2", "a2", "a3", "a3"]


def test_zero_counts_only_origin(conn, monkeypatch, capsys):
    _interleave(conn)
    _, out, _ = run_cli(monkeypatch, capsys, n3memory.cmd_recall_thread, None, "a2", 0, 0, "jsonl")
    assert _ids(out) == ["a2", "a2"]


def test_origin_without_session_returns_only_itself(conn, monkeypatch, capsys):
    for t in ("x1", "x2", "x3"):
        add(conn, f"q {t}", turn_id=t)
    conn.commit()
    _, out, _ = run_cli(monkeypatch, capsys, n3memory.cmd_recall_thread, None, "x2", 2, 2, "jsonl")
    assert _ids(out) == ["x2"]


def test_variable_limit_eight(conn, monkeypatch, capsys):
    for i in range(12):
        add(conn, f"q {i}", session_id="S", turn_id=f"t{i:02d}")
    conn.commit()
    real = n3memory._open_existing_db

    def limited():
        c = real()
        c.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 8)
        return c
    monkeypatch.setattr(n3memory, "_open_existing_db", limited)
    _, out, _ = run_cli(monkeypatch, capsys, n3memory.cmd_recall_thread, None, "t05", 10, 10, "jsonl")
    assert _ids(out) == [f"t{i:02d}" for i in range(12)]


def test_tsv_format_and_jsonl_keys_unchanged(conn, monkeypatch, capsys):
    _interleave(conn)
    _, out, _ = run_cli(monkeypatch, capsys, n3memory.cmd_recall_thread, None, "a1", 0, 0, "tsv")
    assert out.rstrip().endswith("Total: 2 records")
    _, out, _ = run_cli(monkeypatch, capsys, n3memory.cmd_recall_thread, None, "a1", 0, 0, "jsonl")
    assert set(json.loads(out.splitlines()[0])) == {"id", "timestamp", "agent_name", "turn_id", "content"}
