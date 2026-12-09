"""UserPromptSubmit hook entry: write the audit log first, then run `--hook-submit`."""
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

# UTF-8 on stdin/stdout/stderr (Windows cp932 would turn non-ASCII input into mojibake that is then
# saved for good). This must run before the first sys.stdin.read().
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

HOOK_NAME = "UserPromptSubmit"


def _write_audit(record):
    """Append one JSONL record. A failure goes to stderr and never stops the hook."""
    try:
        folder = _os.path.dirname(AUDIT_LOG)
        if folder:
            _os.makedirs(folder, exist_ok=True)
        with open(AUDIT_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=True) + "\n")
    except Exception as e:  # noqa: BLE001
        print(f"N3MC: audit.log could not be written ({type(e).__name__}: {e})", file=sys.stderr)


def main():
    raw_text = sys.stdin.read()
    try:
        event = json.loads(raw_text)
        payload = event
    except ValueError:
        event = None
        payload = {"raw": raw_text}
    raw_for_log = raw_text[:4096]

    excluded = False
    if isinstance(event, dict):
        try:
            excluded = exclusion.prompt_excluded(event)
            if not excluded and "last_assistant_message" in event:
                lam = event.get("last_assistant_message")
                if exclusion.reply_excluded(_os.path.dirname(AUDIT_LOG), event.get("session_id") or "", lam):
                    # the previous reply is left out of the log (it is also left out of the DB): its turn
                    # was excluded (a save refusal), or it holds a credential
                    payload = {k: v for k, v in event.items() if k != "last_assistant_message"}
                    raw_for_log = json.dumps(payload, ensure_ascii=True)[:4096]
        except Exception as e:  # noqa: BLE001
            print(f"N3MC: exclusion check failed ({type(e).__name__}: {e})", file=sys.stderr)

    if not excluded:
        _write_audit({
            "ts": datetime.now(timezone.utc).isoformat(),
            "hook": HOOK_NAME,
            "raw": raw_for_log,
            "payload": payload,
        })

    proc = subprocess.run(
        [*python_cmd(), "-m", "n3memorycore.n3memory", "--hook-submit"],
        input=raw_text.encode("utf-8", "replace"),
    )
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
