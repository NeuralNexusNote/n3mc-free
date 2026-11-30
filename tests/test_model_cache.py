"""_load_model falls back to the local snapshot of the same model when the name load fails."""
import sys
import types

import pytest

from n3memorycore.core import processor
from tests.conftest import MODEL_NAME


def _install(monkeypatch, st_loader, snapshot):
    st = types.ModuleType("sentence_transformers")
    st.SentenceTransformer = st_loader
    hub = types.ModuleType("huggingface_hub")
    hub.snapshot_download = snapshot
    monkeypatch.setitem(sys.modules, "sentence_transformers", st)
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)


_REAL_LOAD = processor._load_model  # taken at import, before the autouse fixture replaces it


def _real_load():
    return _REAL_LOAD


def test_snapshot_used_when_name_load_fails(monkeypatch):
    calls = []

    def st(name):
        calls.append(name)
        if name == MODEL_NAME:
            raise OSError("offline")
        return ("model", name)

    def snap(name, local_files_only=False):
        assert local_files_only is True
        return "/cache/snap"
    _install(monkeypatch, st, snap)
    load = _real_load()
    assert load(MODEL_NAME) == ("model", "/cache/snap")
    assert calls == [MODEL_NAME, "/cache/snap"]


def test_incomplete_cache_raises_original_error(monkeypatch):
    def st(name):
        raise OSError("offline")

    def snap(name, local_files_only=False):
        raise FileNotFoundError("no snapshot")
    _install(monkeypatch, st, snap)
    load = _real_load()
    with pytest.raises(OSError, match="offline"):
        load(MODEL_NAME)
