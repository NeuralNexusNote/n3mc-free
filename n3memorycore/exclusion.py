"""Explicit save refusals and credentials: the turns that must not reach audit.log, search or the DB.

Imports only the standard library and paths, so the hook entry modules can use it before anything
heavy is loaded.
"""
import hashlib
import json
import os
import re
import uuid

from .paths import MEMORY_DIR, TURN_ID_FILE

EXCLUDED_NOTICE = "This turn was excluded from memory (a save refusal or a credential was detected)."
NOT_RECORDED_NOTICE = ("The exclusion of this turn could not be recorded (the data folder could not be written), "
                       "so its reply may still be saved. Check that the N3MC data folder is writable.")
# The turn_id of an excluded turn starts with this, so the turn_id file alone tells every later
# process that the turn is excluded (the skip_ marker file is the second record of the same fact).
EXCLUDED_TURN_PREFIX = "skip-"
# Input the user did not type (§4.5 "Skip system inputs").
SYSTEM_PROMPT_PREFIXES = ("<task-notification>", "<agent-message from=", "<system-reminder>")
# Keys of a UserPromptSubmit event that carry the previous turn's reply, not the current turn.
PREV_REPLY_KEYS = ("last_assistant_message",)

_JA_REQUEST_END = r"(?=[。！!？?、,\s]*$|[。！!？?\r\n\u0085  ])"
_NO_SAVE = re.compile(
    r"(?:保存|記録|記憶)(?:を|は)?(?:しないで(?:ください)?|しなくて(?:も)?(?:いい|よい|大丈夫)|禁止|不要|やめて(?:ください)?|止めて(?:ください)?)"
    + _JA_REQUEST_END + "|"
    + r"(?:(?:記憶に|メモリに)残さないで|覚えないで)(?:ください)?" + _JA_REQUEST_END + "|"
    + r"(?:^|[.!?\r\n\u0085  ]\s*)(?:please\s+)?(?:do not|don['’]t|never)\s+"
    r"(?:save|store|record|remember)\s+(?:(?:this|that)(?:\s+(?:reply|message|turn|conversation|chat))?|anything|our conversation|my (?:message|reply))"
    r"(?:\s+(?:in|to)\s+memory)?(?=\s*(?:[.!?,;\r\n\u0085  ]|$))|"
    r"(?:off the record|do not add (?:this|that) to memory)", re.I)
_SECRETS = re.compile(
    r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----|"
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|"
    r"github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|"
    r"AIza[0-9A-Za-z_-]{30,})\b|"
    r"\bBearer\s+[A-Za-z0-9._~+/-]{16,}\b", re.I)
_CREDENTIAL_ASSIGNMENT = re.compile(
    r"(?:\b(?:api[_ -]?key|access[_ -]?token|secret|password|passwd)|"
    r"パスワード|秘密鍵|認証トークン)[\"']?\s*[:=：]\s*[\"'`]?(\S+?)(?=[\"'`;,}\]\s]|$)", re.I)


def is_save_refusal(text):
    return bool(text) and bool(_NO_SAVE.search(text))


def has_secrets(text):
    if not text:
        return False
    if _SECRETS.search(text):
        return True
    for match in _CREDENTIAL_ASSIGNMENT.finditer(text):
        value = match.group(1).strip("\"'`")
        if re.match(r"(?:os\.(?:environ|getenv)|getenv\(|process\.env\b|\$|%|<|環境変数)", value, re.I):
            continue
        if re.fullmatch(r"(?:x+|\*+|your[_-]?[a-z_-]+|placeholder|dummy|example|changeme)", value, re.I):
            continue
        # A plain word ("required", "string", "sunshine") describes a field; it is not a secret. A
        # secret-looking value has a digit or a symbol, mixes cases inside the word, or is long.
        if re.fullmatch(r"[A-Za-z]+", value) and len(value) < 16 and (value.islower() or value.isupper()
                                                                       or value.istitle()):
            continue
        if len(value) >= 6 and re.fullmatch(r"[A-Za-z0-9_./+~!@#$%^&*()=:-]+", value):
            return True
    return False


def strings(value):
    """Every string in a JSON value; a key/value pair is also yielded joined, so a nested
    {"password": "..."} is seen like `password: ...`."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, str):
                yield f"{key}: {item}"
            yield str(key)
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def payload_has_secrets(payload):
    return any(has_secrets(s) for s in strings(payload))


def marker_path(session_id, turn_id):
    key = hashlib.sha256(f"{session_id or ''}\0{turn_id or ''}".encode("utf-8", "surrogatepass")).hexdigest()
    return os.path.join(MEMORY_DIR, f"skip_{key}")


def new_excluded_turn_id():
    return EXCLUDED_TURN_PREFIX + str(uuid.uuid4())


def is_marked(session_id, turn_id):
    """The turn is excluded: its turn_id says so, or its skip_ marker exists. Without a turn_id the
    marker of the empty turn_id is checked (written only when the turn_id file could not be)."""
    if turn_id and str(turn_id).startswith(EXCLUDED_TURN_PREFIX):
        return True
    return os.path.exists(marker_path(session_id, turn_id or ""))


def mark(session_id, turn_id):
    """Create the skip_ marker. Returns False when it could not be written."""
    try:
        os.makedirs(MEMORY_DIR, exist_ok=True)
        with open(marker_path(session_id, turn_id or ""), "a", encoding="utf-8"):
            pass
        return True
    except OSError:
        return False


def turn_id_file(session_id):
    if session_id:
        sid = str(session_id)
        safe = re.sub(r"[^a-zA-Z0-9_-]", "_", sid)[:64]
        if safe != sid:  # changed or cut: two ids could share the name, so add a hash of the whole id
            safe += "-" + hashlib.sha256(sid.encode("utf-8", "surrogatepass")).hexdigest()[:16]
        return os.path.join(MEMORY_DIR, f"turn_id_{safe}.txt")
    return TURN_ID_FILE


def read_turn_id(session_id):
    try:
        with open(turn_id_file(session_id), "r", encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def prompt_excluded(prompt_text):
    """A user prompt that must be dropped whole: an explicit save refusal or a credential."""
    return is_save_refusal(prompt_text) or has_secrets(prompt_text)


# --- the user's text of an event, the same way for the entry point and for --hook-submit -------------

def strip_images(payload):
    """The text of a message: a string as it is; of a multimodal array, the `text` of its text parts
    (and plain-string parts) joined with a newline; anything else gives ""."""
    if payload is None:
        return ""
    if isinstance(payload, str):
        return payload
    if isinstance(payload, list):
        parts = []
        for p in payload:
            if isinstance(p, str):
                parts.append(p)
            elif isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str):
                parts.append(p["text"])
        return "\n".join(parts)
    return ""


def extract_text(prompt):
    """The text of a prompt; a string is a multimodal array only when it parses as a non-empty JSON
    array of objects that all have a string `type`."""
    if prompt is None:
        return ""
    if isinstance(prompt, list):
        return strip_images(prompt)
    if not isinstance(prompt, str):
        return ""
    s = prompt.strip()
    if s.startswith("["):
        try:
            arr = json.loads(s)
        except ValueError:
            return prompt
        if (isinstance(arr, list) and arr
                and all(isinstance(x, dict) and isinstance(x.get("type"), str) for x in arr)):
            return strip_images(arr)
    return prompt


def user_prompt_text(text):
    """The user's own text, or None for a system input to skip (leading <system-reminder> blocks removed)."""
    if text is None:
        return None
    s = text.strip()
    if s.startswith("<system-reminder>"):
        while s.startswith("<system-reminder>"):
            end = s.find("</system-reminder>")
            if end < 0:
                return None
            s = s[end + len("</system-reminder>"):].lstrip()
        rest = s.strip()
        if not rest or rest.startswith(SYSTEM_PROMPT_PREFIXES):
            return None
        return rest
    if s.startswith(SYSTEM_PROMPT_PREFIXES):
        return None
    return text


def event_prompt(payload):
    prompt = payload.get("prompt")
    return payload.get("message") if prompt is None else prompt


def event_text(payload):
    """The user's text of a UserPromptSubmit event as --hook-submit saves and searches it (None: a system input)."""
    raw_text = extract_text(event_prompt(payload))
    return user_prompt_text(raw_text) if raw_text.strip() else raw_text


_UNSET = object()


def current_event_excluded(payload, text=_UNSET):
    """The current turn of a UserPromptSubmit event must be dropped whole: the user's text is a save
    refusal or holds a credential, or another string of the event (not the previous reply it may
    carry, see prev_reply_excluded) holds a credential."""
    if text is _UNSET:
        text = event_text(payload)
    if text is not None and prompt_excluded(text):
        return True
    return payload_has_secrets({k: v for k, v in payload.items() if k not in PREV_REPLY_KEYS})


def prev_reply_excluded(payload):
    """The previous reply carried by the event must not be kept: its turn was excluded, or it holds a credential."""
    if all(payload.get(k) is None for k in PREV_REPLY_KEYS):
        return False
    sid = payload.get("session_id") or None
    return is_marked(sid, read_turn_id(sid)) or any(payload_has_secrets(payload.get(k)) for k in PREV_REPLY_KEYS)


def without_prev_reply(payload):
    return {k: v for k, v in payload.items() if k not in PREV_REPLY_KEYS}
