# Changelog

All notable changes to N3MemoryCore Free are documented here.
This project follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.10.3] - 2026-12-17

### Fixed
- **A later counter-question no longer hides a stored answer.** When the same question was asked again and only got a counter-question ("Which one do you mean?"), the search now keeps the earlier exchange that holds the answer as the row of that question, so its Q-A exchange with the answer is injected again. A question identical to the search whose exchanges have no answer is no longer offered as a basis for an answer (it can still be a weak match). Stored records do not change.

### Docs
- README (EN / JP): the request to send for setup is now a full paragraph instead of one line. It asks Claude Code to carry on without stopping from the prerequisite checks, the code generation and the installation through the evaluation of §6, the hook registration and the tests of §7 to the Evidence Report, to continue after you allow an action, to end its final answer with the restart request, and to run the checks that need a restart after you send "I restarted". No change to the code.
- README (EN / JP): the note after the request no longer says that Claude Code always asks once to confirm the folder; it says what to answer if it does.
- Specification (EN / JP): the setup request in the Setup section and the Phase 1 request of "Appendix: Recommended Development Workflow" are now the same full paragraph as in the README.
- README and specification (EN / JP): the setup steps of Method A now end with the install commands and the restart, and say to send "I restarted" in the same session afterwards, as in Pro.
- Specification (EN / JP): the note on moving to Pro now points to the request in step 4 of "Setup" in the Pro specification instead of quoting a one-line request.
- Specification (EN / JP), appendix "Recommended Development Workflow": Phase 2 gains prompt ④, a failure and recovery test. It causes the faults of §3.5 on a temporary data folder without touching the everyday environment, checks that no memory is lost, and checks the retry after recovery. No change to the code.

## [1.10.2] - 2026-12-16

### Changed
- **Specification only**: a new generation is made from the specification
  alone, without fetching or consulting any existing implementation; code you
  have already generated is updated from your existing code. The code is the same as 1.10.1.

## [1.10.1] - 2026-12-16

### Changed
- **Specification only**: the optional quality-review prompt ② (reduce answers
  that cite records which are only related to an unstored fact) is removed from
  the specification, EN and JP. The code is the same as 1.10.0.

## [1.10.0] - 2026-12-15

### Changed
- **The rules file says what is not saved**: the template (`<!-- n3mc-behavior
  v4 -->`) gains a "What Is Not Saved" section: code blocks become `[code
  omitted]`, only the last message of each Claude turn is saved (not the tool
  calls or their output), and refused turns and messages with credentials are
  not saved. An unedited v3 file is backed up and replaced.
- **`python3 -m` works too**: `--init` also allows the memory commands in the
  `python3 -m` form, and the rules file tells Claude to use it on a PC without
  a `python` command (common on Linux).
- **Only you can read `audit.log` (Linux)**: the log, which holds the raw text
  of every message, is created with mode 0600 and its folders are kept at
  0700; a log and folders an earlier version made are tightened on the next
  write.
- **Chunks of English text start at a word**: the 40-character overlap between
  chunks no longer begins in the middle of a word, so no word fragment goes
  into the keyword index.

## [1.9.5] - 2026-12-10

### Added
- **Optional connection to another N3MC server on the same PC**: with
  `connect_server_port` and `connect_server_root` in `config.json`, searches
  and saves go to another N3MC Free or Pro server (for example the edition
  for another AI agent) after its data folder is checked. Nothing is written
  to this folder's DB, there is no fallback to it, and the other server is
  never started or stopped. Off by default.

### Fixed
- **Ordinary requests were dropped as save refusals.** `Don't log anything to stdout in the hook.`,
  `In the test, do not save it to disk`, `Explain what 'off the record' means`, `オフレコの判定の正規表現を直して`
  and similar prompts were taken as a request not to save the conversation, so the whole turn was kept neither
  in the DB nor in `audit.log`. A refusal now has to end as an instruction about this conversation; quoted or
  discussed words, reported speech and requests about code are saved. The refusal rule is no longer applied to
  replies (only the credential rule is, as the specification says).
- **An environment-variable reference was taken as a credential**: `api_key = os.getenv("OPENAI_API_KEY")`
  dropped the turn. Assignments such as `AWS_SECRET_ACCESS_KEY=…` with a real value are now detected.
- **A `config.json` written with a BOM (UTF-8) or in UTF-16** — as Windows PowerShell 5.1 writes it — could not
  be read, so every setting in it was ignored. Both are read now.
- **Replacing code blocks took time growing with the square of the text** when many opening fences never closed
  (`"```x\n" * 16000` took about 30 seconds), so a hook could pass its 120-second limit. It is now about linear.
- **Ordinary code lines were taken as credentials**, so the whole turn (or the whole reply) was kept neither in the
  DB nor in `audit.log`: `password = input("Password: ")`, `secret = settings.SECRET_KEY`,
  `api_key = "YOUR_API_KEY"`, `client_secret=client_secret,` and the like (25 of 40 typical lines). A value that is
  a code expression (a call or subscript, a dotted name, `None)`), equals the key name, is made only of upper-case
  letters and `_`, or contains Japanese text is no longer secret-looking. The price: a password shaped like a code
  expression (`foo(1)`, `abc.def`) is recorded. A type name alone such as `secret_key: SecretStr` is still taken
  as a credential (it cannot be told from a real value).
- **More credentials are detected**: Slack (`xoxb-…` and the like) and GitLab (`glpat-…`) tokens, a password in a
  URL (`postgres://app:S3cretPw9@db.example.com/app`), and assignments to `token` or a name that ends in `token`
  (`GITHUB_TOKEN=…`; not `max_tokens`). A password inside a sentence (`my password is …`) is still not detected.
- **Save refusals**: `ログは記録しないで、標準出力に出して` is no longer a refusal; `今の内容はメモリに残さないで`,
  `以降の会話は記録不要です`, `これは記憶に入れないでください` and `この件は内緒にして、保存もしないで` now are,
  and so are `保存はやめてください` (a sentence that is only the request), `今のは忘れて。` and
  `Please forget what I just said`. `変更は保存しないでね` is not. N3MC Pro and MCP Pro use the same rule.
- **Exclusion rules, second pass**: `変更内容は保存しないでください`, `エラーメッセージは記録しないでください`,
  `それは忘れて、Bでやって` and `Forget it.` (never mind) are no longer save refusals (a subject must be a word of
  its own; a bare refusal phrase after another topic is about that topic). Type annotations such as
  `password: SecretStr` and `Bearer YOUR_ACCESS_TOKEN_HERE` are no longer credentials. Detected now:
  `PGPASSWORD=…`, `DB_PASS=…`, `MYSQL_PWD=…`, `--password …`, `Authorization: Basic …`, Stripe `sk_live_…`,
  Hugging Face `hf_…` and JSON Web Tokens. A long paste could make the checks take minutes (a URL pattern and
  the Japanese sentence search grew with the square of the length); they are linear now. When only the previous
  reply is dropped, the notice now says so (`The previous reply was not saved to memory …`) instead of saying
  that this turn was excluded.
- **A very long message could pass the hook's 120-second limit** (one chunk is embedded at a time, about 0.19
  seconds each), and the chunks not yet saved were kept only in `audit.log`. After 60 seconds the hooks now write
  the remaining chunks straight to the DB without an embedding; the per-turn repair adds the vectors later.
- **A reply was saved twice when the session's turn_id file was missing** (removed by the 30-day clean-up, for
  example): the next prompt read the reply from the transcript and saved it again under a new turn_id. It is now
  skipped when the same session already holds it.
- **The reply of a refused turn could still be kept.** Attached to the next prompt as `last_assistant_message`,
  it was written to `audit.log` (only a credential in a string was checked there); and when the refused turn's
  turn_id file could not be written, the next prompt saved that reply to the DB. The entry points and the
  completion now use one rule: the reply is left out when its turn is excluded (also the empty turn_id) or when
  its text holds a credential.
- Search (code only, not in the spec): a question of 1 or 2 terms (`9464`) could never meet `kw_only_min_terms`
  3, so a record that holds the term was only a weak match; such a question now needs all of its terms (the fix of
  1.9.4, put back). The retrieval benchmark is unchanged.
- Search (code only, not in the spec): `top_matches_session_max` (2), described in the README since 1.9.4, was
  missing from the code; it is back. New settings: `cross_lang_margin` (0.01; the closest record in the other
  language is taken only when it is ahead of the next one), `cross_lang_vector_only` (true; a record in the other
  language is scored by the vector alone), `kw_coverage_power` (0.5; the keyword score of a vector match is
  weighed by the share of the question's terms it holds), `version_short_sim` / `version_prefix_chars` (0.92 / 6;
  short replies that restate the same subject count as versions, newest first). On the retrieval benchmark the
  first place for questions asked in the other language went from 4 to 7 of 10, the newest version came first
  in 4 of 4 (was 2), and unanswerable questions with a Top match went from 10 to 8 of 15 (unrelated ones from 2
  to 0). On a second set of questions written separately, the newest version came first in 1 of 3 (was 0),
  one question asked in the other language was no longer found, and the other results did not change.

### Removed
- **The CPU cross-encoder rerank (specification §5, step 5b) and the judgement that gives no Top matches for a
  fact question that no stored record answers (step 6b) are removed.** The rerank model
  (`hotchpotch/japanese-reranker-xsmall-v2`, about 150 MB) is a Japanese-specialised model and was downloaded on
  the first start. Nothing is downloaded for them any more, and the server no longer loads a rerank model. The
  settings `rerank_enabled`, `rerank_model`, `rerank_alpha`, `rerank_candidates`, `rerank_query_chars`,
  `evidence_gate_enabled`, `evidence_min_rerank` and `evidence_min_rerank_latin` are gone, and `/search` no longer
  returns `"no_evidence"`. A `config.json` that still holds these keys keeps working; they are not read.
  The ordering of the Top matches is as in 1.9.3; the other 1.9.4 changes (the weak-related bonus, no chunk twice,
  and the fixes) stay.

### Docs
- README (EN / JP): the requirements now list the Claude Code plan and the generation effort of Method A — about
  9,000 lines of Python with the tests, which takes time and consumes a lot of usage (tokens). No change to the code.
- README (EN / JP): the setup time is now "about 30 minutes to 1 hour", and the Requirements and "About this project" sections come right after the disclaimer, before "How It Works".
- README (EN / JP): the top now gives what a reader needs before deciding — who it is for, what you get, what you do,
  what it costs, where the memory lives, when it is not a fit, and the license — followed by the shortest way to
  start. A table for choosing among the N3MemoryCore products is added. The comparison with Lite names generation
  from the specification as the primary setup, and "What is saved" names the turns that are not saved (a save
  refusal, a secret-looking value). The Features table no longer cites `top_matches_max` and `min_results` as a
  cap. No change to the code or the specification.

## [1.9.4] - 2026-12-01

### Added
- **Cross-encoder rerank on the CPU (specification §5, step 5b).** After the existing ranking has chosen and
  ordered the Top-match candidates, a small cross-encoder (`hotchpotch/japanese-reranker-xsmall-v2`, about
  150 MB) reads the question and each of the first `rerank_candidates` (20) rows and reorders them by
  `rerank_alpha` (0.6) * cross-encoder score + (1 - alpha) * filter_score / top filter_score. Only the order
  changes; the shown scores do not. Versions of the same content are put back newest-first afterwards. The
  model loads once when the server starts; if it cannot load, or fails on a query, the order stays as it was.
  Settings: `rerank_enabled`, `rerank_model`, `rerank_alpha`, `rerank_candidates`, `rerank_query_chars`.
- **No Top matches for a fact question that no stored record answers (specification §5, step 6b).** For a
  short question that asks for a fact (when, who, where, how much, ...), when no row reaches
  `evidence_min_rerank` (0.1; `evidence_min_rerank_latin` 0.02 for a question without kana or kanji) by the
  rerank model, the rows are shown only as weak matches with a note that they do not answer the question, and
  `/search` returns `"no_evidence": true`. Setting: `evidence_gate_enabled`.
- **The same chunk is not injected twice** (`pair_dedupe_enabled`): a chunk shown under Top matches appears in
  the Q-A exchange as `_(shown above as [n])_`.
- The review prompts of the recommended workflow (Phase 3) add a second prompt that asks to reduce answers
  presented from records that are only related.

### Fixed
- **The previous reply is recovered from the transcript also when it contains a
  raw U+2028, U+2029 or U+0085.** The transcript was split into lines with
  `str.splitlines()`, which also cuts at these characters, so such a reply was
  not found when the Stop hook had not saved it. Lines are now split at LF only
  (CRLF accepted).
- The specification adds rules that prevent faults found in sibling editions:
  - The full-text search text leaves out the role prefix and `[code omitted]`;
    existing rows are rebuilt once.
  - The resident server's working folder is the data folder.
  - `CLAUDE.md` with a BOM or a non-UTF-8 encoding; `--init` with a non-string
    `command` or an unreadable `settings.json`.
  - `code_version` covers every `.py` file; out-of-range times; the order in
    which the Stop hook reads `turn_id`; `last_shown` of notices; the prompt is
    saved even when the search fails.
- **`audit.log` keeps the line for an input with a lone surrogate.** Both hook
  entry points wrote the record with `ensure_ascii=False`, so a prompt or reply
  holding a lone surrogate (for example from a `"\ud83d"` JSON escape) made the
  write fail with `UnicodeEncodeError` and the line was lost. The record is now
  written with `ensure_ascii=True` (specification "audit.log `raw`").
- **Code fences are paired by line.** A fence was closed by the next `` ``` ``
  found anywhere, so a `` ``` `` in a sentence replaced the prose after it with
  `[code omitted]` and kept the code, and a `` ``` `` inside code dropped the prose
  between two blocks. An opening fence is now a line of 3 or more backticks
  (up to 3 spaces before it) with an optional info string, and the closing
  fence is a line of only backticks, at least as many as the opening one;
  an unclosed fence is left as it is (specification "Fence definition").
- **The wait for a starting server is measured by the clock.** It was counted
  as 120 checks of `/health`, and each check can wait up to 5 seconds for a
  process that accepts the connection but does not answer, so a hung server
  could hold a hook for up to 11 minutes; Claude Code stops the hook at 120
  seconds and the prompt was not saved. Both waits now end after 60 seconds,
  and each check gets at most the time left (specification "Starting the
  server" step 7).
- **A hook path with `'`, `&` or another shell character is quoted.** Only a
  path with a space was quoted, so a scripts folder such as
  `C:/Users/O'Brien/...` gave a command that bash could not parse, and every
  hook failed. `shell_path` now quotes such a path and escapes `\`, `"`, `$`
  and `` ` ``; a plain path stays bare (specification `shell_path`).
- **The backup procedure no longer misses the newest records.** The README and
  the specification said to copy `n3memory.db`; while N3MC runs, the newest
  records can still be only in `n3memory.db-wal`, so the copy missed them and
  opened without an error. Backups are now made with SQLite's online backup
  (one `python -c` command that also copies `config.json`), and restoring
  deletes the old `-wal` / `-shm` files first.
- **`--init` no longer registers the hooks when the DB cannot be opened.** It
  printed the error, registered the hooks and said that saving would start;
  it now leaves `settings.json` untouched and exits with status 1.
- **A failed `/repair` write is reported.** A batch that could not be written
  (for example a vector of the wrong dimension) was rolled back, but `/repair`
  answered `{"status": "ok", "count": 0}` and `--repair` exited with 0. It now
  answers HTTP 500 with the reason and `--repair` exits with 1; the hook still
  goes on with the search and the save.
- **`--reembed` stops when this folder's server cannot be stopped.** It went on
  re-embedding while the old server could keep saving vectors of the old model;
  it now changes nothing and exits with status 1 (a server another command had
  already stopped is not a failure).
- **Notices written at the same time are all kept.** Two hooks that wrote
  notices together kept only one of them; reading and writing `notices.json`
  now holds a lock file.
- **Session ids that clean to the same file name get their own `turn_id` file.**
  `chat.alpha` and `chat_alpha` (or two ids with the same first 64 characters)
  shared one file, so a reply could be paired with the other session's
  question; such ids now get a hash of the whole id in the name. A plain UUID
  keeps its file name.
- **A stale server another hook just stopped no longer gives a false
  `stale_server` notice.** Right after `config.json` or the package changed, two
  hooks could both find the old server; the second one's `/shutdown` was
  refused because the server had already ended, so it reported a server it
  could not stop and searched a server that was gone. `/health` is now asked
  once more: no answer is "no server", a healthy answer is used (specification
  "Server check and replacement").
- **An exception in the server check no longer loses the prompt.** The hooks
  now treat it as "no server" (one stderr line) and save directly; the PID-file
  reservation treats any `OSError` (on Windows, a `PermissionError` for a file
  being deleted) like an existing file.
- **`--search` and `--buffer` take a value that starts with `-`.** `--search
  "--force"` ended with `expected one argument`; such a value is now passed as
  the option's value unless it is one of the options.
- Search (code only, not in the spec): a question of 1 or 2 terms (`Lincoln`,
  `Lemon Squeezy`) could never meet `kw_only_min_terms` 3, so a record that
  holds those words was only a weak match; such a question now needs all of
  its terms. The terms are counted without the role prefix and
  `[code omitted]`, as in the full-text index.
- The specification no longer says that chunks dropped by the per-`turn_id`
  cap of 2 always appear in `pairs`: they appear only when their exchange is
  selected for `pairs` and fits within `pair_max_chars`; otherwise the
  exchange is read with `--show-turn` (no code change).
- **Opening the DB keeps its `-wal` / `-shm` as the specification says.** The
  hold of each sidecar is a hard link, or a copy made under a temporary name
  and renamed; a hold made at the same moment by another opening is left
  unchanged. Before, an existing hold was deleted and made again, so two
  openings at once could overwrite the live `-shm` and the DB was set aside as
  corrupt. The copy reads the sidecar through an ordinary `open()`, not
  `shutil.copy2`: on Windows, while `copy2` runs, another connection cannot
  open the live `-shm` for writing and its save failed with
  `attempt to write a readonly database`.
- **A save refusal sent as an array of text parts no longer reaches
  `audit.log`.** The `n3mc-hook` entry point and `--hook-submit` now take the
  user's text with the same functions (`exclusion.py`: the multimodal array,
  its JSON string, leading `<system-reminder>` blocks), so both decide the same
  way.
- **The reply of a refused turn no longer reaches `audit.log` through the next
  prompt.** When the previous reply carried in `last_assistant_message` is
  dropped, the entry point writes the audit line without it (`raw` and
  `payload`).
- **A credential elsewhere in the event drops the turn.** A credential in, for
  example, `metadata` stopped the audit line but the prompt was still searched
  and saved, and so was the reply. A credential only in
  `last_assistant_message` still drops only that reply.
- **A refused turn stays excluded when its marker cannot be written.** The
  turn_id of an excluded turn starts with `skip-` and the turn_id file is
  written through a temporary file and `os.replace`; when the turn_id file
  cannot be written, the previous turn_id is marked instead. A failed write is
  logged without any text, and a notice says so when nothing could be
  recorded. Before, a failed marker let the Stop hook save the reply.
- **A WAL that could not be set aside is no longer lost.** When a sidecar of a
  corrupt DB cannot be moved next to its backup, the held sidecar is kept, no
  new DB is opened under the same name, and the notice
  `db_quarantine_incomplete` gives the paths; the next opening finishes the
  move to the same backup (`n3memory.db.quarantine-pending`). Before, the
  holds were deleted and `db_corrupt` said the DB was set aside.

### Changed
- A row that collapses identical content now takes every value except its ranking values from the newest
  record (before, only id, timestamp, turn_id, agent_name, session_id and rowid were moved).
- **Search improvements on by default (code only, not in the spec).** The
  code was generated again from the specification, which dropped the search
  settings of 1.9.1; they are back, with one more:
  - `vector_min_cos` 0.82 (spec 0.85)
  - `fts_stopwords` (true): English function words (`the`, `is`, `of`, ...)
    are not keyword terms
  - `kw_only_min_terms` (3): a record found only by the keywords needs 3
    question terms to be a Top match
  - `top_matches_max` (5): at most 5 Top matches
  - `cross_lang_min_cos` (0.80): the closest record in the other script
    (Japanese / English) can be a Top match
  - new: `semantic_rescue_min_cos` (0.80) and `semantic_rescue_margin` (0.02):
    the closest exchange is a Top match below `vector_min_cos` when it is at
    least 0.80 and ahead of every other exchange by 0.02
  - new: `top_matches_session_max` (2): at most 2 Top matches from the current
    session, whose records are already in Claude's context; the other slots go
    to other sessions, and slots they leave free go back to the current session
    (a search without a session is not capped)

  A `config.json` written before keeps its own `vector_min_cos`; missing keys
  are added with their defaults. `vector_min_cos` 0.85, `fts_stopwords` false
  and 0 for the other settings restore the spec's search. On the project's
  test set (65 questions): right record first 32 → 39 of 50, within the first
  3: 38 → 45, cross-language within the first 3: 0 → 7 of 10, unanswerable
  questions with an unrelated record: 9 → 2 of 15. Code generated from the
  specification does not have these settings.
- **Weak matches of the same story come first (specification §5, step 7).**
  New setting `weak_related_bonus` (0.025; `0` turns it off). When the weak
  matches fill up to `min_results`, words that two or more distinct exchanges
  among the first three results share (and the question does not contain)
  lift the weak candidates holding them: `weak_related_bonus` × the sum of
  their two highest IDFs, counted over the results and the weak candidates of
  the same search only (no extra SQL, no model call). Top matches and their
  order do not change. This helps a fact told over several exchanges
  (multi-session conversations such as LoCoMo).
- The specification version now matches the package version: the
  specification is `N3MemoryCore_v1.9.4_Free_EN.md` / `_JP.md`, and code
  generated from it reports version 1.9.4.

### Docs
- The note at the end of the specification no longer says that the RAG score
  is unlikely to exceed 7: recent changes can score higher. It now asks for
  improvements whatever the score.
- The steps for a Python that Claude Code cannot see yet also say to quit
  Claude from the "^" at the right end of the taskbar.
- README: the ready-made PostgreSQL edition (`n3mc-pro-pg-team`) is described
  as an edition for a team in one organization.

## [1.9.3] - 2026-11-25

### Fixed
- **The first message of a desktop-app side chat is saved.** The app sends it
  with a `<system-reminder>…</system-reminder>` block in front of the user's
  text, and the UserPromptSubmit hook skipped the whole input as a system
  input. The hook now removes the leading `<system-reminder>` blocks; when the
  rest is user text, it is saved and searched with a new `turn_id`. Inputs of
  blocks only, inputs whose rest is another system input, and inputs without a
  closing tag are still skipped. The transcript walk for the previous reply
  treats such a line as a real prompt (specification "Skip system inputs").

### Docs
- Generation from the specification is the primary way to install: the README
  starts with the setup steps (make an empty folder, put the specification in
  it, open the folder in Claude Code, ask it to implement N3MemoryCore); `pip`
  is the second way.
- Restart guidance: the completion report starts with a restart heading and
  explains how to quit Claude completely; after the restart, send "I
  restarted" in the same session.
- The disclaimer is right after the setup steps; the search-tuning sections
  moved out of the README (the settings are described in the specification).
- The specification says which memory N3MC provides (the conversation history
  layer) and no longer carries development history.
- The specification file name stays v1.9.1; code generated from it reports
  version 1.9.1.

## [1.9.2] - 2026-11-23

Documentation-only release: the code is the same as 1.9.1. It refreshes the
README shown on PyPI.

### Docs
- README (EN/JP): the "Free or Lite?" table describes Lite v2.0.0 (hooks in
  Claude Code, MCP for other applications); the note that Lite v2.0.0 was not
  released yet is removed.
- The embedding model is about 1.1 GB (was "about 470 MB" in the
  specification).
- The specification stays v1.9.1; code generated from it reports version
  1.9.1.

## [1.9.1] - 2026-11-22

### Fixed (2026-11-22)
- **The check for unindexed records no longer slows every prompt** (spec §5.2,
  "Detection of unindexed data"). `--hook-submit` calls `/repair` before every
  prompt, and the check joined `memories_vec` (sqlite-vec) row by row: about
  0.5 ms per record once the DB is past about 1,000 records (0.5 s at 1,600,
  about 10 s at 20,000), even with nothing to repair. It is now
  `rowid NOT IN (SELECT rowid FROM ...)`: 3.6 ms at 1,600 records, the same rows.
- **`--stop` writes nothing in the home folder** (spec §4, "`--stop`
  Hook Specification"). When
  Claude Code was opened in the home folder, the rules file landed in
  `~/.claude/rules/`, Claude Code's user-level folder: it was read in every
  project and stayed after Free was uninstalled. Now, when the current folder
  is the home folder, `--stop` neither writes the rules file nor touches
  `.claude/CLAUDE.md` (the user's `~/.claude/CLAUDE.md`). A file left there by
  an earlier version is not removed; delete `~/.claude/rules/n3mc-behavior.md`
  by hand if you have one.
- **The PID file is removed after the server stops on Windows**: it was
  deleted while still open, which Windows refuses, so it stayed after
  `/shutdown`.
- **`--since` / `--until` errors name the flag** that could not be read
  (`--since: cannot read ...`).
- The code and tests were generated again from the v1.9.1 spec; the tests now
  follow the layout of spec §7 (12 files).

### Changed (2026-11-22, not in the spec)
- **Search settings on by default**: `vector_min_cos` 0.82 (spec 0.85), and the
  new `fts_stopwords` (true), `kw_only_min_terms` (3), `top_matches_max` (5) and
  `cross_lang_min_cos` (0.80). See README "Search settings on by default". A
  `config.json` written before keeps its `vector_min_cos`; the new keys are
  added with their defaults. Writing the spec values restores the spec's search.
  On the project's test set: right record first 31 → 38 of 50 questions,
  unanswerable questions with an unrelated record 9 → 2 of 15; same-language
  right record within the first 3: 39 → 37 of 40.

### Changed in the spec (2026-11-22)
- Python itself is installed by the user (Claude Code sees it only after the
  user signs out or restarts); the Python packages and, on Windows, the
  Visual C++ runtime are installed automatically.
- The ID hierarchy matches the code: `local_id` is the install, not a
  per-session agent, and `turn_id` (one exchange) is listed.
- `--stop` in the home folder (above), and the check for unindexed records is
  written as `NOT IN`, not as a LEFT JOIN on `memories_vec` (above).

### Fixed in the spec (2026-11-20, from the data-safety review of N3MC Pro's generated code)
The same review found these holes in N3MC Pro's spec; the code that followed it had the bugs.
- **Concurrent repair** (§3.5, F11): after the embeddings, the write lock is
  taken and each row is checked again; rows another call filled or deleted
  are skipped. Before, the second of two calls could stop with
  `UNIQUE constraint failed on memories_vec primary key`.
- **FTS punctuation cleaning under the hook's limit** (§3.5): the last rowid
  done is kept in the `meta` key `fts_punct_cursor`, so calls limited to 200
  carry on and finish. Before, each call started at rowid 0.

### Security
- **The resident server refuses requests with an `Origin` header** (spec §3
  "Resident FastAPI Server"): every endpoint returns 403 when the request
  carries `Origin`, whatever its value. A browser adds it to the requests a
  web page sends to another site; the `Host` check did not stop those, because
  their `Host` is `127.0.0.1:<port>`. The CLI and the hooks never send
  `Origin`, so what they do does not change.

## [1.9.0] - 2026-11-18

### Fixed (final review of 2026-11-18)
- **`HTTP_PROXY` no longer takes requests away from the local server** (F16;
  spec §3 Communication): the CLI and the hooks open their requests with a
  proxy-less opener. Until then, with a proxy and no `NO_PROXY` for
  127.0.0.1, the server looked down.
- **A save is no longer locked out while `/repair` embeds** (final review of
  2026-11-18, F11; spec §3.5): the vector repair embeds a whole batch first and
  writes it in one short transaction afterwards. Until then the write
  transaction stayed open while up to 200 records were embedded, and a
  `/buffer` (and its direct-save fallback) that came meanwhile failed with
  `database is locked`. The connection's busy timeout is now an explicit
  10 seconds, and a failed direct save also leaves a `save_failed` notice for
  the next search.
- **A lone surrogate in a prompt or reply no longer loses the turn** (F12;
  spec §4.5): `--hook-submit`, `--save-claude-turn` and `--search` remove lone
  surrogates right after reading their input.
- **A damaged DB that makes SQLite raise is set aside** (F13; spec §3.5):
  `file is not a database` and `database disk image is malformed` from
  opening the DB or from the check are handled like a failed check (set
  aside, new DB, `db_corrupt` notice). Until then nothing was set aside and
  every save failed.
- **Sending a stopped prompt again no longer saves the reply before it again**
  (C-05; spec §4.5 step 3): only the trailing transcript line is skipped as
  the current prompt. Until then, when the user stopped a prompt before any
  reply text and sent the same text again, the reply of the exchange before
  it was saved again under the stopped exchange's `turn_id`.
- **`search_result_limit` is limited to 1–1365** (C-06; spec §3.5): the
  vector search asks sqlite-vec for `3 × search_result_limit` neighbours, and
  sqlite-vec refuses more than 4,096; with 1366 or more every vector search
  returned nothing. A larger value is now ignored with a `config_type` notice.

### Documentation (final review of 2026-11-18, P3)
- C-07: the test lists match the files (`tests/__init__.py`, `test_dedup_concurrent.py` with its own entry instead of Layer 1 `TestDedup`, `test_index_meta.py`,
  `test_search_port_2026_11_17.py`, `test_review_2026_11_17.py`), and
  `memories_fts_bi` is named in the `delete_memory` and repair rules (§5.4).
  The repository's `.claude/settings.json` has the two missing rules
  (`n3mc --show-turn`, `n3mc --recall-thread`), so it keeps the same 14 rules
  as `--init`.

Tests: 322 passed (Windows 11, Python 3.12). The new tests fail on 1.8.1.

## [1.8.1] - 2026-11-17

### Fixed
- **Two saves of the same text for the same turn at once are stored once**
  (second review of 2026-11-17, R04; spec §5.4): every save path writes through
  `insert_memory_once`, which repeats the exact-duplicate check inside
  `BEGIN IMMEDIATE`. Until then both saves passed the check made before the
  embedding and both wrote a row (reproduced with two threads).

### Verified
- 307 tests passed (Windows 11, Python 3.12). The new tests fail on 1.8.0.

## [1.8.0] - 2026-11-17

### Design review (2026-11-17, proposal 3)

Applied through the specification (EN and JP) first, then the code and
tests (`tests/test_index_meta.py`).

#### Changed
- **How the indexes were built is kept inside the database** (spec §3.5
  "Index metadata"): a `meta` table holds `embed_model`, `embed_dim`,
  `embed_model_at`, `fts_punct_cleaned` and `fts_bigram`. Up to 1.7.0 these
  were marker files next to the database, which the backup procedure
  (`n3memory.db` + `config.json`) does not save: restoring an older backup
  on the same PC skipped the bigram fill (older records lost their CJK
  keyword hits), and a database moved to a new PC never reported a model
  mismatch. `vec_model.txt` is read once to fill `embed_model`; the other
  marker files are no longer read.
- **A model mismatch is a notice** (`embed_model_mismatch`), shown at the
  top of search output, instead of a line on the server's stderr.

#### Added
- **`n3mc --reembed`** re-embeds every record with the configured
  `embed_model`, in resumable batches of 200, and records the model. A model
  of another dimension is refused without changing anything.

#### Fixed
- The mismatch warning said "delete `vec_model.txt`, then run `n3mc
  --repair`", but `--repair` only adds missing vectors: the old vectors
  stayed and the warning went silent. The notice now points to `--reembed`.

## [1.7.0] - 2026-11-17

### Code review (2026-11-17)

Applied through the specification (EN and JP) first, then the code and
tests (`tests/test_review_2026_11_17.py`).

#### Fixed
- **A chunk could be longer than `max_chars` (400).** The 40-character
  overlap and the separator were added without checking the total, so
  `chunk_text('x' * 10 + '\n\n' + 'y' * 400)` returned a 412-character chunk.
  The overlap is now shortened to fit; no chunk is longer than `max_chars`.
- **`--init` missed a hook written with backslashes and no quotes**
  (`C:\Tools\n3mc-hook.exe`): the shell-style split dropped the backslashes,
  so the entry was kept and a second one was added. Backslashes are now read
  as `/` when the command is compared.

#### Changed
- Specification §7: `-k "not TestEmbedding"` skips only `TestEmbedding`;
  every `test_api.py` test still loads the embedding model. A new command runs
  everything else without the model:
  `python -m pytest tests/ -v --ignore=tests/test_api.py -k "not TestEmbedding"`.

### Search changes ported from N3MC-Pro (2026-11-17)

Applied through the specification (EN and JP). Adds one FTS5 table
(`memories_fts_bi`) and four config keys (`reply_sim_*`).

#### Fixed
- **A Japanese prompt rarely got a keyword hit**: the FTS query kept a
  space-less sentence as one term, which matched only a record containing
  that exact sentence. A CJK word of 4+ characters is now split into its
  3-character grams (hiragana-only grams dropped), OR-ed and ranked by
  bm25. At most 40 terms (was 30).
- **Subagent reports and app notices were saved as `[user]`**: prompts
  starting with `<agent-message from=` or `<system-reminder>` are now
  neither saved nor searched and keep the current `turn_id`, like
  `<task-notification>`.

#### Added
- **CJK bigram FTS index** (`memories_fts_bi`, `unicode61`): 2-character
  words such as `記憶` or `PR`, which the trigram index cannot match, now
  get keyword hits. Searched with the trigram index on every search, bm25
  normalized per index. Deleted together with the other tables. Existing
  records are indexed once by `--repair` (marker `fts_bigram_v1`).
- **Re-rank by similarity to the reply** (`reply_sim_rerank_enabled`,
  default `false`; `reply_sim_alpha` 0.3, `reply_sim_floor` 0.80,
  `reply_sim_span` 0.15, measured with `multilingual-e5-base`).

### Review of the v1.6.0 code (2026-11-16)

Fixes from the review of the v1.6.0 code (2026-11-16), applied through the
specification (EN and JP). No schema or config changes.

#### Fixed
- **A prompt that was only a JSON array was not saved and not searched**:
  `_extract_text()` read every string that parsed as a JSON array as a
  multimodal array, so `[1, 2, 3]` or `["apple", "banana"]` typed as the
  whole prompt became empty (it was only in `audit.log`). Only a non-empty
  array of objects with a `type` key is a multimodal array now; other text
  is kept as typed.
- **`/repair` reported records it did not repair**: `count` (and the
  `Repaired N record(s)` line) counted every record looked at, so while the
  embedding model was unavailable each call reported N and repaired none.
  It now counts only records that were changed.

#### Changed
- `.claude/rules/n3mc-behavior.md` in this repository is the current
  template (`<!-- n3mc-behavior v3 -->`, with the "Weak Matches" section);
  it was still the v2 text.

## [1.6.0] - 2026-11-16

Spec files renamed `v1.5.0 → v1.6.0`. Fixes from scoring the v1.5.0 code
(2026-11-15), applied through the specification. No schema changes. This
version adds a `config.json` key (`min_results`) and a new heading in the
recalled context, so search results change.

### Fixed
- **Records older than about 5–6 months were never returned**: `min_score`
  and the relative cutoff still compared a score multiplied by `time_decay`
  (90-day half-life), so a record stopped being returned at about 150 days
  (cos 0.86) to 180 days (cos 0.95) even when it was the only record in the
  DB. Both floors now ignore `time_decay`; it only orders the results. In a
  measurement with the real model (50 records, 26 questions), making every
  record one year older no longer changes recall@3 (23/26; v1.5.0: 0/26).
- **No hook ran on a Windows PC where Python had just been installed**
  (found 2026-11-15): Claude Code still had the old `PATH`, so `--init`
  could not find `n3mc-hook` and registered
  `"C:/.../python.exe" -m n3memorycore.n3mc_hook`; a hook command that
  starts with a quote did not run there. `--init` now looks for the entry
  point in the scripts folder of the running Python (normal, then user
  install) before `PATH`, and quotes a path only when it contains a space.

### Changed
- Spec, setup (Path B): Claude Code first shows the install folder and
  waits for a yes; it stops when the folder already holds other files, and
  never installs into the home folder or a system folder.
- Spec, Windows: Microsoft Store `python` shortcuts count as "Python not
  found"; `py -3` is also tried. The abort message lists beginner steps,
  including signing out of Windows once after installing Python so Claude
  Code gets the new `PATH`.
- Spec, Phase 3: the quality review runs in a new session, not in the
  session that implemented the code.

### Added
- **Weak matches** (`min_results`, default 3): when fewer results pass the
  floors, the shortfall is filled with the best candidates the floors
  dropped, shown under `## Possibly related (weak matches — may be
  unrelated)` and marked `"weak": true` in `/search`. They are not used for
  the Q-A exchanges. `0` turns the fill off. Measured: recall@3 23/26 →
  24/26, about 1.9 weak rows per question, and unrelated questions now
  always get 3 rows.
- The rules template (`.claude/rules/n3mc-behavior.md`) is now
  `<!-- n3mc-behavior v3 -->` with a "Weak Matches" section; an unedited v2
  file is backed up and replaced automatically.

## [1.5.0] - 2026-11-14

Spec files renamed `v1.4.0 → v1.5.0`. Fixes from the review of the v1.4.0
code generated from the spec (2026-11-13), applied through the
specification. No schema changes; existing user DBs keep working without
regeneration. `psutil` is now a required dependency.

### Fixed
- **`n3mc --init` removed other N3MC editions' hooks**: every hook whose
  command contained `n3mc_hook` was replaced, so a Pro hook registered on
  the same PC was silently deleted. Only this package's hooks (entry point,
  `-m n3memorycore…`, or a script inside the package) are replaced now;
  others are kept and reported. `settings.json` is backed up before a
  change and written atomically; an invalid file is left untouched.
- **Memories from other sessions were cut from search results**: `min_score`
  and the relative cutoff compared the score after `b_session` (0.6), so a
  record from another session older than about 21 days was dropped even on
  an exact match, and keyword-only hits from other sessions never survived.
  Both floors now use the score without `b_session`; the order is unchanged.
- **Interrupted turns lost Claude's reply**: the UserPromptSubmit step that
  should save the previous reply read `last_assistant_message`, which Claude
  Code only sends to the Stop hook. The reply is now read from the session
  transcript (`transcript_path`): the last text block before the new prompt,
  the same text Stop receives, skipping the `[Request interrupted by user]`
  marker; already-saved chunks are skipped.
- **`--stop` removed unrelated `@…memory_context.md` lines**: only the line
  pointing at this installation's own old file is removed now.
- **Prose between two code blocks in a user message was lost**: the message
  was chunked before purifying. The whole message is purified first.
- **Keyword search rarely matched in automatic searches**: terms were ANDed
  and the whole prompt was the query. Terms are now ORed, split at
  punctuation, and terms under 3 characters (which trigram can never match)
  are dropped.
- **Every hook waited 60 s when the server could not start**: the wait now
  stops when the server process exits; its stderr goes to
  `.memory/server.log`, a `server_start_failed` notice names it, and no new
  start is tried for 5 minutes.
- **Duplicate servers while the model was loading** (psutil missing):
  `psutil` is required, and a server still starting is never duplicated.
- **A long `/repair` made `/health` time out**: the endpoints run in the
  thread pool; the hook repairs at most 200 records per turn.
- **A whole-number float in `config.json` broke every hook**
  (`"search_query_max_chars": 2000.0`): each key now has a type and range;
  out-of-range values are ignored with a `config_type` notice.
  `config.json` is created exclusively (one `owner_id` when two hooks start
  together) and updated atomically.
- **The reply to an image-only prompt joined the previous exchange**: an
  image-only prompt now starts a new `turn_id`.
- **A second DB corruption overwrote the first backup, and the WAL was
  deleted**: backups are time-stamped, the `-wal` / `-shm` files are moved
  with them, and a `db_corrupt` notice is shown.
- **`behavior_md_edited` never cleared and did not say which file**: one
  notice per file, with its path, cleared when the file is updated.
- **`--since` / `--until` were compared as UTC strings**: dates without an
  offset are local time (like `saved=`), and unreadable values are an error.
- **Smaller fixes**: `$N3MC_EMBED_MODEL` (never effective) removed; a failed
  model load is retried at most once a minute; Japanese text is split into
  chunks after `。！？`; `quick_check` runs once per process; requests with a
  non-local `Host` header get 403; the server is detached from the hook
  process; old `turn_id_*.txt` files are removed and `audit.log` is rotated
  at 50 MB.

### Changed
- **`n3mc --init` also writes the permission rules** for the memory commands
  to `~/.claude/settings.json`, so the rules file's "auto-allowed" holds in
  every project.
- **Spec corrections**: the FTS5 trigram unit is 3 characters (not bytes);
  the DDL and `migrate_schema` list `session_id` / `turn_id`; the endpoint
  table lists every body field and the Pro-only 403 endpoints; the test
  tables match the real test names; team sharing over the network is
  documented as not supported; macOS is no longer listed as a target.

## [1.4.0] - 2026-11-14

Spec files renamed `v1.3.2 → v1.4.0`. Fixes found while running the Pro
edition, applied to Free through the specification. No schema changes;
existing user DBs keep working without regeneration.

### Fixed
- **Search returned HTTP 500 for prompts with symbols**: ASCII symbols left
  after punctuation stripping (`\ / # = @ * $ %` …) and bare `AND/OR/NOT`
  reached FTS5 `MATCH` and raised `fts5: syntax error`, so the recalled
  context became "memory search unavailable" (about 12% of prompts in the
  Pro measurement). Every term is now quoted as an FTS5 string, control
  characters become spaces, and an FTS failure no longer fails the search.
- **Records were dropped by similarity dedup**: `/buffer` skipped a new
  record when an existing one had cos_sim ≥ 0.95. Chunks of long, uniformly
  shaped replies and re-made settings hit that threshold, so parts of a
  conversation were never stored. Only exact-text duplicates are skipped
  now, and only within the same `turn_id` (globally for manual `--buffer`).
- **`--since` / `--until` vector search lost in-range records**: the KNN
  picked the global top-k before filtering. The filtered rowids are now
  searched directly (`rowid IN` KNN, exact `vec_distance_l2` fallback).
- **Overwriting a mistyped `config.json`**: an unreadable file was replaced
  with defaults, losing user settings. The file is now left untouched;
  wrongly typed items are ignored individually, with a notice.
- **Stop cleared `turn_id`**: a second Stop in the same prompt started a new
  exchange. The file is kept; the same-turn exact check prevents doubles.

### Changed
- **`memory_context.md` retired**: search results go to stdout only (the
  hook output is what reaches Claude). `--stop` no longer adds an `@import`
  to `.claude/CLAUDE.md`; it removes the old one (with a backup, keeping
  LF/CRLF) and deletes the leftover file once.
- **Shorter, more relevant recalled context**: vector candidates below
  `vector_min_cos` (0.85) are dropped, results below 0.6 × the top score are
  cut, identical contents are collapsed, and Q-A exchanges are limited to
  the top `pair_top_n` (3) turns and `pair_max_chars` (3,000) characters,
  with an "omitted" line pointing to the new `--show-turn` command.
- **Newest version first**: exchanges whose first answer chunk is ≥ 0.98
  similar are treated as versions of the same content and re-ordered
  newest first. Every entry shows `saved=` in local time.
- **Server identity and replacement**: `/health` returns `root`,
  `code_version` (code + `config.json` content) and `pid`. A server of this
  folder with old code or old settings is replaced automatically (new
  `/shutdown`; psutil only for v1.3.x servers). A server of another folder
  on the same port is never stopped or written to: saves go straight to
  this folder's DB and search is skipped, with a notice.
- **Notices**: problems that need a human (port conflict, unreadable
  config, hand-edited rules file, stale server) are shown at the top of the
  recalled context once a day and logged in `audit.log`.
- **Rules file versioning**: `.claude/rules/n3mc-behavior.md` carries a
  version marker and is updated only when it matches a known template.
- `<task-notification>` prompts are neither searched nor saved.
- `bind_host` (default `127.0.0.1`) with a startup warning for other values.

### Removed
- `dedup_threshold` and `context_char_limit` config keys (ignored if present).

## [1.3.4] - 2026-05-30

Patch release aligning the server with the v1.3.2 spec. No API changes,
no schema changes; existing user DBs continue to operate without
regeneration.

### Fixed
- **`--repair` skipped records on large DBs**: the unindexed-record loop
  incremented `OFFSET` each batch, but repaired records drop out of the
  `WHERE mv.rowid IS NULL OR mf.rowid IS NULL` result set, so advancing
  the offset skipped still-unrepaired rows. `OFFSET` is now fixed at `0`,
  with a `batch_repaired == 0` guard to prevent an infinite loop when the
  embedding model is unavailable.
- **Heavy integrity check in the fallback path**: `_buffer_direct` now
  runs `PRAGMA quick_check` instead of `integrity_check`. The full check
  walks every row and took seconds-to-minutes on large DBs on every HTTP
  failure; `quick_check` is the appropriate lightweight check there.
  Startup `lifespan` still uses the full `integrity_check` (once).
- **WAL growth on long-running servers**: `PRAGMA wal_autocheckpoint = 1000`
  is now set on every connection, checkpointing the WAL once it exceeds
  ~4 MB.
- **Top-K crowding by one conversation turn**: `hybrid_search` now caps
  each `turn_id` at 2 chunks in the Top matches list (siblings still
  appear in the Q-A `pairs` section). `turn_id IS NULL` records are exempt.
- **Silent vector-search degradation**: when `embed_query` raises,
  `hybrid_search` now prints `Warning: vector search degraded ...` to
  stderr once and continues with BM25 only, instead of degrading silently.
- **Stale WAL sidecars after corruption recovery**: `_handle_corrupt_db`
  now removes `n3memory.db-wal` and `n3memory.db-shm` alongside renaming
  the corrupt DB, so the fresh empty DB cannot read a stale WAL.
- **`--init` confirmation message** restored to Japanese.
- **`__version__` mismatch**: `n3memorycore.__version__` was `1.3.2`
  while `pyproject.toml` was `1.3.3`. Both are now `1.3.4`.

### Changed
- **`memory_context.md` rendering** aligned to the v1.2.0+ layout: each
  Top match is headed `## [N] score=X (timestamp, agent)`, and Q-A pairs
  are grouped under `### Exchange` blocks after the Top matches.

## [1.3.3] - 2026-05-09

Patch release hardening the dedup window, aligning the server with the
v1.3.2 spec, and expanding platform documentation. No API changes, no
schema changes.

### Fixed
- **Dedup window too narrow**: cosine-similarity deduplication searched
  only `k=5` candidates, so near-duplicates (cos_sim ≥ 0.95) were missed
  when five or more highly-similar records crowded the top-k window.
  Widened to `k=20`.
- **Duplicate server spawn on missing PID file**: `ensure_server` now
  captures the `Popen` handle and writes the PID atomically, preventing
  a race that caused a second server process to spawn when the PID file
  was absent.
- **`n3mc_stop_hook` silent failures**: exit code was not propagated,
  so Claude Code never surfaced save failures. Exit code is now forwarded
  from `--save-claude-turn`.
- **Pro-only endpoint stubs**: `/delete/{id}`, `/gc`, and `/import` now
  return HTTP 403 "Pro feature" per spec §3 instead of 404.

### Tests
All tests updated to reflect the above fixes; layer counts aligned with
spec §7 (27/24/21/20). New coverage: `TestGC`, `TestRefresh`,
`TestStripImages`, `TestDelete` / `TestGC` / `TestImport` for the 403
stubs. Dead `TestMojibake*` classes removed.

### Docs
- Spec files renamed `v1.3.1 → v1.3.2` and synced with Retrieval
  Extensions v1 addendum.
- Ubuntu 22.04 LTS added as a tested platform alongside Windows 11.

## [1.3.2] - 2026-04-30

Patch release fixing three connected bugs that prevented `n3mc` from
working in Claude Code's production bash subprocess even when interactive
smoke tests passed. No API changes, no schema changes.

### Fixed
- **PATH miss for `n3mc --search`**: Claude Code's bash subshell does not
  reliably include the Python `Scripts/` directory. Switched Active RAG
  rule and project permissions to `python -m n3memorycore.n3memory ...`
  as the canonical invocation form (python is always on PATH when n3mc
  is installed).
- **Backslash paths in hook commands on Windows**: `shutil.which()` returns
  `\`-separated paths, but Claude Code's bash interprets `\n`/`\t` as
  escape sequences, corrupting the path. Normalized via
  `pathlib.Path(...).as_posix()` for both the resolved exe and the
  `python -m` fallback.
- **Idempotency marker mismatch**: the dedupe marker `n3mc_hook`
  (underscore) never matched the resolved exe `n3mc-hook.EXE` (hyphen),
  causing each `n3mc --init` re-run to accumulate a duplicate hook entry.
  Markers now cover both hyphen and underscore forms.

### Tests
96 / 96 passing (unchanged).

## [1.3.1] - 2026-04-27

PyPI-readiness patch. Metadata-only change; no behavior, no API,
no file layout changes. Anyone already on v1.3.0 can stay on v1.3.0
without functional drawbacks — v1.3.1 only fixes packaging metadata
so the project is publishable to PyPI.

### Fixed
- **`pyproject.toml` license metadata** now matches the repository's
  `LICENSE` file. v1.3.0's `pyproject.toml` declared the project as
  MIT (both in `project.license` and in the trove classifier), while
  the actual `LICENSE` file is Apache 2.0. Without this fix,
  `pip install` would surface incorrect license information and PyPI
  would reject the upload (or display the wrong license to users).
  - `project.license`: `MIT` → `Apache-2.0`
  - classifier: `License :: OSI Approved :: MIT License` →
    `License :: OSI Approved :: Apache Software License`

### Tests
96 / 96 passing (unchanged from v1.3.0).

## [1.3.0] - 2026-04-27

Distribution release. The implementation is now `pip install`-able as a
proper Python package, the embedding model defaults to multilingual, and
data lives outside the repository so forks no longer ship anyone's personal
memory. The user-facing CLI surface is unchanged from v1.2.1; everything
new is opt-in or transparent after the documented migration steps.

### Added
- **`pip install` support** — `pyproject.toml` declares the project,
  `setuptools` finds the `n3memorycore` package automatically, and three
  console scripts are exposed: `n3mc`, `n3mc-hook`, `n3mc-stop-hook`.
  `pip install -e .` (editable) and `pip install .` (normal) both work
  from the repo root.
- **`n3mc --init` command** — single-shot setup that creates `~/.n3mc/`,
  writes `config.json` with auto-generated `owner_id` / `local_id`, and
  registers the `UserPromptSubmit` / `Stop` hooks in user-global
  `~/.claude/settings.json` pointing at the installed entry-point scripts.
  Idempotent — re-running replaces existing entries that reference our
  scripts (matched by script-name marker, not full path) instead of
  duplicating.
- **Multilingual default model** — `intfloat/multilingual-e5-base`
  (768-dim) replaces `intfloat/e5-base-v2`. Indexes Japanese, English,
  Chinese, Korean and ~100 other languages out of the box. Users who need
  higher precision in a single language can override via `embed_model`
  in `config.json` or the `$N3MC_EMBED_MODEL` environment variable; a new
  `~/.n3mc/.memory/vec_model.txt` marker records the model that built the
  on-disk vectors and `--repair` warns when the marker disagrees with
  current config (manual re-embed path documented in spec §3).
- **`embed_model` config field** — first-class user override for the
  embedding model, resolved at server startup with priority
  `config.json` → `$N3MC_EMBED_MODEL` → built-in default.
- **`paths.py` module** — centralises path resolution. `$N3MC_HOME`
  overrides the data root if `~/.n3mc/` is not where the user wants it.
- **Encoding regression suite restored** — `tests/test_hooks_encoding.py`
  rewritten for the new package layout (16 tests pinning surrogate
  stripping, SQLite acceptance, purify-applies-sanitization, and the
  cp932→utf-8 mojibake heuristic / recovery roundtrip).

### Changed (BREAKING — repository layout and data location)
- **Package layout**: code moved from root-level scripts (`n3memory.py`,
  `n3mc_hook.py`, `n3mc_stop_hook.py`, `core/`) into the lowercase
  `n3memorycore/` package. Imports are now package-relative
  (`from .core.database import ...`); the legacy `sys.path.insert(...)`
  hack at module top is removed. The server is launched as
  `python -m n3memorycore.n3memory --run-server` (file-path invocation
  no longer works because the relative imports require package context).
- **Data location**: persistent data moved from `<repo>/.memory/` and
  `<repo>/config.json` to `~/.n3mc/.memory/` and `~/.n3mc/config.json`.
  This means the repository can be `pip install`-ed without leaking
  per-user data into anyone else's checkout, and the same install
  serves all working directories. **Existing v1.2.x users must
  manually copy their old `.memory/n3memory.db` and `config.json` to
  the new location before upgrading.**
- **Vector model marker renamed**: `vec_e5v2_migrated` (empty marker)
  → `vec_model.txt` (records the embedding-model name in plain text).
  `--repair` now reads the marker and warns when it disagrees with
  `cfg['embed_model']` — search quality is degraded until the user
  rebuilds vectors against the new model. Auto re-embed is intentionally
  not triggered (can take many minutes on a large DB).
- **`@import` line in `.claude/CLAUDE.md`**: `--stop` now writes the
  **absolute path** to `~/.n3mc/.memory/memory_context.md` (resolved at
  hook execution time per machine). The old relative path
  `@../N3MemoryCore/.memory/memory_context.md` no longer makes sense
  because the data dir is outside the project tree. Migration: the
  relative form is detected and rewritten to the absolute form on the
  next `--stop` call.
- **Permission allow-list**: project `.claude/settings.json` permission
  patterns now reference the `n3mc` console script
  (`Bash(n3mc --search *)` etc.) instead of `Bash(python *n3memory.py* …)`.
- **README / spec restructured**: setup section now leads with two
  parallel paths (Path A: AI-Native regeneration; Path B: pip install).
  Path B includes a 5-step procedure (install → connect → verify →
  restart → confirm) and a dedicated troubleshooting section.

### Fixed
- **`init_db` order tolerance**: creating the `idx_memories_turn_id`
  index no longer fails when called against an old-schema DB that lacks
  the `turn_id` column. The index is created only after `migrate_schema`
  adds the column.
- **`strip_fts_punctuation` word boundary**: punctuation between word
  characters is now substituted with a single space, not deleted. This
  preserves the boundary so `Alpha-9` indexes as two tokens
  (`alpha` + `9`) and a query for just `Alpha` matches the record.
  Previously the dash was deleted, concatenating to `alpha9`, which
  required an exact-substring query to hit.
- **`cmd_repair` count surfacing**: the CLI now reads the HTTP
  `count` field from the `/repair` endpoint and prints
  `Repaired N record(s).` to stderr when any records were repaired.
  Previously the server-side stderr message was discarded by
  `subprocess.DEVNULL`, so `--repair` was completely silent on the
  client side regardless of how many records were re-indexed.
- **Repair-loop error visibility**: failures inside `cmd_hook_submit`'s
  pre-search `--repair` call are now logged via `logger.warning`
  instead of swallowed with `pass`, so degraded states are observable
  in the audit log.

### Restored from v1.2.1 (had been lost during the v1.3.0 refactor)
- `core/processor.sanitize_surrogates` — strips lone UTF-16 surrogates
  to prevent silent SQLite `UnicodeEncodeError` data loss on Windows
  subprocess pipes. Applied in `purify_text`, `_buffer_direct`, and
  the audit-log writers in both hook entry points.
- `run_mojibake_recovery` — one-time, idempotent (marker file
  `~/.n3mc/.memory/mojibake_recovered`) cp932→utf-8 roundtrip on
  existing rows from pre-1.2.0 installs. Prefixes recovered content
  with `[recovered] ` and resyncs FTS. Original timestamps are
  preserved so time-decay history is not zeroed. Invoked once at
  server startup (lifespan).

### Removed
- `tests/test_hooks_encoding.py` (old `sys.path` form) — replaced by
  the new package-relative version with the same coverage.
- Legacy root-level scripts (`n3memory.py`, `n3mc_hook.py`,
  `n3mc_stop_hook.py`, `core/`) — superseded by the `n3memorycore/`
  package.
- `<repo>/memory/` directory and the personal `n3memory.db` it
  contained — never appropriate to ship in a public repository.

### Migration from v1.2.x
1. Back up your existing data: copy `<old-repo>/.memory/n3memory.db`
   and `<old-repo>/config.json` aside.
2. `pip install -e .` (or `pip install .`) the new package.
3. `n3mc --init` to create `~/.n3mc/` and register the new hooks.
4. Move your backed-up files into `~/.n3mc/`:
   - `cp .memory/n3memory.db ~/.n3mc/.memory/n3memory.db`
   - `cp config.json ~/.n3mc/config.json`
5. Restart Claude Code (close every running session first — hooks
   are loaded at session start).
6. Run `n3mc --repair` once. If it warns about a model mismatch,
   either accept degraded search quality on old vectors or follow the
   "Switching to a language-specialised model" procedure in spec §3
   to rebuild vectors against the new default
   (`intfloat/multilingual-e5-base`).

### Tests
96 / 96 passing (80 baseline + 16 encoding regression).

## [1.2.1] - 2026-04-25

Maintenance release that completes the encoding-safety contract declared
in v1.2.0. The v1.2.0 tag shipped with the contract documented but several
of its safety features were missing from the binary; v1.2.1 brings the
implementation back into alignment with its own CHANGELOG.

### Added (restored from v1.2.0 CHANGELOG — were missing in v1.2.0 binary)
- `core/processor.sanitize_surrogates` — strips lone UTF-16 surrogates to
  prevent silent SQLite `UnicodeEncodeError` data loss on Windows
  subprocess pipes. Applied at every DB write entry point (`/buffer`,
  `_buffer_direct`, `cmd_hook_submit`, `--save-claude-turn`,
  `write_audit`).
- `run_mojibake_recovery` — one-time, idempotent (marker file)
  cp932 → utf-8 roundtrip on existing rows from pre-1.2.0 installs.
  Prefixes recovered content with `[recovered] ` and resyncs FTS.
  Original timestamps are preserved so time-decay history is not zeroed.
- `tests/test_hooks_encoding.py` — 13 regression tests pinning surrogate
  stripping, clean-Japanese passthrough, SQLite-accepts-sanitized, full
  hook roundtrips for both `UserPromptSubmit` and `Stop`, and mojibake
  heuristic + recovery.
- `scripts/smoke_ja.py` — Japanese encoding smoke test with `--quick`
  (<3s, `/health` + `/buffer` + `/search` roundtrip) and full mode
  (adds Stop-hook surrogate test + pytest encoding suite).

### Fixed (specification corrections, EN / JP)
- **FTS5 schema**: documented as **standalone** (drop
  `content='memories', content_rowid='rowid'`). External-content FTS5
  doesn't support the `DELETE FROM memories_fts WHERE rowid` pattern;
  literal-spec implementations corrupted the FTS index
  (`"database disk image is malformed"`) on first `--repair` /
  `delete_memory` call.
- **`b_local` Free contradiction**: §3 listed `b_local` mismatch=0.6
  while the same section's Identifiers Note declared `b_local` a Pro
  feature. Resolved in favor of the Note — Free always uses
  `b_local = 1.0`.
- **UTF-8 reconfigure scope**: spec only required reconfigure in
  `n3memory.py main()`. Hooks (`n3mc_hook.py`, `n3mc_stop_hook.py`)
  also read stdin; missing reconfigure silently mojibakes Japanese /
  em-dashes on Windows cp932 and persists corrupted bytes to DB. Spec
  now requires reconfigure at module top of every Python entry point.
- **Stop hook subprocess naming**: §5 said "Stop × 2 (buffer + stop)"
  without defining what "buffer" was. Documented `--save-claude-turn`
  as the canonical chunked-save subcommand and added it to §4.5.
- **`/search` failure → `memory_context.md` staleness**: spec didn't
  define failure-path behavior. `cmd_search` now MUST overwrite
  `memory_context.md` (and print to stdout) on every call, including
  empty-query and degraded states, so prior-turn results never leak
  into the next session via `@import`.
- **`--list` head clarification**: §6.2's "first 80 characters of
  content" was ambiguous (full content vs first line). Now explicit:
  `content[:80]` with newlines replaced by spaces, `agent_name=NULL`
  rendered as `-`, tab-separated layout.

### Changed (repo hygiene)
- `.gitignore` excludes `.claude/settings.local.json` (per-user Claude
  Code allow-list, never appropriate to commit).
- `.claude/CLAUDE.md`, `.claude/rules/n3mc-behavior.md`,
  `.claude/settings.json` committed as canonical scaffolding so a
  fresh fork has memory-context wiring active immediately.

### Migration
No manual migration. The mojibake recovery runs once on first server
start after upgrade; rewritten rows carry the `[recovered] ` prefix.
No schema changes, no config changes, no API changes.

### Tests
96 / 96 passing (83 baseline + 13 encoding regression).

## [1.2.0] - 2026-04-18

Reliability release focused on Windows + Japanese environments. All users on
Windows are **strongly encouraged** to upgrade — pre-1.2.0 builds silently
lost data in specific Japanese / cp932 code paths.

### Fixed
- **Windows cp932 lone-surrogate crash (data loss).** UTF-8 Japanese bytes
  arriving through subprocess stdin pipes could be decoded into lone
  `\udcXX` surrogate halves, which then crashed `sqlite3.execute` with
  `UnicodeEncodeError` on the `check_exact_duplicate` / `insert_memory`
  path. The entire Claude response was silently dropped — a direct violation
  of the complete-preservation contract.
  - Added `_sanitize_for_sqlite` in `n3memory.py` and `_sanitize_surrogates`
    in `core/processor.py`, applied at every DB write entry point
    (`/buffer`, `_buffer_direct`, `cmd_hook_submit`) and inside
    `purify` / `purify_text` for defense-in-depth.
- **Stop hook mojibake.** `n3mc_stop_hook.py` read stdin via
  `sys.stdin.read()`, which on Windows defaults to cp932 and misdecoded
  UTF-8 JSON payloads into mojibake (`縺`, `繧`, `菫`, `繝` …). Replaced
  with explicit `sys.stdin.buffer.read().decode("utf-8", errors="replace")`
  across all hook entry points.
- **Historical mojibake data.** Added a migration utility that detects
  pre-fix mojibake rows, performs a `cp932 → utf-8` roundtrip recovery
  (best-effort; lossy where `errors='replace'` had already destroyed bytes),
  prefixes recovered rows with `[recovered] `, and resyncs the FTS index.

### Added
- **`tests/test_hooks_encoding.py`** — 6 regression tests pinning the fixes:
  sanitizer unit tests (lone surrogate stripping, clean-Japanese
  preservation), SQLite-accepts-sanitized, and full hook round-trips for
  both `UserPromptSubmit` and `Stop`.
- **`scripts/smoke_ja.py`** — Encoding smoke-test with `--quick` mode
  (<3 s, `/health` + `/buffer` roundtrip) and full mode (adds surrogate
  Stop-hook test + pytest encoding suite).
- Specification files renamed from `v1.1.0` to `v1.2.0`:
  `N3MemoryCore_v1.2.0_Free_JP.md`, `N3MemoryCore_v1.2.0_Free_EN.md`.

### Migration notes
- No manual migration required. The historical mojibake recovery runs
  automatically on first startup after upgrade; rows that were rewritable
  will carry the `[recovered]` prefix.
- No schema changes, no config changes, no API changes.

### Upgrade instructions
Drop the updated `N3MemoryCore_v1.2.0_Free_*.md` into Claude Code and ask:
"Please apply this upgrade." Your existing DB will be carried over.

## [1.1.0] - earlier

- Renamed `agent_id` to `agent_name`.
- Added `server_host` / `bind_host` to `config.json` for network deployments.
