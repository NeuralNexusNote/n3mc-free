"""Save refusals and credentials: dropped before the audit, the search and the DB (synthetic data only)."""
import io
import json
import os
import sys

import pytest

from n3memorycore import n3memory, n3mc_hook, n3mc_stop_hook, exclusion
from n3memorycore.core.database import get_connection, get_all_memories

SID = "sess-1"
FAKE_KEY = "sk-" + "A1b2C3d4E5f6G7h8I9j0"          # synthetic
REFUSALS = ["この会話の保存はやめてください", "Please don’t save this reply", "覚えないでください",
            "text Do not save this turn.", "off the record"]


def _contents():
    if not os.path.exists(n3memory.DB_PATH):
        return []
    c = get_connection(n3memory.DB_PATH)
    try:
        return [r["content"] for r in get_all_memories(c)]
    finally:
        c.close()


def _stdin(monkeypatch, payload):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))


def _submit(monkeypatch, capsys, prompt, **extra):
    _stdin(monkeypatch, {"session_id": SID, "prompt": prompt, **extra})
    rc = n3memory.cmd_hook_submit()
    return rc, capsys.readouterr().out


def _stop(monkeypatch, msg):
    _stdin(monkeypatch, {"session_id": SID, "last_assistant_message": msg})
    return n3memory.cmd_save_claude_turn()


def _audit_text(isolate):
    p = isolate["mem"] / "audit.log"
    return p.read_text(encoding="utf-8") if p.exists() else ""


@pytest.mark.parametrize("prompt", REFUSALS)
def test_refusal_drops_prompt_and_same_turn_reply(monkeypatch, capsys, prompt):
    rc, out = _submit(monkeypatch, capsys, prompt)
    assert rc == 0 and "excluded from memory" in out and prompt not in out
    assert _stop(monkeypatch, "reply of the refused turn") == 0
    assert _contents() == []
    # the reply is not completed by the next prompt either
    _submit(monkeypatch, capsys, "next question", last_assistant_message="reply of the refused turn")
    assert all("refused turn" not in c for c in _contents())
    assert any("next question" in c for c in _contents())


def test_secret_in_prompt_dropped(monkeypatch, capsys):
    rc, out = _submit(monkeypatch, capsys, f"my key is {FAKE_KEY}")
    assert "excluded" in out and FAKE_KEY not in out
    assert _contents() == []


def test_secret_only_in_reply_not_saved_nor_completed(monkeypatch, capsys):
    _submit(monkeypatch, capsys, "show config")
    assert _stop(monkeypatch, f"api_key: {FAKE_KEY}") == 0
    assert all(FAKE_KEY not in c for c in _contents())
    rc, out = _submit(monkeypatch, capsys, "thanks", last_assistant_message=f"api_key: {FAKE_KEY}")
    assert all(FAKE_KEY not in c for c in _contents())
    assert "excluded" in out


def test_secret_in_transcript_prev_reply_not_completed(monkeypatch, capsys, tmp_path):
    t = tmp_path / "t.jsonl"
    lines = [{"type": "user", "message": {"role": "user", "content": "q1"}},
             {"type": "assistant", "message": {"role": "assistant",
                                               "content": [{"type": "text", "text": f"password: hunter2hunter2"}]}}]
    t.write_text("\n".join(json.dumps(l) for l in lines), encoding="utf-8")
    _submit(monkeypatch, capsys, "q1")
    _submit(monkeypatch, capsys, "q2", transcript_path=str(t))
    assert all("hunter2" not in c for c in _contents())


@pytest.mark.parametrize("text", [
    '{"api_key": "abcd1234efgh"}', "password: `Zx9!kLm2pQ`", "Bearer abcdefghijklmnop1234",
    "-----BEGIN RSA PRIVATE KEY-----", "パスワード：Qw3rty!9xz",
    "password: Tr0ub4dor", "password: hunterHunter", "secret: correcthorsebatterystaple"])
def test_credential_forms_detected(text):
    assert exclusion.has_secrets(text)


def test_nested_event_values_detected():
    assert exclusion.payload_has_secrets({"a": {"b": [{"password": "Zx9kLm2pQw"}]}})


@pytest.mark.parametrize("text", [
    "API key: 環境変数から読みます", "api_key = os.environ['API_KEY']", "password: xxxxxx", "token: $TOKEN",
    "この関数は結果を保存しないで返すように直して", "Why does the hook never save the reply when the server is down?",
    "ok", "はい", "保存処理を実装してください",
    "the password: required field is missing", "api_key: string in the OpenAPI schema", "例: `password: sunshine`"])
def test_ordinary_text_not_excluded(text):
    assert not exclusion.prompt_excluded(text)


def test_ordinary_turn_still_saved(monkeypatch, capsys):
    _submit(monkeypatch, capsys, "ok")
    _stop(monkeypatch, "done")
    assert len(_contents()) == 2


def test_hook_entries_write_no_audit_for_excluded(monkeypatch, isolate):
    monkeypatch.setattr(n3mc_hook, "_run", lambda flag, raw: 0)
    monkeypatch.setattr(n3mc_stop_hook, "_run", lambda flag, raw=None: 0)
    _stdin(monkeypatch, {"session_id": SID, "prompt": "この会話の保存はやめてください"})
    n3mc_hook.main()
    _stdin(monkeypatch, {"session_id": SID, "last_assistant_message": f"token = {FAKE_KEY}"})
    n3mc_stop_hook.main()
    assert _audit_text(isolate) == ""
    _stdin(monkeypatch, {"session_id": SID, "prompt": "hello"})
    n3mc_hook.main()
    assert "hello" in _audit_text(isolate)


def test_stop_audit_suppressed_for_marked_turn(monkeypatch, capsys, isolate):
    monkeypatch.setattr(n3mc_stop_hook, "_run", lambda flag, raw=None: 0)
    _submit(monkeypatch, capsys, "Please don’t save this reply")
    _stdin(monkeypatch, {"session_id": SID, "last_assistant_message": "plain reply"})
    n3mc_stop_hook.main()
    assert _audit_text(isolate) == ""


# --- the entry points and the helper together: audit.log, search and DB agree ----------------------

import builtins
import re

REFUSAL = "Do not save this turn."


def _texts():
    return [re.sub(r"^\[(?:user|claude)\] ", "", c) for c in _contents()]


def _hooks_in_process(monkeypatch, searched=None):
    """Run the --hook-submit / --save-claude-turn helpers in this process from the entry points."""
    def run_submit(flag, raw):
        monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
        return n3memory.cmd_hook_submit()

    def run_stop(flag, raw=None):
        if flag != "--save-claude-turn":
            return 0
        monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
        return n3memory.cmd_save_claude_turn()

    monkeypatch.setattr(n3mc_hook, "_run", run_submit)
    monkeypatch.setattr(n3mc_stop_hook, "_run", run_stop)
    if searched is not None:
        monkeypatch.setattr(n3memory, "_search_output",
                            lambda query, *a, **k: searched.append(query) or "_No relevant memories found._\n")


def _entry_submit(monkeypatch, capsys, prompt, **extra):
    _stdin(monkeypatch, {"session_id": SID, "prompt": prompt, **extra})
    n3mc_hook.main()
    return capsys.readouterr().out


def _entry_stop(monkeypatch, capsys, msg):
    _stdin(monkeypatch, {"session_id": SID, "last_assistant_message": msg})
    n3mc_stop_hook.main()
    return capsys.readouterr().out


@pytest.mark.parametrize("prompt", [
    REFUSAL,
    [{"type": "text", "text": REFUSAL}],
    json.dumps([{"type": "text", "text": REFUSAL}]),
    f"<system-reminder>app notice</system-reminder>\n{REFUSAL}",
])
def test_entry_refusal_any_prompt_form_no_audit(monkeypatch, capsys, isolate, prompt):
    searched = []
    _hooks_in_process(monkeypatch, searched)
    out = _entry_submit(monkeypatch, capsys, prompt)
    assert "excluded from memory" in out and not searched
    _entry_stop(monkeypatch, capsys, "reply of the refused turn")
    log = _audit_text(isolate)
    assert "save this turn" not in log and "refused turn" not in log
    assert _texts() == []


def test_entry_completion_of_refused_reply_not_audited(monkeypatch, capsys, isolate):
    searched = []
    _hooks_in_process(monkeypatch, searched)
    _entry_submit(monkeypatch, capsys, [{"type": "text", "text": REFUSAL}])
    _entry_submit(monkeypatch, capsys, "next question", last_assistant_message="private previous reply")
    log = _audit_text(isolate)
    assert "private previous reply" not in log
    assert "next question" in log
    for line in log.splitlines():
        rec = json.loads(line)
        assert "private previous reply" not in rec.get("raw", "")
        assert "private previous reply" not in json.dumps(rec.get("payload"))
    assert searched == ["next question"]
    assert _texts() == ["next question"]


def test_entry_credential_in_event_drops_turn(monkeypatch, capsys, isolate):
    searched = []
    _hooks_in_process(monkeypatch, searched)
    out = _entry_submit(monkeypatch, capsys, "normal question", metadata={"password": "SyntheticValue88"})
    assert "excluded from memory" in out
    _entry_stop(monkeypatch, capsys, "normal reply")
    assert not searched
    assert _texts() == []
    log = _audit_text(isolate)
    assert "SyntheticValue88" not in log and "normal question" not in log and "normal reply" not in log
    # the next ordinary turn is searched and saved
    _entry_submit(monkeypatch, capsys, "later question")
    assert searched == ["later question"] and _texts() == ["later question"]


def test_entry_credential_only_in_prev_reply(monkeypatch, capsys, isolate):
    searched = []
    _hooks_in_process(monkeypatch, searched)
    _entry_submit(monkeypatch, capsys, "first question")
    out = _entry_submit(monkeypatch, capsys, "second question",
                        last_assistant_message="password: SyntheticValue88")
    assert "excluded from memory" in out
    assert searched == ["first question", "second question"]
    assert sorted(_texts()) == ["first question", "second question"]
    log = _audit_text(isolate)
    assert "SyntheticValue88" not in log and "second question" in log


def _fail_open(monkeypatch, module, needle):
    """open() for writing in `module` raises PermissionError for paths containing `needle`; reading
    and other paths work."""
    def fake(path, mode="r", *a, **k):
        if needle in os.path.basename(str(path)) and any(c in mode for c in "wax+"):
            raise PermissionError(13, "injected", str(path))
        return builtins.open(path, mode, *a, **k)
    monkeypatch.setattr(module, "open", fake, raising=False)


def _restore_open(monkeypatch, module):
    monkeypatch.setattr(module, "open", builtins.open, raising=False)


@pytest.mark.parametrize("fail", ["marker", "turn_id"])
def test_exclusion_survives_a_failed_write(monkeypatch, capsys, isolate, fail):
    _hooks_in_process(monkeypatch, [])
    _entry_submit(monkeypatch, capsys, "q0")
    _entry_stop(monkeypatch, capsys, "a0")
    if fail == "marker":
        _fail_open(monkeypatch, exclusion, "skip_")
    else:
        _fail_open(monkeypatch, n3memory, "turn_id_")
    out = _entry_submit(monkeypatch, capsys, REFUSAL)
    assert "excluded from memory" in out and REFUSAL not in out
    _restore_open(monkeypatch, exclusion)
    _restore_open(monkeypatch, n3memory)
    _entry_stop(monkeypatch, capsys, "reply of the refused turn")
    _entry_submit(monkeypatch, capsys, "q2", last_assistant_message="reply of the refused turn")
    log = _audit_text(isolate)
    assert "refused turn" not in log and "save this turn" not in log
    assert "excluded" not in json.dumps(_texts()) and all("refused" not in c for c in _texts())
    assert sorted(_texts()) == ["a0", "q0", "q2"]
    # the failure is reported without the text
    assert any(json.loads(l).get("stage") == "exclusion_write_failed" for l in log.splitlines())


def test_exclusion_not_recorded_at_all_is_shown(monkeypatch, capsys, isolate):
    _hooks_in_process(monkeypatch, [])
    _fail_open(monkeypatch, exclusion, "skip_")
    _fail_open(monkeypatch, n3memory, "turn_id_")
    out = _entry_submit(monkeypatch, capsys, REFUSAL)
    assert "could not be recorded" in out and REFUSAL not in out
