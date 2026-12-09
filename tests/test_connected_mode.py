"""Connecting to another N3MC server on this PC (a fake target; no real server, no real data folder)."""
import io
import json
import sys
import urllib.error

import pytest

from n3memorycore import n3memory, n3mc_hook
from n3memorycore.core import database as d

PORT = 18999


class FakeTarget:
    """Stands in for http://127.0.0.1:<PORT>. Records every request."""
    def __init__(self, root, answering=True):
        self.root = root
        self.answering = answering
        self.requests = []

    def handle(self, method, port, path, body):
        self.requests.append((method, path, body))
        if not self.answering:
            raise urllib.error.URLError("refused")
        if path == "/health":
            return {"status": "ok", "root": self.root, "code_version": "whatever", "pid": 1}
        if path == "/search":
            return {"results": [{"id": "r1", "content": "[user] shared memory", "score": 0.9, "timestamp": "2026-11-13T01:34:56+00:00",
                                 "turn_id": "TT", "weak": False, "agent_name": "claude-code"}], "pairs": {}, "pairs_omitted": {}}
        if path == "/buffer":
            return {"status": "ok", "count": 1}
        return {"status": "ok", "count": 0}


@pytest.fixture
def target(monkeypatch, isolated_home):
    t = FakeTarget(str(isolated_home["tmp"] / "other-home"))
    def fake_request(method, port, path, body=None, timeout=30):
        assert port == PORT, f"unexpected port {port}"
        return t.handle(method, port, path, body)
    monkeypatch.setattr(n3memory, "_request", fake_request)
    return t


def connect(isolated_home, port=PORT, root=None):
    cfg = {"connect_server_port": port, "connect_server_root": root if root is not None else str(isolated_home["tmp"] / "other-home")}
    (isolated_home["home"] / "config.json").write_text(json.dumps(cfg), encoding="utf-8")


def run_hook(monkeypatch, event):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    n3memory.cmd_hook_submit()
    return out.getvalue()


def own_rows():
    import os
    if not os.path.exists(n3memory.DB_PATH):
        return 0
    c = d.get_connection(n3memory.DB_PATH)
    try:
        return d.count_memories(c)
    except Exception:
        return 0
    finally:
        c.close()


class TestConnectConfig:
    def test_default_is_standalone(self, cfg):
        assert n3memory._connection_mode(cfg) == ("standalone", None)
        assert "connection_incomplete" not in n3memory._read_notices()

    def test_one_key_only_is_standalone_with_notice(self, isolated_home):
        (isolated_home["home"] / "config.json").write_text('{"connect_server_port": 18999}', encoding="utf-8")
        assert n3memory._connection_mode(n3memory._load_config())[0] == "standalone"
        assert "connect_server_port and connect_server_root must both be set" in n3memory._read_notices()["connection_incomplete"]["message"]

    @pytest.mark.parametrize("port,root", [("18999", "C:/x"), (True, "C:/x"), (0, "C:/x"), (70000, "C:/x"), (18999, "relative/path"), (18999, 5)])
    def test_invalid_values_are_standalone_with_notice(self, isolated_home, port, root):
        (isolated_home["home"] / "config.json").write_text(json.dumps({"connect_server_port": port, "connect_server_root": root}), encoding="utf-8")
        assert n3memory._connection_mode(n3memory._load_config())[0] == "standalone"
        assert "connection_incomplete" in n3memory._read_notices()

    def test_own_root_is_standalone_with_notice(self, isolated_home):
        connect(isolated_home, root=n3memory.HOME_DIR)
        assert n3memory._connection_mode(n3memory._load_config())[0] == "standalone"
        assert "connection_incomplete" in n3memory._read_notices()

    def test_notice_cleared_when_valid(self, isolated_home):
        (isolated_home["home"] / "config.json").write_text('{"connect_server_port": 18999}', encoding="utf-8")
        n3memory._connection_mode(n3memory._load_config())
        connect(isolated_home)
        assert n3memory._connection_mode(n3memory._load_config())[0] == "connected"
        assert "connection_incomplete" not in n3memory._read_notices()


class TestConnectedSaveSearch:
    def test_search_and_save_go_to_target(self, isolated_home, target, monkeypatch):
        connect(isolated_home)
        out = run_hook(monkeypatch, {"session_id": "S1", "prompt": "what is shared?"})
        assert "shared memory" in out and out.startswith("# Recalled Memory Context")
        searches = [r for r in target.requests if r[1] == "/search"]
        saves = [r for r in target.requests if r[1] == "/buffer"]
        assert searches and searches[0][2]["query"] == "what is shared?" and searches[0][2]["session_id"] == "S1"
        assert saves and saves[0][2]["content"] == "[user] what is shared?"

    def test_save_body_has_ids_without_owner(self, isolated_home, target, monkeypatch):
        connect(isolated_home)
        run_hook(monkeypatch, {"session_id": "S1", "prompt": "hello", "cwd": str(isolated_home["tmp"])})
        body = [r for r in target.requests if r[1] == "/buffer"][0][2]
        cfg = n3memory._load_config()
        assert body["agent_name"] == "claude-code" and body["session_id"] == "S1" and body["turn_id"]
        assert body["local_id"] == cfg["local_id"] and "owner_id" not in body
        assert body["project"] == isolated_home["tmp"].name

    def test_own_db_not_written(self, isolated_home, target, monkeypatch):
        connect(isolated_home)
        run_hook(monkeypatch, {"session_id": "S1", "prompt": "hello"})
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "S1", "last_assistant_message": "reply"})))
        n3memory.cmd_save_claude_turn()
        assert own_rows() == 0
        assert not [r for r in target.requests if r[1] in ("/repair", "/shutdown")]

    def test_audit_log_still_written(self, isolated_home, target, monkeypatch):
        connect(isolated_home)
        monkeypatch.setattr(n3mc_hook.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0})())
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "S1", "prompt": "audit me"})))
        n3mc_hook.main()
        assert "audit me" in (isolated_home["mem"] / "audit.log").read_text(encoding="utf-8")


class TestConnectedUnavailable:
    def _check(self, isolated_home, monkeypatch, out_has=True):
        out = run_hook(monkeypatch, {"session_id": "S1", "prompt": "hello"})
        assert "_(memory search unavailable: the connected N3MC server is not available)_" in out
        assert own_rows() == 0
        assert "shared_server_unavailable" in n3memory._read_notices()
        assert "neither searched nor saved" in n3memory._read_notices()["shared_server_unavailable"]["message"]

    def test_no_answer_no_fallback(self, isolated_home, target, monkeypatch):
        connect(isolated_home)
        target.answering = False
        self._check(isolated_home, monkeypatch)

    def test_root_mismatch_no_fallback(self, isolated_home, target, monkeypatch):
        connect(isolated_home)
        target.root = "C:/someone-elses-home"
        self._check(isolated_home, monkeypatch)


class TestConnectedNoManagement:
    def test_never_starts_or_stops_target(self, isolated_home, target, monkeypatch):
        connect(isolated_home)
        run_hook(monkeypatch, {"session_id": "S1", "prompt": "hello"})
        n3memory.main(["--search", "x"])
        paths = {r[1] for r in target.requests}
        assert paths <= {"/health", "/search", "/buffer"}

    def test_local_commands_refused(self, isolated_home, target, capsys):
        connect(isolated_home)
        for args in (["--repair"], ["--reembed"]):
            assert n3memory.main(args) == 1
            assert "it is not available while connect_server_port and connect_server_root are set" in capsys.readouterr().err
        assert not [r for r in target.requests if r[1] in ("/repair", "/shutdown", "/reembed")]

    def test_list_reads_the_own_db(self, isolated_home, target, capsys):
        connect(isolated_home)
        assert n3memory.main(["--list"]) == 1            # no own DB: "No DB found", nothing sent to the target
        assert not [r for r in target.requests if r[1] != "/health"]
