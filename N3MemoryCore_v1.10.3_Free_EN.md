# N3MemoryCore (N3MC) v1.10.3 [Immutable Memory]
> A NeuralNexusNote™ product

> **What is "Immutable Memory"?** Every save is physically committed to disk the instant it occurs — no buffering, no async writes. Even a forced kill of the process immediately after saving leaves the data intact. This is the core design principle of N3MC.
>
> **Which memory N3MC provides**: N3MC is the **conversation history** layer of the AI's memory — its long-term, episodic memory (what was said, when, and in which conversation). It keeps conversations as they happened and brings back the related moments later. It does not cover the rules that are always loaded (user settings such as CLAUDE.md) or connections to external tools.
>
> **Who is this for?** Claude Code users who want persistent, searchable memory that survives across sessions — without manually maintaining CLAUDE.md.
>
> **Tested with**: Claude Pro (claude.ai/code) on Windows 11 and Ubuntu.

## ⚠️ Disclaimer & Distribution Terms

This software and specification are provided **"AS-IS"** without warranty of any kind.

- **No Support**: The author provides no bug fixes, answers to questions, or guarantees of operation.
- **No Warranty / No Liability**: The author shall not be liable for any damages arising from use of this software, including but not limited to data loss, business interruption, or third-party claims.
- **Use at Your Own Risk**: You assume full responsibility for your use of this software.
- **Right to Change**: The author may modify or discontinue this software at any time without notice.

By using this software, you agree to the terms above.

- **License**: Apache License 2.0. See the LICENSE file for details.

> **Removal (Uninstall)**: To remove N3MemoryCore, do not delete the folder directly. Instead, ask Claude Code: "Please delete N3MemoryCore." This ensures the hook configuration is also properly removed.
> **Backup before removal**: To carry over your memories, save the following two files before deletion: `n3memory.db` (memory data) and `config.json` (contains the `owner_id` and `local_id` UUIDv4 keys). These must be kept together — without the matching keys, owner verification and environment classification will not function correctly. Save the DB with the command in "Data Backup" below, not by copying the file: while N3MC runs, the newest records can still be only in `n3memory.db-wal`.

> **For implementation questions**: While the author cannot be contacted for support, you can load this specification into Claude Code and ask questions directly — Claude Code can assist with implementation and customization.
> **For customization**: When customizing N3MemoryCore, tell Claude Code where this specification file is and say "Please update the specification too." This specification itself was created that way.

---

## Setup

### Prerequisites

| Item | Requirement |
| :--- | :--- |
| Python | 3.10 or higher |
| pip packages | `fastapi` `uvicorn` `pydantic` `sqlite-vec` `sentence-transformers` `uuid7` `psutil` (**required** — the CLI uses it to tell whether the process in the PID file is this folder's server while it is still starting; see §3 "PID file handling") |
| Claude Code | Any recent version (hook support required — configured automatically, no prior knowledge needed) |
| Git | Only for Method B (`git clone`); Method A does not use it |

### Quick Start

There are two ways to set it up. Method A, generating the code from this specification, is the primary one; Method B, installing the package, is a bonus:

**Method A: Generate from the spec (primary, recommended)**

> **Generate from this spec only (spec first)**: When generating anew from this specification, on Windows and Ubuntu alike, build the code and tests from the attached specification (the copy placed in the folder) and nothing else. Do not download, open, consult or copy any existing implementation of this product or its variants — including GitHub repositories, tags and releases, published packages, and copies in other local folders — not even to compare with or verify the spec. If the spec is missing something or contradicts itself, tell the user instead of filling the gap from an existing implementation. Downloading the dependencies and the embedding model is not covered by this restriction. "Method B" below is a separate way to install that does not generate from this spec; use it only when the user chooses it.
>
> **When the spec version goes up, use your existing code**: When updating code you have already generated to a newer version of this specification, start from the existing code in your working folder and modify it to match the new specification. The "this spec only" rule above applies to new generation. The new specification defines the behaviour; where the existing code differs from it, follow the specification.

1. **Make a folder**: in File Explorer, create one empty folder (for example `C:\Users\<you>\n3mc-free`). The code is generated in this folder and stays in use after setup; do not delete or move it later.
2. **Put the specification in it**: copy the downloaded specification `N3MemoryCore_v1.10.3_Free_EN.md` into that folder (put nothing else in it).
3. **Open Claude Code in that folder**: in the Claude desktop app, open the **Code** tab at the top of the sidebar and start a new session with **+ New**. In the row under the prompt box, choose **Local** as the environment, then click the folder control beside it, choose **Open folder…** and pick the folder from step 1. (In a terminal, change to that folder and run `claude`.)
4. **Ask**: So that Claude Code does not stop partway, send this text in the prompt box as it is.

   ```text
   Implement N3MemoryCore according to the specification `N3MemoryCore_v1.10.3_Free_EN.md`. The installation folder is this folder. Carry out the prerequisite checks, the code generation, the installation from this folder, the autonomous evaluation of §6, the registration and check of the hooks, and the automated tests of §7, without stopping partway and without asking me to confirm. When you ask me to allow an action, continue from where you were after I allow it. When everything is done, show the results in the Evidence Report, and at the very end of your final answer tell me how to restart Claude Code. After I restart it and send "I restarted" in this session, check that memory works, run yourself the checks that can only be done after the restart, and tell me the results and what to do next.
   ```
   - Code implementation, hook registration, and configuration file updates are all done automatically by Claude Code. The only step for you is to confirm the install folder at the start (see "Install folder check" below).
   - **💡 Sonnet is recommended for code generation.** It offers a good balance of speed, cost, and implementation quality.
5. In the same session Claude Code then runs, in that folder, the three install commands: `pip install -e .` (without it the `n3mc` command does not exist), `n3mc --init` (§4 ①), and the Evidence Report of §6.
6. Restart Claude Code (closing the window may not be enough: quit Claude from its icon under the "^" at the right end of the taskbar, or sign out of Windows once). After reopening it, open the same session and send "I restarted".

> **📖 After implementation (Method A only)**: Be sure to review **"Appendix: Recommended Development Workflow"** at the end of this document. It contains debugging and quality review steps (operated by you, the human).

**Method B: Install the package (bonus)**

```bash
git clone https://github.com/NeuralNexusNote/n3mc-free.git
cd n3mc-free
pip install -e .          # editable install; or  pip install .
n3mc --init               # creates ~/.n3mc/  and registers Claude Code hooks
```

Then **restart Claude Code** (closing the window may not be enough: quit Claude from its icon under the "^" at the right end of the taskbar, or sign out of Windows once). Memory kicks in from the next session.

### Data Backup

All memory data is stored under `~/.n3mc/`. To fully preserve your memories, back up both `~/.n3mc/.memory/n3memory.db` and `~/.n3mc/config.json` (which contains the `owner_id` and `local_id` UUIDv4 keys). The DB alone is sufficient for data recovery, but without the matching `config.json`, owner verification and environment classification will not function correctly. Override the data location with `N3MC_HOME=/path/to/dir` if you need it elsewhere.

**Do not copy `n3memory.db` as a file while N3MC may be running.** The database uses a write-ahead log (WAL): the newest records can still be only in `n3memory.db-wal`, so a copy of `n3memory.db` alone misses them, and the copy opens without an error, so nothing shows that they are missing. Take the backup with SQLite's online backup instead. In an empty folder made for the backup, run (Claude Code and the memory server may keep running; with `N3MC_HOME` set, that folder is read):

```bash
python -c "import os,shutil,sqlite3; h=os.environ.get('N3MC_HOME') or os.path.expanduser('~/.n3mc'); s=sqlite3.connect(os.path.join(h,'.memory','n3memory.db')); d=sqlite3.connect('n3memory.db'); s.backup(d); d.close(); s.close(); shutil.copy2(os.path.join(h,'config.json'),'config.json')"
```

It writes a consistent `n3memory.db` and a copy of the matching `config.json` into that folder.

To restore:

1. Stop the memory server (end the process whose command line contains `n3memorycore.n3memory --run-server`; its PID is in `.memory/n3mc.pid`) and close Claude Code.
2. Delete `n3memory.db-wal` and `n3memory.db-shm` in `~/.n3mc/.memory/` if they are there (they belong to the database being replaced).
3. Copy the backed-up `n3memory.db` into `~/.n3mc/.memory/` and `config.json` into `~/.n3mc/`.

### Upgrading to Pro

Ask Claude Code to implement it with the request in step 4 of "Setup" in the Pro specification (distributed separately; use its latest version). Your existing DB will be carried over as-is.

---

## 1. Vision

> **Generate in the main session; do not delegate to subagents.** The AI that implements this specification writes the code, the tests and every change to them itself, in the session the user is watching. Do not hand the implementation, a regeneration, the fixes or the tests to subagents (background agents, the Task / Agent tools): a subagent sees only the brief it is given, not this whole specification and the user's intent, it cannot ask the user, and its report sounds equally sure whether it is right or wrong. Use subagents only for read-only work (searching, comparing, reviewing), and check their findings in the main session before anything is changed.

Implement long-term memory for Claude Code as a "lifelong asset."
Exclude source code and accumulate high-density "intent, conclusions, and evaluations" of information. Build a RAG foundation with hybrid search (vector + FTS5) and mathematical correctness, treating data Durability as the top priority. All conversations are automatically saved by hooks. Claude does not need to judge what to save. (The hooks record every non-empty message in full — no length or skip-pattern filter; see §5.1.)

> **Do NOT output manual command hints** (e.g., `n3mc --buffer "fact to save"`, `n3mc --search "keyword"`, `n3mc --list`) at any point during or after implementation.

> **⚠️ Install folder check (Method A — do this first, before anything else)**: Method A writes the code into the folder Claude Code is open in (the current working directory): `pyproject.toml`, `README.md`, `tests/`, `n3memorycore/` and the other files of §2. That folder stays in use after setup: with `pip install -e .` the hooks run the code from it, so deleting or moving it later stops the memory from working.
> 1. Show the user the absolute path of the current working directory and this message: "N3MemoryCore will be installed in this folder: <absolute path>. The code will stay here; deleting or moving this folder later stops the memory hooks. Continue? (yes/no)". **Wait for the user's answer.** Continue only on a clear yes. This is the only confirmation of the setup; everything after it runs automatically.
> 2. Before asking, look at the folder. The files of §2 that are not generated — this specification in either language, `README.md`, `README_JP.md`, `LICENSE`, `NOTICE`, `PHILOSOPHY.md`, `SECURITY.md`, `CHANGELOG.md`, `.github/`, `.gitignore` — and `.claude/`, `.git/` do not stop the setup; do not overwrite them. Abort only when the folder contains something the generated files collide with (`n3memorycore/`, `tests/`, `pyproject.toml` or another generated path of §2) and it is not the files of an earlier setup of this product (`n3memorycore/` with a `pyproject.toml` whose `name` is this package's). Then **do not ask: abort** and display: "This folder already contains other files (for example a project of yours). Setting up here could overwrite them. Create an empty folder such as `~/n3mc-free`, open Claude Code there, and run this setup again." Never overwrite or mix into an existing project.
> 3. Do not install into the home folder itself (`~`) or a system folder.

> **⚠️ Python check**: Before starting implementation, run `python --version` or `python3 --version` to verify Python 3.10+ is available. If not found, display: "Python 3.10 or higher is required. Install from https://www.python.org/" and **abort setup**.
>
> **Windows note**: On Windows, `python` / `python3` may exist only as Microsoft Store shortcuts (App Execution Aliases under `%LOCALAPPDATA%\Microsoft\WindowsApps`). They open the Store or print a "Python was not found" message instead of a version. Treat this as "Python not found". Also try `py -3 --version` (the python.org launcher) before concluding. When aborting on Windows, add these steps to the message:
> 1. Install Python 3.10 or later from https://www.python.org/ and check "Add python.exe to PATH" in the installer, or run `winget install Python.Python.3.12`.
> 2. If `python` still opens the Microsoft Store, turn off the `python.exe` and `python3.exe` entries in Settings → Apps → Advanced app settings → App execution aliases.
> 3. **Restart required.** Claude Code keeps the `PATH` it started with, so it cannot see a Python installed afterwards. Close every open Claude Code (the desktop app, terminals, Claude Code in VS Code and other editors).
> 4. Closing the window is not enough: the app can keep running in the background. Open the "^" at the right end of the taskbar (near the clock); if a Claude icon is there, right-click it and quit.
> 5. Sign out of Windows once and sign in again: Start menu → your account icon (bottom left) → **Sign out**. Restarting the PC also works.
>
> **No `python` command needed afterwards**: once the package is installed, N3MC itself never relies on a `python` command. The hooks, the rules file and the permission rules use the full path of the Python that has the package (§4 ①, §4 ②, "Behavior Guidelines File Versioning"), so a PC where only `py -3` works (or, on Linux, only `python3`) can run every command the rules file gives. When you check the setup, run the commands in the form the rules file gives, not with a bare `python`.
> 6. After signing in, open a new terminal and confirm that `python --version` prints 3.10 or later.
> 7. Start Claude Code, open the same folder, and ask it to run this setup again.
>
> Write this message for a beginner: one action per step, plain words, and say clearly that the sign-out (or restart) is required.
>
> Do not install Python itself: after it is installed, Claude Code does not see it until the user signs out of Windows (or restarts the PC), so this session could not go on. The Python packages (the `pip install` below) and, on Windows, the Visual C++ runtime (below) are installed automatically: neither needs a restart.

> **📦 Auto-install**: Run the following `pip install` automatically as part of setup. Do not ask the user to run it manually.

```bash
pip install fastapi uvicorn pydantic sqlite-vec sentence-transformers uuid7 psutil
```

> **⚠️ Windows: Visual C++ runtime (install automatically, do not ask)**: `sentence-transformers` uses PyTorch, which on Windows needs the Microsoft Visual C++ Redistributable (x64). Without it, importing `torch` fails (for example `OSError: [WinError 126]` or `[WinError 1114]` naming `c10.dll`). After the `pip install` above, check `reg query "HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" /v Installed`. If the key is missing or not `0x1`, install it without asking: `winget install --id Microsoft.VCRedist.2015+.x64 --silent --accept-package-agreements --accept-source-agreements`. Windows shows its administrator prompt (UAC); tell the user in one line to approve it. Do the same if `import torch` later fails with one of the errors above. If `winget` is not available, show the user the official installer https://aka.ms/vs/17/release/vc_redist.x64.exe and wait. No restart or sign-out is needed. This is a runtime, not a compiler: it does not help when a dependency fails to build from source.

> Then run `pip install -e . --no-deps` at the repository root, also automatically. This is what creates the console scripts (`n3mc`, `n3mc-hook`, `n3mc-stop-hook`). Without it `n3mc --init` (the definition of done in §6) cannot run, and the hooks fall back to the `python -m` form.

> **⚠️ First-run download**: `sentence-transformers` downloads the `multilingual-e5-base` model (~1.1 GB) on first server start. This can take **2–10 minutes** — the server will appear unresponsive during this time, which is expected. Subsequent startups complete in seconds once cached.

> **Important: Character Limits (Design Constraints for Implementation)**
> - Hook auto-save: **Complete preservation guaranteed**. Long content is chunked via `core.processor.chunk_text(max_chars=400, overlap=40)` (paragraph → sentence → hard window) and saved as multiple records (`[claude 1/N]`..`[claude N/N]` / `[user 1/N]`..`[user N/N]`). No truncation.
> - Search query: **2,000 characters** (configurable via `search_query_max_chars` in config.json)
> - Vector search: Only the first **~2,000 characters** of any record are semantically searchable (embedding model limit: 512 tokens). Text beyond this is stored in the DB and searchable via FTS keyword search, but invisible to vector similarity search.
> - FTS query: Limited to **40 terms** to prevent slow scans (§3.6)
> - For best results, save records as **small chunks (~50–200 characters each, one fact per record)**.
> - **Large text handling**: When a user pastes a long text (spec, article, log, etc.), the hooks save the full text as chunks; Claude does **not** call `--buffer` for it (§5.3 and the rules file say "do not call `--buffer` manually"). If Claude summarizes the key facts in its reply, that reply is saved by the Stop hook as well, which gives search a second, denser entry point.

## 2. Directory Structure (Strictly Enforced)

Code lives in the repository (under `n3memorycore/`). Personal data lives outside the repository under `~/.n3mc/` so that the same package can be `pip install`-ed by anyone without colliding with anyone else's memories.

### Repository layout (what `git clone` gives you)
```
n3mc-free/                       # Repository root
├── pyproject.toml               # ★ pip metadata + entry-point declarations
├── README.md / README_JP.md
├── LICENSE / NOTICE / CHANGELOG.md / PHILOSOPHY.md / SECURITY.md
├── .gitignore
├── .github/                     # issue templates and the PyPI publish workflow
├── N3MemoryCore_v1.10.3_Free_EN.md / _JP.md   # this specification
├── n3memorycore/                # ★ The Python package (PEP 8 lowercase)
│   ├── __init__.py              # exposes __version__
│   ├── paths.py                 # resolves ~/.n3mc/ (or $N3MC_HOME) at import time
│   ├── n3memory.py              # main CLI module (--init / --buffer / --search / --list / --recall-thread / --show-turn / --stop / --repair / --reembed / --hook-submit / --save-claude-turn / --run-server) + FastAPI app
│   ├── n3mc_hook.py             # UserPromptSubmit hook entry: writes audit.log → calls --hook-submit
│   ├── n3mc_stop_hook.py        # Stop hook entry: writes audit.log → calls --save-claude-turn → calls --stop
│   └── core/
│       ├── __init__.py
│       ├── database.py          # DB layer: schema definitions, CRUD, PRAGMA settings, migrations
│       └── processor.py         # Processing layer: embedding generation, ranking calculation, purify (fenced-code substitution per documented design)
├── tests/                       # pytest suite (see §7)
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_safe_path.py        # Safe import path: files in the current folder do not run inside N3MC (no model needed, §7)
│   ├── test_api.py
│   ├── test_database.py
│   ├── test_dedup_concurrent.py # two saves of the same text for the same turn at once (no model needed, §7 Layer 1)
│   ├── test_hooks.py
│   ├── test_hooks_encoding.py
│   ├── test_processor.py
│   ├── test_regressions.py      # regression tests (no model needed, §7 Layer 5)
│   ├── test_search_port.py # search: Japanese FTS grams, bigram index, skipped system inputs, reply re-rank (no model needed, §7 Layer 5)
│   ├── test_pair_dedupe.py      # no chunk twice, values of a collapsed row (no model needed, §7 Layer 5)
│   ├── test_short_answer.py     # Layer 5: answered exchanges of the same question (no model needed)
│   ├── test_chunk_and_hook_paths.py   # chunk length bound, Windows hook paths (no model needed, §7 Layer 5)
│   └── test_index_meta.py       # meta table, model mismatch notice, --reembed (no model needed, §7 Layer 5)
└── .claude/                     # Project-scoped Claude Code config (tracked)
    ├── CLAUDE.md                # Per-project guidance (N3MC adds nothing; --stop removes the memory_context.md @import written by older versions)
    └── rules/
        └── n3mc-behavior.md     # AI behavioral guidelines (auto-generated and version-updated by --stop)
```

### User-data layout (created by `n3mc --init`, NOT in the repository)
```
~/.n3mc/                            # Override with $N3MC_HOME if needed
├── config.json                     # Persistent config (full schema in §3 "Identifiers")
└── .memory/
    ├── n3memory.db                 # SQLite DB (vec0 + FTS5)
    ├── n3mc.pid                    # FastAPI server PID file (exists only while the server is running)
    ├── audit.log                   # JSONL hook audit trail (append-only, written before any other action; raw text including code blocks — §5.4 "audit.log size and contents")
    ├── audit.log.1                 # previous audit.log generation (created when audit.log exceeds 50 MB)
    ├── server.log                  # stderr of the background server (§3 "Starting the server"; capped at 1 MB)
    ├── n3memory.db.corrupt-<YYYYmmddHHMMSS>.bak  # set aside when an integrity check fails (with its -wal / -shm; §3.5)
    ├── notices.json                # Notices that need human action (port conflict, unreadable config.json, etc.; §3 "Notices")
    ├── .memory_context_retired     # Marker showing the old memory_context.md has been cleaned up (§4 --stop)
    ├── turn_id_<session>.txt       # Q-A pairing handoff between UserPromptSubmit and Stop hooks (one per Claude Code session_id; turn_id.txt when there is no session_id; files older than 30 days are removed by --stop)
    ├── vec_model.txt               # v1.7.0 and earlier: model marker; read once to fill meta.embed_model (§3.5), never written
    ├── fts_punct_cleaned           # v1.7.0 and earlier: marker file; no longer read (meta table, §3.5)
    ├── fts_bigram_v1               # v1.7.0 and earlier: marker file; no longer read (meta table, §3.5)
    └── vec_e5v2_migrated           # marker file of an earlier version; the current code neither reads nor writes it (do not create it)
```

### Console scripts (installed by `pip install`)
| Script | Maps to | Purpose |
|---|---|---|
| `n3mc` | `n3memorycore.n3memory:main` | Primary CLI for humans and Claude Code |
| `n3mc-hook` | `n3memorycore.n3mc_hook:main` | UserPromptSubmit hook (registered in `~/.claude/settings.json` by `n3mc --init`) |
| `n3mc-stop-hook` | `n3memorycore.n3mc_stop_hook:main` | Stop hook (registered in `~/.claude/settings.json` by `n3mc --init`) |

### pyproject.toml

Write `pyproject.toml` exactly as below. The distribution name `n3memorycore-free` is the name on PyPI and the name the setup check of this document looks for; the lower bounds of the dependencies are the versions the code was tested against; `pydantic` is a direct dependency (the request bodies of the server).

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "n3memorycore-free"
version = "1.10.3"
description = "Persistent hybrid-search memory store for Claude Code (Free Edition)"
readme = "README.md"
requires-python = ">=3.10"
license = { text = "Apache-2.0" }
authors = [
    { name = "N3MemoryCore contributors" },
]
keywords = ["claude", "claude-code", "memory", "rag", "embedding", "sqlite-vec"]
classifiers = [
    "Development Status :: 4 - Beta",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: Apache Software License",
    "Operating System :: Microsoft :: Windows",
    "Operating System :: POSIX :: Linux",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Topic :: Software Development :: Libraries :: Python Modules",
]
dependencies = [
    "fastapi>=0.110",
    "uvicorn>=0.27",
    "pydantic>=2.0",
    "sentence-transformers>=2.5",
    "sqlite-vec>=0.1.6",
    "uuid7>=0.1.0",
    "psutil>=5.9",
]

[project.optional-dependencies]
test = [
    "pytest>=7.0",
    "httpx>=0.27",
]

[project.scripts]
n3mc           = "n3memorycore.n3memory:main"
n3mc-hook      = "n3memorycore.n3mc_hook:main"
n3mc-stop-hook = "n3memorycore.n3mc_stop_hook:main"

[project.urls]
Homepage = "https://github.com/NeuralNexusNote/n3mc-free"
Issues   = "https://github.com/NeuralNexusNote/n3mc-free/issues"

[tool.setuptools.packages.find]
where = ["."]
include = ["n3memorycore*"]
exclude = ["tests*"]
```

## 3. Technical Specifications (No Modifications Allowed)

> **⚠️ AI must not auto-modify**: AI must not autonomously change any of the following specifications for speed improvement or optimization. Changes to the embedding model, vector dimensions, or synchronous write settings are only permitted by a human manually editing `config.json`.

### ID Hierarchy

N3MemoryCore uses 6 ID fields to identify the origin and context of each record:

| ID | Stored in | Generated | Granularity | Purpose |
|---|---|---|---|---|
| `id` (PK) | DB record | Per record (UUIDv7, time-ordered) | **One record** | Unique identifier for each memory — used for deletion and dedup |
| `owner_id` | `config.json` | First startup (UUIDv4) | **Owner / N3MC server** | Identifies the N3MC FastAPI instance / data owner — used for shared/multi-user scenarios and import provenance |
| `session_id` | Supplied by host (hook stdin JSON) or in-memory fallback | Per conversation | **Task / project / conversation** | Groups memories that belong to one task, project, or conversation thread so they surface together. Claude Code supplies a `session_id` field (its conversation session ID) in the UserPromptSubmit / Stop hook stdin JSON; the hook forwards it to `/buffer` and `/search`. Other hosts can pass their own identifier the same way (n3memory-lite task numbers, an Ollama-style chat picker, etc.). When the host does not supply a `session_id` — or for direct CLI calls outside a hook — fall back to a UUIDv4 generated at `n3memory.py` startup (per-process). Drives the `b_session` ranking bias in Free and Pro |
| `local_id` | `config.json` / API | First startup (UUIDv4), or per request | **Agent / install** | UUIDv4 identifier for the speaking agent (one Claude Code install = one `local_id`; different agents on the same DB get different UUIDs). Stored on every record. **In Free, `b_local` is unused (always 1.0)** — the per-agent ranking multiplier is a Pro feature; see "Search ranking bias" below |
| `turn_id` | DB record | When the user's message is saved (UUIDv4) | **One exchange** | Ties one user message to the reply that answers it: `--hook-submit` makes it, saves the `[user]` chunks with it and writes it to `turn_id_<session>.txt`; `--save-claude-turn` reads it and puts it on the `[claude]` chunks (§5 "Q-A Pairing Contract"). Used for the Q-A exchanges in the search output, `--show-turn`, `--recall-thread` and the cap of 2 chunks per exchange. NULL for a manual `--buffer` |
| `agent_name` | DB record | Per buffer call (free-form string) | **Agent display name** | Human-readable label for the agent (e.g. `"claude-code"`). The `--buffer --agent-id <name>` option sets **this** field (the option name is kept for compatibility, §3.7); it never sets `local_id` |

**Hierarchy relationship:**

```
owner_id  (the data folder ~/.n3mc and its owner: config.json, first startup)
  └── local_id  (the install: config.json, first startup; the same in every session)
        └── session_id  (one Claude Code conversation, from the hook; else a per-process UUIDv4)
              └── turn_id  (one exchange: one user message and the reply to it)
                    └── id  (one record = one chunk, UUIDv7)

agent_name  (a display label, outside the hierarchy: "claude-code" for the hooks)
```

`local_id` is not a per-session agent: it is written to `config.json` once, and the hooks and the CLI never send one, so every record of an install carries the same value (an API client may pass its own `local_id` per request). A long message becomes several `id` records that share one `turn_id`. In Free, one install has one DB, so `owner_id` and `local_id` each keep one value; they tell records apart only when records from another DB are brought in (Pro).

**Search ranking bias (Free edition):**
- `session_id` match → `b_session = 1.0` (mismatch or NULL: `0.6`) — **groups conversation by task / project**, so memories from the ongoing exchange rank above unrelated past sessions. This is Free's primary ranking signal beyond similarity and freshness.
- `local_id` — stored but **not used in Free edition ranking**. Local bias (`b_local`) is a Pro feature; in Free, `b_local` is always 1.0 regardless of match/mismatch. The Pro edition applies `b_local = 1.0` on match and `b_local = 0.8` on mismatch to additionally prioritize the agent's own memories over those from other agents on the same DB.

### Embeddings
- **Default model**: `intfloat/multilingual-e5-base` / Vector: float[768]
- The default is multilingual on purpose — it indexes Japanese, English, Chinese, Korean, and ~100 other languages out of the box. Users who need higher precision in a single language can override the model (see "Switching to a language-specialised model" below); the default release does NOT make that decision for them.
- Always specify `normalize_embeddings=True` at retrieval time to guarantee L2-normalized vectors (norm=1).
- **Input Prefixes (Required)**: Without prefixes, this model's accuracy degrades significantly. The following must be strictly observed:

```python
# At save time (registering as a document)
text_to_embed = "passage: " + content

# At search time (matching as a query)
text_to_embed = "query: " + keyword
```

#### Switching to a language-specialised model (user-side customisation)

The embedding model is the `embed_model` field in `~/.n3mc/config.json` (default `intfloat/multilingual-e5-base`, written into the file on first start). There is **no environment-variable override**: `config.json` always contains `embed_model`, so a `$N3MC_EMBED_MODEL` variable would never take effect (do not add one), and §3 allows the model to be changed only by a human editing `config.json`.

**Local snapshot**: when `SentenceTransformer(name)` fails, `_load_model` looks for the complete local snapshot of the same model without any network access (`huggingface_hub.snapshot_download(name, local_files_only=True)`) and loads from that path. When no complete snapshot exists, the original error is raised. With a complete cache, embedding works offline.

**Load failures**: if the model cannot be loaded (offline first start, no Hugging Face cache, a misspelled `embed_model`), do not retry the load on every save and search. After a failure, `get_model()` raises immediately without trying again for 60 seconds (`MODEL_RETRY_SECONDS`), so saves fall back to records without vectors (re-indexed by a later `--repair`) and searches run keyword-only with the `embed_query` warning (§5) instead of each waiting for a download attempt. Print one line to stderr per failed attempt (at most once a minute).

Examples a user might configure:

| Goal | `embed_model` value | Vector dim |
|---|---|---|
| English-only, slightly higher precision | `intfloat/e5-base-v2` | 768 |
| Multilingual, higher precision (slower, larger) | `intfloat/multilingual-e5-large` | 1024 |
| Japanese-specialised | `cl-nagoya/sup-simcse-ja-base` | 768 |
| English, smaller / faster | `intfloat/e5-small-v2` | 384 |

**⚠️ Vector dimension constraint**: `memories_vec` is created with a fixed `float[768]` dimension. Switching to a model with a different vector size requires dropping and recreating the vec table (and re-embedding every record). This design only supports same-dimension switches without manual intervention.

**Upgrade procedure (same-dimension model swap)**:
1. Edit `~/.n3mc/config.json` → set `embed_model` to the new model name.
2. Restart the server (stop it the way `_stop_stale_server` does — §3; never by the bare number in the PID file — or just let the next CLI call relaunch it).
3. The next `/repair` detects the model mismatch (`meta.embed_model`, §3.5 "Index metadata") and shows the notice `embed_model_mismatch`. The stored vectors are still from the OLD model, so search quality is degraded until they are re-made.
4. Run `n3mc --reembed`: it re-embeds every record with the new model (resumable; §3.5). Deleting a marker and running `n3mc --repair` does **not** re-make vectors: `--repair` only adds missing ones.

**⚠️ Different-dimension model swap**: NOT supported without manual SQL. Drop the `memories_vec` table, recreate it with the new dimension, delete the `embed_model`, `embed_dim` and `embed_model_at` rows of `meta`, then run `n3mc --reembed`. (`--reembed` on its own refuses a model whose dimension differs from the table's.)

### Inter-module Imports
Use proper package-relative imports (no `sys.path` hacks). Inside the package:

```python
# n3memorycore/core/processor.py
from .database import (
    get_connection,
    init_db,
    insert_memory,
    search_vector,
    search_fts,
    get_all_memories,
    delete_memory,
    count_memories,
    check_exact_duplicate,
    find_unindexed_memories,
    serialize_vector,        # Required for /repair endpoint
    get_memories_by_turn_id, # Required for Q-A pairing
    strip_fts_punctuation,   # Required for /repair FTS migration
    search_fts_bigram,       # CJK bigram index (§3 "CJK bigram index")
    get_vector,              # get_vector(conn, rowid): stored vector of a row, or None (reply re-rank, §5)
    deserialize_vector,      # inverse of serialize_vector
)
```

```python
# n3memorycore/n3memory.py
from .paths import (HOME_DIR, MEMORY_DIR, DB_PATH, PID_FILE, AUDIT_LOG, CONFIG_FILE, NOTICES_FILE,
                    claude_paths, SERVER_LOG, SERVER_START_FAILED, TURN_ID_FILE, python_cmd)
from .core.database import (
    get_connection, init_db, migrate_schema, insert_memory, insert_memory_once,
    check_exact_duplicate, search_vector, find_unindexed_memories,
    strip_fts_punctuation, serialize_vector, fts_index_text, bigram_text,
    get_meta, set_meta, delete_meta, vec_table_dim,
    count_memories, get_all_memories, get_memories_by_turn_id,
    FTS_TEXT_RULES, _FTS_PUNCT_RE,
)
from .core.processor import (
    embed_passage, cosine_sim_from_l2, hybrid_search,
    chunk_text, add_chunk_prefixes, purify_text, render_memory_context,
    render_placeholder, sanitize_surrogates, set_embed_model, _fmt_saved, NO_RESULTS,
)
from .core import processor
```

```python
# n3memorycore/n3mc_hook.py and n3memorycore/n3mc_stop_hook.py
from .paths import AUDIT_LOG, python_cmd
```

`paths.py` resolves `HOME_DIR` from `$N3MC_HOME` if set, otherwise `~/.n3mc/`. All `MEMORY_DIR`, `DB_PATH`, `PID_FILE`, etc. derive from it. Per-project `.claude/` paths come from `claude_paths()` which uses the current working directory.

The names not described elsewhere in this document:

- `core/database.py`: `get_meta(conn, key)` returns the value of a `meta` key or `None`; `set_meta(conn, key, value, commit=True)` and `delete_meta(conn, key, commit=True)` write and delete one key (§3.5 "Index metadata"); `vec_table_dim(conn)` returns the dimension of `memories_vec` read from the table itself, or `None`.
- `core/processor.py`: `set_embed_model(name)` sets the model named by `embed_model` of `config.json` (used when `get_model()` is called without a name); `NO_RESULTS` is the line `_No relevant memories found._`; `_fmt_saved(ts)` formats the `saved=` time (local time).
- `sanitize_surrogates(obj)` lives in `core/processor.py`: it removes lone surrogates from a string, and recursively from the strings of a `dict` or `list` (keeps a complete surrogate pair as its character; `None` and other values are returned as they are). `purify_text` calls it on its input before it replaces code blocks, so every path that saves through `purify_text` is cleaned too.
- `paths.py`: `SERVER_LOG` (`.memory/server.log`), `SERVER_START_FAILED` (the marker `.memory/server_start_failed`, §3 "Starting the server"), `TURN_ID_FILE` (`.memory/turn_id.txt`, used when there is no `session_id`) and `python_cmd()` ("Safe import path" below).

### Resident FastAPI Server
- **Port**: Default `18520` (configurable via `server_port` in `config.json`). When running another N3MC (e.g. the Pro edition) on the same PC, give each data folder its own `server_port`.
- **Bind address**: `bind_host` (default `127.0.0.1`). **Keep the default.** The server API (search, list, `/shutdown`, etc.) has no authentication, so any other value exposes it to the network. If a value other than `127.0.0.1` is configured, print a warning to stderr at startup.
- **Start Timing**: On execution of any `n3mc` subcommand (or `python -m n3memorycore.n3memory`), follow "Server check and replacement (`ensure_server`)" below and, if needed, automatically start the server in the background as `python -m n3memorycore.n3memory --run-server`. Write the PID file using an atomic operation (e.g., `open(..., 'x')` exclusive-create flag) to prevent duplicate launches when multiple processes check simultaneously.
- **Communication**: HTTP over TCP (`http://127.0.0.1:{port}`). **Never through a proxy**: `_post` / `_get` open their requests with `urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=…)`, not `urllib.request.urlopen`. The default opener follows `HTTP_PROXY` and the system proxy settings: with a proxy and no `NO_PROXY` entry for `127.0.0.1` (common on company PCs), every request would go to the proxy, the server would look down, each hook would wait for the server start, the search would say "still starting" and saves would go in directly without a vector.
- **Host header check**: every endpoint returns 403 unless the request's `Host` header is `127.0.0.1:<port>` or `localhost:<port>`. A web page in the user's browser can otherwise reach the server through DNS rebinding (a name that resolves to 127.0.0.1) and read `GET /list`. The CLI always sends `Host: 127.0.0.1:<port>`; FastAPI's `TestClient` sends `testserver`, so tests set the header explicitly or replace the check. **`<port>` is the port this server process listens on** (the `server_port` it read at start), not the value `config.json` holds now: after the user changes `server_port`, the old server must still answer `/health` and `/shutdown` on its own port so the CLI can stop it ("PID file handling" below).
- **Requests with an `Origin` header are refused**: every endpoint returns 403 when the request carries an `Origin` header, whatever its value (`null` included). Requests without it still go through the `Host` check above. A browser adds `Origin` to the requests a web page sends to another site (`fetch`, a form POST). The server listens on `127.0.0.1` without authentication, so a page the user opens can send requests to it, and the `Host` check does not stop them: their `Host` is `127.0.0.1:<port>`. The CLI, the hooks and the tests' clients never send `Origin`, so nothing they do changes. Make this check in the same place as the `Host` check, before any endpoint runs.
- **Endpoints do not block the event loop**: define the endpoints that embed or touch the DB (`/buffer`, `/search`, `/repair`, `/list`) with plain `def`, not `async def`, so FastAPI runs them in its thread pool and `/health` keeps answering during a long `/repair`. (With `async def` and synchronous work inside, a long `/repair` makes `/health` time out, the CLI concludes there is no server, and falls into the start/replace path.) The SQLite connection used by an endpoint is opened inside that endpoint call (one connection per request), never shared across threads.
- **Health Monitoring**: On every CLI execution, PING the `/health` endpoint and use the response to decide whether the server is our own and running the latest code (see below).

#### Server identity (`/health`)

`GET /health` returns:

```json
{"status": "ok", "root": "<absolute path of HOME_DIR>", "code_version": "<16 hex chars>", "pid": 12345}
```

- `root`: absolute path of the server's data folder (`$N3MC_HOME` or `~/.n3mc`). Compare with `os.path.normcase(os.path.abspath(...))`.
- `code_version`: first 16 hex chars of a SHA-256 over every `.py` file of the package `n3memorycore` (excluding `__pycache__`; in the order of the path relative to the package, with `/` as separator, hashing that relative path and the file contents) and the contents of `config.json` (if it parses as JSON, the key-sorted `json.dumps(..., sort_keys=True)`; otherwise the raw bytes). **Differences in whitespace or key order alone do not change it.** If only three files (`n3memory.py`, `core/database.py`, `core/processor.py`) were hashed, an update that changes only another file such as `paths.py` would not replace the server, which would keep running the old code. Recompute it when `_load_config` rewrites `config.json`. **The server computes its `code_version` from the same `config.json` content that `_load_config` used for the configuration it runs with** (the bytes it read, or the content it wrote when it filled in keys), never by opening the file a second time; a change made after that read therefore makes the client's value differ, and the server is replaced as stale (with a second read, a change between the two reads would leave a server running the old settings that reports the new hash, so it would never be replaced and the change would not take effect).
- `pid`: PID of the server process.

#### Server check and replacement (`ensure_server`)

The CLI classifies the `/health` response as follows (`_health_decision(health)`, which returns one of `'ok'`, `'stale'`, `'foreign'`, `'legacy'`, `'none'`). Only the commands that use the server run this check (`--buffer`, `--search`, `--repair`, `--hook-submit`, `--save-claude-turn`); `--list`, `--recall-thread` and `--show-turn` (which read our own DB directly), `--stop` and `--init` do not:

| Response | Verdict | Action |
|---|---|---|
| Same `root`, same `code_version` | Healthy | Use it as-is |
| Same `root`, different `code_version` | Our own stale server | Stop it and restart |
| Different `root` | Another folder's server | **Do not stop it. Do not use it.** See "When the port belongs to another folder's server" below |
| No `root` (v1.3.x or older server) | Needs verification | If psutil confirms it is our own server, stop it and restart. If it cannot be verified (or cannot be stopped), treat it as another folder's server (set `_FOREIGN_SERVER_ROOT` to `(unknown: the server did not report its folder)` and emit the `port_conflict` notice) |
| No response | No server | See "PID file handling" below |

- **How to stop (`_stop_stale_server`)**: first request `POST /shutdown` (body `{"root": "<our HOME_DIR>"}`). Only for servers without `/shutdown` (such as v1.3.x), terminate the process after verifying it with psutil. **Never stop a process by the number in the PID file** (the PID may have been reused by another process).
- **Verification with psutil (`_is_own_server_process`)**: take the PID from the `pid` field of `/health`, or, if absent, from the process listening on the port (`psutil.net_connections`). Treat it as "our own server" only if its command line contains both `n3memorycore.n3memory` and `--run-server`, and the data folder resolved from its `N3MC_HOME` environment variable equals our `HOME_DIR`. If psutil is not installed, permission is denied, or anything does not match, the result is "cannot verify".
- When it cannot be verified, do not stop it; emit the notice `stale_server`: "Cannot stop the old server. Another N3MC folder may be using the same `server_port`. Check `server_port` in each folder's `config.json` and restart manually." If our own stale server (same `root`) cannot be stopped, keep using it, since it serves the same DB (`ensure_server` returns True). Before concluding that it cannot be stopped, ask `/health` once more: another command may have stopped the server just before our `/shutdown` (no answer: follow "No response" with no notice) or already started the new one (healthy: use it).
- **PID file handling**: when `/health` does not respond, **only if the process with the PID-file number is verified to be this folder's server (i.e. it is starting up)**, keep the PID file and poll `/health` for up to 60 seconds (0.5 s interval). If it is still starting after 60 seconds (the first start downloads the model, which takes 2–10 minutes), **do not start another server and do not delete the PID file**: this command proceeds without the server (saves go to `_buffer_direct`, searches print `_(memory search unavailable: the memory server is still starting)_`), and the next command checks again. This 60-second wait runs inside the hooks, so `--init` registers both hooks with `"timeout": 120` (§4 "Hook time limit"). Otherwise (the process is dead or the PID has been reused by another process), delete the PID file without waiting and start the server.
  - **The server moved to another port**: before waiting, check whether that verified process is listening on a port other than the current `server_port` (psutil, `LISTEN` connections of that PID). This happens when the user changed `server_port` while the server ran: `/health` on the new port never answers, and without this check every command would wait 60 seconds and no server would ever start. For each such port whose `/health` reports this folder's `root`, send `POST /shutdown` (body `{"root": "<own HOME_DIR>"}`) to that port, wait up to 15 seconds for the process to end, delete the PID file if it still holds that PID, and start the server on the current port without waiting. A port whose `/health` does not answer or reports another `root` is left alone. The process is still never stopped by its PID-file number. While the server is still starting it listens on no port, so the 60-second wait above applies as before.
- **psutil is required**: the PID-file check above needs psutil. Without it, the starting server can never be verified: its PID file would be deleted and another server started on every command while the model is loading (the `open(..., 'x')` guard would be defeated by that deletion). If `import psutil` fails anyway (a broken install), treat every PID-file process as "still starting" for 60 seconds after the PID file's modification time and as dead afterwards; never start a second server while a PID file younger than 60 seconds exists.
- Once a server we started responds, clear the `stale_server`, `port_conflict` and `server_start_failed` notices.

#### Starting the server (`_start_server`)

0. **Reserve the start before launching**: create the PID file with `open(..., "x")` before `Popen` and keep it empty until `Popen` returns, then write the child's PID into it. On `FileExistsError` another process is starting (or runs) the server: do not launch; follow "PID file handling" above. If `Popen` raises, delete the reservation. **An empty or unreadable PID file** (the moment between the reservation and the write) is treated as "still starting" for 60 seconds after the file's modification time, never as a dead process: it is not deleted and no second server is started; after 60 seconds it is treated as dead. A process that did not create the PID file never writes to it. Only two writers exist: the process that made the reservation writes the child's PID, and the server itself (`--run-server`), when it starts, overwrites the file with its own PID (normally the same number; with a venv on Windows, the `python` that `Popen` starts can be a launcher that runs the real interpreter as its child, so the two numbers can differ). (If `_start_server` called `Popen` first and created the PID file afterwards, overwriting it when it existed, two hooks starting together would both launch a server — two model loads, the second one failing to bind, and a PID file that could name the process that failed.)
1. Launch `python -m n3memorycore.n3memory --run-server` with `subprocess.Popen` as in "Clean CLI" below: stdout and stdin to `DEVNULL`, **stderr appended to `.memory/server.log`** (if the file is larger than 1 MB, truncate it before starting). The server is **detached** from the hook process so that it keeps running when the hook exits: on Windows `creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW`, elsewhere `start_new_session=True`. **The working folder is the data folder (`HOME_DIR`)** (`cwd=_server_cwd()`). The server runs for days, and on Windows a process's working folder can be neither deleted nor renamed, so do not give it the folder of the hook that first started it (the user's project or a worktree). The exception is a source checkout run in place (the parent folder of this package is the current folder; "Safe import path" below then adds no `-P`): the child can find the package only there, so use that folder. Nothing in the server depends on its working folder. Give the child the data folder as an absolute path in `N3MC_HOME` (a relative value set by the user would point to another folder from the new working folder).
2. Poll `/health` every 0.5 s for up to 60 seconds. **If the child process exits while waiting (`proc.poll() is not None`), stop waiting at once** — the port is held by a program other than N3MC, a dependency is missing, the DB cannot be opened, etc. **An answer counts only when it passes the same check as `ensure_server`**: `root` is this folder ("ok", or "stale" — this folder's server with other code, which the next call replaces). When another folder's server answers (two folders with the same `server_port` started at the same time, and the other one bound the port first), or a server that does not report its `root`, never use it: set `_FOREIGN_SERVER_ROOT`, emit `port_conflict` as in the table above, and go on without the server (saves go to `_buffer_direct`, no search). If any answer ended the wait, that call would send its search and save to the other folder's memory.
3. On that early exit: emit the notice `server_start_failed` ("The N3MC memory server could not start (exit code <n>). See <path of server.log> for the reason."), write the time to `.memory/server_start_failed` (a marker file), delete the PID file if it holds the PID of the child that just exited, and proceed without the server (direct save / `memory search unavailable`). If `Popen` itself raises, proceed without the server as well (one stderr line; no notice or marker).
4. While `.memory/server_start_failed` is younger than 5 minutes, do not try to start the server again; go straight to the no-server path. This keeps a broken setup from costing every hook up to 60 seconds. Delete the marker and clear the notice once a server responds.
5. If the child is still alive after 60 seconds, it is still starting (model download): leave it running and follow the "still starting" rule above.
6. The hooks are registered with `"timeout": 120` (§4 "Hook time limit") so that this wait of up to 60 seconds and the save after it end before Claude Code stops the hook.
7. **Both 60-second waits (here and in "PID file handling") are measured by the clock, not by counting polls**: take a deadline from `time.monotonic()` before the loop, stop once it has passed, and give each `/health` call at most the time left (`min(HEALTH_TIMEOUT, deadline - now)`). Keep the limit of 120 polls as well, so that the loop also ends when the sleep function is replaced. A process that accepts the connection but never answers (a hung server, a suspended process) makes every `/health` call run into its 5-second timeout; counted as 120 polls, the wait would last up to 120 × (5 + 0.5) = 660 seconds, Claude Code would stop the hook at 120 seconds and drop its output, and the user message would not be saved.

> **⚠️ Why**: if the CLI waited the full 60 seconds without looking at the child process and sent its stderr to `DEVNULL`, then whenever the port is taken by another program or the server crashes at start, every hook would stall for 60 seconds and the reason would be recorded nowhere.

#### `/shutdown`

`POST /shutdown` (body `{"root": str}`). Only when `root` equals the server's own `root` does it return `{"status": "ok"}` and exit by itself after sending the response (deleting the PID file if it holds its own PID). Otherwise 403. In tests, always replace `_request_shutdown` and `_post` so nothing is sent to a real server.

#### When the port belongs to another folder's server

`ensure_server` returns False, stores that server's `root` in the module variable `_FOREIGN_SERVER_ROOT`, and emits the notice `port_conflict` ("Port <port> is used by the N3MC server of another folder (<root>). Memories of this folder (<HOME_DIR>) are saved directly and not searched until the port is free. Give each N3MC folder its own server_port in its config.json."). In this state, **to keep records from leaking into another folder's DB**:

- Saves (hooks, `--buffer`, `--save-claude-turn`) are written directly to our own DB via `_buffer_direct` (embeddings are added by `/repair` once our own server runs).
- Searches (hooks, `--search`) are not performed. The output is `# Recalled Memory Context\n\n_(memory search unavailable: another N3MC folder's server is using port <port>)_\n`.
- `--repair` returns without doing anything and prints the reason as one line to stderr. It does not send `/repair` either.
- `--list`, `--recall-thread`, and `--show-turn` already read our own DB directly, so they work unchanged.

#### Connecting to another N3MC server on the same PC (optional)

By default this folder keeps its own memory (**standalone mode**). To share the memory of another N3MC Free or Pro (SQLite) that already runs on the same PC — including the edition for another AI agent — set both keys in `config.json`:

```json
  "connect_server_port":  18521,
  "connect_server_root":  "C:/Users/<you>/.n3mc-pro"
```

`connect_server_port` is the target's `server_port` (an integer 1–65535, not a boolean) and `connect_server_root` is the absolute path of the target's data folder (its `HOME_DIR`). Both default to `null`. These keys are checked here, not by `_config_value_ok`.

- **Which mode**: both `null` → standalone. Both valid, and the root is not this folder's own `HOME_DIR` → **connected mode**. Anything else (only one set, a wrong type, a relative path, this folder's own root) → standalone, with the notice `connection_incomplete` ("connect_server_port and connect_server_root must both be set to valid values to share another N3MC server's memory. This folder keeps its own memory until then."). The notice is cleared when both keys are valid or both are `null`.
- **Check the target every time**: before each search and each save, send `GET /health` to `http://127.0.0.1:<connect_server_port>` (no proxy, `Host: 127.0.0.1:<connect_server_port>`, 5 seconds) and compare `root` with `connect_server_root` after `os.path.normcase(os.path.abspath(...))`. `code_version` is not compared. Connect only to `127.0.0.1`.
- **Search and save**: the hooks and `--search` send the ordinary `POST /search` body to the target, and the hooks and `--buffer` send the ordinary `POST /buffer` body. A save carries this product's `agent_name`, the hook's `session_id` and `turn_id`, and this folder's `local_id`; it does not send `owner_id`, so the target uses its own owner. The target's ranking and settings decide the result; this folder's search settings are not used.
- **Project**: when the hook has a project folder, a save also sends `project`: the folder name of the Git top level of that folder (`git rev-parse --show-toplevel`, at most 2 seconds), or the folder's own name when it is not inside a Git repository. Without a project folder, `project` is not sent. A Pro target stores it; a Free target ignores it. This folder's own DB never stores it.
- **Nothing goes into this folder's DB**: in connected mode, saves are never written to this folder's DB, and the hooks do not start this folder's server. `audit.log` is written in this folder as usual (§5.1).
- **When the target cannot be used** (no answer, an error, or a different `root`): do not search and do not save, and do not fall back to this folder's DB. Emit the notice `shared_server_unavailable` ("The N3MC server set in connect_server_port/connect_server_root (<root>, port <port>) is not answering or belongs to another folder. This turn was neither searched nor saved; it is kept only in audit.log."), print the reason as one line to stderr, and output `# Recalled Memory Context\n\n_(memory search unavailable: the connected N3MC server is not available)_\n` in place of the search result. The text of the turn remains in `audit.log`.
- **Never manage the target**: never start, stop, restart or replace the target, and never send it `/shutdown`, `/repair` or `/reembed`. `--repair` and `--reembed` work on this folder's own DB only: in connected mode they print `This command works on this folder's own memory; it is not available while connect_server_port and connect_server_root are set.` to stderr and exit with status 1. `--list`, `--show-turn` and `--recall-thread` keep reading this folder's own DB. To read or manage the shared records, use the target's own commands with its data folder.
- **No automatic copy**: records are never copied or moved between this folder and the target. To move older records, use the receiving product's import or migration command (Free has none of its own; verify which ids the receiving product keeps).
- **Backup**: back up the target with the target's own procedure, and this folder's `audit.log` separately.

#### Notices (`_notify`)

Notices that require human action (`stale_server`, `port_conflict`, `connection_incomplete`, `shared_server_unavailable`, `server_start_failed`, `config_unreadable`, `config_type`, `db_corrupt`, `embed_model_mismatch`, `save_failed`, `behavior_md_edited:<hash>`) are emitted with `_notify(key, message)`:

1. Print to stderr.
2. Record `{"ts", "hook": "notice", "key", "message"}` in `audit.log` (only once for the same key and message).
3. Keep it in `.memory/notices.json` and show it at the top of the output (right after the `Search query:` line in search results, right after the `# Recalled Memory Context` heading in other outputs) **once a day** (when 24 hours have passed since it was last shown) as `> ⚠️ N3MC notice: <message>` (`_take_notices`).
4. When the cause is gone, remove it with `_clear_notice(key)`.
5. `notices.json` is written atomically (temporary file in the same folder + `os.replace`), like `config.json` (§3.5). Each read-modify-write of it (`_notify`, `_clear_notice`, `_take_notices`) holds the lock file `notices.json.lock`, made with exclusive create (`os.O_CREAT | os.O_EXCL`), retried every 20 ms for up to 2 seconds (then the write goes on without it rather than holding up a hook) and removed afterwards; a lock older than 10 seconds was left by a killed process and is removed. Without the lock, two hooks writing notices at the same time keep only one of them, and the other is never shown.

In tests, always point `NOTICES_FILE` and `AUDIT_LOG` to a temporary folder (never write to the real `~/.n3mc`).
- **Response Target**: Around 0.7s (total of embedding generation + DB search). Treat this as a target, not a strict requirement, as it depends on hardware, OS, and model cache state.
- **First Start**: Because model preloading runs before uvicorn starts, every start of the server takes time, not only the first one. Even with the model already cached, a hook that has to start the server waits tens of seconds for the model to load (the calls after it take about a second). When the model is not cached yet, its download takes 2–10 minutes; the hooks wait at most 60 seconds and go on without the server ("PID file handling" above). This is an accepted behavior by design; the hooks' `"timeout": 120` (§4 "Hook time limit") covers the wait.

### SQLite Durability Settings
Force the following on every connection:
```sql
PRAGMA synchronous = FULL;
PRAGMA journal_mode = WAL;
PRAGMA wal_autocheckpoint = 1000;
```

- `PRAGMA wal_autocheckpoint = 1000;` — Automatic checkpoint when WAL grows past 1000 pages (~4MB). Prevents unbounded WAL growth during long-running sessions.

### Immediate Physical Writes (No Modifications or Optimizations Allowed)
On `--buffer` or API-based saves, complete INSERT and COMMIT at that instant.

**The following are absolutely prohibited (even for performance improvement):**
- Write buffering (`write_buffer`, `batch_insert`, deferred COMMIT, etc.)
- Asynchronous writes (`asyncio`, thread queues, background tasks, etc.)
- Transaction batching (combining multiple INSERTs into one transaction)

> **Note: Background of immediate physical save**
> A record that is held in memory (buffered) instead of being committed at once is lost if the process is forcibly terminated before the deferred write. Committing at the moment of saving means a forced termination right after a save loses nothing. Durability takes priority over speed. This is not a performance choice but an immutable design constraint.

### Identifiers

- **Owner ID**: Generate a UUIDv4 on first launch and save it to `config.json`. Stamp it on every record. Used to preserve data provenance when merging N3MC instances.
- **Local ID**: Generate a UUIDv4 on first launch (if absent from `config.json`) and save it persistently. Identifier for the N3MC installation (or agent). Stamp it on every record. For multi-agent scenarios, the `/buffer` API accepts a `local_id` parameter to specify an agent-specific UUIDv4 (falls back to config.json value when omitted).
  - **Use cases**: Multiple Claude Code installations (each machine or install gets its own `local_id`); different agents sharing the same N3MC DB (e.g., Claude Code + CordX each run as separate instances with distinct `local_id`s); separating memories by agent type or project environment.
  - **Note**: In Free, `local_id` is stored per-record but not used in ranking. The `B_local` bias multiplier that prioritizes same-environment memories is a Pro feature.
- **Session ID**: A grouping key for one task / project / conversation. **Resolution order**: (1) explicit `session_id` argument on the `/buffer` and `/search` API calls (highest priority — used by hosts that already track sessions, e.g. n3memory-lite assigns task numbers, an Ollama-style chat picker can pass the chat id); (2) `N3MC_SESSION_ID` environment variable (the CLI `--buffer` / `--search` send the calling process's value as the (1) `session_id` when it is set. The resident server is usually started by a hook, so the server's own environment does not have a value the user set on the CLI side; without sending it, the user's value has no effect); (3) per-process UUIDv4 generated at server startup (fallback for clients like Claude Code that cannot read a host session id). Stored on every record but **not persisted to `config.json`** — `session_id` is meant to identify a transient task / project, not a persistent installation. Drives the `b_session` ranking bias (match=1.0 / mismatch=0.6) so memories from the current task surface above unrelated past sessions.

Complete `config.json` schema (auto-initialize any missing fields with the default values below):

```json
{
  "owner_id":             "<UUIDv4 auto-generated>",
  "local_id":             "<UUIDv4 auto-generated>",
  "bind_host":            "127.0.0.1",
  "server_port":          18520,
  "connect_server_port":  null,
  "connect_server_root":  null,
  "embed_model":          "intfloat/multilingual-e5-base",
  "half_life_days":       90,
  "bm25_min_threshold":   0.1,
  "search_result_limit":  20,
  "min_score":            0.2,
  "search_query_max_chars": 2000,
  "vector_min_cos":       0.85,
  "relative_min_score_ratio": 0.6,
  "min_results":          3,
  "pair_top_n":           3,
  "pair_max_chars":       3000,
  "version_order_enabled": true,
  "version_sim_threshold": 0.98,
  "version_min_chars":    100,
  "reply_sim_rerank_enabled": false,
  "reply_sim_alpha":      0.3,
  "reply_sim_floor":      0.80,
  "reply_sim_span":       0.15,
  "weak_related_bonus":   0.025,
  "pair_dedupe_enabled":  true,
  "context_max_chars":    9500
}
```

- `bind_host`: Address the server listens on. Keep the default `127.0.0.1` (§3 "Resident FastAPI Server").
- `search_result_limit`: Maximum number of results returned by `--search` (1–1365, §3.5 "Allowed values").
- `min_score`: Excludes results whose `filter_score` (the score without `time_decay` and `b_session`; §3 "Ranking Formula") is below this value from `--search` output (default `0.2`). Set to `0.0` to disable.
- `search_query_max_chars`: Maximum characters used from a search query (default `2000`). The embedding model (512 tokens) cannot process more than ~2000 chars meaningfully. Increase at the cost of slower FTS queries.
- `vector_min_cos`: Minimum cosine similarity for a vector-search candidate (default `0.85`). With multilingual-e5, even unrelated records score 0.80–0.85, so candidates below this are discarded. **0.85 was measured with `multilingual-e5-base`.** Re-measure for other embedding models. A reasonable range is 0.80–0.88 (lower picks up more but mixes in weakly related records; higher shortens the injected context but is more likely to drop relevant records).
- `relative_min_score_ratio`: Discards results whose `filter_score` is below this fraction of the highest `filter_score` (default `0.6`; §5 "Search Result Filtering and Ordering"). Set to `0.0` to disable.
- `min_results`: When fewer results than this pass the floors, the shortfall is filled with **weak matches** — candidates the floors dropped, shown under a separate heading (default `3`; §5 "Search Result Filtering and Ordering", step 7). Set to `0` to disable the fill.
- `pair_top_n` / `pair_max_chars`: Only the exchanges of the top `pair_top_n` results are injected as Q-A exchanges, up to `pair_max_chars` characters in total (§5 "Q-A Pairing Contract").
- `version_order_enabled` / `version_sim_threshold` / `version_min_chars`: Ordering newer versions of the same content first (§5). `0.98` was also measured with `multilingual-e5-base`.
- `reply_sim_rerank_enabled` / `reply_sim_alpha` / `reply_sim_floor` / `reply_sim_span`: Re-ranking by similarity to the reply (§5 "Search Result Filtering and Ordering", step 2b). Off by default. `0.80` and `0.15` were measured with `multilingual-e5-base`; another embedding model changes the cosine range, so re-measure them.
- `weak_related_bonus`: The weight of the related-term bonus used when weak matches are filled in (default `0.025`; §5 "Search Result Filtering and Ordering", step 7). Set to `0` to disable the bonus.
- `pair_dedupe_enabled`: a chunk printed under Top matches is not printed again in the Q-A exchanges (§5 "Q-A Pairing Contract", 5).
- `context_max_chars`: The upper bound on the size of the `# Recalled Memory Context` block that the UserPromptSubmit hook prints (default `9500`; allowed 2000–10000). Claude Code moves hook output longer than 10,000 characters to a file and leaves only the first 2,000 characters as an excerpt in Claude's context, so the search results of a longer block never reach Claude. A manual `--search` is not limited (§5 "Context size limit").
- `dedup_threshold` and `context_char_limit` from v1.3.x are **removed**. If they remain in an existing `config.json`, they are ignored (no need to delete them).
- Write values without quotes (`"vector_min_cos": 0.83`). Values of the wrong type or outside the allowed range are ignored (§3.5 "Allowed values").
- Editing `config.json` changes `code_version`, so the next command automatically restarts the server and the new values take effect.
- Internal processing parameters such as KNN fetch count (K value) and `--repair` batch size are left to the implementer's discretion. The K value must stay within sqlite-vec's limit of 4,096 for every allowed `search_result_limit` (the default is `3 × search_result_limit`; §3.5 "Allowed values").

> **Multi-account usage on a single PC**: When running multiple Claude Code accounts on one machine and connecting them to the same N3MC server (same `server_port` and DB path), each account's `config.json` is auto-generated independently, resulting in different `owner_id` / `local_id` values. In the Free edition this does not affect ranking, but after upgrading to Pro, memories from other accounts will have `B_local=0.8` decay applied. To treat all accounts' memories equally, copy the first account's `config.json` to the other accounts so that `owner_id` / `local_id` are unified.

> **Team sharing: not supported.** The CLI always connects to `127.0.0.1:<server_port>` (there is no setting for a remote server address), the server has no authentication or encryption, and it rejects requests whose `Host` header is not local or that carry an `Origin` header (§3 "Resident FastAPI Server"). Keep `bind_host` at its default. Sharing one memory DB across a team would need a different design.

> **Database migration (advanced)**: The current specification assumes SQLite + sqlite-vec, but for larger teams, migration to PostgreSQL + pgvector is technically feasible. Consult Claude Code for schema compatibility, connection pooling, and migration procedures.

- **Primary Key**: UUIDv7 (time-sortable; generated at DB insert time). Use the external library `uuid7` (PyPI). Import it as `from uuid_extensions import uuid7` and use `str(uuid7())` as the ID (the distribution is named `uuid7` but the module is `uuid_extensions`; `import uuid7` raises `ModuleNotFoundError`).

### Ranking Formula

```
Final Score = (cos_sim × 0.7 + keyword_relevance × 0.3) × time_decay × b_session
```

**Function names (`core/processor.py`)**: the parts of the formula and of the search are these functions; the tests of §7 call them by these names and arguments:

| Function | Returns |
|---|---|
| `cosine_sim_from_l2(l2_distance)` | `cos_sim` (below) |
| `compute_time_decay(ts, half_life_days, now=None)` | `time_decay` (below). `ts` is the record's `timestamp` (ISO 8601; without a time zone it is read as UTC); `now` defaults to the current UTC time; a `ts` that cannot be read gives `1.0` |
| `keyword_relevance(bm25, max_abs, threshold, small_db=False)` | `keyword_relevance` (below). `bm25` is the raw `bm25()` value, `max_abs` the largest `-bm25` of that table's results, `threshold` is `bm25_min_threshold`, `small_db` is true while `memories` holds 2 or fewer rows (the exception below) |
| `b_session(record_session, current_session)` | `1.0` when both are equal and `current_session` is not `None`, otherwise `0.6` |
| `combined_score(cos_sim, keyword_relevance, time_decay, b_session)` | the pair `(score, filter_score)` (table "`time_decay` and `b_session` order; they do not filter" below) |
| `hybrid_search(conn, query, cfg, session_id=None, since=None, until=None)` | the whole search of §5 "Search Result Filtering and Ordering": `{"results", "pairs", "pairs_omitted"}` as in §4.5 "Response Format"; an empty query gives empty values |
| `render_memory_context(query, data, notices=None, dedupe_pairs=False, max_chars=None)` | the `# Recalled Memory Context` text made from that `data` (§5), with `notices` (a list of messages) at the top; `dedupe_pairs` is §5 "Q-A Pairing Contract", 5, and the hook's search passes the value of `pair_dedupe_enabled` |
| `render_placeholder(text, notices=None)` | the output without results: the heading `# Recalled Memory Context`, a blank line, the notices, then the line `text` (for example `_(memory search unavailable: …)_`) |

**cos_sim (Mathematical Correctness)**:

$$cos\_sim = \max(0,\ 1.0 - \frac{L2\_distance^2}{2})$$

- When vectors are L2-normalized, `L2_distance² = 2(1 - cosθ)` holds, making the above formula equivalent to `cosθ`.
- Negative values (opposite-direction vectors) break ranking, so clamp with `max(0, ...)`.
- **Prerequisite**: This formula is invalid if `normalize_embeddings=True` has not been applied.

**keyword_relevance (Normalizing FTS5 BM25)**:

SQLite FTS5's `bm25()` returns negative values (more negative = more relevant). Normalize to `[0.0, 1.0]` as follows:

1. If the absolute value of the raw score is less than `bm25_min_threshold` (value from `config.json`, default `0.1`) (nearly irrelevant), set `keyword_relevance = 0.0`.
2. Otherwise, normalize by the maximum absolute value in the result set:

$$keyword\_relevance = \frac{-bm25\_score}{\max(1.0,\ \max_{results}(-bm25\_score))}$$

If the search returns 0 results, set `keyword_relevance = 0.0`.

**Exception: DBs with 2 or fewer records**: with one or two records FTS5 clamps IDF to about `1e-6`, so a genuine match scores about `-2e-6`, step 1 turns it into 0 and the keyword hit disappears (with no embedding available the search returns nothing). Only while `memories` holds 2 or fewer rows, skip step 1 and use `keyword_relevance = -bm25_score ÷ max(-bm25_score)` (the best hit is 1.0). With 3 or more records the formula above applies unchanged.

The keyword search runs on two FTS5 tables (trigram and CJK bigram, below). Normalize each table's bm25 by **that table's own** maximum; a record found by both keeps the higher `keyword_relevance`.

**FTS5 Table Definition**: Always create the FTS5 virtual table with `tokenize='trigram'`. **Use a standalone (non-`content=`) FTS5 table** — do NOT use the external-content variant (`content='memories', content_rowid='rowid'`). External-content FTS5 does not support the natural `DELETE FROM memories_fts WHERE rowid = ?` pattern required by `delete_memory` and the `--repair` migration loops; it requires a `INSERT INTO memories_fts(memories_fts, rowid, content) VALUES('delete', ?, ?)` ritual instead, and getting that wrong corrupts the FTS index ("database disk image is malformed"). The standalone form keeps a private FTS shadow whose rowid we align with `memories.rowid` ourselves: after `INSERT INTO memories(...)`, retrieve `cursor.lastrowid` and pass it to `INSERT INTO memories_fts(rowid, content) VALUES (?, ?)`.

```sql
-- memories table (UUIDv7 as primary key; rowid is implicitly managed by SQLite)
CREATE TABLE memories (
    id        TEXT PRIMARY KEY,  -- UUIDv7
    content   TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    owner_id  TEXT NOT NULL,
    local_id  TEXT,             -- N3MC install identifier (from config.json; can be overridden via API for multi-agent scenarios)
    agent_name  TEXT,             -- Identifies the AI agent that wrote the record (e.g. "claude-code"). NULL for records written before v1.1 or without agent tagging
    session_id  TEXT,             -- Conversation / task grouping key (§3 "Identifiers"); drives b_session
    turn_id     TEXT              -- Q-A exchange key shared by the [user] and [claude] rows of one turn (§5 "Q-A Pairing Contract")
    -- SQLite automatically assigns an implicit INTEGER rowid to every table
);
CREATE INDEX IF NOT EXISTS idx_memories_turn_id ON memories(turn_id);

-- FTS5 standalone — rowid alignment with memories.rowid is maintained manually (trigram: substring matching that also works for Japanese)
CREATE VIRTUAL TABLE memories_fts USING fts5(
    content,
    tokenize='trigram'
);

-- CJK bigram index: stores bigram_text(fts_index_text(content)); same rowid as memories
CREATE VIRTUAL TABLE memories_fts_bi USING fts5(
    content,
    tokenize='unicode61'
);

-- sqlite-vec KNN vector search (linked to memories table via rowid)
CREATE VIRTUAL TABLE memories_vec USING vec0(
    embedding float[768]
);
-- On INSERT: INSERT INTO memories_vec(rowid, embedding) VALUES (memories.rowid, serialize_vector(vec))
-- On DELETE: DELETE FROM memories_fts WHERE rowid = <rowid>; DELETE FROM memories_fts_bi WHERE rowid = <rowid>; DELETE FROM memories_vec WHERE rowid = <rowid>;
-- ⚠️ When deleting from memories, always delete from memories_fts, memories_fts_bi and memories_vec in the same transaction.
--    Orphaned records in vec/fts will corrupt search results.
```

**Schema Migration (`migrate_schema`)**: At startup, check `PRAGMA table_info(memories)` and add any missing columns idempotently:

```sql
ALTER TABLE memories ADD COLUMN local_id  TEXT;
ALTER TABLE memories ADD COLUMN agent_name  TEXT;
ALTER TABLE memories ADD COLUMN session_id  TEXT;
ALTER TABLE memories ADD COLUMN turn_id  TEXT;
CREATE INDEX IF NOT EXISTS idx_memories_turn_id ON memories(turn_id);  -- after turn_id exists
```

Additionally, `migrate_schema()` detects if the existing `memories_fts` table was created with `tokenize='porter unicode61'` and automatically recreates it with `tokenize='trigram'`, re-indexing all records. This one-time migration lets existing databases benefit from the improved Japanese search precision.

`agent_name TEXT` — identifies the AI agent that wrote the record (e.g. `"claude-code"`). `NULL` for records written before v1.1 or without agent tagging.

> **Note: Rationale for FTS5 Tokenizer Selection**
> `trigram` is adopted for substring matching optimized for Japanese text. Japanese has no spaces between words, so a word-boundary tokenizer such as `porter unicode61` treats a whole sentence as one token and effectively disables FTS. `trigram` indexes 3-character substrings, so Japanese keyword search works without morphological analysis. It also works for space-separated languages such as English, and the Free edition is published on PyPI and used in every country, so the default must work in any language (English word-form normalization such as "running" → "run" is not performed; the vector search covers it). Users adapt the final tokenizer to their own language and environment (e.g. `porter unicode61` for English-centric use, or a morphological analyzer); the README says so.

**FTS5 Constraint**: The `trigram` tokenizer indexes **3-character** units (characters, not bytes). A term of fewer than 3 characters — `AI`, `東京`, `龍馬` — can never match (FTS5 returns no rows for it). `_build_fts_query` therefore drops terms shorter than 3 characters; when no term is left, skip the trigram search (the bigram index below still runs). (Counting the unit as "3 bytes" instead would let 2-character Japanese terms such as `東京` pass the check and always return 0 rows.)

**FTS Punctuation Stripping (mandatory on both INSERT and MATCH)**: Punctuation adjacent to words can cause tokenization mismatches. Apply the **same punctuation stripping function** both when **INSERTing into FTS5** and when **building the MATCH query**:

```python
_FTS_PUNCT_RE = re.compile(r'[「」『』【】（）()\[\]{}<>〈〉《》・、。,.!！?？;；:：\-―─…\'\"“”‘’]')

def strip_fts_punctuation(text: str) -> str:
    cleaned = _FTS_PUNCT_RE.sub('', text)
    return re.sub(r'\s+', ' ', cleaned).strip()

# N3MC's own role prefix (once, at the start) and the `[code omitted]` placeholder are not words of the record
_FTS_ROLE_PREFIX_RE = re.compile(r'^\[(?:user|claude)(?: \d+/\d+)?\] ?')

def fts_index_text(content: str) -> str:
    return _FTS_ROLE_PREFIX_RE.sub('', content, count=1).replace('[code omitted]', ' ')

# On INSERT: store original text in memories table; in FTS, the text without the prefix and [code omitted], punctuation stripped
INSERT INTO memories_fts(rowid, content) VALUES (?, strip_fts_punctuation(fts_index_text(content)))

# On MATCH: control chars and punctuation → spaces → split on
# whitespace. A word of more than 3 characters that contains CJK is split into
# its overlapping 3-character grams, and hiragana-only grams are dropped; other
# words of 3+ characters stay whole; shorter words are dropped. Remove
# duplicates, keep at most 40 terms, wrap each in "..." (escaping " as ""),
# join with OR.
_FTS_MAX_TERMS = 40  # Prevent FTS5 freeze on large text input
_FTS_CTRL_RE = re.compile(r'[\x00-\x1f\x7f]')
_CJK_CHAR_RE = re.compile(r'[々-〇぀-ヿ㐀-鿿豈-﫿가-힯]')
_HIRAGANA_ONLY_RE = re.compile(r'^[぀-ゟー]+$')

def _build_fts_query(query: str) -> str:
    terms, seen = [], set()
    for word in _FTS_PUNCT_RE.sub(' ', _FTS_CTRL_RE.sub(' ', query or '')).split():
        if len(word) > 3 and _CJK_CHAR_RE.search(word):
            grams = [word[i:i + 3] for i in range(len(word) - 2)]
            grams = [g for g in grams if not _HIRAGANA_ONLY_RE.match(g)]
        elif len(word) >= 3:
            grams = [word]
        else:
            grams = []
        for g in grams:
            if g not in seen:
                seen.add(g)
                terms.append(g)
    terms = terms[:_FTS_MAX_TERMS]
    if not terms:
        return ""                                  # → skip the trigram search
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in terms)
```

- **The INSERT side keeps words joined** (`strip_fts_punctuation` removes punctuation), so no FTS re-registration or migration marker is needed for the query rules below. Only the query side turns punctuation into spaces. Example: the stored `架空の惑星「アルファ9」の気温設定` is indexed as `架空の惑星アルファ9の気温設定`; the query `「アルファ9」の気温は？` becomes the terms `アルフ`, `ルファ`, `ファ9`, `の気温`, `気温は` (OR).
- **Words written by N3MC are not indexed**: on every path (`insert_memory`, the re-insert and the one-time steps of `/repair`), the text put into the two FTS tables is made from `fts_index_text(content)`: it removes the leading role prefix (the part matched once by `^\[(?:user|claude)(?: \d+/\d+)?\] ?`) and turns every `[code omitted]` into a space. The record's content is stored with them, so without this every reply row has the word `claude`, every question row the word `user`, and every row with a replaced code block the words `code` and `omitted`; a question containing these words (`Claude Code settings`) then matches unrelated rows by keyword. Brackets typed by the user (`[Alpha-9]`, a `[claude]` in the middle of the text) are content and stay.
- **Why OR**: do not join the quoted terms with AND (FTS5's implicit operator). The hook uses the whole user message as the query, so with AND a sentence such as `what is the quick fox doing in my DB` would return 0 rows even when a record contained `quick` and `fox`, and a Japanese sentence without spaces would be one long term that matched only a record containing that exact sentence. The keyword part (30 %) of the score would therefore be almost always 0 in automatic searches. With OR, a record matches when it contains any term, and FTS5's `bm25()` ranks records with more and rarer terms higher. Terms shorter than 3 characters never match under trigram and are dropped.
- **Why CJK words are split into 3-character grams**: without the split, a Japanese sentence without punctuation is one term and matches only a record containing that exact sentence. On a real N3MC-Pro DB (200 recent prompts), only 33% of the prompts got any FTS hit without the split; with the grams OR-ed, 97% did, and `bm25()` ranks records by how many and how rare the shared grams are. Hiragana-only grams (`してく`, `ください`) appear in most records and are dropped. This also turns a space-separated query (English) into OR of its words.

**CJK characters**: `_CJK_CHAR_RE` also covers `々` `〆` `〇` (U+3005–U+3007), so `佐々木` and `時々` stay one run. The rules version is `"3"`: a DB marked `"2"` is rebuilt by `/repair` as described below.

**CJK bigram index (`memories_fts_bi`)**: the trigram index cannot match a 2-character word (`記憶`, `設定`, `PR`). A second standalone FTS5 table (`tokenize='unicode61'`) stores `bigram_text(fts_index_text(content))`: after `strip_fts_punctuation`, each CJK run (a run of `_CJK_CHAR_RE` characters) becomes its overlapping 2-character grams and other runs stay whole (`N3MCの設定` → `N3MC の設 設定`).

- `insert_memory` writes both tables. **Every delete path** deletes from both (see above).
- The query side (`build_bigram_query`) OR-s the query's bigram tokens, quoted. Hiragana-only tokens are dropped when anything else is left; a 1-character non-CJK token is dropped.
- `hybrid_search` always searches both tables (`search_fts` and `search_fts_bigram`) and merges them as described under "keyword_relevance". If the bigram search fails, continue with the trigram results.
- Records saved before the table existed are indexed once by `--repair` (key `fts_bigram` of the `meta` table, §3.5; shares the `max_records` budget with the other steps; its marker is written only when every row is indexed).
- **When the rules for the indexed text change, `/repair` rebuilds it once**: the version of the rules of `fts_index_text` is the constant `FTS_TEXT_RULES = "3"`. When the `meta` key `fts_text_rules` differs from it (including when it is missing), `/repair` reads all rows in `rowid` order, 200 at a time, deletes the rows with that rowid from `memories_fts` and `memories_fts_bi`, and inserts them again with the text of the current rules (also into a table that had no row). It proceeds like the FTS punctuation cleaning (§3.5 "Migration Batch Processing": keyset, position in the `meta` key `fts_text_cursor`, obeys `max_records`). When it has read to the end, it writes `fts_text_rules` and deletes `fts_text_cursor`. On a new DB too, the first `/repair` writes `fts_text_rules`. Without the rebuild, old rows keep words such as `[claude]`.
- Why (measured in N3MC-Pro, 138 labeled questions): removing the bigram index lowered MRR by 0.046 (95% interval −0.089 to −0.007).

> **⚠️ Quoting each term is mandatory**: Even after punctuation stripping, ASCII symbols such as `\ / # = @ * $ % + ^ ~ |` and bare `AND` / `OR` / `NOT` / `NEAR` remain. Passing them to `MATCH` as-is causes an FTS5 syntax error (`fts5: syntax error near "\"`, etc.), `/search` returns HTTP 500, and memory injection degrades to "memory search unavailable" (observed on about 12% of prompts). Wrapping each term as an FTS5 string `"..."` makes symbols and operators match literally. (The quoted terms are joined with `OR`; the `OR` written between them is outside the quotes and is the operator, while a user's `OR` inside a term stays literal.)
>
> **Keep searching on exceptions**: `hybrid_search` catches exceptions from `search_fts` and continues with no keyword results (vector search only). An FTS failure must not fail the whole search.

During `--repair`, detect existing FTS records that were indexed with punctuation and re-register them with stripped text. This FTS cleaning runs as a **one-time migration**: after completion, write the key `fts_punct_cleaned` of the `meta` table (§3.5 "Index metadata"). If the key exists, skip the scan to avoid a full-table scan on every session start.

**Score for FTS-only Hits**: Records that appear in FTS results but not in vector search results should be included in results with `cos_sim = 0.0` for integrated score calculation. Their final score is at most `0.3 × time_decay × b_session`, but they must not be excluded from ranking. Because `min_score` (0.2) and the relative cutoff are judged on `filter_score` (the score **without** `time_decay` and `b_session`, below), a keyword-only hit (at most 0.3 as a `filter_score`) is kept when its `keyword_relevance` is at least 0.67, however old it is and whichever session wrote it.

**Vector Search owner_id Filter**: Since `search_vector` is a single-user system, no filtering by `owner_id` is performed. KNN search targets all records. (This is a deliberate design decision; multi-user support would require rework.)

**Filtered vector search (`--since` / `--until`)**: vec0 KNN (`k = ?`) first selects the k nearest records from the whole table, so applying the time range afterwards leaves almost no in-range records. When a filter is present, **run KNN only over the filtered rowids**. Do it in two steps:

```sql
-- 1) get rowid and distance from memories_vec
SELECT rowid, distance FROM memories_vec
 WHERE embedding MATCH :vec AND k = :k
   AND rowid IN (SELECT rowid FROM memories WHERE timestamp >= :since AND timestamp <= :until)
-- 2) look up memories by those rowids
```

- KNN with `rowid IN (subquery)` is confirmed on sqlite-vec v0.1.7. If it raises `sqlite3.OperationalError` (older sqlite-vec, etc.), fall back to computing `vec_distance_l2(embedding, :vec)` for every filtered row and sorting by distance (`_search_vector_exact`).
- Without a filter, use `search_vector` (KNN over the whole table) as before.

**time_decay (half-life of `half_life_days` days)**:

$$time\_decay = 2^{-\frac{days\_elapsed}{half\_life\_days}}$$

`days_elapsed` is the elapsed days (floating point) since the record's creation timestamp. Use the `half_life_days` value from `config.json` (default 90).

`time_decay` **only orders** the results: it is part of `score`, not of `filter_score`, so an old record is ranked below a newer one of the same relevance but is never dropped for its age (see the table below).

**Bias coefficients (Free edition)**:

| Bias | Condition | Coefficient (fixed value) |
| :--- | :--- | :---: |
| **$b_{session}$** | Matches current `session_id` | **1.0** |
| | Mismatch or NULL | **0.6** |

- `b_session` is the **only** bias multiplier in Free. It groups memories that belong to the same task / project / conversation, so the ongoing exchange surfaces above unrelated past sessions. The stronger `0.6` mismatch penalty makes the current session the primary ranking signal beyond raw similarity and freshness.
- Bias coefficients are fixed values and cannot be changed via the configuration file.
- Compute `b_session` in Python, in the same loop that merges the vector and FTS candidates (the two result sets are combined in Python, so a SQL `CASE` would not help).

**`time_decay` and `b_session` order; they do not filter**: every candidate carries two values:

| Value | Formula | Used for |
|---|---|---|
| `score` | `filter_score × time_decay × b_session` = `(cos_sim × 0.7 + keyword_relevance × 0.3) × time_decay × b_session` | The order of the results (and the `score=` shown) |
| `filter_score` | `cos_sim × 0.7 + keyword_relevance × 0.3` (no `time_decay`, no `b_session`) | `min_score` and the relative cutoff (§5 "Search Result Filtering and Ordering", steps 2 and 4), and the order of the weak matches (step 7) |

> **⚠️ Why**: if both floors compared the final score, `b_session` (0.6) and the relative cutoff (0.6) would multiply. As soon as the current session had one vector hit (cos ≥ 0.85, score ≥ 0.6), another session's record would need `cos × time_decay ≥` the top cos to survive: with the 90-day half-life, **every record from another session older than about 21 days would be cut even when its content matched exactly** (example: a current-session record at cos 0.86 stays, a 30-day-old record from another session at cos 0.99 scores 0.33 and falls under the cutoff 0.602 × 0.6 = 0.361). A keyword-only hit from another session (at most 0.18) would always be under `min_score` 0.2, and manual `--search` treats every record as another session, so it would never show keyword-only hits. The current session's records are already in Claude's context; cutting everything else would defeat the purpose of cross-session memory.

> **⚠️ Why `time_decay` is not in `filter_score` either**: if `filter_score` were multiplied by `time_decay` and compared with `min_score` (0.2), then with the 90-day half-life a record would stop being returned at about 150 days (cos 0.86) to 180 days (cos 0.95) **even when it was the only record in the DB**; it would stay in the DB and in `--list`, but search could no longer reach it. In a measurement with the real model (50 records, 26 questions), making every record one year older dropped recall@3 from 23/26 to **0/26**. §1 promises a lifelong asset, so age may lower a record's rank but must not hide it. Without `time_decay` in `filter_score`, the one-year-old set returned 23/26 again, with the same number of results and no more noise.

- `b_local` (agent / installation grouping) is **not** applied in Free — every record is treated as `b_local = 1.0` regardless of match. The `B_local` multiplier that separates memories per agent / install is a **Pro feature**; in Pro it applies `b_local = 1.0` on match and `b_local = 0.8` on mismatch.

### Clean CLI
Keep model load warnings and similar output out of the CLI's stdout (which becomes Claude's context). When launching the FastAPI server as a subprocess from `n3memory.py`, redirect its streams as follows (handled internally, not by the caller):

```python
import os, subprocess, sys
log = open(SERVER_LOG, "ab")          # .memory/server.log, truncated first if > 1 MB
kwargs = {}
if os.name == "nt":
    kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
else:
    kwargs["start_new_session"] = True
proc = subprocess.Popen(
    [*python_cmd(), '-m', 'n3memorycore.n3memory', '--run-server'],   # python_cmd(): "Safe import path" below
    stderr=log, stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
    cwd=_server_cwd(),   # the data folder (HOME_DIR); a source checkout run in place: that folder
    **kwargs,
)
```

- stderr goes to `.memory/server.log`, not `DEVNULL`, so a server that fails to start leaves its reason behind (§3 "Starting the server").
- The detach flags keep the server alive after the hook process that started it exits.
- `cwd` is the data folder (§3 "Starting the server"). Left as the hook's folder, that folder could be neither deleted nor renamed by the user while the server runs (Windows).

- The `-m n3memorycore.n3memory` form is required so the package's relative imports resolve. Do **not** spawn the server by absolute file path.
- The caller (e.g., hooks in `settings.json`) does not need to add any redirects.

**Safe import path**: `python -m <module>` puts the current folder first on `sys.path`. The hooks and the commands of §4 run in the folder the user has open in Claude Code. Without the two rules below, a file in that folder with the name of any module N3MC imports (for example `shlex.py` or `fastapi.py` in a repository the user has just cloned) is imported, and runs, inside N3MC.

**Rule 1 — entry modules drop the current folder.** Every module of the package that can be the program's entry — the ones that end with `if __name__ == "__main__":`; here `n3memory.py`, `n3mc_hook.py` and `n3mc_stop_hook.py` — has the following block as its **first statements**, right after the docstring and before any other import (in the hook modules, the UTF-8 block comes after it):

```python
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
```

- It acts only when the module is the program (`python -m …`). Imported by a console script or by a test, it does nothing: a library must not change the `sys.path` of the program that imports it.
- `os` and `sys` are already loaded when the block runs, so importing them reads no file.
- The entry is kept when the package itself lives in the current folder (a source checkout run in place, not installed): without it the package could not be found.

**Rule 2 — children are started with `python_cmd()`.** `paths.py` has:

```python
def python_cmd():
    """The command that starts a child Python: [sys.executable], plus -P on Python 3.11 and later so
    that the child does not put the current folder on sys.path (see the safe-path block at the top of
    the entry modules). -P is left out when this package itself lives in the current folder (a source
    checkout run in place), because the child could then not find the package."""
    import sys
    cmd = [sys.executable]
    try:
        cwd = os.path.normcase(os.path.abspath(os.getcwd()))
        pkg_parent = os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if sys.version_info >= (3, 11) and pkg_parent != cwd:
            cmd.append("-P")
    except Exception:  # noqa: BLE001
        pass
    return cmd
```

Every child Python process — the server in the code above and the calls of the hook modules — is started as `[*python_cmd(), '-m', …]`, never as `[sys.executable, '-m', …]`. `-P` (Python 3.11) keeps Python from adding the current folder at all, which also covers a folder there that has the name of this package.

**What the rules do not cover**: a folder or file in the current folder with the name of this package itself (`n3memorycore`), when the program is entered by `python -m …` typed in that folder (the commands of §4, and a hook registered in the `python -m` form). The block is never reached, because the other package is the one that is imported. On Python 3.10 the same holds for the children (there is no `-P`), and a `runpy.py` in that folder runs as well. Entering through the console scripts, or with `python -P -m …` on Python 3.11 and later, avoids it.

**Character Encoding (UTF-8)**: At the start of `main()` in `n3memorycore/n3memory.py`, **AND at module top of `n3memorycore/n3mc_hook.py` and `n3memorycore/n3mc_stop_hook.py`** (before any `sys.stdin.read()` or `subprocess.run` invocation), execute the following to resolve character corruption in Windows cp932 environments from within the program itself:

```python
for _stream_name in ("stdin", "stdout", "stderr"):
    _s = getattr(sys, _stream_name, None)
    if _s is not None and hasattr(_s, 'reconfigure'):
        try:
            _s.reconfigure(encoding='utf-8')
        except Exception:
            pass
```

- With this, the caller does not need to specify `python -X utf8`.
- `reconfigure` is available from Python 3.7 onward. For older environments, use the `PYTHONUTF8=1` environment variable as an alternative.
- All multilingual text (Japanese, English, Chinese, etc.) is unified as UTF-8.
- ⚠️ **The reconfigure block is required in EVERY Python entry point that reads stdin or pipes stdin into a subprocess** — that includes `n3memorycore/n3memory.py`, `n3memorycore/n3mc_hook.py`, AND `n3memorycore/n3mc_stop_hook.py`. Forgetting it on any one of them silently mojibakes non-ASCII input on Windows (Japanese, em-dashes, etc.); the corrupted bytes are then persisted to `audit.log` and the DB and cannot be recovered. Run the block at module top in the hooks (not inside `main()`) so it precedes the first `sys.stdin.read()`.

**Path Portability**: All file path construction in Python code must use `os.path.join()` or `pathlib.Path`. Hardcoded path separator characters (`\` or `/` as string literals in path construction) are prohibited. The system must run on Windows and Linux without code changes.

```python
# Correct
import os
db_path = os.path.join(base_dir, "data", "memory.db")

# Also correct
from pathlib import Path
db_path = Path(base_dir) / "data" / "memory.db"

# Prohibited — hardcoded separator
db_path = base_dir + "/data/memory.db"   # NG
db_path = base_dir + "\\data\\memory.db" # NG
```

- Note: Paths in `settings.json` hook commands and `.claude/` configuration files are shell strings, not Python code. Use forward slashes (`/`) in those contexts (see §4 path separator warning).
- Supported platforms are **Windows and Linux** (tested on Windows 11 and Ubuntu). macOS is not a target. Regenerating from this spec on either OS must produce a working implementation without code changes.

---

## 3.5. Resilience & Error Handling

### config.json Corruption Recovery

Users edit `config.json` by hand (e.g. to tune `vector_min_cos`), so assume it may contain mistakes. **Never overwrite a mistyped `config.json`** (overwriting an unreadable file with defaults would wipe user settings such as a changed port).

| Case | Behavior |
|---|---|
| File does not exist | Save the defaults with a new `owner_id` and `local_id`, **creating the file exclusively** (see "Writing config.json" below) |
| Not valid JSON, or the top level is not an object (a leading UTF-8 BOM and UTF-16 with a BOM are read: Windows PowerShell 5.1 writes them with `Set-Content -Encoding UTF8` and `Out-File`) | **Do not rewrite `config.json`.** Run on the defaults meanwhile. Recover `owner_id` / `local_id` from the DB (below); if the DB has none either, use a new UUID **for this run only** (not saved). Emit the notice `config_unreadable` ("<path of config.json> cannot be read (<reason>). N3MC runs with default settings and did not change the file. Fix the file; the notice disappears once it can be read.", where `<reason>` is `<ErrorType>: <message>` of the read or parse error, or `the top level is not a JSON object`) |
| A value's type differs from the default (e.g. `"vector_min_cos": "0.83"` — a quoted number), or the value is outside its allowed range (table below) | Ignore **only that key** and use its default; use the other keys. Do not rewrite `config.json`. Emit the notice `config_type` naming the key ("<path of config.json>: these settings have a wrong type or a value out of range and were ignored (the defaults are used): <keys>. Write numbers without quotes.", where `<keys>` are the ignored keys, sorted and joined with `, `) |
| Reads correctly | Add any missing IDs or default keys and save. Clear the `config_unreadable` and `config_type` notices |

- **Both at once** (a value of a wrong type or out of range, and missing IDs or default keys): add the missing keys and save as in the last row, and leave the wrong value in the file as it is (it is not replaced by its default). That key alone still uses its default, and the `config_type` notice stays.

- Type check (`_config_value_ok(key, value)`): if the default is a boolean, accept only booleans; if a string, accept only strings; numbers follow the table below (booleans are never numbers). Keys whose default is `None` (`owner_id`, `local_id`, `connect_server_port`, `connect_server_root`) and keys not in the defaults are not checked.

**Allowed values**:

| Keys | Type | Allowed range |
|---|---|---|
| `server_port` | integer | 1–65535 |
| `connect_server_port`, `connect_server_root` | integer / absolute path, or `null` | checked in §3 "Connecting to another N3MC server on the same PC" |
| `search_result_limit` | integer | 1–1365 |
| `pair_top_n`, `pair_max_chars`, `search_query_max_chars`, `version_min_chars` | integer | ≥ 1 |
| `min_results` | integer | ≥ 0 |
| `context_max_chars` | integer | 2000–10000 (Claude Code moves hook output longer than 10,000 characters to a file; §5 "Context size limit") |
| `half_life_days` | number (int or float) | > 0 |
| `bm25_min_threshold` | number | ≥ 0 |
| `min_score`, `vector_min_cos`, `relative_min_score_ratio`, `version_sim_threshold`, `reply_sim_alpha`, `reply_sim_floor`, `weak_related_bonus` | number | 0–1 |
| `reply_sim_span` | number | > 0 |

- "Integer" means a JSON integer (`2000`). A float such as `2000.0` is **not** accepted, even when its value is whole: these keys are used as slice bounds and counts (`user_text[:search_query_max_chars]`): accepting `2000.0` would make every `--hook-submit` fail with `TypeError` before searching, and the user message would never reach the DB (it would only be in `audit.log`). A negative `server_port` or `half_life_days: 0` must not pass the check either.
- Out-of-range values are treated exactly like wrongly typed ones: that key alone uses its default and the `config_type` notice names it.
- **Why `search_result_limit` stops at 1365**: the vector search asks sqlite-vec for `k = 3 × search_result_limit` neighbours, and sqlite-vec refuses a `k` above 4,096. With 1366 or more, every vector search would return nothing (sqlite-vec: "k value in knn query too large"; only a log warning) and the search would go on with keyword hits only. 3 × 1365 = 4,095 is the largest value that works.

**Writing `config.json`**:

- **Creating** a missing file uses exclusive creation (`open(path, "x")`). If it fails with `FileExistsError`, another process created the file first: read that file instead of writing. Two hooks starting at the same time on a fresh install therefore end up with one `owner_id` (without it, two different ones could be written, the second overwriting the first after records had been stamped with it).
- **Updating** an existing file (adding missing keys) writes a temporary file in the same folder and replaces the original with `os.replace`, so an interrupted write never leaves a truncated `config.json`. `notices.json` is written the same way.
- **Filling in `owner_id` / `local_id` of an existing file** is serialized across processes: take the lock file `.memory/config.lock` with exclusive creation (retry every 0.05 s for up to 10 s; a lock file older than 10 s is stale and is removed), read `config.json` again inside the lock, add only what is still missing, write it with `os.replace`, then delete the lock. Every process uses the IDs found on disk (or written) under the lock. When the lock cannot be taken within 10 s (or cannot be created at all), fill in without it. (Without the lock, two processes that read the same file without IDs, with no records in the DB to recover them from, would each write its own `owner_id`, and the records of the process that lost would carry an ID that is not in the file.)
- Notices go through the §3 "Notices" mechanism (stderr, `audit.log`, and once a day at the top of search results). Fixing the file clears them on the next load.
- **ID recovery from the DB**: if `owner_id` or `local_id` cannot be obtained, use the most frequent value from existing DB records (`SELECT owner_id FROM memories GROUP BY owner_id ORDER BY COUNT(*) DESC LIMIT 1`). Only generate a new UUID if the DB also has no records.

> **Note: Background of DB-based ID recovery**
> If `owner_id`/`local_id` are silently regenerated, bias calculations for all existing memories become incorrect. DB recovery prevents this silent failure.

### DB Corruption Detection and Recovery

At server startup (`lifespan`), run the full `PRAGMA integrity_check` exactly once. In the `_buffer_direct` fallback path, run **`PRAGMA quick_check`** instead — `integrity_check` walks every row of every table and takes seconds-to-minutes on large DBs, which is unacceptable for a fallback path triggered on every HTTP failure, so the lightweight `quick_check` is used there. **Run the `quick_check` at most once per process**: remember the result in a module variable. While another folder's server holds the port, every chunk goes through `_buffer_direct`, so a check on every call would run `quick_check` once per chunk. In either case:

1. If the result is not `ok`, set the DB aside as `n3memory.db.corrupt-<YYYYmmddHHMMSS>.bak` (local time; if that name exists, `…-2.bak`, `…-3.bak`, …).
2. **Move** the `n3memory.db-wal` and `n3memory.db-shm` sidecar files with it, under the same name pattern (`n3memory.db.corrupt-<YYYYmmddHHMMSS>.bak-wal`, `…-shm`), instead of deleting them. The new empty DB must not replay the old WAL — moving them away achieves that just as deleting would — and the WAL may hold the most recent records, which `sqlite3 <backup> ".recover"` can still read when it sits next to the backup under matching names (rename them back to `<name>-wal` / `<name>-shm` before recovering). **Hold them before opening**: when the main file is not a database, SQLite deletes `-wal` / `-shm` while opening it, so there would be nothing left to move. Each time `_connect_checked` (below) opens the DB, first make a hard link of each existing sidecar named `<sidecar>.n3mc-hold` (`n3memory.db-wal.n3mc-hold`; a copy when a hard link cannot be made). **When that name already exists, leave it as it is and never write into it**: another opening of the DB at the same moment made it, and it can be a hard link to the live sidecar, so copying over it would overwrite the live `-shm` / `-wal` and damage the DB. Make the copy under a temporary name in the same folder and rename it to the hold name with `os.replace`. Read the sidecar through an ordinary `open(…, "rb")` when copying, not through `shutil.copy2`: on Windows `shutil.copy2` copies with the file-copy call of the OS, and while it runs another connection cannot open the live `-shm` for writing, so its save fails with `attempt to write a readonly database`. When setting the DB aside, move the sidecar itself if it still exists, otherwise its held link; delete the held links afterwards, and also when the DB opened without a problem. **When a sidecar cannot be moved** (another program holds it): before moving the main file, write `n3memory.db.quarantine-pending` (JSON `{"backup": "<backup path>"}`, through a temporary file and `os.replace`), and remove it when the main file cannot be moved. If a sidecar (or its held link) cannot be moved next to the backup, keep the held links, do not open a new DB under the same name (it would replay the old WAL), emit the notice `db_quarantine_incomplete` naming each source path, target path and error, and raise: the save fails with `save_failed`, and `db_corrupt` is not emitted yet. Every later opening of the DB (`_connect_checked` and the server's own openings) first finishes a pending setting-aside: it moves the remaining sidecars next to the same backup, then removes the pending file and the held links, clears `db_quarantine_incomplete` and emits `db_corrupt`; while it still fails, the DB is not opened. While the pending file exists, the held links are not deleted (also not by another process that opened the DB without a problem).
3. Create a new empty DB.
4. Output a warning message to stderr (including recovery instructions), and emit the notice `db_corrupt` ("The memory DB failed its integrity check and was set aside as <path>. A new empty DB is in use. To recover records: sqlite3 <path> .recover | sqlite3 recovered.db"). The notice appears at the top of search results like every notice (§3 "Notices").

> **⚠️ Why**: with a fixed name such as `.corrupt.bak`, a second corruption would overwrite the first backup, and deleting the WAL and SHM files would discard records that a recovery could use. A stderr line alone is not enough: hooks never show it.

**A damaged file that makes SQLite raise**: when opening the DB (the `PRAGMA`s inside `get_connection`) or the check itself raises `sqlite3.DatabaseError` — not its subclass `OperationalError` (e.g. `database is locked`) — whose message contains `file is not a database` or `malformed` (`database disk image is malformed`), treat it like a result other than `ok`: steps 1–4 above (set aside, new empty DB, notice). One helper does this for both checks: `_connect_checked(pragma)` opens `DB_PATH`, runs `PRAGMA <pragma>` (`integrity_check` at startup, `quick_check` once per process in `_buffer_direct`, none after that) and returns an open connection; `_is_corruption_error(e)` is the test above. `get_connection` closes its connection before re-raising a failed `PRAGMA`, so the file can be moved on Windows. Any other `DatabaseError` is raised unchanged; the failure to load sqlite-vec keeps its own message with `Recovery: pip install sqlite-vec`. (If only a check that returns rows other than `ok` were handled, a file of garbage (`file is not a database`) or a damaged first page (`database disk image is malformed`) would be neither set aside nor reported: every save of the hooks would fail with "Physical save failed" on stderr only, and the server would not start.)

### Migration Batch Processing

Bulk migrations inside `/repair` (vector re-indexing, FTS punctuation cleaning) execute in **batches of 200**. To prevent OOM on large DBs, fetch using `LIMIT 200` instead of `fetchall()`. **Always keep `OFFSET` at `0`** — repaired records automatically drop out of the `WHERE mv.rowid IS NULL OR mf.rowid IS NULL` result set, so incrementing `OFFSET` across batches would skip the remaining unrepaired records (e.g., 400 unrepaired → 200 repaired → `OFFSET 200` returns 0 rows → remaining 200 permanently skipped). Exit immediately if a batch produces zero progress (e.g., embedding model unavailable) to prevent infinite loops.

**No write lock while embedding**: the vector repair computes the embeddings of the whole batch first, outside any transaction (an open one is committed before), and only then inserts the batch's `memories_vec` / `memories_fts` / `memories_fts_bi` rows and commits — the same order as `--reembed`. (If the first `INSERT … memories_vec` opened the write transaction while the rest of the batch — up to 200 records — was still being embedded, a `/buffer` that arrived meanwhile would wait for the busy timeout and fail with `database is locked`, and so would its `_buffer_direct` fallback, so the prompt would not be saved.) **Check again before writing**: after the embeddings, take the write lock with `BEGIN IMMEDIATE`, and for each row of the batch check that the `memories` row still exists and is the same record (same `id` or `content`) and that `memories_fts` / `memories_fts_bi` / `memories_vec` still have no row for that rowid; write only what is missing. Rows another call (a hook in another window, a manual `--repair`) has filled meanwhile, and rows deleted meanwhile, are skipped. (Without this check, when two calls read the same unrepaired row, the later one would stop with `UNIQUE constraint failed on memories_vec primary key`.)

**Per-call limit for hooks**: `/repair` accepts an optional body `{"max_records": int}`. `--hook-submit` sends `{"max_records": 200}` (one batch), so a large backlog — e.g. many records saved through `_buffer_direct` while another folder's server held the port — is worked off a batch per turn instead of blocking one prompt for minutes. `n3mc --repair` sends no limit and processes everything. The one-time migrations (FTS punctuation cleaning, vector re-index) follow the same limit; their markers are written only when the migration has finished. **How the limit is counted**: `max_records` is one budget per call, shared in this order by the FTS punctuation cleaning, the FTS text rebuild (§3 "CJK bigram index") and the vector repair. Each step uses up the number of rows it **read**, whether or not it changed them, and a step that finds the budget used up does not run. The fill of `memories_fts_bi` for old rows takes its rows from the same budget (§3). The vector repair also selects rows that are missing only from `memories_fts_bi` (`find_unindexed_memories` checks `memories_vec`, `memories_fts` and `memories_fts_bi`) and re-inserts the missing bigram row.

**A failed write stops the repair and is reported**: when writing a batch fails (for example a vector whose dimension differs from `memories_vec`), roll that batch back, stop, and answer `/repair` with HTTP 500 whose `detail` is `repair stopped after <n> record(s): <error>`; batches already committed stay. `--repair` prints that `detail` and exits with status 1. `--hook-submit` prints one stderr line and goes on with the search and the save, as for any failed `/repair`. Answering `{"status": "ok", "count": 0}` would make a repair that could not write look like one with nothing left to do.

The **FTS punctuation cleaning** is the exception: processed rows do not drop out of its result set (they are only UPDATEd), so `OFFSET 0` would never finish. Page it with a keyset instead: `WHERE rowid > <last rowid of the previous batch> ORDER BY rowid LIMIT 200`. **Carry on where the last call stopped**: write the last rowid done to the `meta` key `fts_punct_cursor` in the same transaction as each batch's rewrites; the next call starts after it, not at rowid 0 (so calls with `max_records` keep moving on, also across restarts). When the last row has been read, write `fts_punct_cleaned` and delete `fts_punct_cursor`. (Without the cursor, every call with a limit would start again at rowid 0, never reach row 201, and never write the marker.) **Which rows it rewrites**: a row was "indexed with punctuation" when its `memories_fts` row still contains a character matched by `_FTS_PUNCT_RE`. Only such a row is deleted from `memories_fts` and inserted again with `strip_fts_punctuation(fts_index_text(content))`, and each rewritten row counts in the `count` of `/repair`; other rows are read (they use up the budget) but not changed.

### Index metadata (`meta` table) and `--reembed`

The facts that describe how the indexes of `n3memory.db` were built live **inside the database**, in a table created by `init_db`:

```sql
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
```

| Key | Value | Written by |
|---|---|---|
| `embed_model` | name of the model that made the vectors in `memories_vec` | `/repair` (first time) and `--reembed` |
| `embed_dim` | dimension of `memories_vec`, read from the table itself (`768` for a table created by `init_db`) | same |
| `embed_model_at` | when `embed_model` was written (UTC ISO 8601) | same |
| `fts_punct_cleaned` | `1` when the FTS punctuation cleaning has finished | `/repair` |
| `fts_punct_cursor` | The last rowid the FTS punctuation cleaning has done; deleted when it finishes | `/repair` |
| `fts_bigram` | `1` when `memories_fts_bi` has been filled for older rows | `/repair` |
| `fts_text_rules`, `fts_text_cursor` | The version of the rules (`FTS_TEXT_RULES`) that made the text of the two FTS tables, and the last rowid of an unfinished rebuild (deleted when it finishes; §3 "CJK bigram index") | `/repair` |
| `reembed_model`, `reembed_cursor` | progress of an unfinished `--reembed` | `--reembed` (removed when it finishes) |

- **`/repair`** runs a one-time step (FTS punctuation cleaning, bigram fill, FTS text rebuild) when its key is missing **in the database** (for the rebuild: when its value differs from the current version), and writes the key only when the step has finished. All of them are idempotent, so running one again on a database that had it already only costs one scan.
- **Dimension of `memories_vec`**: always read from the table itself — the number in `float[N]` of `SELECT sql FROM sqlite_master WHERE name = 'memories_vec'` — never from the constant `EMBED_DIM`. `/repair` writes that value to `embed_dim` when it fills in missing `meta` rows, and `--reembed` (step 2 below) compares the probe vector with it. (With the constant 768, after the manual procedure of §3 "Embeddings" with a 384-dimensional table, `--reembed` would say `memories_vec has 768` and exit with status 1, so the vector index could not be rebuilt.)
- **`embed_model` when missing**: if `memories_vec` has no rows, the configured `embed_model`; otherwise the content of `.memory/vec_model.txt` when that file exists and is not empty (the marker of v1.7.0 and earlier); otherwise the configured `embed_model`. The file is only read for this; it is never written or deleted.
- **Model mismatch**: when `meta.embed_model` differs from the configured `embed_model`, `/repair` emits the notice `embed_model_mismatch` (§3 "Notices"): `The stored vectors were made with <recorded>, but config.json sets embed_model to <configured>. Search quality is degraded until they are re-made: run n3mc --reembed (it re-embeds all <N> records with <configured>), or set embed_model back to <recorded>.` When they match, the notice is cleared.
- **`n3mc --reembed`** re-embeds every record with the configured `embed_model`, **in the CLI process** (it can take minutes; an HTTP call would time out):
  1. Stop this folder's server (the same `/shutdown` request as a stale server, §3 "Starting the server"), so that it is started again with the configured model by the next CLI call. A server of another folder is left alone. If this folder's server still answers `/health` after that (the request was refused, or it still runs when the wait for the port ends), print `N3MC: --reembed: the memory server of this folder could not be stopped, so nothing was changed ...`, change nothing and exit with status 1: a server still running with the old model would save vectors of the old model between the new ones. When `/health` no longer answers (another command stopped it first), go on.
  2. Load the configured model and embed one probe text. If its dimension differs from the dimension of `memories_vec` (read from the table, above), print `N3MC: --reembed: <model> makes <d>-dimensional vectors but memories_vec has <D>; a different dimension needs the manual procedure in §3 "Embeddings".`, change nothing, and exit with status 1.
  3. Resume point: when `meta.reembed_model` equals the configured model, start after `meta.reembed_cursor` (a `memories.rowid`); otherwise start from the beginning and write `reembed_model`.
  4. Batches of 200 rows ordered by `rowid`: embed the batch (`"passage: " + content`, normalized), then in one transaction delete those rows from `memories_vec`, insert the new vectors, and set `reembed_cursor` to the last rowid. Print `Re-embedded <done> / <total>` to stderr after each batch.
  5. When no rows remain: set `embed_model`, `embed_dim`, `embed_model_at`; delete `reembed_model` and `reembed_cursor`; clear the `embed_model_mismatch` notice; print `Re-embedded <N> record(s) with <model>.`
  - An interrupted run (Ctrl+C, crash) keeps every finished batch; running `--reembed` again continues from the cursor. Rows saved while it runs are embedded by the restarted server with the configured model.
  - `--reembed` is not in the auto-approved permission rules (§4 ②): a human runs it.

> **Why**: the backup procedure saves `n3memory.db` and `config.json` only, so these facts must not live in marker files next to the database (`vec_model.txt`, `fts_punct_cleaned`, `fts_bigram_v1`, as in v1.7.0 and earlier). With marker files, restoring an older backup on the same PC would keep the newer markers, so the bigram fill would be skipped and older records would lose their CJK keyword hits; moving a database built with another model to a new PC would write the configured model into a new `vec_model.txt`, so the mismatch would never be reported. Deleting `vec_model.txt` and running `n3mc --repair` does not help either: `--repair` only adds vectors that are missing, so the old vectors would stay and the warning would go silent.

---

## 3.6. Retrieval Extensions

> **Purpose**: Strengthen retrieval over already-saved memories. All entries here are **additive**; existing schemas, existing CLI flags, and existing behaviors are not modified.

### `--since` / `--until` (Time-Range Filter)

```bash
python -m n3memorycore.n3memory --search "keyword" --since 2026-01-01 --until 2026-03-31
```

- Accepted as options on `--search` and `--list`.
- AND-combines `WHERE timestamp >= ? AND timestamp <= ?` against the existing `timestamp` column. No schema additions.
- **Parsing (`_parse_time_bound`)**: accept a date (`2026-11-13`) or an ISO 8601 datetime with `T` or a space between date and time (`2026-11-13T09:00`, `2026-11-13 09:00:00`), with or without an offset (`+09:00`, `Z`). A date-only `since` means 00:00:00 and a date-only `until` means 23:59:59.999999.
- **Time zone**: a value without an offset (including every date-only value) is read in the **local time zone** of the machine — the same clock as `saved=` in the output — and converted to UTC. A value with an offset is converted to UTC as given. The converted bound is formatted exactly like the stored `timestamp` values (the format `insert_memory` writes, UTC) so the string comparison in SQL is correct. **A value the local time zone cannot be applied to is read as UTC**: on Windows `astimezone()` raises `OSError` before 1970 and near the end of the year 9999 (`--since 1969-01-01`, `--until 9999-12-31`). A value that the time difference moves outside the years 1–9999 becomes `0001-01-01T00:00:00+00:00` or `9999-12-31T23:59:59.999999+00:00`. Uncaught, the CLI ends with a traceback and `/search` returns 500.
- **Format of the stored `timestamp`**: every record is saved with `datetime.now(timezone.utc).isoformat()` — for example `2026-11-13T01:34:56.123456+00:00` (microseconds, offset `+00:00`, never `Z`). The bounds of `--since` / `--until` are produced with `dt.astimezone(timezone.utc).isoformat()`. SQL compares these values as strings, so another format (a `Z` suffix, no microseconds) would compare wrongly against the rows of an existing DB. A stored value without an offset is read as UTC by `time_decay`; a value that cannot be parsed gives `time_decay` = 1.0.
- **Unreadable values**: if a bound cannot be parsed (`yesterday`, `2026-13-01`), print one line to stderr (`--since: cannot read 'yesterday' (use 2026-11-13 or 2026-11-13T09:00)`) and exit with status 2 without searching. If `since` is later than `until`, do the same with `--since is later than --until`.
- Either bound may be specified alone (open-ended range).

> **⚠️ Why**: do not compare the raw argument string with the UTC timestamps in the DB. In Japan, `--since 2026-11-13` would then drop records saved between 00:00 and 08:59 local time on the 13th (they are on the 12th in UTC) even though `saved=` shows them as the 13th; `yesterday` would be compared as a string without any error; and `2026-01-01 10:00:00` (space) would sort wrongly against the `T`-separated stored values.

### `--recall-thread` (Conversation Reconstruction)

```bash
python -m n3memorycore.n3memory --recall-thread <turn_id> [--before N] [--after N]
```

- Returns the target `turn_id` plus the N preceding and N following turns, in chronological order.
- Defaults: `--before 2`, `--after 2`.
- Uses the existing `idx_memories_turn_id` index. No new index required.
- Output format matches `--list` (tab-separated; `--format jsonl` supported), ending with `Total: N records`.
- **Which rows**: take the smallest and the largest `rowid` of the target turn and its `session_id`. Only turns of that same session are counted: a turn of another session is never returned, even when it was saved in between. A target whose records have no `session_id` (an old DB) returns only itself. The N preceding turns are the N distinct `turn_id`s (not NULL, not the target, same `session_id`) with the largest `MAX(rowid)` below the target's smallest rowid; the N following turns are those with the smallest `MIN(rowid)` above the target's largest rowid. Rows whose `turn_id` is NULL are never counted as a turn. Print every row of the selected turns in `rowid` order; read them in batches of at most 8 `turn_id`s, so that no query exceeds SQLite's limit on bound variables. When there is no DB file, print `No DB found at <path>` to stderr and exit with status 1.
- **`--format jsonl` keys**: `--list` prints one object per record with the keys `id, timestamp, agent_name, content`; `--recall-thread` prints `id, timestamp, agent_name, turn_id, content` (`ensure_ascii=False`). With `--format jsonl`, neither command prints the `Total:` line, so every line of stdout is one JSON object.
- **Operational rule**: When the snippet returned by `--search` is insufficient, Claude SHOULD pass the hit's `turn_id` to `--recall-thread` to retrieve surrounding context. End users do not need to invoke this command directly.

---

## 3.7. Backward Compatibility (Mandatory)

No feature added by this specification may break the existing `memories` / `memories_vec` / `memories_fts` schemas or the behavior of existing CLI flags. New features MUST be implemented as one of the following:

- New CLI flags or new subcommands
- New DB tables or new indexes (`CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`)
- Column additions to existing tables only via `ALTER TABLE ... ADD COLUMN` (`DROP` / `RENAME` are forbidden)

Existing user DBs MUST continue to operate under the new specification without regeneration.

---

## 4. Claude Code Integration Settings (Core of Automation)

Register hooks **and the permission rules for the N3MC commands** in the **user-global** Claude Code settings (`~/.claude/settings.json`) using absolute paths so they apply to all sessions. `n3mc --init` writes both (§4 ①, ②).

> **🛑 [Mandatory automated step] Hook registration is NOT optional and NOT user-deferred**
>
> The single most common reason cross-session RAG fails to work after a "successful" install is that the AI implementing this spec generated all the Python code, started the server, ran `--buffer` / `--search` smoke tests successfully — and then **left the `~/.claude/settings.json` hook block to the user** (or skipped it because it touches a global config file). When this happens, every subsequent Claude Code session running outside the project directory has **zero hooks firing**, so no conversation gets auto-saved and no `--search` runs at the start of each turn. The user sees the smoke test pass, believes the install is complete, and discovers months later that nothing they said to Claude was ever recorded.
>
> **The implementation MUST write the hook block in §4 ① below into `~/.claude/settings.json` idempotently as part of automated setup, before reporting completion.** Method B (`pip install` + `n3mc --init`) does this for you. Method A (AI-Native regeneration) must do it programmatically — do not ask the user to do it manually, and do not skip it because it modifies a global file.
>
> Verification gate (also see §6 test 7): the implementation is **not** complete until the global `~/.claude/settings.json` contains hook entries whose `command` strings reference `n3mc-hook` (UserPromptSubmit) and `n3mc-stop-hook` (Stop). For pip installs, those resolve to the absolute path of the entry-point scripts (e.g. `.../Scripts/n3mc-hook.exe` on Windows or `.../bin/n3mc-hook` on Unix).

### ① Global Settings (`~/.claude/settings.json`) — Hook Registration

#### Let `n3mc --init` do it (recommended)

After `pip install`, run:

```bash
n3mc --init
```

This writes the hook block into `~/.claude/settings.json` with the absolute path of `n3mc-hook` / `n3mc-stop-hook` (looked up first in the scripts folder of the running Python, then with `shutil.which`; see `resolve_cmd` in the Idempotent Hook Installation Algorithm below), and adds the permission rules of §4 ② to `permissions.allow`. Re-running is a no-op (idempotent — entries that belong to **this package** are replaced rather than duplicated; hooks of other N3MC editions are left alone, see the Idempotent Hook Installation Algorithm below).

Before that, `--init` creates the data folder, `config.json` and the DB. When the DB cannot be created or opened (a folder in its place, no write permission), it prints the reason with `the hooks were not registered`, leaves `settings.json` untouched, does not print the start message and exits with status 1: hooks registered over a DB that cannot be opened would announce saving that cannot happen. Run again after fixing the cause, it registers as usual.

The resulting block looks like (paths vary per machine):

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "C:/Users/you/AppData/Local/Programs/Python/Python312/Scripts/n3mc-hook.EXE",
            "timeout": 120
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "C:/Users/you/AppData/Local/Programs/Python/Python312/Scripts/n3mc-stop-hook.EXE",
            "timeout": 120
          }
        ]
      }
    ]
  }
}
```

> **⚠️ Path separators**: Claude Code uses a bash shell, so Windows backslashes (`\`) are interpreted as escape sequences (`\n`→newline, `\t`→tab). `n3mc --init` always writes forward slashes — if you patch the file by hand, do the same.

#### Idempotent Hook Installation Algorithm (for AI-Native regeneration)

When regenerating from this spec, the AI must execute logic equivalent to the following against `~/.claude/settings.json`. The merge **preserves all existing fields** (`permissions`, `autoUpdatesChannel`, anything else the user has) and only adds the two hook entries and the missing permission rules; hook entries that belong to **this package** are replaced (not duplicated). **Hooks of other programs — including other N3MC editions such as Pro, whose hook is also a script named `n3mc_hook.py` — are never removed.** Re-running the algorithm on an already-installed environment is a no-op (nothing is written).

```python
# n3memorycore/n3memory.py:cmd_init — runnable equivalent of the mandatory step
import datetime, json, os, pathlib, shlex, shutil, sys, sysconfig, tempfile
import n3memorycore

SETTINGS = pathlib.Path(os.path.expanduser("~/.claude/settings.json"))
PKG_DIR = os.path.normcase(os.path.abspath(os.path.dirname(n3memorycore.__file__)))

HOOK_TIMEOUT_SECONDS = 120  # "timeout" of both hook entries (Hook time limit, below)

OURS = {  # event -> (entry-point name, module name)
    "UserPromptSubmit": ("n3mc-hook", "n3memorycore.n3mc_hook"),
    "Stop":             ("n3mc-stop-hook", "n3memorycore.n3mc_stop_hook"),
}

def _tokens(command: str) -> list:
    # Backslashes become "/" first: posix shlex treats an unquoted "\" as an
    # escape, so C:\Tools\n3mc-hook.exe would turn into C:Toolsn3mc-hook.exe
    # and the entry would be missed. The tokens are only
    # compared, never executed.
    command = command.replace("\\", "/")
    try:
        return shlex.split(command, posix=True)
    except ValueError:
        return command.split()

def is_own_hook(command: str, event: str) -> bool:
    """True only for a hook command that runs THIS package's hook."""
    exe_name, module = OURS[event]
    toks = _tokens(command)
    if not toks:
        return False
    # (a) the executable is our entry point: n3mc-hook / n3mc-hook.exe (any folder)
    first = os.path.basename(toks[0]).lower()
    if first.endswith(".exe"):
        first = first[:-4]
    if first == exe_name:
        return True
    # (b) python -m n3memorycore.n3mc_hook
    for i, t in enumerate(toks[:-1]):
        if t == "-m" and toks[i + 1] == module:
            return True
    # (c) a script inside this package's folder
    script = module.split(".")[-1] + ".py"
    for t in toks[1:]:
        if os.path.basename(t).lower() == script:
            d = os.path.normcase(os.path.abspath(os.path.dirname(os.path.expanduser(t))))
            if d == PKG_DIR:
                return True
    return False

# Characters that make bash (Git Bash on Windows) split or reinterpret an unquoted word.
SHELL_SPECIAL = frozenset(" \t'\"&|;<>()$`\\!#*?[]{}~")

def shell_path(p) -> str:
    # Forward slashes always (bash reads "\" as an escape). Quote ONLY when the
    # path has a space or another character in SHELL_SPECIAL: a command that
    # starts with a quote fails as a hook on some Windows setups, while a bare
    # path works; but an unquoted ' or & (C:/Users/O'Brien/...) is a bash
    # syntax error, and the hook would fail on every prompt.
    s = pathlib.Path(p).as_posix()
    if not any(c in SHELL_SPECIAL for c in s):
        return s
    for ch in ("\\", '"', "$", "`"):   # still special inside double quotes
        s = s.replace(ch, "\\" + ch)
    return f'"{s}"'

def resolve_cmd(script_name: str) -> str:
    # 1. The scripts folder of the Python running --init (normal, then user
    #    install). Found even when PATH is stale, e.g. Python was installed
    #    after Claude Code started and Scripts/ is not on PATH yet.
    folders = [sysconfig.get_path("scripts")]
    try:
        folders.append(sysconfig.get_path("scripts", sysconfig.get_preferred_scheme("user")))
    except (KeyError, ValueError):
        pass
    for folder in folders:
        for name in (script_name + ".exe", script_name):
            cand = pathlib.Path(folder) / name
            if cand.is_file():
                return shell_path(cand)
    # 2. PATH.
    exe = shutil.which(script_name)
    if exe:
        return shell_path(exe)
    # 3. Last resort: python -m (unquoted unless shell_path has to quote the path).
    module = {"n3mc-hook": "n3memorycore.n3mc_hook",
              "n3mc-stop-hook": "n3memorycore.n3mc_stop_hook"}[script_name]
    return f'{shell_path(sys.executable)} -m {module}'

def cli_form():
    """The command form the rules file and the full-path permission rules give Claude."""
    return f'{shell_path(sys.executable)} -m n3memorycore.n3memory'

# 1. Read. An unreadable file is never touched (no rewrite, no "repair").
if SETTINGS.exists():
    try:
        raw = SETTINGS.read_text(encoding="utf-8")
    except UnicodeDecodeError:                           # cp932 and the like
        sys.exit(f"{SETTINGS} is not UTF-8 text. Nothing was changed. "
                 "Save it as UTF-8, then run n3mc --init again.")
    try:
        settings = json.loads(raw)
    except json.JSONDecodeError as e:
        sys.exit(f"{SETTINGS} is not valid JSON ({e}). Nothing was changed. "
                 "Fix the file, then run n3mc --init again.")
    perms = settings.get("permissions", {}) if isinstance(settings, dict) else None
    if (not isinstance(settings, dict) or not isinstance(settings.get("hooks", {}), dict)
            or not isinstance(perms, dict) or not isinstance(perms.get("allow", []), list)):
        sys.exit(f"{SETTINGS} has an unexpected structure. Nothing was changed.")
    before = json.loads(raw)
else:
    raw, settings, before = None, {}, None

# 2. Merge hooks: replace only our own entries; keep (and report) other N3MC hooks.
hooks = settings.setdefault("hooks", {})
for event, (exe_name, _module) in OURS.items():
    kept = []
    for entry in hooks.get(event, []):
        inner = [h for h in entry.get("hooks", [])     # a command that is not a string (null) is not ours
                 if not (isinstance(h.get("command"), str) and is_own_hook(h["command"], event))]
        for h in inner:
            c = h.get("command")
            if isinstance(c, str) and any(m in c for m in ("n3mc_hook", "n3mc-hook", "n3mc_stop_hook", "n3mc-stop-hook")):
                print(f"Another N3MC hook is registered for {event} and was left in place: {c}")
        if inner:
            kept.append({**entry, "hooks": inner})
    kept.append({"hooks": [{"type": "command", "command": resolve_cmd(exe_name),
                            "timeout": HOOK_TIMEOUT_SECONDS}]})
    hooks[event] = kept

# 3. Add the missing permission rules of §4 ② (never remove anything).
allow = settings.setdefault("permissions", {}).setdefault("allow", [])
for rule in permission_rules():          # §4 ②: PERMISSION_RULES, then the full-path rules
    if rule not in allow:
        allow.append(rule)

# 4. Write only when something changed: back up, then replace atomically.
if settings != before:
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    if raw is not None:
        stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        shutil.copy2(SETTINGS, SETTINGS.with_name(f"settings.json.bak-n3mc-{stamp}"))
    fd, tmp = tempfile.mkstemp(dir=SETTINGS.parent, prefix=".settings.json.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, SETTINGS)
```

- **Hook time limit**: both entries carry `"timeout": 120` (seconds). Claude Code's documentation gives a default of 600 seconds when `timeout` is missing, lowered to 30 seconds for UserPromptSubmit, and drops the output of a hook it stops. A hook that has to start the server waits up to 60 seconds for it (§3 "PID file handling", "Starting the server") and saves after that; the Stop entry runs `--save-claude-turn` (the same wait of up to 60 seconds) and then `--stop`. Without a `timeout`, the first prompt after the PC starts or after the server is replaced (tens of seconds, §3 "First Start") would be stopped at 30 seconds: the search result would never reach Claude, and the prompt, which `--hook-submit` saves after the search, could be missing from the DB (it stays in `audit.log`). 60 seconds would not leave time for the save after a full wait, so the value is 120. An entry of ours written by an older version without `timeout` is replaced by the new one when `--init` runs again (the rule below); users who registered with an older version run `n3mc --init` once more.
- **Which entries are ours**: only (a) a command whose executable is `n3mc-hook` / `n3mc-stop-hook` (the `.exe` suffix is ignored, the folder does not matter), (b) a command with `-m n3memorycore.n3mc_hook` / `-m n3memorycore.n3mc_stop_hook`, or (c) a command that runs `n3mc_hook.py` / `n3mc_stop_hook.py` **from this package's folder**. Both the entry-point form and the `-m` form must be recognized, or each re-run leaks a duplicate (entries stack up, one per re-run).
- **Other N3MC hooks stay**: a command that only *contains* `n3mc_hook` — for example `python ".../N3MemoryCore/n3mc_hook.py"` — belongs to another edition and is kept; `--init` prints `Another N3MC hook is registered for <event> and was left in place: <command>`. When both are registered, both run every turn; removing one is the user's decision.
- **Backup and atomic write**: before changing an existing file, copy it to `~/.claude/settings.json.bak-n3mc-<YYYYmmddHHMMSS>`; write through a temporary file in the same folder and `os.replace`. If the file cannot be read as a JSON object (or `hooks` / `permissions` / `permissions.allow` have the wrong type), change nothing, print the reason and exit with status 1.
- **Leave what cannot be read**: a hook item whose `command` is not a string (`null` and the like) is not ours and is kept. When `settings.json` cannot be read as UTF-8, change nothing, print a one-line message and exit with status 1. Raising an exception in either case would end `--init` with a traceback.
- **Do NOT use `git add`-style trust** (`if "hooks" not in settings: settings["hooks"] = {...}`): an empty `hooks: {}` key still passes that check and the user ends up with no hooks. Always inspect the inner arrays.
- **Cross-platform path**: forward slashes only inside the `command` string, even on Windows. Always normalize `shutil.which()` results via `pathlib.Path(exe).as_posix()`. The bash shell Claude Code spawns interprets backslashes as escape sequences (`\n` → newline, `\t` → tab), so a raw `\Users\...` path silently corrupts during shell parsing.
- **Command form**: `resolve_cmd` looks for the entry point in the scripts folder of the Python running `--init` (`sysconfig.get_path("scripts")`, then the user scheme) **before** `shutil.which`, and puts the path in double quotes **only when it contains a space or another character that bash treats specially** (`SHELL_SPECIAL` in `shell_path`), escaping `\`, `"`, `$` and `` ` `` inside the quotes. Never wrap a plain path in quotes.

> **⚠️ Why**: when Python has just been installed, the running Claude Code still has the old `PATH` without `Python3xx/Scripts`. `shutil.which("n3mc-hook")` then returns nothing, and `--init` would register the fallback `"C:/.../python.exe" -m n3memorycore.n3mc_hook`; on some Windows PCs a hook command with leading quotes never runs (`audit.log` gets no hook entry). Looking in the scripts folder of `sys.executable` finds the entry point regardless of `PATH`, and a bare path works there.

> **⚠️ Why**: do not replace every hook whose command merely contains `n3mc-hook` or `n3mc_hook`. On a PC that also runs N3MC Pro (registered as `python ".../N3MemoryCore/n3mc_hook.py"`), `n3mc --init` would then silently delete the Pro hooks, although §3 explicitly supports running both on one PC with separate `server_port`s. Likewise, do not write `settings.json` in place without a backup, and do not let an invalid file make `--init` end with a traceback.

### ② Permission Rules (`PERMISSION_RULES`, written by `n3mc --init`)

`n3mc --init` adds the rules below to `permissions.allow` in the user-global `~/.claude/settings.json` (only the missing ones; nothing is removed), so Claude can run the memory commands in every project without a confirmation prompt — as the rules file says. Registering only the hooks is not enough: outside this repository (whose own `.claude/settings.json` carries the list) the commands would not be allowed, and the rules file's statement "This form is auto-allowed" would be false.

There are three callable entry-point forms, and **Claude uses the full-path form `<python> -m n3memorycore.n3memory ...`**, where `<python>` is `shell_path(sys.executable)` of the Python that has the package (`cli_form()`, §4 ①): the form the rules file gives ("Behavior Guidelines File Versioning"). The bash subshell Claude Code spawns for permission-gated commands does NOT reliably include the Python `Scripts/` directory on its `PATH` — the `n3mc` console script appears to work in interactive smoke tests but silently fails with `command not found` in production hook contexts — and a bare `python` is not reliable either: on Windows it may be only a Microsoft Store shortcut (a PC where only `py -3` works), on Linux there may be only `python3`, and in a venv it is another Python. So `--init` adds, after the list below, the same seven commands in the full-path form (`permission_rules()`: `Bash(<python> -m n3memorycore.n3memory --search *)` and so on, with the `<python>` of `cli_form()`). The `python -m` and `python3 -m` rules of the list stay, for commands typed by hand and for rules files written by an earlier version. The hints n3mc prints (such as "for the rest, `--show-turn`") keep saying `python -m`; the template's "Active RAG" tells Claude to run them in the full-path form. The hook scripts (`n3mc-hook` / `n3mc-stop-hook`) are spawned by Claude Code itself with absolute paths and do not need `Bash(...)` permissions.

```json
{
  "permissions": {
    "allow": [
      "Bash(python -m n3memorycore.n3memory --search *)",
      "Bash(python -m n3memorycore.n3memory --buffer *)",
      "Bash(python -m n3memorycore.n3memory --list*)",
      "Bash(python -m n3memorycore.n3memory --repair*)",
      "Bash(python -m n3memorycore.n3memory --stop*)",
      "Bash(python -m n3memorycore.n3memory --show-turn *)",
      "Bash(python -m n3memorycore.n3memory --recall-thread *)",
      "Bash(python3 -m n3memorycore.n3memory --search *)",
      "Bash(python3 -m n3memorycore.n3memory --buffer *)",
      "Bash(python3 -m n3memorycore.n3memory --list*)",
      "Bash(python3 -m n3memorycore.n3memory --repair*)",
      "Bash(python3 -m n3memorycore.n3memory --stop*)",
      "Bash(python3 -m n3memorycore.n3memory --show-turn *)",
      "Bash(python3 -m n3memorycore.n3memory --recall-thread *)",
      "Bash(n3mc --search *)",
      "Bash(n3mc --buffer *)",
      "Bash(n3mc --list*)",
      "Bash(n3mc --repair*)",
      "Bash(n3mc --stop*)",
      "Bash(n3mc --show-turn *)",
      "Bash(n3mc --recall-thread *)"
    ]
  }
}
```

> **🛑 Preferred invocation form (important)**: The Active RAG rule in `.claude/rules/n3mc-behavior.md` instructs Claude to call `<python> -m n3memorycore.n3memory --search "<keywords>"`, with the full path of the Python that has the package. The bare `n3mc --search ...` form passes interactive-shell smoke tests but in the bash subshell Claude Code spawns for tool calls and prompt-submit hooks, `n3mc` is frequently NOT on `PATH`, leading to a silent "search just doesn't run" failure mode; a bare `python` fails the same way on a PC where it is missing or is only a Microsoft Store shortcut. The full-path form is invariant across launch contexts.
>
> **⚠️ Path quoting**: The `n3mc` console-script form is convenient for interactive use but is `PATH`-dependent. The full-path rules match the Python that ran `--init`; when the package is later run by another Python (a new venv), run `n3mc --init` again with that Python. A path with a space or another character that bash treats specially is written in double quotes (`shell_path`), in the rules file and in the permission rules alike.
>
> **The generated folder gets no `.claude/settings.json`.** In Method A `--init` always puts the same list into `~/.claude/settings.json`, and Claude Code does not write its own settings files with its file tools without a confirmation (with automatic approval they are refused).

### `--stop` Hook Specification (Session Termination Processing)

The responsibility of `--stop` is **session-end cleanup (preparing the AI behavioral guidelines and cleaning up the memory_context.md left by older versions)**. Saving conversation content is fully automated by hooks. Claude AI does not need to manually call `--buffer`. The `Stop` hook (`n3memorycore/n3mc_stop_hook.py`, exposed as the `n3mc-stop-hook` entry point) auto-saves Claude's last response in addition to running `--stop` (see [Automated] in §5).

**`n3mc-stop-hook` stdin input spec**: Claude Code passes the following JSON to the Stop hook via standard input. `last_assistant_message` contains the full text of Claude's last response.

```json
{
  "session_id": "<session ID>",
  "stop_hook_active": true,
  "last_assistant_message": "Full text of Claude's last response"
}
```

Processing order on `--stop` execution:

**Project folder (`<project>`)**: steps 1 and 2 work in the project folder, not in whatever folder the hook runs in. `<project>` is the value of the environment variable `CLAUDE_PROJECT_DIR` when it is set and names an existing folder (Claude Code sets it for the hook commands it starts: the root of the project the session was started in; on Windows it is written with forward slashes, e.g. `C:/Users/you/work`); otherwise (for example `--stop` run by hand) it is `<cwd>`, the process's working folder. Why: hooks run in the session's current working folder, which is a subfolder after Claude has `cd`ed into it, so using that folder would make `--stop` create `.claude/rules/n3mc-behavior.md` in subfolders as well. A rules file in a subfolder is loaded whenever Claude reads files in that folder, on top of the project's own file, and it stays after this product is uninstalled. Files already created in subfolders are left alone: `--stop` does not search the user's folders.

**Not in the home folder**: when `<project>` is the user's home folder (`os.path.normcase(os.path.realpath(project)) == os.path.normcase(os.path.realpath(os.path.expanduser("~")))`), skip steps 1 and 2: do not create or change `.claude/rules/n3mc-behavior.md`, and do not read `.claude/CLAUDE.md`. Step 3 still runs, and nothing is printed. Why: the home folder's `.claude/` is Claude Code's user-level folder, and the rules in `~/.claude/rules/` are loaded in every project. A rules file written there when the user opens Claude Code in the home folder (or runs `--stop` there by hand) is read in every project on top of the project's own file, and it stays after this product is uninstalled, telling Claude to run commands that are gone. `~/.claude/CLAUDE.md` is the user's file and is not touched (the same rule as the clean-up below). A file already there is neither read nor removed. Step 2 is skipped as a whole, so the old `~/.n3mc/.memory/memory_context.md` (cleanup step 2 below) is not deleted in this case either; the next `--stop` in a project folder deletes it.

1. Prepare `<project>/.claude/rules/n3mc-behavior.md` (AI behavioral guidelines) (`_ensure_behavior_md`; see "Behavior Guidelines File Versioning" below).
2. If `<project>/.claude/CLAUDE.md` contains a memory_context `@import` line written by an older version, remove it (`_retire_memory_context`, below). **N3MC adds nothing to CLAUDE.md.** If CLAUDE.md does not exist, do not create it.
3. Housekeeping: delete `.memory/turn_id_*.txt` files whose modification time is more than 30 days old (one file is created per Claude Code session, and nothing else removes them), and rotate `audit.log` when it exceeds 50 MB (§5.4 "audit.log size and contents").
4. Exit normally. Produce no output on success (silence). `--stop` does not write to the DB, so it never prints the physical-save warning; errors in steps 1–3 go to stderr as one line each and do not change the exit status.

> **`--stop` does not stop the server**: Despite its name, `--stop` is the Stop-hook cleanup; the memory server keeps running. When you change the server code or `config.json`, the next command replaces the server automatically because `code_version` differs (§3).

### Retirement of memory_context.md

Up to v1.3.x, `--search` results were also written to `~/.n3mc/.memory/memory_context.md`, and `--stop` added an absolute-path `@import` line to `<cwd>/.claude/CLAUDE.md`. **This mechanism is not used.**

- **Reason**: There is only one `memory_context.md` per PC, and it is overwritten by questions from every session and every project. What a new session loads via `@import` at startup is **the search result of a different conversation**, consuming context every time. Per-turn memory already arrives through the **stdout** of the UserPromptSubmit hook, so neither the file nor the `@import` is needed.
- **Implementation**: `--search` / `--hook-submit` print search results **to stdout only**. They neither create nor write `memory_context.md`. The `CONTEXT_FILE` constant may remain in `paths.py` (used only for cleanup).
- **Cleanup (`_retire_memory_context`, run on every `--stop`)**:
  1. If `<project>/.claude/CLAUDE.md` (§4 "`--stop`": the project folder) contains an `@import` line **that points at this installation's own `CONTEXT_FILE`** (`HOME_DIR/.memory/memory_context.md`), remove that line and the block of N3MC comment lines directly before it (`# N3MemoryCore — …` / `# Path resolves to …` / `# If you have not yet run …`, including blank lines between the comments and the `@import` line). Leave the rest of the file unchanged. Candidate lines are found with the regex `^[ \t]*@[^\n]*memory_context\.md[ \t]*$` (line by line; paths containing spaces also match); a candidate is removed **only if** the path after `@` (stripped, `~` expanded) is absolute and `os.path.normcase(os.path.normpath(path)) == os.path.normcase(os.path.normpath(CONTEXT_FILE))` (forward and back slashes compare equal). Relative paths (`@../.memory/memory_context.md`), other folders (`@C:/other/.memory/memory_context.md`, another edition's file) and names that merely end the same way (`@docs/notes_about_memory_context.md`) are kept. Before rewriting, save a backup as `CLAUDE.md.bak-n3mc-<YYYYmmddHHMMSS>`. **Write the file back with its original line endings (LF / CRLF).** If no matching line exists, do not touch the file (read only). Each project has its own CLAUDE.md, so do not make this a one-time step with a marker; check every time.
  **Encoding**: read `CLAUDE.md` as UTF-8. Strip a leading BOM before looking at the lines and put it back when writing (without stripping it, an `@import` on the first line is not matched and stays). A file that cannot be read as UTF-8 (cp932 and the like) was not written by N3MC: skip it without rewriting (one line to stderr). Reading it with undecodable characters replaced (`errors="replace"` and the like) would, when a line is removed, write the other Japanese text back as U+FFFD.
  2. If `~/.n3mc/.memory/memory_context.md` still exists, delete it and, when it was deleted, create `.memory/.memory_context_retired`. If the marker exists, do nothing (if there is no file, create no marker and check again on the next `--stop`).
- Other CLAUDE.md files where the user wrote an `@import` themselves (such as `~/.claude/CLAUDE.md`) are left untouched, and inside the project's CLAUDE.md only lines naming this installation's own file are removed.

> **⚠️ Why**: do not remove every line the regex matches, whatever the path. Because the Stop hook runs in whatever folder Claude Code is working in, that would remove `@` lines that other programs or the user had written — another N3MC edition that still uses `memory_context.md`, a relative import, even `@docs/notes_about_memory_context.md`. Older Free versions always wrote the absolute path of their own `CONTEXT_FILE`, so comparing with that path removes everything they wrote and nothing else.

### Behavior Guidelines File Versioning (`_ensure_behavior_md`)

Claude Code loads `.claude/rules/n3mc-behavior.md` automatically at session start. The first line of the template (`_BEHAVIOR_MD_CONTENT`) is the version marker `<!-- n3mc-behavior v5 -->` (`v2` in v1.4.0 – v1.5.0, `v3` in v1.6.0 – v1.9.5, `v4` in the published v1.10.0 – v1.10.3 packages). The template holds `{cli}` where a command is given; the file is written with `{cli}` replaced by `cli_form()` of the process that runs `--stop` (`_render_behavior_md()`), the full path of the Python that has the package, so Claude runs exactly that Python. The template contains the following sections:

- **Fully Automatic Saving** — hooks save every conversation: every non-empty user message and, of each Claude response, the last message of the turn. Do not call `--buffer` manually. Stay silent on successful saves.
- **What Is Not Saved** — a record is not a full copy of the session. Fenced code blocks become `[code omitted]`; of a Claude turn only the last message is saved, not the earlier messages, the tool calls or their output (command output, file contents); a turn the user asks not to save and a message that holds a credential are not saved (§4.5 "Save refusals and credentials"). When code or output a record mentions is needed, read the file or run the command again. This keeps Claude from assuming that the memory holds code or command output.
- **Recalled Memory Context** — every turn, `# Recalled Memory Context` arrives as the output of the UserPromptSubmit hook. Read `## Top matches` first and use `## Previous matching Q-A exchanges` as supplementary context. If several versions of the same content appear, the one with the newer `saved` is the current one. If there is a `> ⚠️ N3MC notice:` line, relay its content to the user.
- **Weak Matches** — records under `## Possibly related (weak matches — may be unrelated)` did not pass the relevance floors and are often unrelated. Use one only when it is actually relevant to the question; if it is not, ignore it and do not mention it.
- **Active RAG** — when context is insufficient, run `{cli} --search "<keywords>"` yourself (the full-path form, not `n3mc`, `python` or `python3`; see §4 ② for why). A command shown in a `python -m` or `python3 -m` form is run in the full-path form.
- **Cut Exchanges** — if a Q-A exchange has an `_(… omitted …)_` line and the omitted part is needed for the answer, run the `--show-turn <turn_id>` command written there, in the full-path form, to read the full text.
- **Recall Acknowledgment** — only when search results actually shape the reply, open the reply with a short acknowledgment in the user's language.
- **Fatal-Failure Warning** — surface physical save failures prominently.

File handling:

| Existing file | Behavior |
|---|---|
| None | Write the rendered template |
| The content equals the template rendered for this installation | Nothing; clear the notice `behavior_md_edited:<hash>` for this path |
| The content **with its command forms taken out** (below) equals the current template, or the hash of the content, with or without its command forms taken out, is in `_KNOWN_BEHAVIOR_MD_HASHES` (a previously distributed template) | Back it up (`n3mc-behavior.md.bak-n3mc-<datetime>`), then write the rendered template; clear the notice. This covers another Python path (a moved venv) and every earlier version |
| First line equals the current marker (anything else at this version: the user has merged the template and edited it) | Do nothing to the file; clear the notice `behavior_md_edited:<hash>` for this path |
| Anything else (edited by the user) | **Do not replace it.** Emit the notice `behavior_md_edited:<hash>` ("The rules file <absolute path> has been edited by hand, so it was not updated. Merge the new template manually if needed."), where `<hash>` is the first 12 hex chars of the SHA-256 of the file's absolute path |
- Content is compared with line endings normalized to LF. "A previous template" is decided by comparing the first 16 hex chars of the SHA-256 of the content against `_KNOWN_BEHAVIOR_MD_HASHES`, both as it is and with its command forms taken out. **Taking the command forms out** (`_strip_cli_form`): replace every match of ``(?:"[^"\n]*"|[^\s`"]+) -m n3memorycore\\.n3memory`` with `{cli}`. The template itself names no other command in that form, so the rendered template taken out is the template again. Write the file through a temporary file in the same folder and `os.replace`. The templates up to v1.3.x are `ade0a59b94f59f9a` and `34ed39efe5a3833d`. The `v2` template of v1.4.0 – v1.5.0 is `5af3c015c06c62c1`. The `v3` template of v1.6.0 – v1.9.5 is `297e6ef476f90e92`. The `v4` template of the published v1.10.0 – v1.10.3 packages is `d13c0ba4d59d9009`.
- **Whenever the template changes, bump the marker version and add the hash of the previous template (unrendered, with `{cli}`) to `_KNOWN_BEHAVIOR_MD_HASHES`.**
- **Old notice key**: the v1.4.0 key `behavior_md_edited` (without a path hash) can no longer be cleared by the rule above, so `_ensure_behavior_md` removes it whenever it runs.
- **One notice per file**: notices live in one `notices.json` per PC, but rules files are per project, so the key includes a hash of the path and the message names the file. With one key without the path, the message would not say which project's file was meant, and it would keep appearing once a day after the user had merged the template, because nothing would clear it.
- **`notices.json`**: one JSON object `{<key>: {"message": <text>, "last_shown": <epoch seconds or null>}}`. `_notify` stores the message with `last_shown: null` unless the same key already holds the same message (then nothing changes, and nothing is appended to `audit.log`). A notice is shown when `last_shown` is null or at least 86,400 seconds old; showing it sets `last_shown` to now. The interval is per key. When `last_shown` cannot be read as a number (a string, a damaged value), treat it as not yet shown (null) and write the current time after showing it. Raising an exception would stop the search and the saving of that message.
- **Template text**: `_BEHAVIOR_MD_CONTENT` is exactly the text below, with a line feed after the last line. Write it as it is; do not rephrase it. The section list above is a summary of it. When this text changes, the marker version goes up and the hash of this text joins `_KNOWN_BEHAVIOR_MD_HASHES` (rule above), so the text itself has to be reproducible.

````markdown
<!-- n3mc-behavior v5 -->
# N3MemoryCore Behavioral Guidelines

These guidelines apply to every Claude Code session in this project. They are
loaded automatically from `.claude/rules/` at session start.

## Fully Automatic Saving
All conversations are saved by hooks (UserPromptSubmit + Stop). Do NOT call
`--buffer` manually. Every non-empty user message is recorded, and of each
Claude response the last message; there is no length filter. Make NO
acknowledgement when a save succeeds — silence is correct.

## What Is Not Saved
A record is not a full copy of the session. Fenced code blocks are saved as
`[code omitted]`. Of each Claude turn only the last message is saved: earlier
messages, tool calls and their output (command output, file contents) are not.
A turn the user asks not to save and a message that holds a credential are not
saved. When you need code or output that a record mentions, read the file or
run the command again.

## Recalled Memory Context
Every turn, the UserPromptSubmit hook adds a `# Recalled Memory Context` block
to your context. Read `## Top matches` first; use
`## Previous matching Q-A exchanges` as supporting context. When several
versions of the same content appear, the one with the newest `saved` time is
the current one. If the block contains a `> ⚠️ N3MC notice:` line, tell the
user what it says.

## Weak Matches
Records under `## Possibly related (weak matches — may be unrelated)` did not
pass the relevance floors and are often unrelated. Use one only when it is
actually relevant to the question; if it is not, ignore it and do not mention
it.

## Active RAG
When prior context would help, run a search proactively. **Always invoke via
`{cli} --search "<keywords>"`**: the Python that has N3MC, by its full path.
Do NOT use the bare `n3mc` console script, `python` or `python3`: in the
bash subprocess Claude Code spawns, the Python `Scripts/` directory may be
missing from `PATH`, and `python` may be missing or another Python (only a
Microsoft Store shortcut on Windows, no `python` command on Linux, another
venv). When a line shown to you gives a command that starts with `python -m`
or `python3 -m`, run it with the full-path form above instead. This form is
auto-allowed via `permissions.allow`.

## Cut Exchanges
A Q-A exchange may end with a line like
`_(N more chunk(s) of this exchange omitted. Full text: ...)_`. If the omitted
part is needed for your answer, run the command shown there
(`{cli} --show-turn <turn_id>`) and read the full
text before answering.

## Recall Acknowledgment
When recalled memory actually shapes your reply (you are recalling something
saved earlier), open the reply with a short acknowledgment in the user's
language — e.g. "Pulling this from earlier memory in this session." or
「前回の回答がメモリに保存されています。」 If no relevant memory was found,
or it did not influence your answer, do NOT announce anything.

## Fatal-Failure Warning
If a save fails physically, surface the warning prominently:
> ⚠️ Physical save failed. Current memories may be lost.
````

---

## 4.5. FastAPI Endpoint Specification

The CLI sends HTTP requests to the FastAPI server. All endpoints are issued to `http://127.0.0.1:{server_port}`.

| Method | Path | Corresponding CLI Command | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | (internal health check) | Returns `{"status": "ok", "root", "code_version", "pid"}` (§3 "Server identity") |
| `POST` | `/buffer` | `--buffer`, hooks | Body `{"content": str, "agent_name": str?, "local_id": str?, "session_id": str?, "turn_id": str?}` (omitted `local_id` → `config.json`; omitted `session_id` → the server's session, §3 "Identifiers"; the CLI sends `N3MC_SESSION_ID` when it is set). Saves |
| `POST` | `/search` | `--search`, `--hook-submit` | Body `{"query": str, "session_id": str?, "since": str?, "until": str?}`. `since` / `until` are parsed with the same rules as the CLI (§3.6); an unreadable value returns 400. Returns results |
| `POST` | `/repair` | `--repair`, `--hook-submit` | Body optional: `{"max_records": int?}` (§3.5 "Migration Batch Processing"). Repairs unindexed records |
| `GET` | `/list` | (no CLI command) | Returns all records (each record includes `agent_name`). Kept for API clients; `--list`, `--recall-thread` and `--show-turn` read the DB directly and never call it |
| `POST` | `/shutdown` | (internal, server replacement) | Body `{"root": str}`. Exits only when `root` equals its own `root`; otherwise 403 (§3) |
| `DELETE` | `/delete/{id}` | — | **Pro only.** Free always returns 403 (`{"detail": "Pro feature"}`) |
| `POST` | `/gc` | — | **Pro only.** Free returns 403 |
| `POST` | `/import` | — | **Pro only.** Free returns 403 |

Every endpoint also returns 403 when the `Host` header is not local, or when the request carries an `Origin` header (§3 "Resident FastAPI Server").

- Duplicate handling in `/buffer`: skip **only exactly identical text** (`check_exact_duplicate`). With a `turn_id`, compare **only within the same `turn_id`**; without a `turn_id` (manual `--buffer`), compare across all records. Check for an exact match before computing the embedding. **No similarity-based (cos_sim) deduplication is performed** (§5.4).

### `--show-turn` (Full Text of an Exchange)

```bash
python -m n3memorycore.n3memory --show-turn <turn_id>
```

- Prints all records of the given `turn_id` in the same order as Q-A pairs ([user] → [claude], by rowid within each role), **without truncating content**. Each record is preceded by a `--- <id> saved=<local time> ---` line, and the output ends with `Total: N records`.
- Reads our own DB directly (no server needed).
- This command is written into the omission line (§5) shown when an injected Q-A exchange is cut by `pair_max_chars`.

### `--hook-submit` (UserPromptSubmit Hook Entry Point)

```bash
echo '{"session_id":"…","transcript_path":"/path/to/session.jsonl","prompt":"user input"}' | n3mc --hook-submit
```

Reads the UserPromptSubmit JSON from stdin. Claude Code sends `session_id`, `transcript_path`, `cwd`, `permission_mode`, `hook_event_name` and `prompt` (newer versions add more keys; ignore unknown ones). `message` is accepted as an alias of `prompt`. **There is no `last_assistant_message` in this input** (that key exists only in the Stop input); if a caller supplies one anyway, use it in place of the transcript lookup. Performs all UserPromptSubmit operations in a single process via HTTP requests to the server: `--repair` → `--buffer` (save Claude's previous response, read from the transcript — below) → `--search` → `--buffer` (save user message). Called by the `n3mc-hook` entry point (`n3memorycore/n3mc_hook.py`); the AI does not need to run this manually. All records saved by this hook are automatically tagged with `agent_name = "claude-code"`. **Lone surrogates**: right after parsing, `--hook-submit` and `--save-claude-turn` pass the whole hook JSON through `sanitize_surrogates`, and the previous reply read from the transcript as well; `--search` does the same with its argument. Every later step (search, the printed `Search query:` line, comparison, saving) uses the cleaned text. (Otherwise a prompt with a lone surrogate such as `\ud83d` would get its search results but fail with `UnicodeEncodeError` when the output is printed — before the prompt is saved — so the prompt would be lost and nothing injected.)

- **Previous Claude response from the transcript**: `transcript_path` is the session's JSONL transcript. Read it from the end and take **the last assistant text block that precedes the current prompt** — the same text the Stop hook receives as `last_assistant_message`:
  1. Walk the lines backwards. **A line ends only at LF** (split the bytes at 0x0A, then drop one trailing CR): do not use `str.splitlines()`, which also cuts at U+2028, U+2029, U+0085 and the other Unicode line breaks — JSON keeps those characters unescaped inside a string, so a reply containing one would be cut into lines that are not JSON and would not be found. Skip lines that are not JSON objects, lines with `isSidechain: true` (sub-agents), and every line whose `type` is neither `user` nor `assistant`.
  2. Skip `user` lines that are **not a real prompt**: lines with `isMeta: true`; lines whose `message.content` has no string and no `type: "text"` part (`tool_result` only — part of the same reply); and lines whose text starts with `[Request interrupted by user` (the marker Claude Code writes when the user interrupts), `<command-`, `<local-command-` (slash commands and their output), or one of `_SYSTEM_PROMPT_PREFIXES`. A line that starts with `<system-reminder>` is handled as in "Skip system inputs" below: remove the leading blocks, and when the rest is user text, the line is a real prompt whose text is that rest (step 3 compares this text).
  3. Skip the current prompt itself — **the trailing line only**: the newest `user` or `assistant` line of the walk (lines skipped in step 1 and `isMeta` lines do not count) is skipped when it is a real prompt whose text is the new prompt (the transcript may or may not contain it yet). An older real-prompt line ends the walk (step 4) even when its text is the same as the new prompt.
  4. The first `assistant` line found that has a non-empty `type: "text"` part gives the answer: its **last** non-empty text part. Ignore `thinking` and `tool_use` parts. If another real user prompt is reached first, there is no previous response.
  - **Why the last block only**: Claude Code's Stop input carries only the final text block of a reply (measured: each of 6 Stop inputs equalled one text block of the transcript, and none equalled the text blocks of its turn joined together). Taking the same block makes the exact-match check skip it when Stop already saved it; joining the blocks would store a second, slightly different copy for every turn that used tools. Text written before tool calls in the same reply is not saved — Stop does not save it either.
  - **Why the interruption marker is skipped**: when the user interrupts, Claude Code writes a `user` line with the text `[Request interrupted by user]` (or `… for tool use]`) after the partial reply. Treating it as a prompt would stop the walk right there, and the interrupted reply — the case this lookup exists for — would never be found.
  - **Why the trailing line only**: if every real-prompt line whose text is the new prompt were skipped, then when the user interrupts a prompt before any reply text and sends the same text again, the walk would skip the interrupted prompt as well and return the reply of the exchange before it, which would then be saved again under the interrupted exchange's `turn_id`. When the transcript contains the current prompt, it is the newest line; a line with the same text behind an interruption marker or a reply is an earlier prompt.
  - Read at most the last 5 MB of the file (seek from the end), and treat any failure (missing path, unreadable file, unexpected structure) as "no previous response": write `{"hook": "UserPromptSubmit", "stage": "transcript_unreadable", "reason": "<short reason>"}` to `audit.log` and continue. An input without `transcript_path` is recorded the same way (`"reason": "no transcript_path"`). The transcript is only a recovery source; it must never make the hook fail.
  - Save the response with the turn_id from `turn_id_<session>.txt` (the previous exchange; when the file is missing, with a new UUID4 that is not written to the file), through the normal chunking (`purify_text` on the whole text, then `[claude]` / `[claude i/N]`). When the Stop hook already saved it, the chunks are identical and the exact-match check within the same `turn_id` (§5.4) skips every chunk, so nothing is stored twice. When the session has no turn_id file (it was removed by the 30-day clean-up, for example), the reply found in the transcript may already have been saved by the Stop hook under its own turn_id. Before saving it under a new one, look in this folder's DB for a record of the same `session_id` whose content equals the first record the reply would produce, and skip the reply when there is one. If the DB cannot be read, save the reply: a duplicate is better than a loss. (In connected mode this folder's DB is not used, and the reply is sent as before.)
  - **Measured input**: the UserPromptSubmit inputs examined in the audit logs of the Pro and Free editions all had the keys `session_id, transcript_path, cwd, scratchpad_dir, prompt_id, permission_mode, hook_event_name, prompt` (+ `session_title`), and none had `last_assistant_message`. The transcript lines carry `type`, `isSidechain` and `message.role` / `message.content` as described above.

> **⚠️ Why**: Claude Code never sends `last_assistant_message` in the UserPromptSubmit input. If step 2 read it from there, the "Recovery path" of the Q-A contract would never run: a reply whose Stop hook did not run (interrupted turn, crash) would be neither in the DB nor in `audit.log`.

- **Image-only prompts**: when `_extract_text()` returns nothing (the prompt is only images), still generate a **new** `turn_id` and write it to `turn_id_<session>.txt`; only the `[user]` save is skipped. Otherwise the reply to the image would be saved under the previous question's `turn_id` (the Stop hook does not clear the file) and appear as part of an unrelated exchange.
- **Typed text that is valid JSON**: `_extract_text()` treats a string `prompt` as a multimodal array **only when it parses as a non-empty JSON array whose elements are all objects with a string `type` key** (`[{"type":"text",…},{"type":"image",…}]`). Any other prompt is the user's own text and is returned unchanged, including text that happens to be valid JSON: `[1, 2, 3]`, `["apple", "banana"]`, `[]`, `[{"id": 1}]`. If every string that parses as a JSON array were read as a multimodal array, a prompt that is only such an array would become empty: it would not be searched and not be saved to the DB (it would only be in `audit.log`). The text of a multimodal array is taken by `_strip_images(payload)`: it joins with `\n` the `text` of the parts whose `type` is `"text"` (and parts that are plain strings), drops image and every other part, and returns `""` when no text is left; a string is returned unchanged. `--save-claude-turn` applies it too when `last_assistant_message` is an array.
- **Save refusals and credentials**: before the audit line, the search and the DB, `n3memorycore/exclusion.py` (standard library and `paths` only) drops a turn in these cases. (a) The prompt is an explicit save refusal in Japanese or English (`この会話の保存はやめてください`, `覚えないでください`, `Please don’t save this reply` with a straight or curly apostrophe, `off the record`; instructions separated by Unicode line breaks count). A question or request that only mentions saving is not a refusal (`この関数は結果を保存しないで返すように直して`, `Why does the hook never save the reply when the server is down?`). A phrase is a refusal only when it ends as an instruction about this conversation: an English `don't save it` and the like is a refusal only when the sentence ends right after the object (up to `this conversation`, `in your memory`, `please`); when the sentence goes on (`In the test, do not save it to disk`, `Don't log anything to stdout in the hook.`, `Don't save it to the repo, add it to .gitignore.`) it is not. `off the record`, `オフレコ` and `ここだけの話` are not a refusal inside quotes or brackets (`Explain what 'off the record' means`, `『ここだけの話』という表現の意味は？`), in `What does off the record mean?`, or as a word being talked about (`オフレコの判定の正規表現を直して`); `これはオフレコでお願いします` and `ここだけの話だけど、` are refusals. A Japanese refusal phrase followed by `、と` or `って` (reported speech: `メッセージの記録はしないでほしい、とユーザーに言われたら`), or with `ように` later in the same sentence (`それを保存しないで、メモリ上で処理するように直して`), is not a refusal. A bare `記録しないで` or `覚えないで` without a subject that points at this conversation (`この会話は`, `これは`, `この件は` and the like), followed by `、` and another instruction, is not a refusal (`ログは記録しないで、標準出力に出して`); with such a subject, or when only a word of request follows (`これは記録しないで、お願いします`), it is. `残さないで` and `入れないで` with a target such as `メモリに` or `記憶に`, and `記録不要` or `保存不要` without `は`, are refusals when they go with such a subject (`今の内容はメモリに残さないで`, `これは記憶に入れないでください`, `以降の会話は記録不要です`); `保存もしないで` and `保存はやめて` are refusals when such a subject comes earlier in the same sentence (`この件は内緒にして、保存もしないで`) or when the sentence is only that request (`保存はやめてください`); with another topic before them they are not (`変更は保存しないでね`, `この関数の結果は保存しないでください`); the same holds for a bare `記録しないで` or `覚えないで` (`エラーメッセージは記録しないでください` is not a refusal). A subject is a word of its own: `内容` in `変更内容` and `メッセージ` in `エラーメッセージ` do not point at this conversation. `忘れて` followed by `、` and another instruction drops an idea, not the conversation (`それは忘れて、Bでやって` is not a refusal). `今の` also points at this conversation (`今のは忘れて。`). English `forget` is a refusal only as a request at the start of a sentence that ends after `what I (just) said` or after a word that names this conversation (`Please forget what I just said`, `forget this conversation`); `Forget it.` (never mind), `Don't forget that the deploy is tomorrow` and `forget this bug, the real issue is X` are not. A refused turn is kept neither in the DB nor in `audit.log`, so a rule that matches too widely silently loses ordinary requests. (b) The prompt, or any string of the event (also a key/value pair of a nested object), holds a credential: a private-key header, a service token (`sk-…`, `ghp_…`, `github_pat_…`, `AKIA…`, `AIza…`, Slack's `xoxb-…` / `xoxa-…` / `xoxp-…` / `xoxr-…` / `xoxs-…`, GitLab's `glpat-…`, Stripe's `sk_live_…` / `sk_test_…` / `rk_live_…`, Hugging Face's `hf_…`, a JSON Web Token `eyJ….eyJ….…`), a Bearer token that is not a placeholder name (`Bearer YOUR_ACCESS_TOKEN_HERE` is recorded), `Authorization: Basic <base64>` whose decoded `user:password` has a secret-looking password, a command-line option `--password`, `--passwd`, `--pwd`, `--token`, `--api-key` or `--secret` with a secret-looking value (`--password Xy7kq2ab`), a password in a URL (`<scheme>://<user>:<password>@<host>` with a secret-looking password: `postgres://app:S3cretPw9@db.example.com/app`), or an assignment such as `api_key`, `access_token`, `secret`, `secret_access_key`, `password`, `token` (the key word may end a longer name: `PGPASSWORD`, `DB_PASSWORD`, `refresh_token`, `GITHUB_TOKEN`; not `tokens`, `tokenizer` or `max_tokens`), `pass` and `pwd` (only as a word of their own or after `_`: `DB_PASS`, `MYSQL_PWD`; not `bypass`), `パスワード` with a secret-looking value (quoted JSON keys and values in backticks included). A **secret-looking value** has at least 6 characters and contains a digit or a symbol, mixes upper and lower case inside the word, or has 16 or more characters. A value of letters only that is a plain word (all lower case, all upper case, or only the first letter upper case) with fewer than 16 characters is a description, not a secret (`the password: required field is missing` and `api_key: string in the OpenAPI schema` are recorded). A value that is a code expression is not secret-looking: an identifier (dotted or not) followed at once by `(` or `[` (`hash_password(pw)`, `token_response["access_token"]`, `Optional[str]`), two or more identifiers joined by dots (`settings.SECRET_KEY`, `args.password`), or `None`, `null`, `True`, `False` or `undefined` followed by `)`, `:` or `,`. Neither is a value equal to the key name (`client_secret=client_secret`), a value made only of upper-case letters and `_` (`YOUR_API_KEY`), or a value that contains hiragana, katakana or kanji (a sentence, not a password). Conversations about code are full of such lines, and an excluded turn is kept neither in the DB nor in `audit.log`. The price is that a password shaped like a code expression (`foo(1)`, `abc.def`) is recorded. A value after `:` that is two or more capitalised words of three or more letters with no digit is a type name, not a secret (`password: SecretStr`, `token: AccessToken`). Questions about an implementation (`この関数は結果を保存しないで返すように直して`), environment-variable references, dummy values such as `xxxxxx` and `API key: 環境変数から読みます` are not credentials. Short texts such as `ok` are recorded. **Every check runs in time linear in the length of the text**: the `n3mc-hook` entry point and `--hook-submit` both judge the whole prompt and every string of the event, so a pattern that rescans the text for each match (a scheme of any length before `://`, the start of the sentence searched again for each refusal phrase) would pass the hook's time limit on a long paste. A prompt of 200,000 characters is judged in well under a second.
  - A refused or credential prompt: `--hook-submit` writes no audit line (the `n3mc-hook` entry point checks the same rule before Step 0), does not search or save, and records the exclusion (below). It prints the placeholder with the notice `This turn was excluded from memory (a save refusal or a credential was detected).` — never the text itself.
  - **One rule for the entry point and `--hook-submit`**: both take the user's text the same way, with the same functions of `exclusion.py`: `_extract_text()` (a string, an array of text parts, or a string that is such a JSON array), then the removal of leading `<system-reminder>` blocks; the refusal and credential checks run on that text. A credential in any other string of the event excludes the current turn as well, except in `last_assistant_message`: that is the previous turn's reply, and a credential only there drops only that reply (the completion bullet below) while the current prompt is still searched and saved. If the entry point checked only a string `prompt`, a refusal sent as an array of text parts would be written to `audit.log`; if `--hook-submit` checked only the prompt, a credential elsewhere in the event would keep the audit line out but the turn would still be searched and saved.
  - **Recording the exclusion**: the reply arrives later in another process, so the exclusion must be on disk. The new `turn_id` starts with `skip-` (`skip-<UUID4>`; nothing is saved under it) and is written to `turn_id_<session>.txt` through a temporary file in the same folder and `os.replace`, so a failed write leaves the previous `turn_id` whole; the empty file `.memory/skip_<sha256(session_id + NUL + turn_id)>` is created as well. A turn is excluded when its `turn_id` starts with `skip-` or its `skip_` file exists, so either record is enough. When the `turn_id` file cannot be written it still names the previous turn: create the `skip_` file of that `turn_id` (of the empty `turn_id` when there is none) as well, so the Stop hook and the next completion drop the reply of the refused turn. When a write fails, write an `audit.log` line `{"stage": "exclusion_write_failed", "turn_id_written": …, "marker_written": …, "previous_turn_marked": …}` without any text; when nothing could be recorded, add the notice `The exclusion of this turn could not be recorded (the data folder could not be written), so its reply may still be saved. Check that the N3MC data folder is writable.`
  - The reply of that turn: `--save-claude-turn` (and the Stop entry point, before its audit line) finds the exclusion (above) for `(session_id, current turn_id)` and drops the reply. A reply that holds a credential is dropped as well; a prompt that was already saved stays. **The save-refusal rule is not applied to a reply** (it is a rule for the user's prompt; a reply that says `Don't save it to the repo` or explains `off the record` is saved).
  - The completion of a previous reply (the next `--hook-submit`, from `last_assistant_message` or the transcript) is dropped under the same two rules and adds the notice `The previous reply was not saved to memory (its turn was excluded, or it held a credential).` to the output — not the notice of an excluded turn: the current prompt is saved, and a notice that names this turn would make the user think it was lost. When the `last_assistant_message` of the event is dropped this way, the entry point writes the audit line without that key (in both `raw` and `payload`).
  - **One rule for a previous reply**: the Stop entry point and `--save-claude-turn`, the `n3mc-hook` entry point (for a `last_assistant_message` in its input) and the completion in `--hook-submit` decide with the same function, `exclusion.reply_excluded(memory_dir, session_id, reply)`. The reply is left out when the turn named in `turn_id_<session>.txt` is excluded — the empty turn_id when the file is missing, which is what is marked when the file could not be written — or when its text (taken with `_extract_text()`, so a string or an array of text parts) holds a credential. If the entry point checked only a credential in a string, the reply of a refused turn attached to the next prompt would be written to `audit.log`; if the completion skipped the check when the turn_id is empty, the reply of a refused turn whose turn_id file could not be written would be saved. The rule reads only the session's own files, so another session is not affected.
  - `skip_` files older than 30 days are removed by the housekeeping of `--stop`.
- **Skip system inputs**: If the user message starts with one of `_SYSTEM_PROMPT_PREFIXES` (`<task-notification>`, `<agent-message from=` and `<system-reminder>`) — input the user did not type, such as completion notices from background tasks, a subagent's report or an app notice — do not repair, save, or search, and **do not assign a new `turn_id`** (Claude's reply to that notice goes into the current exchange's `turn_id`). Write a line `{"hook": "UserPromptSubmit", "stage": "skipped", "reason": "system_prompt"}` to `audit.log`, print the empty result (`_No relevant memories found._`) to stdout, and exit. Add any other system inputs found later to `_SYSTEM_PROMPT_PREFIXES`. **User text after leading `<system-reminder>` blocks**: the app may send a `<system-reminder>…</system-reminder>` block in front of the user's message (for example, the first message of a side chat in the desktop app). When the message starts with `<system-reminder>`, first remove every `<system-reminder>…</system-reminder>` block that follows one another at the start, and strip the surrounding whitespace of the rest. When the rest is not empty and does not start with one of `_SYSTEM_PROMPT_PREFIXES`, it is text the user typed: treat it as the user message and repair, save and search as usual, with a new `turn_id` (both the save and the search use the text with the blocks removed). When the rest is empty, starts with a system input again, or a closing `</system-reminder>` tag is missing, skip as before.
- When the port belongs to another folder's server, follow §3 "When the port belongs to another folder's server" (save directly, do not search).

### `--save-claude-turn` (Stop Hook Helper)

```bash
echo '{"session_id":"...","stop_hook_active":true,"last_assistant_message":"Claude response text"}' | n3mc --save-claude-turn
```

Reads the same Stop-hook JSON from stdin, extracts `last_assistant_message`, applies `purify_text` to the whole text, then `chunk_text(max_chars=400, overlap=40)`, and saves each chunk as a `[claude]` / `[claude i/N]` record via HTTP `/buffer` calls in a single process. The `turn_id` is read from `~/.n3mc/.memory/turn_id_<session>.txt` (set earlier by `--hook-submit` when it saved the user message). **The turn_id file is not cleared after saving** (the next UserPromptSubmit overwrites it). If Stop fires twice within the same question (e.g. a reply to a background-task notice), the exact-match check within the same exchange prevents double saves. If the file is missing, a fresh UUID4 turn_id is generated. **Read the turn_id file before loading the configuration and checking the server (`ensure_server`).** Starting or replacing the server can take up to about 60 seconds; if the hook of the next message writes a new turn_id to the same file meanwhile, this reply would be saved under the next exchange's turn_id. Called by the `n3mc-stop-hook` entry point (`n3memorycore/n3mc_stop_hook.py`) only; the AI does not invoke this manually.

> **Note: Why a dedicated subcommand**
> Why a dedicated subcommand and not `--buffer -`? The Stop hook itself reads stdin to extract the JSON envelope; using `--buffer -` would either double-consume stdin or require N subprocess invocations (one per chunk). `--save-claude-turn` performs all chunked saves in a single process, in order, sharing one HTTP keep-alive to the resident server, and it is the canonical "buffer" call referenced in the per-turn subprocess count below.

**A long message must not run into the hook's time limit.** `--hook-submit` and `--save-claude-turn` measure the time since the process started. Once 60 seconds have passed, the remaining chunks of the message are written straight to SQLite without an embedding (the same direct write that is used when the server is not available, `_buffer_direct`), and one line on stderr says how many chunks were written that way; no notice is added. The per-turn repair adds their vectors in the following turns. Embedding one chunk at a time, a message of a few hundred thousand characters would otherwise pass the 120-second limit, and the chunks not yet sent would be kept only in `audit.log`. In connected mode the chunks keep going to the connected server. A manual `--buffer` is not affected.

### Response Format

```json
// POST /buffer, /repair — on success
{"status": "ok", "count": <number of records saved (/buffer) or actually changed (/repair)>}

// POST /buffer — not saved (empty, or exact duplicate)
{"status": "skipped", "count": 0, "reason": "empty" | "exact_duplicate"}

// POST /search — on success
{
  "results": [
    {"id": "...", "content": "...", "score": 0.8523, "timestamp": "...", "turn_id": "...", "weak": false},
    ...
    {"id": "...", "content": "...", "score": 0.4120, "timestamp": "...", "turn_id": "...", "weak": true}
  ],
  "pairs": {"<turn_id>": [{"id": "...", "content": "...", "timestamp": "..."}, ...]},
  "pairs_omitted": {"<turn_id>": <number of chunks omitted due to pair_max_chars>}
}

// "weak": true for the weak matches added by the minimum-results fill
// (§5 "Search Result Filtering and Ordering", step 7). They always come after
// every row with "weak": false. Clients that ignore the key see the weak matches
// as ordinary results at the end of the list.

// GET /list — on success
{
  "records": [
    {"id": "...", "content": "...", "timestamp": "...", "agent_name": "..."},
    ...
  ],
  "total": <count>
}

// On error (common)
{"status": "error", "message": "<error details>"}
```

---

## 5. Operational Protocol (Fully Automatic Saving & Active RAG)

> **Audience distinction**: The instructions below are classified as **[AI Behavioral Guidelines]** (instructions to Claude itself) and **[Implementation Specs]** (processing to be implemented as a program). This section is divided into the following four subsections:
> - **5.1 Complete-Recording Contract** — the invariants of "what is always saved" (6 guarantees)
> - **5.2 Hook Automation Flow** — the execution model and ordering of UserPromptSubmit / Stop
> - **5.3 AI Behavioral Guidelines** — usage rules Claude itself must honor
> - **5.4 Implementation Specification Details** — the remaining server / hook implementation requirements

### 5.1 Complete-Recording Contract

N3MC is marketed as **complete preservation** (完全保存). The hook write path therefore honors these six guarantees:

1. Every user message and every Claude response is recorded in FULL, character-for-character, with no truncation. The "Claude response" is the last message of Claude's turn (not the earlier messages, the tool calls or their output). The exceptions are those of 3.
2. Long content is split into overlapping chunks by `chunk_text` (max_chars=400, overlap=40, paragraph → sentence → hard-window hierarchy). Each chunk is tagged `[user]` / `[claude]` for single-chunk content, or `[user i/N]` / `[claude i/N]` for multi-chunk content.
   - **Sentence ends**: a sentence ends at `.` `!` `?` followed by whitespace, **or** at `。` `！` `？` (no whitespace needed). With the ASCII marks alone, Japanese text without blank lines would fall through to the 400-character hard window and be cut mid-sentence.
   - **The overlap starts at a word** (`_overlap_tail`): the overlap is the previous chunk's last 40 characters (or as many as fit). Only when that cut falls inside an ASCII word (the characters on both sides of the cut are ASCII letters, digits or `_`), the tail starts after its first whitespace instead. A tail without whitespace (Japanese or Chinese text, for example) is kept as it is. Why: cut by count alone, many English chunks began with a word fragment (`ation of the …`); the fragment goes into the full-text index as a word of its own and matches no query.
   - **Length bound**: no chunk is longer than `max_chars`, overlap and separator included. When the previous chunk's 40-character tail, the separator and the next part would together exceed `max_chars`, the tail is shortened to fit (to nothing when the part alone fills the chunk; the separator is then dropped too). A part longer than `max_chars` goes to the hard window, whose windows are at most `max_chars` long. Why: if the tail were added without checking, `chunk_text('x' * 10 + '\n\n' + 'y' * 400)` would return a 412-character chunk; for Japanese text, where a character is about one token, that moves a chunk toward the embedding model's 512-token input limit, beyond which the text is not embedded.
   - **What "character-for-character" covers**: every character of the message is in some chunk, in order. The chunk boundaries are not byte-exact: paragraphs are stripped and re-joined with one blank line (`\n\n`), sentences with one space, and neighbouring chunks share up to 40 characters of overlap. Joining the chunks therefore does not reproduce the original whitespace between paragraphs and sentences; `audit.log` keeps the raw input.
3. NO length filter, NO skip-pattern filter (the only turns left out are those of §4.5 "Save refusals and credentials"). Fenced code blocks ARE substituted with `[code omitted]` per documented product design (applied once to the **whole** message before chunking — §5.4); this is the single documented exception and applies to conversation records only (source code is not in scope of complete recording). N3MemoryCore records conversation text, not source code. Inline backtick spans are preserved.
4. An append-only JSONL audit log at `~/.n3mc/.memory/audit.log` is written BEFORE anything can fail. This is the last-resort authoritative transcript. Every hook invocation (UserPromptSubmit + Stop) writes one JSON record: `{"ts", "hook", "raw", "payload"}`. **Only the user can read `audit.log`** (it holds the raw text of every message, code blocks and credentials included; the folder also holds the database): every writer of the log (the two hooks and `_audit` of `n3mc`) appends through `paths.append_audit_line`, which creates the log with mode `0600` and keeps `~/.n3mc` and `~/.n3mc/.memory` at `0700`; on every write it takes the group and other bits off the folders, `audit.log` and `audit.log.1` an earlier version made (POSIX). A failing `chmod` is ignored (the write goes on).
5. On HTTP POST failure to the embedding server, writes fall back to `_buffer_direct` (direct SQLite insert without an embedding; re-indexed by the next `--repair`). Silent drops are forbidden; every failure path either succeeds via fallback or emits to stderr.
6. Image-only prompts still trigger repair + search + Claude-turn save + audit-log entry, and still start a new `turn_id`. Only Step 4 (user save) is skipped because there is no user text to record.

### 5.2 Hook Automation Flow

> The concrete execution model that realizes the "Complete-Recording Contract" above. The `audit.log` write always runs first as Step 0 (the last-resort guarantee for contract item 4).

- **[Automated] Auto-repair, search, and conversation saving**: The `UserPromptSubmit` hook (`n3memorycore/n3mc_hook.py`, registered as `n3mc-hook`) first performs **Step 0 — audit log (always first)** in the hook's own process: before anything else, every hook invocation appends one JSON record `{"ts", "hook", "raw", "payload"}` to the append-only `~/.n3mc/.memory/audit.log`. This is the last-resort authoritative transcript; it is written BEFORE anything can fail, so even if every later step errors out, the raw input is preserved. Then it calls `n3mc --hook-submit`, which performs the following steps in a single process (`--hook-submit` does not write this record; it writes only the stage records that carry a `stage`). Then: `--repair` (fix unindexed data; at most 200 records per turn, §3.5), `--buffer` (auto-save Claude's previous response, **read from `transcript_path`** (§4.5 `--hook-submit`), with complete preservation — `purify_text` on the whole text, then chunked via `chunk_text(max_chars=400, overlap=40)` and saved as `[claude]` / `[claude i/N]` records; already-saved chunks are skipped by the exact-match check), `--search` (retrieve memories), and `--buffer` (auto-save the user message with complete preservation — `purify_text` on the whole message, then chunked and saved as `[user]` / `[user i/N]` records). **No length filter, no skip-pattern filter**: every non-empty input is recorded character-for-character with no truncation. When Claude Code passes an image+text prompt, the `prompt` field may be a JSON array; `_extract_text()` extracts only `type=="text"` parts (only an array of objects with a `type` key counts as such an array; typed text that is valid JSON is kept as typed — §4.5). **An exception in search and rendering (Step 3) does not skip Step 4**: catch it, print `_(memory search unavailable: <exception type>)_`, write the new `turn_id` and save the message. Otherwise the message is not saved and the next reply is saved under the previous exchange's `turn_id`. If the result is empty (image-only prompt), only Step 4 (user save) is skipped because there is no user text to record — repair, Claude-turn save, search, the new `turn_id` and the audit-log entry still run. The raw multimodal payload is captured in `audit.log`.
- **[Implementation Spec] Hook subprocess execution method (must not be changed)**: Subprocess calls within `n3memorycore/n3mc_hook.py` and `n3memorycore/n3mc_stop_hook.py` must use **`subprocess.run` (synchronous/blocking)**, waiting for each command to complete before proceeding to the next. **Do not use `Popen` (async/fire-and-forget).** **Reason**: `--repair` → `--search` has an execution order dependency (search results are incomplete if repair hasn't finished). Additionally, if control returns to Claude before `--search` finishes printing to stdout, the search results cannot be read. Asynchronizing for speed destroys data integrity and search accuracy. Note: only the FastAPI server startup (§3 Clean CLI) uses `Popen` (since it does not need to wait for startup to complete).
- **[Automated] Auto-save of Claude's responses**: The `Stop` hook (`n3memorycore/n3mc_stop_hook.py`, registered as `n3mc-stop-hook`) first writes its Step 0 audit-log record (in-process), then invokes two synchronous subprocesses in order:
  1. `python -m n3memorycore.n3memory --save-claude-turn` (stdin = Stop-hook JSON) — chunked save of `last_assistant_message` with `[claude]` / `[claude i/N]` prefixes, sharing the existing turn_id for Q-A pairing. No length filter is applied; every non-empty response is recorded. **Do not use `--buffer -` here**: the Stop hook already consumed stdin to write the audit log.
  2. `python -m n3memorycore.n3memory --stop` — prepares the AI behavioral guidelines and cleans up the old memory_context (see §4 "`--stop` Hook Specification").

  Total subprocesses per turn: `UserPromptSubmit` × 1 (`--hook-submit`) + `Stop` × 2 (`--save-claude-turn` + `--stop`) = 3 calls.
- **[Implementation Specs] Detection of unindexed data**: Detect records that exist in the `memories` table but not in `memories_vec` **or** `memories_fts` as unindexed data (both indexes checked, written as `m.rowid NOT IN (SELECT rowid FROM memories_vec)` and the same for `memories_fts`; **do not LEFT JOIN `memories_vec`**: in a join, sqlite-vec looks up the vec0 table once per `memories` row, about 0.5 ms per record on a file DB, so the check would grow with the DB — 0.5 s at 1,600 records, about 10 s at 20,000 — and, because `--hook-submit` calls `/repair` before every prompt, every prompt would wait that long even with nothing to repair. Each `NOT IN` subquery is read once: 3.6 ms at 1,600 records, the same rows as the join). Generate embeddings for vec-missing records and re-insert into FTS for fts-missing records (into `memories_fts`, and into `memories_fts_bi` when its row is missing too). Also runs the one-time FTS punctuation cleaning migration on first execution (see §3 "FTS punctuation stripping"). Output a warning only if 1 or more records were repaired (`n3mc --repair` prints `Repaired N record(s)` to stdout only when the count is 1 or more, and nothing when it is 0; `--hook-submit` prints `N3MC: Repaired N record(s)` to stderr). **`count`**: the `count` of the `/repair` response and of the warning is the number of records this call actually changed — an FTS row cleaned or re-inserted, or a vector added. A record that was looked at but not changed (its embedding could not be computed and its FTS row was already there) is not counted. Counting every record looked at would make each call report `Repaired N record(s)` while the embedding model is unavailable, though it repaired none. **Two repairs at once**: the embeddings are computed outside any write transaction (§3.5 "No write lock while embedding"), so two repairs (two chats, a hook and `--repair`) may pick the same rows. Write each batch inside `BEGIN IMMEDIATE` and, for every row, check again there whether its `memories_fts` row and its `memories_vec` row already exist; insert only what is still missing. Without this the second repair would fail with `UNIQUE constraint failed on memories_vec primary key` (nothing would be lost).
### 5.3 AI Behavioral Guidelines

- **[AI Behavioral Guidelines] Fully Automatic Saving**: All conversations are automatically saved by hooks (UserPromptSubmit / Stop). Claude does not need to judge what to save or manually call `--buffer`. **Every non-empty user message and every non-empty Claude response (the last message of the turn) is recorded in FULL, character-for-character, with no truncation, except for the replacements and turns of §5.1, 3.** There is no length filter (no `len(text) >= 10` / `>= 3` threshold) and no skip-pattern filter (no `_SKIP_PATTERNS` "ok / yes / thanks" routine-response filter). Short acknowledgements such as `ok` or `yes` are recorded like any other input.
- **[AI Behavioral Guidelines] Silence on successful save**: When a save succeeds, make no report or acknowledgment — maintain silence.
- **[AI Behavioral Guidelines] Active RAG**: When knowledge is insufficient, proactively execute `--search` to retrieve relevant memories. The command is auto-approved via `permissions.allow` — no confirmation needed.
- **[AI Behavioral Guidelines] Recall acknowledgment**: When `--search` results **actually shape your reply** (you are recalling information saved in an earlier turn), open the reply with a short acknowledgment **in the user's language**, e.g. Japanese 「前回の回答がメモリに保存されています。」 or English "Pulling this from earlier memory in this session." **If no relevant memory was found, or if retrieved snippets did not influence your answer, do not announce anything.** Never announce the mere act of searching — only the act of recalling. This lets the user see the memory layer is alive each turn.
- **[AI Behavioral Guidelines] Reading the memory context**: Per-turn memory arrives as the output of the UserPromptSubmit hook (`# Recalled Memory Context`). Read `## Top matches` first and use the Q-A exchanges as supplementary context. If several versions of the same content appear, the one with the newer `saved` is the current one. When an exchange is cut and the full text is needed, run the `--show-turn` command given in the omission line. If there is a `> ⚠️ N3MC notice:` line, relay it to the user.
- **[AI Behavioral Guidelines] Weak matches**: records under `## Possibly related (weak matches — may be unrelated)` did not pass the relevance floors and are added only so that a search is never empty. Use one only when it is actually relevant to the question; if it is not, ignore it and do not mention it (do not say that unrelated memories were found).

### 5.4 Implementation Specification Details

- **[Implementation Specs] Fatal failure warning**: Only when a DB write fails, or the DB record count does not change after INSERT, display the following prominently:
  > ⚠️ Physical save failed. Current memories may be lost.

  The program prints (to stderr) this English sentence. The template of the behavior guidelines file (§4, `## Fatal-Failure Warning`) contains the same English sentence.

  When the direct save (`_buffer_direct`) fails as well, also call `_notify('save_failed', "A record could not be saved (<ErrorType>: <message>). Current memories may be lost; if it happens again, check that no other program holds the memory database.")`, so the next search output shows it (the warning on the hook's stderr is read by nobody). **Clearing it**: every save that ends `ok` or `skipped` — through the server (`/buffer`, `_save_record`) or `_buffer_direct` — calls `_clear_notice('save_failed')`. (If only a successful `_buffer_direct` cleared it, then after one failed direct save, saves through the server would succeed but the notice would be shown once a day for good.)
- **[Implementation Spec] Context injection (stdout only)**: `--search` results must be **printed to stdout via `print()`**. Claude Code adds the stdout of the UserPromptSubmit hook to that turn's context. Without stdout output, Claude cannot see the search results and will respond "I don't have that memory" even when the data exists in the DB. **Do not write to `memory_context.md` or any other file** (§4 "Retirement of memory_context.md").
- **[Implementation Spec] Output on every invocation (including degraded states)**: `cmd_search` MUST print to stdout on **every** invocation, regardless of outcome. Failure paths emit a degraded-state placeholder so the state of the memory layer is visible to Claude:
  - **Empty query** (image-only prompt, or `--search ""`) → `# Recalled Memory Context\n\n_No relevant memories found._\n`.
  - **Server unreachable / `/search` non-2xx error** → `# Recalled Memory Context\n\n_(memory search unavailable: <reason>)_\n`.
  - **Port belongs to another folder's server** → the text given in §3.
  - **Successful results** → the rendered markdown (Top matches, then weak matches if any, then Q-A exchanges; §5 "Q-A Pairing Contract" 5).
  - In every case, any pending notices (§3 "Notices") are inserted right after the `# Recalled Memory Context` heading (right after the `Search query:` line in search results).
- **[Implementation Spec] stdin input**: `--buffer` accepts `-` in place of a text argument to read from standard input (e.g., `cat file.txt | n3mc --buffer -`). Do NOT use `--buffer -` inside the Stop hook (`n3memorycore/n3mc_stop_hook.py`) — the Stop hook itself reads Claude Code's JSON from stdin, so using `-` would double-consume it and break the hook. `--buffer` also accepts an optional `--agent-id NAME` argument that sets the record's **`agent_name`** display label (e.g., `n3mc --buffer "text" --agent-id "claude-code"`). Despite its name it does not set `local_id`; the name is kept for compatibility (§3.7). A manual `--buffer` saves the text as **one record**: it is not chunked and gets no `[user]` / `[claude]` prefix and no `turn_id`.
- **[Implementation Specs] Fenced code blocks are substituted with `[code omitted]`**: Fenced code blocks are replaced with `[code omitted]` per documented product design: N3MemoryCore records conversation text, not source code. Inline backtick spans are preserved. All non-code content is stored verbatim (no length filter, no skip-pattern filter, see Complete-Recording Contract above). `purify_text` / `_purify` substitute closed fenced blocks only; inline code and unclosed fences are left untouched.
  - **Fence definition**: an opening fence is a line that holds only a run of 3 or more backticks at the start of the line (up to 3 spaces before it) and an optional info string (without backticks). A closing fence is a line that holds only backticks, at least as many as the opening fence (spaces before and after are allowed; a `\r` at the end of the line counts as a space). Everything from the opening line to the first closing line after it is replaced by one `[code omitted]` (the newline after the closing line is kept). A `` ``` `` in the middle of a sentence (not at the start of a line) and a `` ``` `` line inside code that is shorter than the opening fence are not fences. An opening line that is never closed is not replaced: it stays as prose, and the search continues from the next line. `~~~` fences are not handled. **Take time roughly linear in the text**: do not read to the end of the text again for every opening line that is never closed. That way `"```x
" * 16000` (80 KB) takes about 30 seconds, growing with the square of the length, so a hook can pass its 120-second limit. Remember the smallest backtick count of an opening line that found no closing line, and do not search again for an opening line with at least that many backticks (later lines only have fewer closing candidates, so the result is the same).
    > **⚠️ Reason**: closing at the next `` ``` `` wherever it appears turns a `` ``` `` in prose into an opening fence, so the prose is replaced by `[code omitted]` and the code is kept. A `` ``` `` inside code closes the block there, so the prose between two blocks is lost.
  - **Purify the whole message, then chunk**: for both the user message and Claude's response, `purify_text` runs **once on the full text before `chunk_text`**. Chunking first and purifying each chunk does not work: a fence split across chunks, or a closing fence repeated in the 40-character overlap, pairs with the wrong opening fence, so prose between two code blocks would be replaced by `[code omitted]` and lost while the code of the second block was stored, and a code block longer than 400 characters would be stored as-is because its fences land in different chunks. The per-record purify in `/buffer` and `_buffer_direct` stays (it handles manual `--buffer`; after the whole-text pass no paired fence is left, so it changes nothing for hook records).
- **[Customization] Language localization**: Not applicable. There are no skip patterns (`_SKIP_PATTERNS`), by the complete-recording contract; there is nothing language-specific to localize in the hook filter layer.
- **[Implementation Specs] Deduplication & HTTP-failure fallback**:
  - Saving is skipped **only for exactly identical text** (`check_exact_duplicate(conn, content, turn_id=...)`). With a `turn_id`, compare **only within the same `turn_id`**. Without a `turn_id` (manual `--buffer`), compare across all records. The same rule applies to both `/buffer` and `_buffer_direct`.
  - **Checked again inside the write**: the check above runs before the embedding, so a duplicate costs no model call. Two saves of the same text for the same turn can still arrive at once (a hook retried after a timeout, `/buffer` and `_buffer_direct` together) and both pass it. So every save path (`/buffer`, `_buffer_direct`) writes through `insert_memory_once(conn, id, content, timestamp, owner_id, turn_id=..., **the other insert_memory arguments)` in `core/database.py`: commit any open transaction, `BEGIN IMMEDIATE` (one writer at a time; it waits up to the connection's busy timeout of 10 seconds — `get_connection` opens with `sqlite3.connect(db_path, check_same_thread=False, timeout=BUSY_TIMEOUT_SECONDS)`, `BUSY_TIMEOUT_SECONDS = 10` in `core/database.py`), run `check_exact_duplicate` again, then either roll back and return `None` — reported like the first check (`/buffer`: `{"status": "skipped", "count": 0, "reason": "exact_duplicate"}`) — or call `insert_memory` (which commits) and return its rowid. (Without this, two such saves would both write a row.)
  - **No similarity-based (cos_sim) deduplication is performed.** Do not discard a new record whenever an existing record has cos_sim ≥ 0.95: with multilingual-e5, chunks of a long, uniformly formatted reply, or the new and old versions of an almost identical settings text, score around 0.95, so "a new version of the same content" cannot be distinguished from "different content that looks alike". As a result, saving a settings text of about 2,000 characters with 12 items could lose one of its chunks, and recreating the settings could drop parts of the new version — breaking the Complete-Recording Contract. To prefer the newer version, handle it in search ordering instead of deleting (§5 "Search Result Filtering and Ordering").
  - **The reason for not comparing across all records** is that unchanged chunks of recreated settings are exactly identical to the old version, so comparing across all records would leave holes in the new version's exchange.
  - On HTTP POST failure to the embedding server (server stopped, timeout, or non-2xx): the write falls back to `_buffer_direct()`, which inserts the record directly into SQLite without an embedding vector. The missing vec-index entry is repaired on the next `--repair` call. **Silent drops are forbidden**: every failure path either succeeds via `_buffer_direct` or emits a message to stderr. Combined with the Step 0 audit log, this guarantees that no user message, and no Claude response that reaches a hook, is lost. A Claude response reaches a hook through the Stop hook or, when Stop did not run, through the next prompt's transcript lookup (§4.5); a response after which neither hook runs (e.g. the last reply before Claude Code is closed while Stop is skipped) is not saved.
- **[Implementation Specs] HTTP timeout**: `_post()` uses a 30-second timeout for HTTP requests to the server. This accommodates CPU-based embedding inference which can take 4–5 seconds under load.
- **[Implementation Specs] Other waits**: `/health` and `/shutdown` requests time out after 5 seconds. After asking a server to stop, wait until its port is free for at most 15 seconds, polling every 0.3 seconds; a process that must be ended is `terminate()`d, waited for 5 seconds, then `kill()`ed. `/shutdown` answers first and ends the process 0.3 seconds later. The PID file is removed only when it still holds the number of the process that was stopped. uvicorn runs with `log_level='error'`.
- **[Implementation Specs] `turn_id_<session>.txt` file name**: `<session>` is the hook's `session_id` with every character outside `[a-zA-Z0-9_-]` replaced by `_`, cut to the first 64 characters. The value comes from the hook's JSON, so it must never reach the file system unchanged (a path separator in it would leave `.memory/`). When this changes the value or cuts it, append `-` and the first 16 hex characters of the SHA-256 of the whole `session_id` (UTF-8): two ids that clean to the same text (`chat.alpha` and `chat_alpha`, or two ids with the same first 64 characters) would otherwise share one file, and a reply would be paired with the other session's question. An id made only of those characters and at most 64 long (a plain UUID) keeps its plain name.
- **[Implementation Specs] audit.log `raw`**: in `{"ts", "hook", "raw", "payload"}`, `raw` is only the **first 4,096 characters** of stdin; `payload` is the parsed JSON in full. When stdin is not JSON, `payload` is `{"raw": <the whole stdin>}`. Writing the whole input into `raw` as well would make the log grow about twice as fast. The record is written with `json.dumps(record, ensure_ascii=True)` (with `ensure_ascii=False`, an input that contains a lone surrogate — for example one read from a JSON escape such as `"\ud83d"` — makes the write raise `UnicodeEncodeError`, and no line is kept).
- **[Implementation Specs] Reading a config.json that was just created**: exclusive creation makes the file first and writes it a moment later, so a second hook that starts at the same time can read an empty file. `_read_config_file()` therefore reads again, every 0.05 seconds and at most 20 times, **only while the file's modification time is less than 2 seconds old**; an older file that does not parse fails at once (`config_unreadable`). Without this, the second hook of the very first turn reports `config_unreadable` and saves that turn under a temporary ID.
- **[Implementation Specs] Exit status of the hook entry points**: `n3mc_hook.py` exits with the exit status of `--hook-submit`; `n3mc_stop_hook.py` exits with the exit status of `--save-claude-turn` (the result of `--stop` is not used).
- **[Implementation Specs] `/buffer` answering 200 with an error**: when the record count did not grow after the INSERT, `/buffer` returns `{"status": "error", "message": "record count did not change after INSERT"}` with HTTP 200. The CLI treats a `status` of `error` like an HTTP failure and falls back to `_buffer_direct`.
- **[Implementation Specs] Fields of a `/search` result row**: besides the keys shown in the response example (`id, content, score, timestamp, turn_id, weak`), every row carries `agent_name`, `session_id`, `filter_score`, `cos_sim` and `keyword_relevance`. The rendering reads `agent_name`; a row without it is shown with the agent `-`. Rows with equal `score` are ordered by `(score, timestamp, id)` descending.
- **[Implementation Specs] ensure_server() concurrent startup wait**: **Only when the process with the PID-file number is verified to be this folder's server (another process is starting it)**, wait up to 60 seconds, measured by the clock (§3 "Starting the server" step 7). If it is still starting after that (first-run model download takes 2–10 minutes), this command proceeds without the server and does not start a second one. If that process is dead or is a different process, start the server without waiting (§3 "PID file handling").
- **[Implementation Specs] audit.log size and contents**: `audit.log` holds the raw hook input — every prompt and reply in full, **including code blocks and anything pasted** (it is not purified). The full text is in `payload`; `raw` is cut to 4,096 characters (below). Treat it as private data. When it exceeds 50 MB, `--stop` renames it to `audit.log.1` (replacing an older `audit.log.1`) and the next hook starts a new file, so at most about 100 MB is kept. Write failures of `audit.log` go to stderr and never stop a hook.
- **[Implementation Specs] _load_vec_extension idempotency**: Loading the sqlite-vec extension twice on the same connection is a no-op — if the extension is already loaded, the load call raises an exception containing "already" or "duplicate" in its message. Catch such exceptions and continue; re-raise all others.
- **[Implementation Specs] delete_memory transactional**: `delete_memory` calls `_load_vec_extension(conn)` first, then wraps the four DELETEs (memories_fts, memories_fts_bi, memories_vec, memories) in a try/except with `conn.rollback()` on failure. All four tables succeed or all roll back together.
- **[Implementation Specs] lifespan startup**: Use FastAPI's `@asynccontextmanager` lifespan pattern (`async def lifespan(app: FastAPI)` with `yield`, passed to `FastAPI(lifespan=lifespan)`) instead of the deprecated `@app.on_event("startup")`.
- **[Implementation Specs] Vector model record**: On every `/repair`, the server compares `meta.embed_model` (written the first time, §3.5 "Index metadata") with `cfg['embed_model']` and emits or clears the notice `embed_model_mismatch`. It does NOT re-embed on its own (the operation can take many minutes on a large DB); the notice tells the user to run `n3mc --reembed`.

### Q-A Pairing Contract
Every [user] and [claude i/N] row recorded for the same conversational turn shares a `turn_id` (UUID4). This lets N3MemoryCore reassemble the full previous exchange when a similar question returns later, instead of surfacing only isolated chunks.

1. **Turn identifier**: When the UserPromptSubmit hook saves the user's message U_k, it generates a new turn_id T_k, attaches T_k to every [user i/N] chunk, and persists T_k to `.memory/turn_id_<session>.txt` (`.memory/turn_id.txt` when Claude Code gives no session_id).
2. **Claude-side pairing**: When the Stop hook saves Claude's response C_k, it reads T_k from `.memory/turn_id_<session>.txt` and attaches it to every [claude i/N] chunk. The file is not cleared (the next UserPromptSubmit overwrites it).
3. **Recovery path**: If the Stop hook is skipped, the next UserPromptSubmit's Step 2 reads C_k from `transcript_path` (§4.5 `--hook-submit`) and saves it with T_k from the file, so U_k and C_k still share the same turn_id. (Claude Code never sends C_k in the UserPromptSubmit input, so it is read from the transcript.)
4. **Pair reconstruction**: `/search` returns three fields — `results` (score-ranked hits), `pairs` (ordered sibling rows sharing a turn_id), and `pairs_omitted`. Ordering is: [user] rows first, then [claude] rows, by rowid within each role.
   - **Number and size of injected exchanges**: `pairs` contains only the first `pair_top_n` (3) turn_ids encountered while scanning `results` from the top. **Weak matches (`weak: true`) are skipped in this scan**: their exchanges are never put in `pairs`. Sibling rows are added in order; from the row at which the running total across all exchanges would exceed `pair_max_chars` (3,000 characters), no further rows are added. The number of remaining rows of that exchange goes into `pairs_omitted[turn_id]`, and later exchanges are not included. An exchange whose first row alone exceeds the limit is not put in `pairs`; `pairs_omitted[turn_id]` gets all of its rows (the renderer prints only `### turn_id: <turn_id>` and the omission line for it). Without these limits (all sibling rows of every top exchange), the injected context could exceed 20,000 characters in a single turn.

   **Critical implementation rule**: `hybrid_search` returns `{"results", "pairs"}`, but **`results` MUST NOT exclude records that also belong to a pair**. `results` contains all score-ranked hits in full (pair members are kept). `pairs` is a separate supplementary list of siblings grouped by turn_id. Overlap is allowed because the renderer places `## Top matches` first and `## Previous matching Q-A exchanges` second, so Claude reads the highest-confidence answer first regardless of overlap.
5. **Rendering**: The search-result markdown (`render_memory_context`) puts a **`## Top matches (use these to answer the question)` block FIRST**. Top matches contain all high-scoring records in score order, **including records that also belong to a Q-A pair** (do NOT suppress them from the result list). Q-A pairs follow as a **`## Previous matching Q-A exchanges (supplementary context)`** block placed AFTER Top matches. When `pair_dedupe_enabled` is true (the default), a chunk of an exchange that is the same record (the same `id`) as a row printed under Top matches in the same block is printed as one line `_(shown above as [<number>])_` instead of its text (the same text is not injected twice). When it is false, the text is printed as it is.

   Output shape:

   ```markdown
   # Recalled Memory Context
   Search query: <query>

   > ⚠️ N3MC notice: <notice, if any; once a day>

   ## Top matches (use these to answer the question)

   _If several versions of the same content appear, the one with the newest `saved` time is the current one._

   ## [1] score=0.8123 saved=2026-11-13 10:34 (UTC+0900) claude-code turn=<turn_id>
   <content>

   ## Possibly related (weak matches — may be unrelated)

   ## [2] score=0.4120 saved=2025-08-02 21:15 (UTC+0900) claude-code turn=<turn_id>
   <content>

   ## Previous matching Q-A exchanges (supplementary context)

   ### turn_id: <turn_id> saved=2026-11-13 10:34 (UTC+0900)
   <content of sibling rows>
   _(N more chunk(s) of this exchange omitted. Full text: `python -m n3memorycore.n3memory --show-turn <turn_id>`)_
   ```

   - `saved=` converts the UTC value in the DB to **local time** and appends `(UTC±hhmm)` (`_fmt_saved`). For an exchange, `saved=` is the time of its first row. `--show-turn` also builds its `saved=` with `_fmt_saved`.
   - The sentence "if several versions of the same content appear, the one with the newer saved is the current one" is placed at the top of Top matches. Recreating settings makes both the old and new versions appear, so this lets Claude tell which is current.
   - The omission line is printed at the end of each exchange listed in `pairs_omitted`.
   - **Weak matches**: rows with `weak: true` are printed under `## Possibly related (weak matches — may be unrelated)`, after Top matches and before the Q-A exchanges, in the same `## [n] score=… saved=… <agent_name> turn=<turn_id>` form. `turn=<turn_id>` is printed in every strong and weak heading whose record has a `turn_id` (a record of an old DB without one has no `turn=` part), so a hit can be opened with `--show-turn` or `--recall-thread` even when its supplementary exchange was cut. Numbering continues from Top matches (`[n]` is unique in the block). The heading is printed only when there is at least one weak match.
   - **No top matches but weak matches**: print `_No relevant memories found._` in place of the Top matches block (no `## Top matches` heading and no versions sentence), then the weak-matches heading and rows, numbered from `[1]`. With neither top nor weak matches, the output stays `_No relevant memories found._`.
   - **Context size limit**: the UserPromptSubmit hook (`--hook-submit`) passes `context_max_chars` as `max_chars` of `render_memory_context(query, data, notices=None, dedupe_pairs=False, max_chars=None)`. A manual `--search` passes nothing, so its output is not shortened. The degraded-state texts (§5.4, such as `_(memory search unavailable: …)_`) are not limited. `hybrid_search` is unchanged; only the rendering is limited.
     - **Why**: Claude Code limits a hook's stdout to 10,000 characters. Longer output is saved to a file, and Claude receives only the path of that file and an excerpt of the first 2,000 characters, so the search results do not arrive. With `search_result_limit` 20, twenty chunks of about 400 characters make a block longer than 10,000 characters (about 10,900 were measured).
     - **Size** (`context_size(text)`): the number of UTF-16 code units of the text (a character outside the BMP counts as 2) plus the number of newlines (so one newline counts as 2; a Windows pipe may deliver a newline as CR LF). The hook writes the block and one final newline, so the block fits when `context_size(block) + 2 <= max_chars`.
     - **Shortening steps**: the query on the `Search query:` line is cut to its first 2,000 characters, with `…` added when it was cut. Then the whole block is built; if it fits, it is printed as it is. If not, the following are done in order, stopping as soon as the block fits.
       1. Remove Top matches rows one at a time, starting with the lowest-ranked, only while more than 3 remain. After the last row kept, print `_(N lower-ranked match(es) omitted to keep this block within the context limit.)_` and a blank line (N is the number of removed rows). The chunks of removed rows do not count as "shown rows", so inside a Q-A exchange they are printed as text.
       2. Remove Q-A exchanges one at a time, starting with the last. If none remains, do not print the `## Previous matching Q-A exchanges` heading.
       3. Shorten the query on the `Search query:` line to the longest prefix, plus `…`, that makes the whole block fit (if it does not fit even with a zero-length query, make the query `…` and go on to 4).
       4. Cut the text: print the longest beginning of the block (without trailing whitespace) that fits together with a blank line and `_(cut here to keep this block within the context limit.)_`.
     - Notice lines and weak-match rows are not removed in steps 1 and 2.
6. **Schema**: `memories.turn_id TEXT` with index `idx_memories_turn_id`. `insert_memory(..., turn_id=None)` is the keyword-only parameter. `get_memories_by_turn_id(conn, turn_id)` is the helper used by retrieval.

> **Note: Background of the rendering order**
> Do not use the reverse ordering (Q-A pairs at top, pair members suppressed from results). It causes a critical failure mode in databases dominated by recurring conversation themes (e.g., a user who regularly discusses project management): the chunks of one popular turn_id would occupy the top of the score ranking, and pair extraction would yank them out of `results`, leaving `## Top matches` empty of useful data. Claude, encountering 5KB of unrelated conversation history at the top of the memory context, would conclude "the answer isn't here" and fall back to MCP / training, falsely reporting "I don't have that information" even though the actual data record existed in the DB. The ordering above eliminates this failure mode.

### embed_query Failure Warning

If `embed_query` raises an exception (model not loaded, GPU failure, etc.), the search continues with BM25 alone and zero vector candidates. **Because this fallback significantly reduces recall, emit a single `Warning: vector search degraded (embed_query failed: <reason>)` message to stderr** — do not let recall silently degrade.

### Top-K Chunk-Duplication Cap

When a long Claude turn is split into many chunks, hybrid search can fill the entire Top-K with sibling chunks of one `turn_id`. To prevent this, the result-shaping stage of `hybrid_search` enforces **a per-`turn_id` cap of at most 2 chunks** in the Top-K list; subsequent siblings are dropped from Top-K. A dropped chunk appears in the injected context only when its exchange is selected for `pairs` (the Q-A siblings; the top `pair_top_n` exchanges) and the chunk fits within `pair_max_chars` (§5 "Q-A Pairing Contract" 4). Otherwise it does not appear in the injected context, and the full exchange is read with `--show-turn <turn_id>` (for an exchange cut from `pairs`, the omission line shows this command). Records with `turn_id` NULL (manual `--buffer` etc.) are exempt from the cap.

### Search Result Filtering and Ordering

After computing scores, `hybrid_search` shapes the results in the following order. With `min_score` (0.2) alone, unrelated records with cos similarity 0.80–0.85 would stay in the candidates and the injected context would become long and weakly related.

1. **Vector candidate floor**: discard vector candidates with cos_sim below `vector_min_cos` (0.85) (if the record also hit FTS, it remains as an FTS-only hit with `cos_sim = 0.0`).
2. **Score calculation and `min_score`**: compute `score` and `filter_score` (§3 "Bias coefficients"; `filter_score` has neither `time_decay` nor `b_session`). Discard results whose **`filter_score`** is below `min_score`. Order the rest by `score`.
   - **2b. Re-rank by similarity to the reply (only when `reply_sim_rerank_enabled` is true, default false)**: for each result with a `turn_id`, average the stored embeddings of the exchange's `[claude` rows and take the cosine with the query embedding; then `score = (1 − α) × score ÷ best score + α × max(0, (cos − reply_sim_floor) ÷ reply_sim_span)` (α = `reply_sim_alpha`) and re-order. Stored vectors only (no model call), one SQL query for all exchanges; on any error, or when the query could not be embedded, keep the results unchanged. `filter_score` is not changed. Why: the best chunk of an exchange is often its request, so a similarly worded but unrelated request takes first place; in N3MC-Pro (138 labeled questions) α 0.3 raised MRR by 0.029 (95% interval +0.009 to +0.049), mostly at rank 1. Costs: `score` moves to a 0–1 scale, and with short queries (25 characters or less) the order rarely changes.
3. **Ordering versions of the same content (`_order_versions_newest_first`, when `version_order_enabled` is true)**: Recreating settings can surface both the old and new versions, with the old one ranked higher. Since Q-A injection fills from the top up to `pair_max_chars`, only the old version might get in. Therefore:
   - For each turn_id in the results, the representative is the embedding (already stored in `memories_vec`) of the exchange's "first `[claude` row whose content is at least `version_min_chars` (100) characters". Exchanges without a representative and results without a turn_id are excluded.
   - If the representatives of **different turn_ids** have cos similarity ≥ `version_sim_threshold` (0.98), treat them as versions of the same content and group them (linked transitively).
   - Within each group, reorder the exchanges newest first (descending `(timestamp, id)` of each exchange's first row; `id` is UUIDv7, so the order is determined even within the same second). **The result positions and the scores at those positions stay as they are** (`filter_score` stays with its position, like `score`); only the rows placed into those positions are swapped (the newest version inherits the group's highest score). The order of rows within the same exchange is not changed.
   - Reordered rows are tagged with `_version_group`. **No record is deleted.**
   - Basis for 0.98 (measured with multilingual-e5-base): old vs. new version of the same settings 1.0; settings of the same shape but different content 0.88–0.91; different items within one reply up to 0.95. **Do not compare by the question text alone** ("create settings for X" vs. "create settings for Y" score 0.985).
   - Limitations: exchanges that share only their opening may be treated as versions. A new version that does not rewrite the whole text (the representative chunk unchanged) is not detected.
4. **Relative cutoff**: discard results whose **`filter_score`** is below `relative_min_score_ratio` (0.6) × the highest `filter_score`. Rows tagged `_version_group` are not dropped (old versions are kept too). Step 3 moves rows between positions while each position keeps its `score`; `filter_score` moves with the position in the same way.
5. **Collapsing identical content (`_collapse_identical_content`)**: results with exactly the same content are reduced to a single entry at the highest position. That entry keeps the **ranking values** of its position (`score`, `filter_score`, `cos_sim`, `keyword_relevance`, `_version_group`) and takes **every other value** (`id`, `timestamp`, `turn_id`, `rowid`, `session_id`, `agent_name` and so on) from the **newest record** (newer `timestamp`; on a tie, the larger `id`). Why: moving only some values gives a row whose `id` is the newer record while its `session_id` or `agent_name` is the older one's, so the source in the injected block disagrees with the record looked up by `id`.
   - **The same question: an exchange that holds an answer represents it**: when the rows collapsed are user messages (rows starting with `[user`) whose text ends with a question mark, the values other than the ranking values are taken from an exchange that holds an answer, not simply from the newest record. A text ends with a question mark when its last character, after trailing white space, closing brackets and closing quotes, is `?` or `？` (`!?` and `?!` count too). The reply of an exchange is its `[claude` rows of the same `turn_id`, in the order of the Q-A exchanges, role prefixes removed, joined with line breaks; it is cut into parts at runs of `。!！?？`, at line breaks and at an ASCII `.` followed by white space (the `.` of `1.5` does not cut). Each exchange gets a tier: **1** — there is a reply and it does not end with a question mark; **2** — it ends with a question mark, but an earlier part does not (an answer followed by a question, such as "120名です。ほかに確認しますか？"); **3** — there is no reply, or every part ends with a question mark (a counter-question, such as "どの件ですか？" or "本館ですか？\n別館ですか？"). The representative is the newest exchange of the lowest tier present; the ranking values stay those of the position. Other rows (requests, replies, notes) are collapsed to the newest record as before. A newer answer to the same question ("46" after "45") still wins, since both are tier 1. Why: when the newer exchange of the same question is only a counter-question, taking the newest record made the older exchange that holds the answer unreachable, and a short answer such as "45" does not reach the top rows on its own.
   - **A question without an answer is no basis**: when the search query (surrounding white space removed) is the same text as such a question (role prefix and surrounding white space removed), the question's exchanges of tier 3 are not used as a basis for an answer: their rows leave the normal rows (they can still come back as weak matches, step 7), and they are not Q-A exchanges (step 8). A search for the question history ("what did I ask about …?") has a different text and is not affected. Do not fill the freed place with an unrelated exchange. Tier 2 exchanges stay: a counter-question with a preface or a line break cannot be told from an answer followed by a question by the sentence form alone, and this rule uses no word lists.
   - **Reading the replies**: one query for all the exchanges concerned, only for the candidates' own exchanges, in the same range as the search (its period). They are read only when two or more rows hold the same question or a row holds the query's own question. Keep the `turn_id` of every candidate before collapsing (after it, the older exchange cannot be found). No model and no word lists are used, only the stored rows; a short answer is never dropped for its length or for having few words in common with the query.
6. **Per-turn_id cap of 2** (see "Top-K Chunk-Duplication Cap" above) and `search_result_limit`.
7. **Minimum-results fill with weak matches**: when fewer than `min(min_results, search_result_limit)` results remain after step 6, add the shortfall from the candidates that **this search fetched but steps 1, 2 or 4 dropped**:
   - Weak candidates are: vector candidates dropped by `vector_min_cos` in step 1, **with their actual `cos_sim`** (not the `0.0` they get as FTS-only hits), and results dropped by `min_score` (step 2) or the relative cutoff (step 4). A record dropped in step 1 that also hit FTS is one candidate with its actual `cos_sim` and its `keyword_relevance`. Candidates whose `filter_score` is below `1e-6` (no similarity and no keyword signal; the L2 → cos conversion of float32 vectors leaves about `1e-7` for orthogonal vectors, so do not compare with exactly `0`) are never added. The `since` / `until` range applies as for normal results (weak candidates come from the same filtered search).
   - Take them in **descending `filter_score` plus the related-term bonus below** (a candidate without a bonus uses `filter_score` alone; ties: newer `(timestamp, id)` first). `score` is computed with the same formula as for normal results and is the `score=` shown, but it does not decide the order of weak matches. The bonus only orders the candidates: it is not added to `filter_score` or `score`, and the `1e-6` floor is checked on `filter_score` without it.
   - **Related-term bonus** (`weak_related_bonus`, default `0.025`; `0` disables it): among the first 3 results after step 6, take the rows that have a `turn_id`, only the first row per `turn_id` (the seed rows). With fewer than 2 seed exchanges there is no bonus. Turn each row's content into a set of terms by passing it through `fts_index_text`, lower-casing it and splitting it with the rules of the question's bigram terms (the terms of `build_bigram_query`). A term that occurs in 2 or more seed exchanges and is not among the lower-cased bigram terms of the question is a **related term**. Over the N rows made of the results after step 6 and the weak candidates that can be added (`filter_score` at least `1e-6`, not already a result), find the related terms each row holds; with df the number of rows holding a term, only terms with df ≤ N / 4 get IDF = log(1 + (N − df + 0.5) / (df + 0.5)). The bonus of a weak candidate is `weak_related_bonus` × the sum of the 2 highest IDFs of the related terms it holds. Only rows this search already fetched are used: no extra SQL, no model call. The results of step 6 and their order do not change. Why: when a fact was told over several exchanges (multi-session conversations), the exchange with the answer often lacks the question's words and falls below the floors; rare words that distinct top exchanges share point to the other exchanges of the same story.
   - Apply step 5 (identical content) and step 6 (at most 2 rows per `turn_id`) to the added rows **together with the rows already in the results**: a weak candidate whose content equals a result row, or whose `turn_id` already has 2 rows in the results, is skipped and the next candidate is tried.
   - Stop when the total reaches `min(min_results, search_result_limit)` or the candidates run out. Mark every added row `_weak` (`"weak": true` in `/search`, §4.5). Weak rows always come after every normal row.
   - `min_results: 0` disables this step. An empty query has no candidates, so it returns nothing.
   - Weak rows take no part in steps 3 – 6 of the normal results (they are not moved by version ordering and do not count toward the relative cutoff's top score).
8. **Selecting Q-A exchanges** (`pair_top_n` / `pair_max_chars`; see "Q-A Pairing Contract" above). Only rows without `_weak` are scanned.

> **Note: Why weak matches**: the floors are tuned to keep the injected context short, so a turn could get no memory at all: in a measurement with the real model (50 records, 26 questions) a question got 1.0 result on average and 2 of 26 got none. Adding up to 3 weak matches raised recall@3 from 23/26 to 24/26 and added about 2 weak rows per question. **Cost**: every turn can carry up to 3 more chunks (up to 400 characters each), mostly weakly related, and even an unrelated question always gets 3 rows. They are kept under their own heading so Claude can skip them, and they are excluded from the Q-A exchanges so the large exchange block is never filled with weak material. The heading, the `min_results` key and the guideline wording are shared with N3MC Lite.

---

## 6. Autonomous Evaluation ([N3MC v1.10.3 Evidence Report])
After implementation is complete, autonomously resolve the following tests and report a perfect score (⭐⭐⭐⭐⭐).

> **How to run them (to save time)**: when the tests use a temporary data folder:
> - Prepare one temporary data folder and one port, and keep the resident server running across the tests. Do not recreate the folder or restart the server for each test (every start reloads the embedding model, about 20–30 seconds).
> - Run the tests that rewrite `config.json` last, together (changing settings can restart the server).
> - Make only the data folder temporary. Even when `HOME` / `USERPROFILE` are changed, keep `HF_HOME` pointing at the real model cache (`~/.cache/huggingface`), so the model (about 1.1 GB) is not downloaded again.
> - While fixing, run only the pytest files (§7) that concern the change; run the whole suite once, at the end.

> **Definition of "implementation complete"**: Autonomously execute tests 1–6 below → run `n3mc --init` (displays "saving will start from the next session") → run test 7.1 (hook registration check) → report ⭐⭐⭐⭐⭐. Tests 7.2 and 7.3 need a new session opened outside the project, so they are "checks after restart": they are not part of the conditions for completion, and are not counted as "unchecked" or as failures in the report (in the report, mention them only as 1–2 lines on what the user can look at after restarting). Tests 8–10 are verified automatically through live session activity (`--search` output, hook firing, conversation turns). All of these steps must finish before the implementation is considered done.

> **Shape of the completion report**: so that the user does not miss the restart, write the completion report in this shape.
> - **The restart request goes at the very end of the report.** Write the test results and notes first, then the heading `## ⚠️ Claude Code must be restarted`. Right below the heading, write in bold: "Click the triangle "^" at the right end of the taskbar (near the clock), right-click the Claude icon in it and quit", followed by the restart steps (below). The last line of the report is `> ⚠️ **Memory does not work until Claude Code is restarted.**`
> - **Nothing comes after the restart request.** Finish all the work (tests, registration, clean-up) before writing the report. After the request, write no further paragraph or summary, run no tool and send no other reply. Reason: messages that follow push the request up off the screen, and the user misses the restart.
> - After the bold sentence under the heading, write the restart steps for beginners: one action per step, in plain words. Never reduce them to the single sentence "Restart Claude Code". Tell the user:
>   1. Close every open Claude Code (the desktop app, terminals, Claude Code in VS Code and other editors).
>   2. Closing the window is not always enough: the app can keep running in the background. On Windows, open the "^" at the right end of the taskbar (near the clock); if a Claude icon is there, right-click it and quit.
>   3. If unsure, sign out of Windows once and sign in again: Start menu → your account icon (bottom left) → **Sign out**. Restarting the PC also works.
>   4. Open Claude Code again. Memory works from the next session.
>   5. After reopening, open this same session and send "I restarted".
> - When the user sends "I restarted" (or the same in their language), check that the message was saved (this product's `--list` shows its `[user]` line) and that `# Recalled Memory Context` arrived in that turn, and tell the user briefly whether memory works. Then tell them what to do next: go to Phase 2 of the appendix "Recommended Development Workflow" at the end of the specification and paste its prompts in order.


1. **Resident Speed & Process Management**: Measure and record the response time of `--search` (target: up to 2.0s on CPU). Verify that PID file creation, deletion, and restart function correctly.

2. **Force-termination Test (Proof of Durability)**: Save one record via `--buffer`, immediately force-terminate the process (Ctrl+C), then physically prove that the record remains in the DB after restart by running `--list`. The output format for `--list` is as follows (one record per line, tab-separated, exactly four columns):

   ```
   [UUIDv7]\t[timestamp]\t[agent_name]\t[first 80 characters of content]
   ```

   - The columns are joined with a single tab (`\t`), not spaces.
   - "First 80 characters of content" means `content[:80]` — the leading 80 characters of the **full content string**, NOT of the first line. Newlines (`\n`, `\r`) within those 80 characters MUST be replaced with a single space so the tab-separated layout stays on one line per record. A tab (`\t`) within them is replaced with a single space as well, so every line keeps exactly four columns.
   - If `agent_name` is `NULL`, render it as `-`.
   - Records are printed in ascending `rowid` order (the order in which they were saved).
   - Output the total record count `Total: N records` at the end.
   - `--format` takes `tsv` (the default, this format) or `jsonl` (§3.6 "`--format jsonl` keys").
   - When there is no DB file, print `No DB found at <path>` to stderr (nothing to stdout) and exit with status 1.
   - Statically confirm during code review that `write_buffer`, `batch_insert`, asynchronous writes, and deferred COMMITs are absent.

3. **Real Person Test (Historical Data)**: After saving text about a real historical figure, run `--search` with that person's name and confirm that the relevant record appears **within the top 3 results** as the pass criterion. Additionally, verify that `--search` results are **printed to stdout** (visible in the terminal). If stdout is empty, this test fails.
   - Japanese example: "坂本龍馬" (Sakamoto Ryoma)
   - English example: "Abraham Lincoln"

4. **Fictional Setting Test (Creative Fictional Settings)**: After saving text containing a fictional setting (e.g., character names, world-building, proper nouns), retrieve it via `--search` and confirm that **all fields of the saved text are restored verbatim** as the pass criterion. Fictional setting text (non-code) is preserved verbatim per the Complete-Recording Contract; code blocks in Claude's response are still substituted with `[code omitted]` by documented design.
   - Japanese example: "ソラニア (fictional floating city)"
   - English example: Any fictional character, location, or proper noun

5. **FTS Punctuation Resilience Test**: Save text containing brackets and punctuation via `--buffer`, then run `--search` with a query that omits the brackets. The pass criterion is that the record appears **within the top 3 results**. This test verifies that punctuation stripping is applied both to the FTS5 trigram index on INSERT and to the query on MATCH.
   - English example: save `"Planet [Alpha-9] temperature settings"`, search with `"Alpha-9 temperature"`
   - Japanese example: save `架空の惑星「アルファ9」の気温設定`, search with `アルファ9の気温`
   - Additionally, run `--search` with a query containing symbols (e.g. `C:\Users\test #tag = @a * $b % AND OR NOT "q"`) and confirm that it **does not error** (no `memory search unavailable` on stdout) and returns results (§3 "Quoting each term is mandatory").

6. **--repair FTS Migration Test**: Delete the `fts_punct_cleaned` row of the `meta` table (`python -c "import os,sqlite3; c=sqlite3.connect(os.path.expanduser('~/.n3mc/.memory/n3memory.db')); c.execute('DELETE FROM meta WHERE key=?', ('fts_punct_cleaned',)); c.commit()"`), then run `n3mc --repair` and verify the following:
   - FTS cleaning is executed (if punctuated records exist, the count is reported)
   - The `meta` row `fts_punct_cleaned` is written again
   - Running `n3mc --repair` again skips FTS cleaning (full-table scan is avoided due to the key)

7. **Hook integration test**: Verify 7.1 within a Claude Code session. 7.2 and 7.3 are "checks after restart": the generating Claude does not run them (the user checks them in a new session after restarting; they are not part of the conditions for completion, and are not counted as "unchecked" or as failures in the report).
   1. **Global hook registration is in place** (mandatory gate — see §4 ① "Mandatory automated step"). Run:
      ```bash
      python -c "import json,os; s=json.load(open(os.path.expanduser('~/.claude/settings.json'), encoding='utf-8')); h=s.get('hooks',{}); assert any('n3memorycore.n3mc_hook' in c.get('command','').lower() or 'n3mc-hook' in c.get('command','').lower() for e in h.get('UserPromptSubmit',[]) for c in e.get('hooks',[])), 'UserPromptSubmit hook missing'; assert any('n3memorycore.n3mc_stop_hook' in c.get('command','').lower() or 'n3mc-stop-hook' in c.get('command','').lower() for e in h.get('Stop',[]) for c in e.get('hooks',[])), 'Stop hook missing'; assert 'Bash(python -m n3memorycore.n3memory --search *)' in s.get('permissions',{}).get('allow',[]), 'permission rules missing'; print('OK')"
      ```
      Pass criterion: prints `OK` (the check looks for this package's entry point or module, so another edition's `n3mc_hook.py` does not satisfy it, and for the §4 ② permission rules). If this assertion fails, **the implementation is not complete** — run `n3mc --init` (Method B) or re-run the idempotent installer (Method A) in §4 ① before continuing. Without this gate, the next two sub-tests will appear to pass when run from inside the project directory (where local hooks may exist or developers run hooks manually) yet fail silently for any session the user opens elsewhere — exactly the cross-session RAG failure this gate exists to prevent.
   2. **UserPromptSubmit**: From a Claude Code session running **outside the n3mc-free project directory** (e.g. `~`), send a user message and confirm that `# Recalled Memory Context` is included in that turn's context (the hook's stdout). Confirm that both the preceding Claude response (read from the transcript when Stop did not save it, §4.5) and the user message are saved to the DB (check `n3mc --list` for records with `[claude]` and `[user]` prefixes). The "outside the project directory" stipulation is essential — running the test from inside the project would mask a missing global registration.
   3. **Stop**: After session termination of that same outside-the-project session, confirm that Claude's final response is saved to the DB. Confirm that the first line of the project's `.claude/rules/n3mc-behavior.md` is `<!-- n3mc-behavior v3 -->`. Confirm that the project's `.claude/CLAUDE.md` contains **no** `@import` line for `memory_context.md`.

8. **stdout output test (no memory_context.md)**: Run `--search` and confirm that results are **printed to stdout** and that `~/.n3mc/.memory/memory_context.md` is **not created**.

9. **Complete-Recording Test**: Verify that the filters described below do not exist and that every non-empty input is recorded:
    - Pass a Stop-hook JSON whose `last_assistant_message` is a 2-character string to `--save-claude-turn` and confirm the **`[claude]` record IS saved**. (There is no `len(text) >= 3` filter. `--hook-submit` saves its prompt as `[user]`, so a `[claude]` record is checked through the Stop path.)
    - Pass a 5-character string with `[user]` prefix via `--hook-submit` and confirm the **record IS saved**. (There is no `len(text) >= 10` filter.)
    - Pass a routine response (e.g., `ok`, `yes`, `thanks`) as `[user]` and confirm the **record IS saved**. (There is no `_SKIP_PATTERNS` filter.)
    - Send a save refusal and a prompt with a synthetic credential through the `n3mc-hook` entry point and confirm that **no audit line, no search and no record** results, that the reply of that turn is not saved, and that the next prompt does not complete it.
    - Verify that an `audit.log` entry is written for every hook invocation (except the excluded turns above), independent of whether the buffer write succeeds (the hook modules write this record, so check it through the `n3mc-hook` / `n3mc-stop-hook` entry points; calling `--hook-submit` directly does not write it).
    - Save a long, uniformly formatted reply (e.g. a settings text with 12 items, about 2,000 characters, split into 400-character chunks) as one exchange and confirm that **all chunks remain in the DB**. Then save an almost identical settings text (only some values changed) as a separate exchange and confirm that **none of the first exchange's chunks are lost and all chunks of the second remain** (there is no similarity-based deduplication).

10. **Fully Automatic Saving Test**: Verify that hooks save all conversations automatically without Claude's manual intervention.
    1. Record the current DB record count via `--list`.
    2. Conduct **3 or more turns** of conversation within a Claude Code session (user messages + Claude responses). Claude must **not call `--buffer` manually** at any point during this test.
    3. Re-check the DB record count via `--list` and confirm that both user messages (`[user]` prefix) and Claude responses (`[claude]` prefix) have been auto-saved.
    4. **Pass criteria**: **Every** conversation turn has its user message and its Claude response saved — nothing is dropped for being short or matching a routine pattern (per the Complete-Recording Contract). No evidence of Claude manually calling `--buffer`.

---

## Tests and completion criteria

- After changing code, run the tests that cover the changed parts. When verification of the whole of §7 is requested, run everything up to the regression tests in temporary data folders and the real-model tests (`TestEmbedding`, `test_api.py`).
- When a test fails, investigate the cause, fix it within the scope of the request, and run it again. Wait for a running test until it gives its result.
- The work is complete when every required test passes. Skipped tests, expected failures and tests not run are not counted as passed.
- The final report states the commands actually run, the numbers passed, failed and not run, and where the logs are. When something cannot be run because of the environment, it lists the unfinished items and the concrete reason.

## 7. Automated Tests (pytest)

> **Purpose**: Supplement the manual Evidence Report with repeatable, automated regression tests. Run with `python -m pytest tests/ -v` from the project root.
>
> **Prerequisites**: `pip install pytest httpx`
>
> **Embedding model**: Tests that require the embedding model (`test_processor.py::TestEmbedding`, `test_api.py`) use a session-scoped fixture to load the model once (~5s). Every test in `test_api.py` needs the model, because its `client` fixture loads it before the first test; `-k "not TestEmbedding"` does not skip that. All other tests run without the model (also with an empty model cache and `HF_HUB_OFFLINE=1`). Layer 1 tests use deterministic dummy vectors to avoid model dependency.

### Directory Structure

Tests live at the repository root (NOT inside the package). Imports resolve via the installed `n3memorycore` package, not via `sys.path` hacks.

```
n3mc-free/
└── tests/
    ├── conftest.py          # Shared fixtures: isolated DB, config, dummy vectors
    ├── test_safe_path.py    # Safe import path: files in the current folder do not run inside N3MC (no model needed)
    ├── test_database.py     # Layer 1: DB unit tests (CRUD, schema, transactions)
    ├── test_dedup_concurrent.py # Layer 1: two saves of the same text for the same turn at once (no model needed)
    ├── test_processor.py    # Layer 2: Ranking math, purify `[code omitted]` substitution, Refresh
    ├── test_api.py          # Layer 3: FastAPI endpoint tests (TestClient)
    ├── test_hooks.py        # Layer 4: Hook integration (complete-preservation chunking, image strip, audit log)
    ├── test_hooks_encoding.py # Regression tests for surrogate stripping and UTF-8
    ├── test_regressions.py  # Layer 5: Regression tests (no model needed)
    ├── test_search_port.py # Layer 5: Japanese FTS grams, bigram index, skipped system inputs, reply re-rank
    ├── test_pair_dedupe.py  # Layer 5: no chunk twice, values of a collapsed row (no model needed)
    ├── test_short_answer.py # Layer 5: answered exchanges of the same question (no model needed)
    ├── test_chunk_and_hook_paths.py      # Layer 5: chunk length bound, Windows hook paths (no model needed)
    └── test_index_meta.py             # Layer 5: meta table, model mismatch notice, --reembed (no model needed)
```

**Protect real data (mandatory)**: Put an autouse fixture in `conftest.py` that points `HOME_DIR`, `MEMORY_DIR`, `DB_PATH`, `PID_FILE`, `AUDIT_LOG`, `NOTICES_FILE`, `CONFIG_FILE`, `TURN_ID_FILE`, `SERVER_LOG` and the server-start marker of the `n3memory` module — **and the `AUDIT_LOG` of the hook modules** (`n3mc_hook`, `n3mc_stop_hook`) — to a temporary folder, point the user's `~/.claude/settings.json` used by `--init` to a temporary file (e.g. by setting `HOME` / `USERPROFILE` for the test), and replaces `_request_shutdown` and the HTTP senders (`_post`, `_get`) with fakes that never reach a real server. Tests must never write to `notices.json` or `audit.log` in the real `~/.n3mc`, nor send `/shutdown` to the real server (18520).
 **Replacing HOME also moves the Hugging Face cache, so `TestEmbedding` and the like would download the embedding model (about 1.1 GB) again into a temporary folder for every test.** Pin `HF_HOME` in the fixture to the real cache from before the replacement (the value of `HF_HOME` if it is set, otherwise `~/.cache/huggingface`).

Standard fixture import style:

```python
# tests/conftest.py
from n3memorycore.core.database import get_connection, init_db
from n3memorycore.core.processor import get_model
```

Tests should NOT use `sys.path.insert(...)`. Run from the repo root after `pip install -e ".[test]"`:

```bash
python -m pytest tests/ -v
```

### Layer 1: `test_database.py` (27 tests)

| Test Class | Tests | Coverage |
|---|---|---|
| `TestSchema` | `tables_created`, `migrate_idempotent`, `add_missing_columns`, `fts_tokenizer_is_trigram`, `migrate_tokenizer_to_trigram` | Schema creation & migration (incl. `session_id` / `turn_id`) |
| `TestInsertAndRetrieve` | `insert_count`, `three_table_consistency`, `insert_without_embedding`, `rowid_returned` | CRUD & 3-table consistency |
| `TestDelete` | `delete_three_tables`, `delete_nonexistent` | Transactional delete |
| `TestDedup` | `exact_duplicate_detected`, `no_false_positive` | Exact dedup |
| `TestUnindexed` | `vec_missing_detected`, `all_indexed` | Repair detection |
| `TestFTS` | `punctuation_removal`, `short_query_skipped`, `basic_search`, `punctuation_tolerance`, `max_terms_limit` | FTS5 tokenization |
| `TestVectorSearch` | `vector_search_results`, `empty_db_vector_search` | KNN search |
| `TestRetentionAndRange` | `old_records_retained`, `no_gc_decrements_count`, `since_filter_excludes_old`, `until_filter_excludes_new` | Free never deletes old records; time-range filter |
| `TestSerialization` | `roundtrip` | Binary encoding |

**`test_dedup_concurrent.py` (3 tests; no model needed)**: `TestDedupConcurrent` — `concurrent_same_turn_saved_once` (two threads with a barrier call the `/buffer` handler with the same text and `turn_id`: one row, one `ok` and one `exact_duplicate`), `same_text_other_turn_still_saved` (the same text with another `turn_id` is saved twice), `insert_memory_once_returns_none_for_a_duplicate` (the second insert of the same text and `turn_id` returns `None`, leaves no open transaction, and the DB has one row).

### Layer 2: `test_processor.py` (26 tests)

| Test Class | Tests | Coverage |
|---|---|---|
| `TestCosineSim` | `identical_vectors`, `orthogonal_vectors`, `negative_clamped`, `midpoint` | L2→cosine conversion |
| `TestTimeDecay` | `current_time_is_one`, `half_life`, `floor_value`, `bad_timestamp_returns_one` | Half-life decay |
| `TestKeywordRelevance` | `below_threshold_is_zero`, `full_relevance`, `partial_relevance`, `zero_max` | BM25 normalization |
| `TestPurification` | `code_block_replaced`, `inline_code_preserved`, `multiple_blocks_replaced`, `no_code_block_unchanged`, `backticks_in_prose_are_not_a_fence`, `backticks_inside_code_do_not_close`, `many_unclosed_fences_stay_fast`, `longer_unclosed_fence_after_shorter_one_still_closes` | Fenced code blocks → `[code omitted]`; inline code preserved. Pairing of fences (§5.4 "Fence definition"): `"To start a block type ``` then the language\nSome explanation that matters.\n```python\nprint(1)\n```\nAfter."` becomes `"To start a block type ``` then the language\nSome explanation that matters.\n[code omitted]\nAfter."` (the explanation is kept, the code is not). `"First:\n```python\nprint(\"```\")\n```\nText between the blocks.\n```python\ny = 2\n```\nEnd."` becomes `"First:\n[code omitted]\nText between the blocks.\n[code omitted]\nEnd."` (the prose between the blocks is kept). A `` ``` `` line inside a block opened with 4 backticks does not close it. A text of 50,000 opening lines that never close finishes within 2 seconds and is unchanged. `"````x
prose
```y
code
```
end"` becomes `"````x
prose
[code omitted]
end"` (a shorter opening line after a longer unclosed one still closes) |
| `TestEmbedding` | `passage_embedding_shape`, `query_embedding_shape`, `same_text_similar` | Embedding model |
| `TestRefresh` | `exact_duplicate_not_inserted`, `near_identical_not_duplicate` | Duplicate handling (exact match only) |
| `TestBiasScoring` | `session_match`, `session_mismatch_lower`, `full_score_formula` | Ranking formula (`b_session` only; Free has no `b_local`) |

- `floor_value`: a record 3,650 days old (`half_life_days` 90) still has a `time_decay` above 0 (and below `1e-10`): there is no lower bound, and age never makes the weight 0.
- `zero_max`: the divisor is `max(1.0, max)`, so a maximum below 1 does not raise a score (`-0.5` with maximum `0.5` gives `0.5`); in the rule for DBs with 2 or fewer records, a maximum of 0 gives `0.0` (no division by zero).

### Layer 3: `test_api.py` (22 tests)

| Test Class | Tests | Coverage |
|---|---|---|
| `TestHealth` | `health_ok` | Server status |
| `TestBuffer` | `save_content`, `empty_content_skipped`, `agent_name_saved`, `exact_dedup`, `code_block_purified` | Save endpoint |
| `TestSearch` | `empty_db_search`, `save_then_search`, `empty_query`, `score_returned` | Search endpoint |
| `TestRepair` | `repair_runs`, `count_excludes_unrepaired_records` | Repair endpoint (a second run returns `count` 0); `count` is 0 when no embedding could be computed. The locking checks are in `TestRepairLocking` (Layer 5) |
| `TestList` | `list_returns_records`, `list_after_save` | List endpoint |
| `TestDelete` | `delete_returns_403`, `delete_nonexistent_also_403`, `delete_detail_is_pro` | Pro-only endpoint → 403 |
| `TestGC` | `gc_returns_403`, `gc_detail_is_pro` | Pro-only endpoint → 403 |
| `TestImport` | `import_returns_403`, `import_with_data_returns_403`, `import_detail_is_pro` | Pro-only endpoint → 403 |

### Layer 4: `test_hooks.py` (23 tests) and `test_hooks_encoding.py` (12 tests)

| Test Class | Tests | Coverage |
|---|---|---|
| `TestChunkText` | `short_text_single_record`, `long_text_multiple_chunks`, `prefixes_numbered`, `single_chunk_no_number`, `paragraph_split`, `hard_window_fallback` | Complete-preservation chunking |
| `TestStripImages` | `plain_text_unchanged`, `base64_image_stripped`, `image_only_payload_returns_empty` | Image payload stripping |
| `TestExtractText` | `plain_string`, `multimodal_json_list`, `image_only_empty`, `empty_input`, `json_text_is_kept_as_typed` | Multimodal text extraction; typed text that is valid JSON is not read as a multimodal array |
| `TestCompleteRecording` | `short_claude_response_saved`, `short_user_message_saved`, `skip_pattern_abolished`, `code_block_replaced_in_purify`, `inline_code_preserved_in_purify` | Complete-Recording Contract (filters removed) |
| `TestStopIdempotency` | `no_import_added`, `rules_file_created`, `home_folder_untouched`, `project_dir_from_environment` | --stop idempotency. With the current folder = the home folder, `--stop` creates nothing in `.claude/rules/` and leaves `.claude/CLAUDE.md` as it is (a file already there is kept byte for byte). **Project folder**: with `CLAUDE_PROJECT_DIR` naming another temporary folder, `--stop` creates the rules file there and nothing in `<cwd>`; without the variable it creates it in `<cwd>`; with the variable naming the home folder it creates nothing |
| `TestSanitizerUnit` | `strips_lone_high_surrogate`, `strips_lone_low_surrogate`, `clean_japanese_unchanged`, `complete_emoji_pair_preserved`, `recursive_dict`, `recursive_list`, `none_passthrough` | Surrogate stripping (`test_hooks_encoding.py`) |
| `TestSanitizedAcceptedBySQLite` | `sanitized_text_inserts_without_unicode_error` | 〃 |
| `TestPurifyAppliesSanitization` | `purify_strips_surrogates_alongside_code_blocks`, `purify_handles_empty` | 〃 |
| `TestAuditLogLoneSurrogate` | `hook_keeps_one_line`, `stop_hook_keeps_one_line` | With a lone surrogate in the prompt (the JSON escape `"\ud83d"`), `main()` of `n3mc_hook` and of `n3mc_stop_hook` still keeps one line in `audit.log`; the line parses as JSON and the prompt in `payload` is as given; no write failure on stderr (§5.4 "audit.log `raw`") |

> The counts above cover Layers 1–4; the other tests are in Layer 5 only, so these tables stay valid; if a regenerated suite differs, the class and test names here are what to match, not the counts.

### Layer 5: `test_regressions.py`

Embeddings are replaced with deterministic fake vectors built from `zlib.crc32` (`fake_embed`), so the suite runs in seconds without the model.

| Test Class | Tests |
|---|---|
| `TestFtsQuoting` | Queries containing `\ / # = @ * $ %`, `AND/OR/NOT`, `"`, or control characters do not raise; terms containing symbols are hit; `hybrid_search` continues when `search_fts` raises; terms are joined with `OR` (a sentence-like query hits a record that contains only some of its words); terms under 3 characters (`AI`, `東京`) are dropped and a query of only such terms skips FTS; punctuation in the query splits terms (`「アルファ9」の気温は？` hits `架空の惑星「アルファ9」の気温設定`); at most 40 terms; CJK words of 4+ characters become 3-character grams |
| `TestFtsIndexWords` | Words written by N3MC are not indexed. After `insert_memory` of `[user] 今日の天気は晴れでした`, `[claude] 晴れの日は散歩がおすすめです`, `[user] ログの調べ方を教えて`, `[claude] 次のコマンドを実行します\n[code omitted]`, `[user] 設定ファイルの場所は?`, `[claude] 設定は ~/.n3mc/config.json にあります`, `[user] ブラウザの拡張を作りたい` and `[claude] 白樺の記憶の設定です`, `search_fts` returns 0 rows for `code`, `omitted` and `user`, and for `Claude Code の設定` returns only the one row `白樺の記憶の設定です` (not the `散歩` answer and not the code-block row). The stored `content` keeps `[code omitted]` and the prefix. `[Alpha-9]` typed by the user and a `[claude]` in the middle of a sentence stay indexed and are hit by search |
| `TestVectorFilter` | A search with `since` returns in-range records even if they are outside the global KNN top; falls back to exact computation when `rowid IN` is unavailable |
| `TestNoSimilarityDedup` | Similar chunks (cos ≥ 0.95) are all saved; exact matches within the same `turn_id` are skipped; exact matches in a different `turn_id` are saved; without `turn_id`, exact matches are skipped globally |
| `TestSearchShaping` | Candidates below `vector_min_cos` are discarded; relative cutoff; `_version_group` rows survive the cutoff; the newer version comes first; identical content is collapsed; `pair_top_n`, `pair_max_chars`, and `pairs_omitted`; a 30-day-old record from another session with high similarity survives the relative cutoff while a current-session record with lower similarity is present; a keyword-only hit from another session survives `min_score`; the order is still by the final score (current session first); a 400-day-old record with high similarity is returned even when it is the only candidate (`min_score` and the relative cutoff ignore `time_decay`); when a new and a 400-day-old record with the same similarity are both present, both are returned and the new one comes first |
| `test_short_answer.py` | Answered exchanges of the same question (§5 "Search Result Filtering and Ordering" step 5): reply tiers ("45" → 1; "120名です。ほかに確認しますか？" → 2; "どの件ですか？", "本館ですか？\n別館ですか？", "1.5倍ですか？" and no reply → 3); after "45", a later counter-question to the same question leaves the exchange with "45" as the representative, and the counter-question's exchange is neither a normal row nor a Q-A exchange; a newer answer ("46") wins; a question whose exchanges are all counter-questions or have no reply gives no normal row; a search for the question history still finds the question; identical rows that are not questions still collapse to the newest record; a reply split into chunks is judged by the end of the joined text; the replies are read inside the search's period |
| `TestRender` | `saved=` is local time; the versions sentence; the omission line contains `--show-turn`; notices appear at the top; weak rows appear under `## Possibly related (weak matches — may be unrelated)` after Top matches and before the Q-A exchanges, numbered on from Top matches; with no top matches, `_No relevant memories found._` is followed by the weak-matches heading (rows from `[1]`); no weak heading when there are no weak rows |
| `TestNoContextFile` | `--search` does not create `memory_context.md`; `--stop` removes the `@import` of this installation's `CONTEXT_FILE` from CLAUDE.md (with backup, keeping CRLF, paths containing spaces, forward or back slashes); does not touch the file when no line matches; deletes the old file and creates the marker; keeps a relative `@../.memory/memory_context.md`, an `@` line pointing at another folder's `memory_context.md`, and `@docs/notes_about_memory_context.md`; removes an `@import` on the first line of a CLAUDE.md with a BOM and writes it back with the BOM; a cp932 CLAUDE.md stays byte-for-byte unchanged and `--stop` raises no exception |
| `TestBehaviorMd` | Leaves the file alone when the marker matches; `_KNOWN_BEHAVIOR_MD_HASHES` contains the five hashes `ade0a59b94f59f9a`, `34ed39efe5a3833d`, `5af3c015c06c62c1`, `297e6ef476f90e92` and `d13c0ba4d59d9009` (this specification gives only the hashes, not the old bodies, so the test checks that they are in the constant); backs up and replaces a file whose hash is in that constant (the test uses a stand-in old template and adds its hash to the constant; the new file starts with `<!-- n3mc-behavior v5 -->` and contains the Weak Matches and What Is Not Saved sections, the command form of `cli_form()` where the template has `{cli}`, and the sentence on commands that start with `python -m` or `python3 -m`, and not `character-for-character` or `skip-pattern`; the template itself has `` `{cli} --search "<keywords>"` `` and not `n3memorycore.n3memory`); with `sys.executable` set to `C:/Py 3/python.exe` the written file has `` `"C:/Py 3/python.exe" -m n3memorycore.n3memory --search "<keywords>"` `` and, taken out, equals the template; a second `--stop` leaves it; with another `sys.executable` it is backed up and rewritten with the new path; a file that only starts like an earlier template is reported as edited; a file with the current marker and a line of the user's is kept; `PERMISSION_RULES` has the seven `python3 -m` rules right after the seven `python -m` rules, and `permission_rules()` is `PERMISSION_RULES` followed by the seven full-path rules; does not replace a hand-edited file and emits a notice; the notice key contains a hash of the path and the message contains the path; two hand-edited files give two notices; the notice is cleared when the file's first line becomes the current marker |
| `TestServerDecision` | Healthy / different `code_version` / another folder / no `root` and unverifiable; uses `/shutdown` first; 403 when `root` differs; does not wait on a dead PID file; when the PID-file server listens on another port whose `/health` reports this folder, `/shutdown` goes to that port and a new server starts without the 60-second wait; a port reporting another `root` gets no `/shutdown`; the `Host` check uses the port the server listens on, not the current `config.json` |
| `TestNotices` | When `last_shown` in `notices.json` is a string or a damaged value, `_take_notices` raises no exception, shows the notice and sets `last_shown` to now |
| `TestServerStart` | A child that exits during the wait stops the wait at once and emits `server_start_failed` naming `server.log`; within 5 minutes of a failure no new start is attempted; a later successful start clears the notice and the marker; a PID-file process still starting after 60 s is neither replaced nor duplicated; `Popen` gets the detach flags for the platform and stderr goes to `server.log` (process creation replaced by a fake); two `ensure_server` calls started together with no PID file and no server call `Popen` once; when the reserving call's `Popen` raises, the reservation is removed and a later call can start the server; the call that lost never rewrites the PID file; an empty PID file younger than 60 s counts as starting; the `cwd` passed to `Popen` is the data folder (`HOME_DIR`) (for a source checkout run in place, that folder); with a server that accepts the connection but never answers `/health` (each check runs into its timeout), `_wait_for_starting` and `_start_server` both stop after 60 s of clock time and no `/health` call gets more than the time left |
| `TestServerApi` | A request with `Host: evil.example` gets 403 on every endpoint, `127.0.0.1:<port>` and `localhost:<port>` pass; `/buffer`, `/search`, `/repair`, `/list` are plain `def` functions; `/repair` with `{"max_records": 200}` processes at most 200 records and `--hook-submit` sends that limit; with `HTTP_PROXY` pointing to another local server, `_get` still reaches the N3MC server and nothing reaches the proxy; a request with `Origin: http://evil.example`, and one with `Origin: null`, gets 403 on every endpoint even with `Host: 127.0.0.1:<port>`; the same request without `Origin` passes; the requests `_post` and `_get` send carry no `Origin` header |
| `TestForeignServer` | With another folder's server on the port: saves go directly to our own DB, no search, `--repair` does nothing |
| `TestConfig` | Does not overwrite an unreadable `config.json`; reads a `config.json` in UTF-8 with a BOM and in UTF-16; ignores only the mistyped key; notices clear once fixed; whitespace or key order alone in `config.json` does not change `code_version`; `2000.0` for `search_query_max_chars`, `0` for `half_life_days`, `70000` / `-1` for `server_port`, `1.5` for `min_score` are ignored with `config_type` (so are `-1` and `1.5` for `min_results`, while `0` is accepted; `1366` for `search_result_limit` is ignored with `config_type`, while `1365` is accepted and a vector search with `k = 4095` works); a missing file is created with exclusive creation and a concurrent creator's file is read, not overwritten (one `owner_id`); updates go through a temporary file and `os.replace`; two processes started together on an existing `config.json` without IDs (empty DB) both end with the `owner_id` / `local_id` on disk and the user's own keys are kept; the server's `code_version` equals the client's when nothing changed (also after a fill-in write), and a change of `config.json` right after the server read it makes the server `stale` and, after the restart, `ok` with the new settings; changing only the contents of `paths.py` changes `code_version` |
| `TestHookSubmit` | Input starting with `<task-notification>` is neither saved nor searched and does not change `turn_id`; Stop does not clear `turn_id`; the previous Claude response is read from a sample `transcript_path` JSONL (the last text block only; `tool_result`-only user lines, `isMeta` lines, the `[Request interrupted by user]` marker, slash-command lines, `thinking`, `tool_use` and `isSidechain` lines skipped; the current prompt skipped (the trailing line only: an interrupted prompt sent again does not bring back the reply before it); an interrupted reply is found) and saved under the previous `turn_id`; when Stop already saved it nothing is duplicated; a missing or broken transcript is logged as `transcript_unreadable` and the hook still searches and saves the prompt; an image-only prompt writes a new `turn_id`; an input with user text after `<system-reminder>…</system-reminder>` blocks saves and searches the text with the blocks removed and writes a new `turn_id` (an input of blocks only, one whose rest starts with `<task-notification>` or another system prefix, and one without a closing tag are still skipped); in the transcript such a `user` line counts as a real prompt, so no reply before it is returned. An exception in search (`/search` replaced by a fake that raises) still prints `memory search unavailable`, saves the message and writes a new `turn_id`. `--save-claude-turn` saves under the `turn_id` it read first even when the `turn_id` file is rewritten during `ensure_server` (rewritten inside a replaced `ensure_server`) |
| `TestPurifyBeforeChunk` | A user message over 500 characters with two code blocks and prose between them keeps the prose and stores neither code block; a code block longer than 400 characters is replaced, not stored |
| `TestChunkSentences` | Japanese text without blank lines is split after `。` / `！` / `？`, not mid-sentence |
| `TestTimeBounds` | A date-only `--since` is local midnight converted to UTC (checked in the machine's local time zone; where the process time zone can be changed (`TZ` with `time.tzset`, not on Windows), also in a fixed non-UTC time zone); an offset value is honoured; `T` and space separators give the same bound; `yesterday` exits with status 2 and an error line; `since > until` is an error; when `astimezone()` raises `OSError` (replaced), `--since 1969-01-01` and `--until 9999-12-31` raise no exception and are read as UTC |
| `TestDbCorrupt` | Two corruptions give two backups (`n3memory.db.corrupt-<time>.bak`) with their `-wal` / `-shm` moved alongside, not deleted; the `db_corrupt` notice appears; `quick_check` runs once per process; a file of garbage and a DB with a damaged first page are set aside on the next direct save and on the startup check, with the `db_corrupt` notice; `OperationalError` and the sqlite-vec failure are not treated as corruption; an existing `n3memory.db-wal.n3mc-hold` / `-shm.n3mc-hold` (a hard link to the live file) is left unchanged and no byte of the live sidecar is rewritten when the DB is opened again; when a hard link cannot be made, the hold is copied through an ordinary `open()` (not `shutil.copy2`) under a temporary name in the same folder and renamed to the hold name with `os.replace`; when `os.link` raises `FileExistsError` because another opening made the link at the same moment, the hold stays the same file as the live sidecar, no copy is made, and the sidecar's bytes are unchanged; when moving the `-wal` or the `-shm` next to the backup fails, the held sidecar is kept, no new DB file is created (a direct save fails), `db_quarantine_incomplete` names the backup and the target path, and once the cause is gone the next opening moves it next to the same backup, removes the held links and that notice, and emits `db_corrupt` |
| `TestInit` (temporary `settings.json` only) | A Pro-style hook `python ".../N3MemoryCore/n3mc_hook.py"` outside this package is kept and reported; our entry-point (`.exe` or not) and `-m` entries are replaced, not duplicated; re-running writes nothing; a backup is made before a change; an invalid `settings.json` is left unchanged with exit status 1; the §4 ② rules, followed by the same seven rules in the full-path form of `cli_form()` (`permission_rules()`), are added to `permissions.allow` without removing existing rules; with `PATH` emptied, an entry point in the patched scripts folder is still found and written as a bare path; the `-m` fallback starts without a quote when the Python path has no space, and is quoted when it has one; `shell_path` leaves a plain path bare and double-quotes a path with `'` or `&`, escaping `$` and `` ` ``; both entries `--init` writes carry `"timeout": 120`, a re-run does not add entries, and an entry of ours without `timeout` is replaced by one with it; an item whose `command` is `null` is kept without an exception; a cp932 `settings.json` is left unchanged with exit status 1 |
| `TestSaveFailedNotice` | After one direct save fails (`save_failed` is set), a later save through the server (`/buffer` replaced by a fake that answers `ok`) removes the notice, and so does one that answers `skipped` |
| `TestAuditLogIsPrivate` | the two hooks and `_audit` write through `append_audit_line`; (POSIX) even with umask `002` a new `audit.log` is `0600` and `~/.n3mc` and `~/.n3mc/.memory` are `0700`; folders at `0775` and `audit.log` / `audit.log.1` at `0664` from an earlier version are `0600` / `0700` after a write; a failing `chmod` does not fail the write |
| `TestHousekeeping` | `--stop` deletes `turn_id_*.txt` older than 30 days and keeps newer ones; `audit.log` over 50 MB is rotated to `audit.log.1` (size threshold patched for the test) |
| `TestModelRetry` | After a failed model load, `get_model()` does not try again for 60 seconds (load function replaced by a fake); `$N3MC_EMBED_MODEL` has no effect |
| `TestPackaging` | `psutil` is listed in `pyproject.toml` `dependencies` |
| `TestRepairLocking` | `BUSY_TIMEOUT_SECONDS` is 10; while `/repair` embeds a batch (stand-in model 0.2 s per record), another connection gets `BEGIN IMMEDIATE` within 0.5 s; two repairs started together on the same unindexed rows both end without an error and leave one vector per row; `_start_server` does not use a server whose `/health` reports another folder (`port_conflict`, returns False) |
| `TestWeakMatches` | With one result passing the floors and `min_results: 3`, two weak rows are added, ordered by `filter_score`, marked `"weak": true` in `/search` and placed after the normal row; a candidate below `vector_min_cos` is added with its actual cos (its `filter_score` uses that cos); `min_results: 0` adds nothing; nothing is added when enough results pass; `search_result_limit` smaller than `min_results` caps the total; a weak candidate identical to a result row, or from a `turn_id` that already has 2 rows, is skipped; a candidate with `filter_score` below `1e-6` (an orthogonal vector) is never added; weak rows are not used for `pairs`; an empty query returns no weak rows; a weak candidate holding a term that two distinct leading Top-match exchanges share and the question lacks comes before a candidate with a higher `filter_score` (two rows of one exchange give no bonus; with `weak_related_bonus: 0` the order is by `filter_score`); `weak_related_bonus` defaults to `0.025` |
| `TestContextLimit` | `context_size` counts UTF-16 code units and newlines. Without `max_chars` nothing is shortened. A block of 20 results longer than 10,000 characters fits in `context_max_chars`: the lowest Top matches go first and the omission line is printed. Top matches never go below 3 rows, and Q-A exchanges go from the last one. A long query line is shortened, and if the block still does not fit it ends with the cut line. The hook shortens with `context_max_chars`; a manual `--search` does not. `context_max_chars` values 1999, 10001, a fraction and a string are ignored with `config_type`; 10000 is accepted |

### Layer 5: `test_search_port.py` (no model needed)

| Test Class | Tests |
|---|---|
| `TestJapaneseFts` | A Japanese sentence without spaces hits a record containing its words; hiragana-only grams are dropped; symbol-only and 2-character queries do not raise |
| `TestBigramIndex` | `bigram_text('N3MCの設定')` is `N3MC の設 設定`; `記憶` and `PR` hit through the bigram index (and through `hybrid_search`); a failing bigram search keeps the trigram results; `delete_memory` leaves no bigram row; `--repair` fills the bigram rows of an old DB once (two runs, one row per record) |
| `TestSystemInputs` | `<agent-message from=...>` and `<system-reminder>` prompts are neither saved nor searched and keep `turn_id`, while a user question starting with `<agent-message` or `<div>` is not skipped |
| `TestReplyRerank` | The reply re-rank is off by default, moves the exchange with the closer reply up when on, and returns its input on a DB error |
| `TestRolePrefixNotIndexed` | Rows `[claude] …` and `[user] …` do not match the questions `claude` / `user` in either FTS table, and a row containing `[code omitted]` does not match the question `code`; a `[claude]` in the middle of the text does match |

### Layer 5: `test_pair_dedupe.py` (no model needed)

| Test | What it checks |
|---|---|
| No chunk twice | With `dedupe_pairs=True` a chunk of a record shown under Top matches becomes `_(shown above as [1])_` in the exchange and other chunks keep their text; with `False` the text appears twice |
| Collapsing identical content | The kept row's `id`, `turn_id`, `session_id`, `agent_name`, `rowid` are the newest record's; `score`, `filter_score`, `cos_sim`, `keyword_relevance` are those of the upper position |

### Layer 5: `test_index_meta.py` (no model needed)

| Test Class | Tests |
|---|---|
| `TestMetaTable` | `init_db` creates `meta`; `/repair` writes `fts_punct_cleaned` / `fts_bigram` / `embed_model` / `embed_dim`; a restored older database (no `meta` keys) next to v1.7.0 marker files gets its bigram index filled; `embed_model` comes from `vec_model.txt` only when vectors exist; a mismatch emits `embed_model_mismatch` and a match clears it |
| `TestReembed` | With `memories_vec` recreated as `float[384]` and the three `meta` rows deleted, `--reembed` with a 384-dimensional stand-in model succeeds, the vector count equals the record count and `embed_dim` is 384; a model whose dimension really differs changes nothing and exits 1; `--reembed` replaces every vector with the configured model's, writes `embed_model` and clears the notice; it resumes from `reembed_cursor` |
| `TestRecallThreadSession` | Turns of sessions A and B saved alternately (`a1, b1, a2, b2, a3`): `--recall-thread a2 --before 1 --after 1` returns only `a1, a2, a3` in `rowid` order; an origin without `session_id` returns only itself; `--before 0 --after 0` returns the origin only; with the SQLite variable limit lowered to 8, a 12-turn session is returned whole; the TSV and JSONL columns are unchanged |
| `TestExclusion` | Synthetic data only: Japanese and English save refusals (curly apostrophe, Unicode line separators) and credentials (quoted JSON keys, backtick values, nested event values, a secret only in the reply, environment-variable forms such as `AWS_SECRET_ACCESS_KEY=…` and `DB_PASSWORD=…`) drop the prompt, the reply of the same turn and the completion of the previous reply (also from `transcript_path`) before the audit, the search and the DB; the notice carries no body; environment-variable references, `xxxxxx`, `API key: …読みます`, a request to implement saving, short texts such as `ok` and the "not a secret" examples of §4.5 are saved; `Why does the hook never save the reply when the server is down?` is saved; through the entry points with the helper run in the same process, a refusal sent as a string, an array of text parts, a JSON-string array or after a `<system-reminder>` block leaves no audit text, search or DB record for the prompt or its reply; the completion of a refused turn's reply is in neither `raw` nor `payload` of the next audit line, while the next prompt is searched and saved (the reply attached as a string and as an array of text parts; the whole `audit.log`, the DB and the injected context hold none of its text; a normal reply attached in another session at the same time is still logged and saved); when only the `turn_id` file of the refused turn could not be written (the empty turn_id's `skip_` file exists), its reply attached to the next prompt or read from `transcript_path` is in neither the audit line, the DB nor the context, and the next reply is saved with the next prompt's `turn_id`; a credential elsewhere in the event (`metadata`) drops the turn (no search, no DB record, no audit text), and a credential only in `last_assistant_message` drops only that reply; when the `skip_` file or the `turn_id` file cannot be written (each injected alone), the reply is in neither the Stop audit line, the DB nor the next completion, and an `exclusion_write_failed` line without text is written; when neither can be written, the notice says the exclusion could not be recorded |
| `TestIterationMarkCjk` | A DB marked rules `"2"` is rebuilt by `/repair` so that the bigram index finds `佐々木` and `時々`; a second run changes nothing and the content and ids are unchanged |
| `TestBigramRepair` | A record missing only from `memories_fts_bi` is repaired; the old-row bigram fill obeys `max_records` and finishes after several calls |
| `TestModelSnapshot` | With the name load failing and a complete local snapshot, `_load_model` loads the snapshot path; without a snapshot the original error is raised |
| `TestHitTurnId` | Strong and weak headings show `turn=<turn_id>`; a record without a `turn_id` shows none |
| `TestFtsTextRules` | On a DB without `fts_text_rules`, `/repair` rebuilds old FTS rows that hold prefixed text with the text of `fts_index_text` and writes `fts_text_rules` (a second run changes nothing); calls with `max_records` continue from `fts_text_cursor` |

### Layer 5: `test_chunk_and_hook_paths.py` (no model needed)

| Test Class | Tests |
|---|---|
| `TestChunkLimit` | No chunk is longer than `max_chars` (paragraph and sentence paths, `max_chars` 400 and small values, Japanese text); `chunk_text('x' * 10 + '\n\n' + 'y' * 400)` keeps all 410 letters and returns chunks of at most 400; in English text every chunk after the first starts at a word; in Japanese text without spaces the overlap stays 40 characters |
| `TestWindowsHookPaths` | `is_own_hook` recognizes `C:\Tools\n3mc-hook.exe` and `C:\Tools\n3mc-stop-hook.exe` written with backslashes and no quotes, and `--init` then replaces such an entry instead of adding a second one |

### Connected mode: `test_connected_mode.py` (no model needed)

The target is a stub HTTP server (or a `TestClient` app) whose `/health` returns a temporary folder as `root`. No real N3MC server and no real data folder are used.

| Test Class | Tests | Coverage |
|---|---|---|
| `TestConnectConfig` | `default_is_standalone`, `one_key_only_is_standalone_with_notice`, `invalid_values_are_standalone_with_notice`, `own_root_is_standalone_with_notice`, `notice_cleared_when_valid` | Mode selection and `connection_incomplete` |
| `TestConnectedSaveSearch` | `search_and_save_go_to_target`, `save_body_has_ids_without_owner`, `own_db_not_written`, `audit_log_still_written` | With a stub target server in another temporary folder: the hooks and the CLI send `/search` and `/buffer` there, with `agent_name`, `session_id`, `turn_id` and `local_id` and without `owner_id`; this folder's DB gets no row |
| `TestConnectedUnavailable` | `no_answer_no_fallback`, `root_mismatch_no_fallback` | No search and no save, no local DB row, the `shared_server_unavailable` notice, the `memory search unavailable` line, the turn in `audit.log` |
| `TestConnectedNoManagement` | `never_starts_or_stops_target`, `local_commands_refused` | No `/shutdown`, `/repair` or `/reembed` reaches the stub; the refused commands exit 1 with the message of §3 |

### Safe import path: `test_safe_path.py` (no model needed)

Every test that starts a process gives it a temporary data folder and a temporary home folder.

| Test | What it checks |
|---|---|
| `test_there_are_entry_modules` | The main module is one of the modules that end with `if __name__ == "__main__":`, and there are at least 3 of them |
| `test_entry_module_starts_with_the_safe_path_block` (once per entry module) | After the docstring, the first statements are `import os as _os`, `import sys as _sys` and the `if __name__ == "__main__":` block that deletes `sys.path[0]` |
| `test_files_in_the_current_folder_do_not_run` | In a folder that holds `argparse.py`, `shlex.py`, `queue.py`, `fastapi.py`, `pydantic.py`, `sqlite_vec.py`, `numpy.py` and `uvicorn.py` (each writes a marker file and raises `ImportError`), `python -m n3memorycore.n3memory --help` prints the usage, exits 0 and leaves no marker |
| `test_without_the_block_they_would_run` | In the same folder, `python -c "import shlex"` writes the marker (so the test above is real) |
| `test_a_source_checkout_run_in_place_still_works` | From the repository root, without `PYTHONPATH`, `python -m n3memorycore.n3memory --help` exits 0 |
| `test_children_are_started_with_dash_P_outside_a_checkout` | `python_cmd()` is `[sys.executable, "-P"]` in another folder on Python 3.11 and later (`[sys.executable]` on 3.10), and `[sys.executable]` in the repository root |
| `test_no_child_is_started_without_python_cmd` | No module of the package contains `[sys.executable,` |

### Running

```bash
# All tests
python -m pytest tests/ -v

# Single layer
python -m pytest tests/test_database.py -v

# Skip TestEmbedding (test_api.py still loads the model)
python -m pytest tests/ -v -k "not TestEmbedding"

# Without the embedding model (offline, or before the first download)
python -m pytest tests/ -v --ignore=tests/test_api.py -k "not TestEmbedding"
```

> **⚠️ Relationship to Evidence Report**: Automated test failures do **not** block the ⭐⭐⭐⭐⭐ evaluation in §6. The Evidence Report is the sole pass/fail criterion for implementation completion. Automated tests are a supplementary regression suite that developers run at their discretion — they must not cause an infinite fix-and-retry loop during initial implementation.

> **Memory system design (facts)**: stored records are never replaced, merged or deleted automatically; this is the design for §1's "lifelong asset". Free has no command that deletes records (deleting one record, `/delete`, is a Pro feature; Free returns 403). A newer version of nearly the same text (records of different exchanges whose cosine similarity is at least `version_sim_threshold`, 0.98) is listed before the older version in search (§5 "Search Result Filtering and Ordering", step 3). A reworded update is not treated as a version; which one is newer is told by its `saved` time.

---

## 📎 Reference: GPU Acceleration

> With the current default configuration (768-dim multilingual-e5-base model, 1 embedding per prompt), CPU performance is sufficient. GPU is not required.
> Consider GPU acceleration only if switching to a 1024-dim model or if latency is a concern.

If you have an NVIDIA CUDA-compatible GPU, the following command may speed up embeddings:

```
pip install torch --index-url https://download.pytorch.org/whl/cu121
```

- `sentence-transformers` uses PyTorch internally — if GPU-enabled PyTorch is installed, embedding inference automatically runs on the GPU (no code changes needed)
- Cold start (first call after server startup): ~1–1.5 s/call on CPU → ~0.03–0.06 s/call once warm
- GPU may reduce this to ~0.02–0.05 s/call

---

## Appendix: Recommended Development Workflow

> **This appendix is a guide for the human operator.** Copy the prompts inside ``` blocks and paste them into Claude Code. The AI will NOT automatically proceed to the next phase.

| Phase | What you do | Model to use |
|---|---|---|
| 1. Implementation | Paste the prompt to request implementation | **Sonnet** (fast) |
| 2. Debugging | Paste 4 prompts **one at a time** for verification | **Sonnet** |
| 3. Quality review | **Start a new session**, then paste the prompt for evaluation & improvement | **Opus** (deep reasoning) |

---

### Phase 1: Implementation (Sonnet)

Set the model to **Sonnet** and paste the following:

```
Implement N3MemoryCore according to this specification. The installation folder is this folder. Carry out the prerequisite checks, the code generation, the installation from this folder, the autonomous evaluation of §6, the registration and check of the hooks, and the automated tests of §7, without stopping partway and without asking me to confirm. When you ask me to allow an action, continue from where you were after I allow it. When everything is done, show the results in the Evidence Report, and at the very end of your final answer tell me how to restart Claude Code. After I restart it and send "I restarted" in this session, check that memory works, run yourself the checks that can only be done after the restart, and tell me the results and what to do next.
```

Sonnet will automatically handle code generation, hook setup, and server startup. Once complete, proceed to Phase 2 ("done" ≠ "spec-compliant", so do not stop here).

---

### Phase 2: Debugging (Sonnet)

Continue with **Sonnet** and paste the following 4 prompts **one at a time, in order**.

**① Data Flow Trace** (check for data loss along the pipeline)
```
About N3MemoryCore:
Please trace the end-to-end data flow from the search query to Claude by reading the code.
Check whether there are any points along the way where data is lost.
Please make any necessary corrections.
```

**② Specification Comparison** (find unimplemented behavior)
```
Regarding N3MemoryCore:
Please compare the input and output specifications for each CLI command in the specification document with the actual code, one command at a time.
Look for any behaviour specified in the documentation that has not been implemented.
Please make any necessary corrections.
```

**③ Cross-Session Test** (verify data persists across sessions)
```
Regarding N3MemoryCore:
Please run the commands yourself to verify whether the results of saving with --buffer in Session 1 and using --search in Session 2 are visible to Claude.
Please make any necessary corrections.
```

**④ Failure and Recovery Test** (check whether faults cause memory loss)
```
About N3MemoryCore:
Use a dedicated temporary data folder (with its own SQLite database) and a free loopback port, and actually cause the faults described in §3.5 "Resilience & Error Handling" of the specification. Leave the everyday data folder, database and hook settings alone. Save one baseline record, then try 1–3 below. For each test, check the exit status, stdout and stderr, the notices, and what was saved in the database.
1. Server shutdown: stop only the test server. The hook saves and --buffer must keep the records without the server, as the specification says. Then --search must start the server again and find the records saved while it was stopped.
2. Database write failure: hold BEGIN IMMEDIATE on a separate connection to the test database and try --buffer and the hook saves. The exit statuses and notices must be those the specification gives, the existing record must remain, and the failed inputs must not be in the database. Release the lock and send the same inputs again: each text must be saved exactly once, and the notice must clear.
3. Invalid input: pass malformed JSON to the hooks and input containing invalid UTF-8 to --buffer. Each must end as the specification says, with the database unchanged. Correct the input and send it again: it must be saved.
Also try the other faults described in §3.5 that you can cause without touching the everyday environment.
Make any necessary corrections, then run the fixed faults and the retries after recovery again. Finally, stop the test server and append the results to the Evidence Report.
```

Once all 4 are done, proceed to Phase 3.

---

### Phase 3: Quality Review (Opus)

> **⚠️ Review in a new session**: Do not review in the session that implemented and debugged the code. Exit Claude Code, start it again in the same install folder, and begin a new session.
> - The implementing session's context holds its own decisions and explanations, so a review there tends to confirm them instead of checking the code against this specification afresh.
> - A restarted Claude Code also loads the hooks registered during setup, so the review sees the memory working as a user will.
> - In the new session the hooks may recall parts of the implementation conversation; that is expected. Base the review on the code, this specification and the results of commands actually run.

In the new session, set the model to **Opus** and paste ① below.

①
```
Please review N3MemoryCore.
Please make any necessary corrections.

How many points out of 10 does N3MemoryCore score as a memory system and RAG?
Please generate a scorecard with separate scores for the memory system and RAG.
```

Opus will actually execute commands and generate a scorecard with two axes: **Memory System** (save, persistence, deduplication) and **RAG** (search accuracy, ranking, noise resilience).

> **Note**: The memory system side should score well. The RAG side keeps improving, but the following are not yet implemented. **Whatever the RAG score, ask for improvements:**
> - Language-specific tokenization (e.g., MeCab / SudachiPy for Japanese)
> - Language-optimized embedding model (e.g., multilingual-e5-large)
> - Advanced chunking strategy (language- and structure-aware splitting)
>
> Lenient scoring hides improvement opportunities — evaluate strictly. **Regardless of the score, have Opus specifically identify what is missing and always consult on improvements.**

---

Copyright (C) 2026 NeuralNexusNote™ / ArnolfJp019
All names and logos associated with N3MemoryCore and NeuralNexusNote are trademarks of the author.