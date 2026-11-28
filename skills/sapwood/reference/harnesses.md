# What setup installs in each tool

Setup prints a diff for every file below and writes only with `--yes`. Each file is backed up to
`~/.sapwood/backups/` first. `uninstall --harness <tool> --yes` removes exactly these entries and
restores a previous `autoMemoryDirectory`; files Sapwood created are deleted, others are kept.

## Claude Code

`$CLAUDE_CONFIG_DIR/settings.json`, or `~/.claude/settings.json`:

- `autoMemoryDirectory` → `<vault>/<folder>/notes`. Claude Code then writes its own memory files into
  the vault and loads `MEMORY.md` from there in every project, so the index is loaded once, natively.
- `SessionStart` hook: runs maintenance when due and adds a short "This project" block (notes scoped
  to the folder Claude Code was started in, at most 1,500 characters).
- `UserPromptSubmit` hook: adds the one or two notes that clearly match the prompt (BM25 score of at
  least 12, two or more shared words, not already in the index); most prompts get nothing. Turn it off
  with `"auto_recall": false` in `~/.sapwood/config.json`, or tune `recall_min_score`.
- `PostToolUse` hook (in the background) on `Read`, `Write`, `Edit`, `MultiEdit`, `NotebookEdit`,
  `Bash`, `PowerShell`, `WebFetch`, `WebSearch` and MCP tools: logs which notes were read or written,
  marks sessions that used web or MCP tools, and quarantines notes written in them.

Limits: files attached with `@` are read without a tool call, so those reads are not counted.

## Codex

- `~/.codex/hooks.json` (or `$CODEX_HOME/hooks.json`): `SessionStart` prints `MEMORY.md` (with
  absolute links) and the project block as developer context; `UserPromptSubmit` adds matching notes
  as above; `PostToolUse` runs in the background on every tool and finds note paths in shell commands
  and patches.
- `~/.codex/AGENTS.md`: a short marked block pointing at the index, for sessions before the hooks are
  trusted.

Codex runs new hooks only after you review and trust them once in Codex.

## Antigravity

- `~/.gemini/config/hooks.json`, under a top-level `sapwood` key: `SessionStart` injects the index
  through `injectSteps`; `PostToolUse` on `view_file`, `write_to_file`, `replace_file_content`,
  `multi_replace_file_content`, `run_command`, `read_url_content`, `search_web`, browser and MCP tools.
- `~/.gemini/GEMINI.md`: the same marked pointer block (global rules are always loaded).

## MCP (any client)

`sapwood.py mcp` is a stdio MCP server with three tools, `find`, `get` and `add`, and the index as its
`instructions`, which most clients put in the system prompt. It runs outside an agent's sandbox, so saving
works where shell writes are blocked. `setup --harness mcp` prints how to register it; setup never edits
these configs itself:

- Codex: `codex mcp add sapwood -- <python> ~/.sapwood/bin/sapwood.py mcp`
- Claude Code: `claude mcp add --scope user sapwood -- <python> ~/.sapwood/bin/sapwood.py mcp`
- Cursor, Windsurf, Claude Desktop, Antigravity: an `mcpServers` entry with that command and args.

Sapwood's own MCP tools never mark a session as having read external content, and a note added through
them in a session that did is still quarantined.

## Any other tool (Cursor, OpenCode, ...): untested

`setup --harness agents-md` prints the pointer block to paste into that tool's `AGENTS.md` or rules
file. The agent then reads `MEMORY.md` and calls `find`, `get` and `add` itself. Reads are not
counted without hooks, so tiers move only on `get` and `add`.

## Obsidian

`<vault>/.obsidian/graph.json`: seven colour groups, scoped to Sapwood's folder and placed before
any groups you already have: quarantined (pink), rules and pinned notes (violet), hot (green), warm (orange), cold
(blue), archive (grey), topic hubs (brown). The colours were picked to stay apart for colour-blind
readers too, on dark and light themes. If Obsidian is open while setup writes this file, close
and reopen the graph, or re-run setup after closing Obsidian, because the app may write its own copy
on exit.
