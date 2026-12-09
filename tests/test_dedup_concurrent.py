"""The same sentence of the same turn saved twice at once is stored once."""
import threading

from n3memorycore import n3memory
from n3memorycore.core import database as d
from n3memorycore.core.database import get_connection


class TestDedupConcurrent:
    def test_concurrent_same_turn_saved_once(self, client):
        barrier = threading.Barrier(2)
        results = []

        def go():
            barrier.wait()
            results.append(client.post("/buffer", json={"content": "[user] same", "turn_id": "T"}).json())

        threads = [threading.Thread(target=go) for _ in range(2)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert sorted(r["status"] for r in results) == ["ok", "skipped"]
        assert client.get("/list").json()["total"] == 1

    def test_same_text_other_turn_still_saved(self, client):
        client.post("/buffer", json={"content": "[user] same", "turn_id": "A"})
        assert client.post("/buffer", json={"content": "[user] same", "turn_id": "B"}).json()["status"] == "ok"
        assert client.get("/list").json()["total"] == 2

    def test_insert_memory_once_returns_none_for_a_duplicate(self, conn):
        assert d.insert_memory_once(conn, d.new_id(), "x", d.now_iso(), "o", turn_id="T") is not None
        assert d.insert_memory_once(conn, d.new_id(), "x", d.now_iso(), "o", turn_id="T") is None
        assert not conn.in_transaction
        assert d.count_memories(conn) == 1
