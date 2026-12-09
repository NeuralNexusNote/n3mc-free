"""Shared fixtures: an isolated data folder, a fake embedding, no real server, no real ~/.claude."""
import os
import random
import urllib.error
import zlib

import pytest

from n3memorycore import n3memory, n3mc_hook, n3mc_stop_hook, paths
from n3memorycore.core import processor
from n3memorycore.core.database import get_connection, init_db


def fake_embed(text):
    """A deterministic unit vector: the same text always gives the same vector."""
    rng = random.Random(zlib.crc32(text.encode("utf-8")))
    v = [rng.random() - 0.5 for _ in range(768)]
    norm = sum(x * x for x in v) ** 0.5
    return [x / norm for x in v]


def _no_server(*_a, **_k):
    raise urllib.error.URLError("no server in tests")


def pytest_configure(config):
    config.addinivalue_line("markers", "search_improvements: run with the search improvements on (not in the spec)")


@pytest.fixture(autouse=True)
def spec_search_settings(request, monkeypatch):
    """The tests check the search of the specification: the search improvements (on by default, not in the
    specification) are turned off, except in tests marked search_improvements."""
    if request.node.get_closest_marker("search_improvements"):
        return
    for k, v in processor.SPEC_SEARCH_SETTINGS.items():
        monkeypatch.setitem(processor.DEFAULT_CONFIG, k, v)


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Point every path at a temporary folder (never undo with monkeypatch.undo())."""
    home = tmp_path / "n3mc-home"
    mem = home / ".memory"
    mem.mkdir(parents=True)
    user = tmp_path / "user-home"
    (user / ".claude").mkdir(parents=True)
    real_hf = os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface")
    monkeypatch.setenv("HF_HOME", real_hf)
    monkeypatch.setenv("HOME", str(user))
    monkeypatch.setenv("USERPROFILE", str(user))
    monkeypatch.setenv("N3MC_HOME", str(home))
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.delenv("N3MC_SESSION_ID", raising=False)
    values = {
        "HOME_DIR": str(home),
        "MEMORY_DIR": str(mem),
        "DB_PATH": str(mem / "n3memory.db"),
        "PID_FILE": str(mem / "n3mc.pid"),
        "AUDIT_LOG": str(mem / "audit.log"),
        "CONFIG_FILE": str(home / "config.json"),
        "NOTICES_FILE": str(mem / "notices.json"),
        "TURN_ID_FILE": str(mem / "turn_id.txt"),
        "SERVER_LOG": str(mem / "server.log"),
        "SERVER_START_FAILED": str(mem / "server_start_failed"),
        "CONTEXT_FILE": str(mem / "memory_context.md"),
    }
    for name, value in values.items():
        monkeypatch.setattr(n3memory, name, value)
    monkeypatch.setattr(n3mc_hook, "AUDIT_LOG", values["AUDIT_LOG"])
    monkeypatch.setattr(n3mc_stop_hook, "AUDIT_LOG", values["AUDIT_LOG"])
    # a pytest process never talks to a real server
    monkeypatch.setattr(n3memory, "_request", _no_server)
    monkeypatch.setattr(n3memory, "_request_shutdown", lambda *a, **k: False)
    monkeypatch.setattr(n3memory, "_start_server", lambda *a, **k: False)
    monkeypatch.setattr(n3memory.time, "sleep", lambda *_: None)
    n3memory._SERVER_STATE.clear()
    n3memory._QUICK_CHECK_DONE["v"] = False
    n3memory._PORT["v"] = None
    n3memory._PROJECT["name"] = None
    n3memory._FOREIGN_SERVER_ROOT = None
    n3memory._CONFIG_RAW["bytes"] = None
    yield {"home": home, "mem": mem, "user": user, "tmp": tmp_path}


@pytest.fixture
def fake_embeddings(monkeypatch):
    monkeypatch.setattr(n3memory, "embed_passage", fake_embed)
    monkeypatch.setattr(n3memory, "embed_passages", lambda texts: [fake_embed(t) for t in texts])
    monkeypatch.setattr(processor, "embed_query", fake_embed)
    return fake_embed


@pytest.fixture
def conn():
    c = get_connection(n3memory.DB_PATH)
    init_db(c)
    yield c
    c.close()


@pytest.fixture
def cfg():
    c = n3memory._load_config()
    return c


@pytest.fixture
def client(fake_embeddings, cfg):
    from fastapi.testclient import TestClient

    app = n3memory.create_app(cfg)
    with TestClient(app, base_url=f"http://127.0.0.1:{cfg['server_port']}") as c:
        yield c


def make_event(prompt, session_id="sess-1", **extra):
    ev = {"session_id": session_id, "prompt": prompt, "hook_event_name": "UserPromptSubmit"}
    ev.update(extra)
    return ev
