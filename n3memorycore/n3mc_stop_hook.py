"""Stop hook entry: write the audit log first, then `--save-claude-turn` and `--stop`."""
import os as _os
import sys as _sys

if __name__ == "__main__":
    # Safe import path. Started as `python -m <package>.<module>`, Python has put the current folder
    # first on sys.path, so a file there named like a module imported below would run inside this
    # program. Drop that entry, unless this package itself lives in the current folder (a source
    # checkout run in place). Nothing else may be imported before this block.
    try:
        _cwd = _os.path.normcase(_os.path.abspath(_os.getcwd()))
        _pkg_parent = _os.path.normcase(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
        if _sys.path and _os.path.normcase(_os.path.abspath(_sys.path[0])) == _cwd and _pkg_parent != _cwd:
            del _sys.path[0]
    except Exception:  # noqa: BLE001
        pass

# UTF-8 on stdin/stdout/stderr, before the first sys.stdin.read() (see n3mc_hook.py).
for _stream_name in ("stdin", "stdout", "stderr"):
    _s = getattr(_sys, _stream_name, None)
    if _s is not None and hasattr(_s, "reconfigure"):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass

import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

from . import exclusion  # noqa: E402
from .paths import AUDIT_LOG, python_cmd  # noqa: E402

HOOK_NAME = "Stop"


def _write_audit(record):
    try:
        folder = _os.path.dirname(AUDIT_LOG)
        if folder:
            _os.makedirs(folder, exist_ok=True)
        with open(AUDIT_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=True) + "\n")
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: audit.log could not be written ({type(e).__name__}: {e})", file=sys.stderr)


def _reply_excluded(event):
    """The reply of an excluded turn, or a reply that holds a credential, is left out of everything."""
    if not isinstance(event, dict):
        return False
    memory_dir = _os.path.dirname(AUDIT_LOG)
    session_id = event.get("session_id") or ""
    turn_id = exclusion.read_turn_id(memory_dir, session_id)
    if turn_id and exclusion.is_turn_excluded(memory_dir, session_id, turn_id):
        return True
    if not turn_id and exclusion.is_turn_excluded(memory_dir, session_id, ""):
        return True
    reply = event.get("last_assistant_message")
    text = exclusion.extract_text(reply) if reply is not None else ""
    return bool(text) and exclusion.text_excluded(text)


def main():
    raw_text = sys.stdin.read()
    try:
        event = json.loads(raw_text)
        payload = event
    except ValueError:
        event = None
        payload = {"raw": raw_text}

    try:
        excluded = _reply_excluded(event)
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: exclusion check failed ({type(e).__name__}: {e})", file=sys.stderr)
        excluded = False

    rc = 0
    if not excluded:
        _write_audit({
            "ts": datetime.now(timezone.utc).isoformat(),
            "hook": HOOK_NAME,
            "raw": raw_text[:4096],
            "payload": payload,
        })
        proc = subprocess.run(
            [*python_cmd(), "-m", "n3memorycore.n3memory", "--save-claude-turn"],
            input=raw_text.encode("utf-8", "replace"),
        )
        rc = proc.returncode
    subprocess.run(
        [*python_cmd(), "-m", "n3memorycore.n3memory", "--stop"],
        stdin=subprocess.DEVNULL,
    )
    return rc


if __name__ == "__main__":
    sys.exit(main())
