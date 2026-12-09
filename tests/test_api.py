"""Layer 3: the FastAPI endpoints (TestClient, fake embeddings, Host header like a real client)."""
from n3memorycore import n3memory


class TestHealth:
    def test_health_ok(self, client, cfg):
        r = client.get("/health").json()
        assert r["status"] == "ok" and r["root"] == n3memory.HOME_DIR and len(r["code_version"]) == 16 and r["pid"]


class TestBuffer:
    def test_save_content(self, client):
        assert client.post("/buffer", json={"content": "[user] hello"}).json() == {"status": "ok", "count": 1}

    def test_empty_content_skipped(self, client):
        r = client.post("/buffer", json={"content": "   "}).json()
        assert r["status"] == "skipped" and r["reason"] == "empty"

    def test_agent_name_saved(self, client):
        client.post("/buffer", json={"content": "x y z", "agent_name": "claude-code"})
        assert client.get("/list").json()["records"][0]["agent_name"] == "claude-code"

    def test_exact_dedup(self, client):
        client.post("/buffer", json={"content": "dup", "turn_id": "t"})
        r = client.post("/buffer", json={"content": "dup", "turn_id": "t"}).json()
        assert r["status"] == "skipped" and r["reason"] == "exact_duplicate"

    def test_code_block_purified(self, client):
        client.post("/buffer", json={"content": "a\n```\ncode\n```\nb"})
        assert client.get("/list").json()["records"][0]["content"] == "a\n[code omitted]\nb"


class TestSearch:
    def test_empty_db_search(self, client):
        r = client.post("/search", json={"query": "anything"}).json()
        assert r["results"] == []

    def test_save_then_search(self, client):
        client.post("/buffer", json={"content": "[user] 坂本龍馬は土佐藩の出身です", "turn_id": "t1"})
        r = client.post("/search", json={"query": "坂本龍馬は土佐藩の出身です"}).json()
        assert r["results"] and "坂本龍馬" in r["results"][0]["content"]

    def test_empty_query(self, client):
        assert client.post("/search", json={"query": ""}).json()["results"] == []

    def test_score_returned(self, client):
        client.post("/buffer", json={"content": "[user] sample sentence about foxes"})
        row = client.post("/search", json={"query": "sample sentence about foxes"}).json()["results"][0]
        assert row["score"] > 0 and {"filter_score", "cos_sim", "keyword_relevance", "weak", "agent_name"} <= set(row)

    def test_unreadable_bound_is_400(self, client):
        assert client.post("/search", json={"query": "x", "since": "yesterday"}).status_code == 400


class TestRepair:
    def test_repair_runs(self, client):
        assert client.post("/repair").json() == {"status": "ok", "count": 0}

    def test_count_excludes_unrepaired_records(self, client, monkeypatch):
        n3memory_direct = n3memory._buffer_direct("[user] direct record without vector", "claude-code")
        assert n3memory_direct == "ok"
        def boom(texts):
            raise RuntimeError("no model")
        monkeypatch.setattr(n3memory, "embed_passages", boom)
        assert client.post("/repair", json={}).json()["count"] >= 0
        assert client.post("/repair", json={}).json()["count"] == 0

    def test_repair_fixes_vectors(self, client):
        n3memory._buffer_direct("[user] direct record without vector", "claude-code")
        assert client.post("/repair").json()["count"] == 1
        assert client.post("/repair").json()["count"] == 0


class TestList:
    def test_list_returns_records(self, client):
        assert client.get("/list").json() == {"records": [], "total": 0}

    def test_list_after_save(self, client):
        client.post("/buffer", json={"content": "one"})
        assert client.get("/list").json()["total"] == 1


class TestDelete:
    def test_delete_returns_403(self, client):
        assert client.delete("/delete/abc").status_code == 403

    def test_delete_nonexistent_also_403(self, client):
        assert client.delete("/delete/does-not-exist").status_code == 403

    def test_delete_detail_is_pro(self, client):
        assert client.delete("/delete/abc").json()["detail"] == "Pro feature"


class TestGC:
    def test_gc_returns_403(self, client):
        assert client.post("/gc").status_code == 403

    def test_gc_detail_is_pro(self, client):
        assert "Pro" in client.post("/gc").json()["detail"]


class TestImport:
    def test_import_returns_403(self, client):
        assert client.post("/import").status_code == 403

    def test_import_with_data_returns_403(self, client):
        assert client.post("/import", json={"records": [{"content": "x"}]}).status_code == 403

    def test_import_detail_is_pro(self, client):
        assert "Pro" in client.post("/import").json()["detail"]
