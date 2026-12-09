"""Chunk length limit and Windows hook paths."""
from n3memorycore import n3memory
from n3memorycore.core import processor as p


class TestChunkLimit:
    def test_paragraph_and_sentence_paths(self):
        text = "\n\n".join("Sentence number %d is here. " % i * 14 for i in range(8))
        assert all(len(c) <= 400 for c in p.chunk_text(text))

    def test_small_max_chars(self):
        text = "Hello there. " * 80
        assert all(len(c) <= 400 for c in p.chunk_text(text, max_chars=400))
        assert all(len(c) <= 100 for c in p.chunk_text(text, max_chars=100, overlap=10))

    def test_japanese_sentences(self):
        text = "これは日本語の文です。" * 120
        chunks = p.chunk_text(text)
        assert len(chunks) > 2 and all(len(c) <= 400 for c in chunks)

    def test_tail_does_not_overflow(self):
        chunks = p.chunk_text("x" * 10 + "\n\n" + "y" * 400)
        assert all(len(c) <= 400 for c in chunks)
        assert "".join(chunks).count("x") == 10 and "".join(chunks).count("y") == 400

    def test_sentences_split_after_japanese_stops(self):
        text = ("あ" * 30 + "。") * 30
        chunks = p.chunk_text(text)
        assert all(c.rstrip().endswith("。") or c == chunks[-1] for c in chunks)


class TestWindowsHookPaths:
    def test_backslash_paths_are_recognised_and_replaced(self, isolated_home, monkeypatch):
        import json
        settings = isolated_home["user"] / ".claude" / "settings.json"
        settings.write_text(json.dumps({"hooks": {
            "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "C:\\Tools\\n3mc-hook.exe"}]}],
            "Stop": [{"hooks": [{"type": "command", "command": "C:\\Tools\\n3mc-stop-hook.exe"}]}]}}), encoding="utf-8")
        assert n3memory.is_own_hook("C:\\Tools\\n3mc-hook.exe", "UserPromptSubmit")
        assert n3memory.is_own_hook("C:\\Tools\\n3mc-stop-hook.exe", "Stop")
        assert n3memory._register_hooks() == 0
        data = json.loads(settings.read_text(encoding="utf-8"))
        assert len(data["hooks"]["UserPromptSubmit"]) == 1 and len(data["hooks"]["Stop"]) == 1
        assert "C:\\Tools" not in json.dumps(data)
