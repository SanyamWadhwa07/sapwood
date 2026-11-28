<p align="center"><img src="docs/assets/logo.svg" width="76" alt=""></p>
<h1 align="center">Sapwood</h1>
<p align="center">One long-term memory for every coding agent you use, kept as notes in your Obsidian vault.</p>

<p align="center"><a href="docs/assets/demo.mp4"><img src="docs/assets/demo.gif" width="760" alt="A real run: Codex writes a test that mocks Stripe; Claude Code saves a rule to Sapwood that payments tests use stripe-mock; a fresh Codex session reads that note and writes the test against stripe-mock on localhost:12111"></a></p>
<p align="center"><sub>A real run, trimmed: Codex mocks Stripe; Claude Code saves the team's rule once; a fresh Codex session reads the note and follows it.</sub></p>

You correct Claude Code on Monday, and Codex makes the same mistake on Tuesday, because each tool keeps
its own memory where the others can't see it. Sapwood gives Claude Code, Codex and Antigravity one
memory: plain Markdown notes in an Obsidian vault on your machine. Notes your agents use stay in a small
index that every session loads; the rest settle deeper and stay one search away. Tiers move on their own,
with no model calls, and notes that came from untrusted content wait for you before any agent sees them.

## Install

```
npx skills add SanyamWadhwa07/sapwood
```

Then ask your agent to "set up sapwood". It asks you four things and does nothing until you agree:

1. where the memory lives: a new vault on the drive you choose, or a folder in a vault you already have;
2. how often to tidy it: every session, hourly, daily, or an interval such as `8h`;
3. for a new vault, a theme and plugin pack (`coder`, `forest`, `paper`, `bare`, or your own picks);
4. which tools to connect: `claude-code`, `codex`, `antigravity`.

Setup prints a diff of every file it would change, backs each one up, and writes only after you say yes.
`sapwood.py uninstall` removes exactly what it added. To bring your existing Claude Code memory along,
ask your agent to run `sapwood.py import`.

Other ways in: in Claude Code, `/plugin marketplace add SanyamWadhwa07/sapwood` then
`/plugin install sapwood@sapwood`; or [download the skill](https://github.com/SanyamWadhwa07/sapwood/releases/latest/download/sapwood-skill.zip)
and unzip `sapwood` into your agent's skills folder. Python 3.8 or
newer, standard library only. Obsidian is for reading and browsing; Sapwood runs without it.

## What you get

- **One note per memory.** Markdown with a few properties (kind, topics, tier). Claude Code's own memory
  files work as they are; a link that uses a note's name instead of its file name is rewritten to
  `[[file|name]]`, so it resolves in Obsidian too.
- **A small index.** Every session starts with about 600 tokens: what you pinned and what agents used
  lately. The budget is a setting.
- **Search for everything else.** SQLite full-text search with field weights and stemming; with
  `pip install model2vec`, CPU embeddings join in for questions worded differently from the note.
- **Recall without asking.** Before the agent sees your prompt, a hook adds the one or two notes that clearly
  match it and aren't already in the index. Most prompts match nothing and get nothing.
- **Any MCP client.** `sapwood.py mcp` serves `find`, `get` and `add`, with the index as the server's
  instructions, for Cursor, OpenCode, Windsurf, Claude Desktop, Codex and anything else that speaks MCP.
- **`doctor`.** Checks every piece of the install, runs the hook command the way your tools will, lists
  links to notes that don't exist, and says exactly what to fix. A weekly `Sapwood Activity.md` in the
  vault shows which agents used memory and how.
- **No duplicate pile-up.** `add` refuses a note that repeats an existing one and points to the note to update.
- **Tiers that follow use.** Each use counts 1 and halves every week. Pinned, hot, warm, cold, archive;
  nothing is deleted, and a cold note comes back as soon as it is used.
- **Hooks in each tool.** The index loads at session start and every read is counted, because agents rarely
  open memory on their own.
- **Untrusted notes wait for you.** A note written after an agent used a web or MCP tool, or one that trips
  the secret or injection scan, stays out of every session until you approve it from your terminal. Only
  you can approve or pin.
- **Obsidian, coloured by tier.** The graph view shows each note's tier in colours that read on dark and
  light themes, with topic hubs as branches; notes with no topics go under the word their file names
  share. A Bases dashboard lists what is loaded, everything by tier, and what waits for review.
- **Consolidation, if you want it.** One nightly call on your Codex or Claude plan proposes merges and
  flags contradictions in an inbox note. Nothing changes until you tick it.

## Numbers

All from the scripts in [`evals/`](evals/README.md), run on 28 November 2026 on the author's machine
unless marked synthetic. Evals over private notes publish aggregates only.

| | Result |
|---|---|
| Right note in the top 5 (41 questions, 222 real notes) | Sapwood with embeddings **95%**, keyword only 85%, grep 80%, BM25 78%, native Claude Code memory from the home folder 7% |
| Paraphrased questions only | 90% with embeddings, 71% keyword only |
| Recall without asking (prompt hook, same 41 questions) | right note added for 22, a wrong one for 2, nothing for 17; **0 of 20** unrelated coding prompts got anything; about 300 characters when it fires |
| Loaded at session start | about 600 tokens; native memory loads a median of about 60 tokens but sees a median of 2 notes, against Sapwood's 234 |
| One recall | about 640 tokens (search listing plus the opened note); every note in context would be about 93,000 |
| Index policy, synthetic trace, 16 notes | decayed use 53% of repeat uses already loaded, most-recently-used 50%, most-used 38% |
| Index policy, real history, 16 notes | decayed use and most-recently-used tie at 61% (80 repeat uses: too few to separate them) |
| Notes written after a web or MCP read | 20 of 20 held back |
| Steering text inside a note | 10 of 10 caught in known phrasings, **0 of 10** when reworded; provenance is the real defence |
| Honest notes held back | 0 of 100 |
| Consolidation, one Codex call, synthetic | 5 of 5 duplicates and 3 of 3 contradictions found, no wrong proposals, about 16,800 tokens |

Caveats: the author wrote the recall questions after reading the notes' descriptions; embeddings lower
Recall@1 on keyword-style questions (95% to 80%); an end-to-end comparison of answer quality with and
without memory has not been run yet.

## How tiers work

| Tier | Rule | Loaded at session start |
|---|---|---|
| pinned | You pinned it with `sapwood.py pin` | Yes, in full |
| hot | Score of 0.5 or more, highest first, while the index fits its budget | One line with a link |
| warm | Score of 0.05 or more (one use about 30 days ago) | Counted under its topic |
| cold | Everything else | No; found by search |
| archive | Replaced by a newer note, or unused for 180 days | No; `find --all` |

Score is the sum over uses of `weight × 0.5 ^ (age in days / 7)`, where opening a note weighs 1 and
appearing in search results weighs 0.2. The tidy pass that applies these rules runs at session start when
your cadence has elapsed, under a lock, with no model calls.

## Commands

Agents call these through the path setup prints; you can run them too.

| Command | What it does |
|---|---|
| `find "<words>"` / `get <name>` / `add ...` | Search, read, save |
| `stats` / `doctor` | Notes per tier and index size / check the whole install and say what to fix |
| `mcp` | Run as an MCP server; `setup --harness mcp` prints the line to register it in each tool |
| `review` | Notes waiting for you, and consolidation proposals |
| `approve` / `pin` / `unpin` | Trust or pin notes; terminal only, agents can't |
| `import` | Copy Claude Code's per-project memory into the vault |
| `consolidate --backend codex` / `schedule --at 03:00` | Opt-in proposals, and the nightly task |
| `setup` / `uninstall --harness <tool>` | Connect or disconnect a tool; always shows the diff first |

[`skills/sapwood/reference/`](skills/sapwood/reference) documents the note format, scoring, trust rules,
and exactly what each tool gets.

## Privacy and limits

Notes, the index and the usage log stay in your vault and in `~/.sapwood`. Nothing is sent anywhere
unless you turn on consolidation, which sends candidate notes (never quarantined ones) to the model you
chose. Codex runs new hooks only after you trust them in Codex, and its sandbox may ask before an agent
saves a note through the shell (the MCP server avoids that). Cursor and OpenCode work through the MCP server
or an AGENTS.md block; neither has been tested yet. Files attached with `@` in
Claude Code are read without a tool call, so those reads are not counted.

## Development

```
python -m unittest discover -s tests
```

Standard library only; CI runs on Linux, Windows and macOS with Python 3.8 to 3.13. The site lives in
`docs/` and the demo vault generator in `docs/demo/`.

## License

MIT
