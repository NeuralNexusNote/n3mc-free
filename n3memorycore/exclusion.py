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
    "|この件|その件|本件|今の"
)
_JP_SUBJECT_RE = re.compile(rf"(?:{_JP_SUBJECT})(?:は|を|も)")
_JP_REQUEST_TAIL = r"(?:ください|下さい|くれ|ほしい|欲しい|ね|よ)?"
_JP_REFUSE = (
    r"(?:やめて(?:ください|下さい|くれ|ほしい|欲しい)?|しないで(?:ください|下さい|くれ|ほしい|欲しい|ね|よ)?"
    r"|してほしくない|しないでほしい|はいらない|は不要(?:です)?|不要(?:です)?|禁止)"
)
_JP_END = r"(?=$|[\s。.!！?？、,」])"
# A bare "記録しないで" with no subject that points at the conversation, followed by "、" and another
# instruction ("ログは記録しないで、標準出力に出して"), is about something else.
_JP_BARE_REFUSAL = 1
# "保存もしないで" / "保存はやめて" far from its subject ("この件は内緒にして、保存もしないで"): a refusal only when
# a subject that points at the conversation comes earlier in the same sentence, or when nothing comes before
# it in the sentence ("保存はやめてください").
_JP_SUBJECT_EARLIER = 4
_JP_PATTERNS = [
    re.compile(rf"(?:{_JP_SUBJECT})(?:の|を|は|も)?(?:保存|記録|記憶|メモリ)(?:は|を|も)?{_JP_REFUSE}{_JP_END}"),
    re.compile(rf"(?:覚えないで|覚えておかないで|記憶しないで|記録しないで){_JP_REQUEST_TAIL}{_JP_END}"),
    re.compile(
        r"(?<![「『\"'“‘`])(?:オフレコ|ここだけの話)"
        rf"(?:で|だ|です|なんだ|に(?:して|で)|(?:ね|よ)?{_JP_END})"
    ),
    re.compile(rf"(?:{_JP_SUBJECT})(?:は|を|も)?(?:覚えなくて(?:いい|もいい|よい|結構)|忘れて(?:ください|下さい)?){_JP_END}"),
    re.compile(rf"(?:保存|記録|記憶)(?:も|は|を)?(?:しないで|やめて){_JP_REQUEST_TAIL}{_JP_END}"),
    re.compile(
        rf"(?:{_JP_SUBJECT})(?:の|を|は|も)?(?:メモリ|記憶|記録)(?:に|へ|には|にも)"
        rf"(?:残さないで|入れないで){_JP_REQUEST_TAIL}{_JP_END}"
    ),
]
_JP_REQUEST_ONLY_RE = re.compile(r"^[、,]\s*(?:お願い(?:します|しますね|ね)?|頼む|頼みます|よろしく(?:お願いします)?)?\s*(?:[。！？!?\n]|$)")
_EN_LEAD = r"(?:^|[.!?\n;:,]\s*)(?:(?:please|kindly|and|also|just|now)\s+)*"
_EN_PATTERNS = [
    re.compile(
        _EN_LEAD
        + r"(?:do\s*n't|do\s+not|never|stop)\s+(?:saving|recording|remembering|storing|logging|save|record|remember|store|log)\s+"
        r"(?:this|that|these|those|it|my|our|any|anything|the)"
        r"(?:\s+(?:conversation|chat|message|messages|reply|response|session|exchange|part))?"
        r"(?:\s+(?:in|to|into)\s+(?:your\s+|the\s+)?(?:memory|memories))?"
        r"(?:\s*,?\s*please)?\s*(?=$|[.!?;:\n])",
        re.I,
    ),
    re.compile(r"(?<!['\"“‘`])\boff\s+the\s+record\b(?!['\"”’`]|\s+means?\b)", re.I),
    # "Please forget what I just said" (not "Don't forget that ...", not "forget this bug, ...")
    re.compile(
        _EN_LEAD
        + r"forget\s+(?:this|that|it|what\s+i\s+(?:just\s+)?said)"
        r"(?:\s+(?:conversation|chat|message|reply))?(?:\s*,?\s*please)?\s*(?=$|[.!?;:\n])",
        re.I,
    ),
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
    for i, p in enumerate(_JP_PATTERNS):
        for m in p.finditer(t):
            if _jp_not_a_refusal(t, m.end()):
                continue
            if i in (_JP_BARE_REFUSAL, _JP_SUBJECT_EARLIER):
                before = _jp_sentence_before(t, m.start())
                has_subject = bool(_JP_SUBJECT_RE.search(before))
                # "保存はやめてください" alone is a refusal; "変更は保存しないでね" is about something else
                if i == _JP_SUBJECT_EARLIER and not has_subject and before.strip():
                    continue
                rest = t[m.end():]
                if (i == _JP_BARE_REFUSAL and not has_subject and rest[:1] in ("、", ",")
                        and not _JP_REQUEST_ONLY_RE.match(rest)):
                    continue
            return True
    return any(p.search(t) for p in _EN_PATTERNS)


# A Japanese refusal phrase that is reported speech (「…しないでほしい、とユーザーに言われたら」) or part of a
# request about code (「保存しないで、…返すように直して」) is not a refusal of this conversation.
_JP_REPORTED_RE = re.compile(r"^[、,]?\s*(?:と|って)")
_JP_SENTENCE_END_RE = re.compile(r"[。！？!?\n]")


def _jp_sentence_before(text, start):
    """The part of the sentence that comes before position start."""
    head = text[:start]
    m = None
    for m in _JP_SENTENCE_END_RE.finditer(head):
        pass
    return head[m.end():] if m else head


def _jp_not_a_refusal(text, end):
    rest = text[end:]
    if _JP_REPORTED_RE.match(rest):
        return True
    m = _JP_SENTENCE_END_RE.search(rest)
    return "ように" in (rest[: m.start()] if m else rest)


# ---------------------------------------------------------------- credentials

_PRIVATE_KEY_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
_TOKEN_RES = [
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{20,}"),
    re.compile(r"\bglpat-[A-Za-z0-9_\-]{20,}"),
]
_BEARER_RE = re.compile(r"\bBearer\s+([A-Za-z0-9._~+/\-]{16,}=*)")
_ASSIGN_RE = re.compile(
    r"(?<![A-Za-z0-9])[\"'`]?"
    r"(api[_-]?key|access[_-]?token|auth[_-]?token|secret(?:[_-]?access)?(?:[_-]?key)?|client[_-]?secret|password|passwd|token|パスワード|暗証番号)"
    r"[\"'`]?\s*[:=：＝]\s*[\"'`]?([^\s\"'`,;}\]]+)",
    re.I,
)
# <scheme>://<user>:<password>@<host>
_URL_PASSWORD_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9+.\-]*://[^\s:/@]+:([^\s/@]+)@[^\s/@]+")
_DUMMY_RE = re.compile(r"^(?:[xX*•・.\-_#]{4,}|<.*>|\{\{.*\}\}|\$\{?.*|%.*%|\.\.\.)$")


def _same_char(s):
    return len(set(s)) <= 1


_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
# A code expression, not a password: a call or a subscript (hash_password(pw), token_response[, Optional[str),
# a dotted name (settings.SECRET_KEY, args.password), or a literal None/null/True/False/undefined in an
# argument list (None):, None,).
_CALL_OR_INDEX_RE = re.compile(rf"^{_IDENT}(?:\.{_IDENT})*[(\[]")
_DOTTED_RE = re.compile(rf"^{_IDENT}(?:\.{_IDENT})+[,):]*$")
_LITERAL_RE = re.compile(r"^(?:None|null|True|False|undefined)[):,]")
_UPPER_NAME_RE = re.compile(r"^[A-Z_]+$")
_JP_TEXT_RE = re.compile(r"[぀-ヿ㐀-䶿一-鿿]")


def _key_norm(s):
    return re.sub(r"[_\-]", "", s or "").lower()


def _is_code_or_text(v, key=None):
    """True for a value that is code, a placeholder name or a sentence rather than a secret."""
    if _CALL_OR_INDEX_RE.match(v) or _DOTTED_RE.match(v) or _LITERAL_RE.match(v):
        return True
    if key and _key_norm(v.rstrip(",):;")) == _key_norm(key):
        return True
    if _UPPER_NAME_RE.match(v):
        return True
    return bool(_JP_TEXT_RE.search(v))


def _looks_secret(value, key=None):
    v = value.strip()
    if len(v) < 6:
        return False
    if _DUMMY_RE.match(v) or _same_char(v):
        return False
    low = v.lower()
    if low.startswith(("os.environ", "process.env", "getenv", "env[", "env.")) or "environ" in low and "(" in low:
        return False
    if re.search(r"getenv\s*\(|environ\b|process\.env\b|\$env:", low):
        return False
    if _is_code_or_text(v, key):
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
        if _looks_secret(m.group(2), m.group(1)):
            return True
    for m in _URL_PASSWORD_RE.finditer(text):
        if _looks_secret(m.group(1)):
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
    """The rule for a reply (this turn's, or a previous one from the transcript): a credential drops it.
    A save refusal is a rule for the user's prompt only, so a reply that talks about saving is kept."""
    return has_credential(text)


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


def reply_excluded(memory_dir, session_id, reply):
    """The one rule for a reply (Stop, the entry point's audit line, the completion in --hook-submit).

    The reply belongs to the turn named in turn_id_<session>.txt (the empty turn_id when there is no
    file, which is what record_exclusion marks when it could not write the file); it is left out when
    that turn is excluded, or when its text (a string or an array of text parts) holds a credential."""
    turn_id = read_turn_id(memory_dir, session_id)
    if is_turn_excluded(memory_dir, session_id, turn_id):
        return True
    text = extract_text(reply) if reply is not None else ""
    return bool(text) and text_excluded(text)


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
