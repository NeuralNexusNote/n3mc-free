"""Locations of the N3MC data folder (outside the repository) and helpers for child processes."""

import os
import sys
from pathlib import Path


def _resolve_home() -> str:
    env = os.environ.get("N3MC_HOME")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    return os.path.join(os.path.expanduser("~"), ".n3mc")


HOME_DIR = _resolve_home()
MEMORY_DIR = os.path.join(HOME_DIR, ".memory")
DB_PATH = os.path.join(MEMORY_DIR, "n3memory.db")
PID_FILE = os.path.join(MEMORY_DIR, "n3mc.pid")
AUDIT_LOG = os.path.join(MEMORY_DIR, "audit.log")
CONFIG_FILE = os.path.join(HOME_DIR, "config.json")
NOTICES_FILE = os.path.join(MEMORY_DIR, "notices.json")
SERVER_LOG = os.path.join(MEMORY_DIR, "server.log")
SERVER_START_FAILED = os.path.join(MEMORY_DIR, "server_start_failed")
TURN_ID_FILE = os.path.join(MEMORY_DIR, "turn_id.txt")
# Only used to clean up after v1.3.x, which wrote the search result here.
CONTEXT_FILE = os.path.join(MEMORY_DIR, "memory_context.md")


def strip_group_other(path):
    """POSIX: take the group and other bits off ``path`` (an earlier version may have made it 0664 / 0775).
    A failing chmod is ignored."""
    if os.name == "nt":
        return
    try:
        mode = os.stat(path).st_mode & 0o777
        if mode & 0o077:
            os.chmod(path, mode & 0o700)
    except OSError:
        pass


def _private_dir(path):
    if path:
        os.makedirs(path, mode=0o700, exist_ok=True)
        strip_group_other(path)


def append_audit_line(path, line):
    """Append one line to audit.log, which only the user can read (spec 5.1, 4): the log is created 0600,
    its folder and the data folder are kept 0700, and audit.log / audit.log.1 lose group and other bits."""
    folder = os.path.dirname(path)
    if os.path.basename(folder) == ".memory":   # the data folder above .memory holds the database too
        _private_dir(os.path.dirname(folder))
    _private_dir(folder)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    strip_group_other(path)
    strip_group_other(path + ".1")


def claude_paths(project=None):
    """Project-specific Claude Code paths, resolved from the project folder (default: the cwd)."""
    base = Path(project) if project else Path(os.getcwd())
    claude_dir = base / ".claude"
    return {
        "project": str(base),
        "claude_dir": str(claude_dir),
        "rules_dir": str(claude_dir / "rules"),
        "behavior_md": str(claude_dir / "rules" / "n3mc-behavior.md"),
        "claude_md": str(claude_dir / "CLAUDE.md"),
    }


def python_cmd():
    """The command that starts a child Python: [sys.executable], plus -P on Python 3.11 and later so
    that the child does not put the current folder on sys.path (see the safe-path block at the top of
    the entry modules). -P is left out when this package itself lives in the current folder (a source
    checkout run in place), because the child could then not find the package."""
    cmd = [sys.executable]
    try:
        cwd = os.path.normcase(os.path.abspath(os.getcwd()))
        pkg_parent = os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if sys.version_info >= (3, 11) and pkg_parent != cwd:
            cmd.append("-P")
    except Exception:  # noqa: BLE001
        pass
    return cmd
