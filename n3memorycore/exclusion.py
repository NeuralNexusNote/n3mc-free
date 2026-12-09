"""Save refusals and credentials: turns that must never reach the audit log, the search or the DB.

Standard library only (this module is imported by the hook entry points before anything else).
"""

import hashlib
import json
import os
import re
import time
import uuid

SYSTEM_PROMPT_PREFIXES = ("<task-notification>", "<agent-message from=", "<system-reminder>")

EXCLUDED_NOTICE = "This turn was excluded from memory (a save refusal or a credential was detected)."
EXCLUSION_UNRECORDED_NOTICE = (
    "The exclusion of this turn could not be recorded (the data folder could not be written), "
    "so its reply may still be saved. Check that the N3MC data folder is writable."
)

_REMINDER_OPEN = "<system-reminder>"
_REMINDER_CLOSE = "</system-reminder>"


# ---------------------------------------------------------------- extracting the user's text

def strip_images(payload):
    """Text of a multimodal prompt: the "text" parts and plain strings, joined by newlines."""
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list):
        return ""
    parts = []
    for part in payload:
        if isinstance(part, str):
            parts.append(part)
        elif isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
            parts.append(part["text"])
    return "\n".join(p for p in parts if p)


def _is_multimodal_list(value):
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(isinstance(p, dict) and isinstance(p.get("type"), str) for p in value)
    )


def extract_text(prompt):
    """The user's text. A JSON array of typed parts (images + text) is reduced to its text parts;
    anything else that merely parses as JSON is the user's own text and is returned as typed."""
    if prompt is None:
        return ""
    if isinstance(prompt, list):
        return strip_images(prompt) if _is_multimodal_list(prompt) else ""
    if not isinstance(prompt, str):
        return ""
    stripped = prompt.strip()
    if stripped.startswith("["):
        try:
            data = json.loads(stripped)
        except ValueError:
            return prompt
        if _is_multimodal_list(data):
            return strip_images(data)
    return prompt


def strip_leading_reminders(text):
    """Remove the <system-reminder> blocks at the start. Without a closing tag the text is returned as is."""
    t = (text or "").lstrip()
    if not t.startswith(_REMINDER_OPEN):
        return text
    while t.startswith(_REMINDER_OPEN):
        end = t.find(_REMINDER_CLOSE)
        if end < 0:
            return text
        t = t[end + len(_REMINDER_CLOSE):].lstrip()
    return t.strip()


def user_prompt_text(event):
    """The user's own sentence in a UserPromptSubmit event (prompt, or message as its alias)."""
    if not isinstance(event, dict):
        return ""
    raw = event.get("prompt")
    if raw is None:
        raw = event.get("message")
    return strip_leading_reminders(extract_text(raw))


# ---------------------------------------------------------------- save refusals

_LINE_BREAKS_RE = re.compile("[  \u0085\x0b\x0c\x1c\x1d\x1e]")

_JP_SUBJECT = (
    "会話|やり取り|やりとり|内容|発言|返答|回答|メッセージ|話|これ|それ|ここ|以降|今回|やりとりの内容"
)
_JP_REFUSE = (
    r"(?:やめて(?:ください|下さい|くれ|ほしい|欲しい)?|しないで(?:ください|下さい|くれ|ほしい|欲しい|ね|よ)?"
    r"|してほしくない|しないでほしい|はいらない|は不要(?:です)?|禁止)"
)
_JP_END = r"(?=$|[\s。.!！?？、,」])"
_JP_PATTERNS = [
    re.compile(rf"(?:{_JP_SUBJECT})(?:の|を|は|も)?(?:保存|記録|記憶|メモリ)(?:は|を|も)?{_JP_REFUSE}{_JP_END}"),
    re.compile(rf"(?:覚えないで|覚えておかないで|記憶しないで|記録しないで)(?:ください|下さい|くれ|ほしい|ね|よ)?{_JP_END}"),
    re.compile(r"(?:オフレコ|ここだけの話)"),
    re.compile(rf"(?:{_JP_SUBJECT})(?:は|を|も)?(?:覚えなくて(?:いい|もいい|よい|結構)|忘れて(?:ください|下さい)?){_JP_END}"),
]
_EN_LEAD = r"(?:^|[.!?\n;:,]\s*)(?:(?:please|kindly|and|also|just|now)\s+)*"
_EN_PATTERNS = [
    re.compile(
        _EN_LEAD
        + r"(?:do\s*n't|do\s+not|never|stop)\s+(?:saving|recording|remembering|storing|logging|save|record|remember|store|log)\s+"
        r"(?:this|that|these|those|it|my|our|any|anything|the\s+(?:conversation|chat|message|reply|response|session))\b",
        re.I,
    ),
    re.compile(r"\boff\s+the\s+record\b", re.I),
    re.compile(
        r"\b(?:i|we)\s+(?:do\s*n't|do\s+not)\s+want\s+(?:this|that|it|the\s+(?:conversation|chat|message|reply|response))\s+"
        r"(?:to\s+be\s+)?(?:saved|recorded|remembered|stored|logged)\b",
        re.I,
    ),
]


def _normalize_for_refusal(text):
    t = _LINE_BREAKS_RE.sub("\n", text or "")
    return t.replace("’", "'").replace("‘", "'").replace("ʼ", "'")


def is_save_refusal(text):
    """True when the text asks that this conversation not be saved (not when it merely talks about saving)."""
    t = _normalize_for_refusal(text)
    if not t.strip():
        return False
    return any(p.search(t) for p in _JP_PATTERNS) or any(p.search(t) for p in _EN_PATTERNS)


# ---------------------------------------------------------------- credentials

_PRIVATE_KEY_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
_TOKEN_RES = [
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
]
_BEARER_RE = re.compile(r"\bBearer\s+([A-Za-z0-9._~+/\-]{16,}=*)")
_ASSIGN_RE = re.compile(
    r"(?<![A-Za-z0-9])[\"'`]?"
    r"(api[_-]?key|access[_-]?token|auth[_-]?token|secret(?:[_-]?key)?|client[_-]?secret|password|passwd|パスワード|暗証番号)"
    r"[\"'`]?\s*[:=：＝]\s*[\"'`]?([^\s\"'`,;}\]]+)",
    re.I,
)
_DUMMY_RE = re.compile(r"^(?:[xX*•・.\-_#]{4,}|<.*>|\{\{.*\}\}|\$\{?.*|%.*%|\.\.\.)$")


def _same_char(s):
    return len(set(s)) <= 1


def _looks_secret(value):
    v = value.strip()
    if len(v) < 6:
        return False
    if _DUMMY_RE.match(v) or _same_char(v):
        return False
    low = v.lower()
    if low.startswith(("os.environ", "process.env", "getenv", "env[", "env.")) or "environ" in low and "(" in low:
        return False
    if any(c.isdigit() for c in v):
        return True
    if any(not c.isalnum() for c in v):
        return True
    has_lower = any(c.islower() for c in v)
    has_upper = any(c.isupper() for c in v)
    if has_lower and has_upper and not (v[0].isupper() and v[1:].islower()):
        return True
    return len(v) >= 16


def has_credential(text):
    if not text or not isinstance(text, str):
        return False
    if _PRIVATE_KEY_RE.search(text):
        return True
    for rx in _TOKEN_RES:
        for m in rx.finditer(text):
            body = m.group(0)
            if not _same_char(body.split("-", 1)[-1].split("_")[-1]):
                return True
    for m in _BEARER_RE.finditer(text):
        if _looks_secret(m.group(1)) or len(m.group(1)) >= 16:
            return True
    for m in _ASSIGN_RE.finditer(text):
        if _looks_secret(m.group(2)):
            return True
    return False


def iter_strings(obj):
    """Every string in a nested structure: values, and the keys of nested objects."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                yield k
            yield from iter_strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from iter_strings(v)


def _event_pair_strings(obj):
    """key=value strings for nested objects, so that {"password": "Abc123xyz"} is seen as an assignment."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and isinstance(k, str):
                yield f'"{k}": "{v}"'
            else:
                yield from _event_pair_strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _event_pair_strings(v)


def event_has_credential(event, skip_keys=("last_assistant_message",)):
    """A credential in any string of the event, except the keys in skip_keys (the previous reply)."""
    if not isinstance(event, dict):
        return has_credential(event) if isinstance(event, str) else False
    rest = {k: v for k, v in event.items() if k not in skip_keys}
    for s in iter_strings(rest):
        if has_credential(s):
            return True
    return any(has_credential(s) for s in _event_pair_strings(rest))


def text_excluded(text):
    """The same two rules for any single text (a reply, a previous reply from the transcript)."""
    return is_save_refusal(text) or has_credential(text)


def prompt_excluded(event):
    """UserPromptSubmit: True when this turn must be left out entirely."""
    return is_save_refusal(user_prompt_text(event)) or has_credential(user_prompt_text(event)) or event_has_credential(event)


# ---------------------------------------------------------------- recording an exclusion on disk

def safe_session(session_id):
    sid = session_id or ""
    safe = re.sub(r"[^a-zA-Z0-9_-]", "_", sid)[:64]
    if safe != sid:
        safe += "-" + hashlib.sha256(sid.encode("utf-8", "replace")).hexdigest()[:16]
    return safe


def turn_id_path(memory_dir, session_id):
    if not session_id:
        return os.path.join(memory_dir, "turn_id.txt")
    return os.path.join(memory_dir, f"turn_id_{safe_session(session_id)}.txt")


def _marker_path(memory_dir, session_id, turn_id):
    h = hashlib.sha256(((session_id or "") + "\0" + (turn_id or "")).encode("utf-8", "replace")).hexdigest()
    return os.path.join(memory_dir, f"skip_{h}")


def read_turn_id(memory_dir, session_id):
    try:
        with open(turn_id_path(memory_dir, session_id), "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def write_turn_id(memory_dir, session_id, turn_id):
    """Atomic write (a temporary file in the same folder, then os.replace)."""
    path = turn_id_path(memory_dir, session_id)
    os.makedirs(memory_dir, exist_ok=True)
    tmp = f"{path}.{uuid.uuid4().hex}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(turn_id)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def is_turn_excluded(memory_dir, session_id, turn_id):
    if turn_id and turn_id.startswith("skip-"):
        return True
    return os.path.exists(_marker_path(memory_dir, session_id, turn_id))


def record_exclusion(memory_dir, session_id):
    """Remember on disk that this turn is excluded, so the reply (another process, later) is left out too.
    Returns {"turn_id", "turn_id_written", "marker_written", "previous_turn_marked", "recorded"}."""
    previous = read_turn_id(memory_dir, session_id)
    turn_id = "skip-" + str(uuid.uuid4())
    info = {"turn_id": turn_id, "turn_id_written": False, "marker_written": False, "previous_turn_marked": False}
    try:
        write_turn_id(memory_dir, session_id, turn_id)
        info["turn_id_written"] = True
    except OSError:
        pass
    target = turn_id if info["turn_id_written"] else previous
    try:
        os.makedirs(memory_dir, exist_ok=True)
        with open(_marker_path(memory_dir, session_id, target), "w", encoding="utf-8"):
            pass
        info["marker_written"] = True
        info["previous_turn_marked"] = not info["turn_id_written"]
    except OSError:
        pass
    info["recorded"] = info["turn_id_written"] or info["marker_written"]
    return info


def cleanup_skip_files(memory_dir, days=30):
    cutoff = time.time() - days * 86400
    try:
        names = os.listdir(memory_dir)
    except OSError:
        return 0
    removed = 0
    for name in names:
        if not name.startswith("skip_"):
            continue
        p = os.path.join(memory_dir, name)
        try:
            if os.path.getmtime(p) < cutoff:
                os.remove(p)
                removed += 1
        except OSError:
            pass
    return removed
