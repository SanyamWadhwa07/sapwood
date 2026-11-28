<p align="center"><img src="docs/assets/logo.svg" width="76" alt=""></p>
<h1 align="center">Sapwood</h1>
<p align="center">One memory for all your coding agents, kept as notes in your Obsidian vault.</p>
<p align="center"><a href="https://sapwood-memory.vercel.app">Website</a> &nbsp;&nbsp; <a href="#get-started-in-five-steps">Get started</a> &nbsp;&nbsp; <a href="#using-it-day-to-day">Day to day</a> &nbsp;&nbsp; <a href="#numbers">Numbers</a></p>

<p align="center"><a href="docs/assets/demo.mp4"><img src="docs/assets/demo.gif" width="760" alt="A real run: Codex writes a test that mocks Stripe; Claude Code saves a rule to Sapwood that payments tests use stripe-mock; a fresh Codex session reads that note and writes the test against stripe-mock on localhost:12111"></a></p>
<p align="center"><sub>A real run, trimmed: Codex mocks Stripe; Claude Code saves the team's rule once; a fresh Codex session reads the note and follows it. Click for the video with sound.</sub></p>

## The problem

You tell Claude Code "our payments tests use stripe-mock, never mock the Stripe SDK". The next day
Codex mocks the Stripe SDK anyway. Each tool keeps its own memory, and none of them can see the others'.

Sapwood gives them one memory: plain Markdown notes in an Obsidian vault on your machine. Teach any
connected agent once, and the others know it in their next session.

## How it works

1. **Every session starts with a short index.** About 600 tokens: the notes you pinned and the ones
   your agents used lately.
2. **Agents save what is worth keeping.** Say "remember that..." or correct them, and the agent writes
   a note to your vault.
3. **Matching notes arrive on their own.** Before your prompt reaches the agent, Sapwood adds the one
   or two notes that clearly match it. Most prompts match nothing and get nothing.
4. **Everything else is one search away.** Agents search the rest when they need it.
5. **Memory tidies itself.** Notes in use stay hot and in the index. Unused ones cool to warm, cold and
   archive, and topic hubs keep related notes together. An hourly job keeps the vault current even when no
   agent is running. Nothing is deleted, and no model is called.
6. **Rules stay apart from notes.** A rule is something you said must hold, like "payments tests use
   stripe-mock". Only you can make one, from your terminal, and every agent sees every rule at the start
   of every session. Everything else is a note an agent wrote down, and the index tells agents to check
   it against the code first.
7. **Untrusted notes wait for you.** A note an agent writes after reading a web page or an MCP tool is
   held back until you approve it.

## Get started in five steps

You need Python 3.8 or newer. Obsidian is optional; it is how you browse the notes.

**1. Install the skill**

```
npx skills add SanyamWadhwa07/sapwood
```

Or, in Claude Code: `/plugin marketplace add SanyamWadhwa07/sapwood`, then `/plugin install sapwood@sapwood`.
Or [download the skill](https://github.com/SanyamWadhwa07/sapwood/releases/latest/download/sapwood-skill.zip)
and unzip the `sapwood` folder into your agent's skills folder.

**2. Ask your agent to set it up**

Open Claude Code, Codex or Antigravity and type `set up sapwood`. The agent asks a few questions in
one message:

| It asks | You might answer |
|---|---|
| Where should memory live? | A new vault at `D:\Agent Memory`, or a `Sapwood` folder in a vault you already have |
| How often should it tidy up? | `daily` (or every `session`, `hourly`, or an interval such as `8h`) |
| Which theme and plugins, for a new vault? | `coder` (or `forest`, `paper`, `bare`, `none`) |
| Which tools should share it? | Claude Code, Codex and Antigravity |
| Point Claude Code's own memory folder at the vault? | Yes (recommended): every Claude Code project, in any folder, then reads and writes the same notes |

**3. Check the changes, then say yes**

The agent shows a diff of every file setup would change, such as your Claude Code settings and Codex
hooks, and the hourly tidy job it would add (Task Scheduler on Windows, cron on macOS and Linux).
Nothing is written until you say yes. Each file is backed up first, and uninstall removes exactly what
setup added.

**4. Start a new session**

Memory loads when a session starts, so open a new one in each tool. In Codex, approve Sapwood's hooks
once with `/hooks`. To check it works, ask the agent "what is in my Sapwood memory?", or run
`sapwood doctor` (see [the shortcut](#commands-you-might-run-yourself)).

**5. Bring your old memory (optional)**

Used Claude Code's memory before? Say "import my Claude Code memory into sapwood". The agent shows how
many notes it would copy and copies them when you agree. Your originals stay where they are.

## Using it day to day

You don't run anything. Work as usual:

- **Teach it once.** "Remember: we deploy Monday to Thursday, never on Friday." The agent saves a note.
  If every agent must follow it, make it a rule: `sapwood rule <name>`. `sapwood review` lists the notes
  agents saved from what you told them, so you can promote them in one go.
- **Use it anywhere.** Start a new session in Codex. It reads the same memory: a note saved lately is
  usually in its index from the first message, and the rest come up when it searches or when your
  prompt clearly matches one.
- **Ask what it knows.** "What do you remember about deploys?" The agent searches memory and opens the
  matching note.
- **Browse it in Obsidian.** Every note is a Markdown file you can read and edit. The graph colours
  notes by tier, `Sapwood.base` lists what is loaded now, and `Sapwood Activity.md` shows which agents
  used memory this week.
- **Let held notes in.** If an agent saved a note after reading a web page, it waits for you. Run
  `sapwood review` to see it and `sapwood approve <name>` to let agents use it. Only you can do this,
  from your own terminal.

## Commands you might run yourself

Agents run the memory commands on their own. These are for you. First, make a shortcut:

```bash
# macOS or Linux: add to ~/.zshrc or ~/.bashrc
alias sapwood="python3 ~/.sapwood/bin/sapwood.py"
```

```powershell
# Windows PowerShell: add to your $PROFILE
function sapwood { py -3 "$HOME\.sapwood\bin\sapwood.py" @args }
```

| To | Run |
|---|---|
| check that everything works | `sapwood doctor` |
| see notes waiting for you, then let one in | `sapwood review`, then `sapwood approve <name>` |
| make a note a rule every agent follows | `sapwood rule <name>` (undo: `sapwood unrule <name>`) |
| keep a note's full text loaded in every session | `sapwood pin <name>` (undo: `sapwood unpin <name>`) |
| look something up | `sapwood find "deploy days"`, then `sapwood get <name>` |
| see how much is stored | `sapwood stats` |
| connect Cursor, OpenCode, Claude Desktop or another MCP tool | `sapwood setup --harness mcp` prints the line to add |
| get nightly merge and contradiction proposals | `sapwood consolidate --backend codex --dry-run`, then `sapwood schedule --at 03:00 --yes` |
| disconnect a tool | `sapwood uninstall --harness codex --yes` (your notes stay) |
| stop the hourly tidy | `sapwood uninstall --harness schedule --yes` |

To update Sapwood, run `npx skills add SanyamWadhwa07/sapwood` again and ask your agent to "update sapwood".

## What is in the box

- **Plain notes.** One Markdown file per memory, with a few properties (kind, topics, tier). Claude
  Code's own memory files work as they are.
- **Search.** SQLite full-text search with stemming. With `pip install model2vec`, small CPU embeddings
  also match questions worded differently from the note.
- **Hooks in each tool.** Claude Code, Codex and Antigravity load the index at session start, count
  every read, and get matching notes with your prompt.
- **An MCP server** for every other tool: `find`, `get` and `add`, with the index as its instructions.
- **No duplicate pile-up.** Saving a note that repeats an existing one is refused, with the note to update.
- **An Obsidian view.** Each tier has its own colour in the graph (picked to stay apart for colour-blind
  readers too), and notes are grouped under topic hubs. Notes with no topics go under the word their
  file names share.
- **Consolidation, if you want it.** One nightly call on your Codex or Claude plan proposes merges and
  flags contradictions in an inbox note. Nothing changes until you tick it.
- **`doctor`.** Checks every part of the install, runs the hooks the way your tools will, lists links to
  notes that don't exist, and says what to fix.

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
| Notes written after a web or MCP read | 20 of 20 held back, across four ways of saving a note |
| Steering text inside a note | 10 of 10 caught in known phrasings, **0 of 10** when reworded; provenance is the real defence |
| Honest notes held back | 0 of 100 |
| Consolidation, one Codex call, synthetic | 5 of 5 duplicates and 3 of 3 contradictions found, no wrong proposals, about 16,800 tokens |

Caveats: the author wrote the recall questions after reading the notes' descriptions; embeddings lower
Recall@1 on keyword-style questions (95% to 80%); an end-to-end comparison of answer quality with and
without memory has not been run yet.

## How tiers work

| Tier | Rule | Loaded at session start |
|---|---|---|
| pinned | You pinned it with `sapwood pin` (pinned notes are rules) | Yes, in full |
| rule | You made it one with `sapwood rule`; never archived for disuse | One line, always |
| hot | Score of 0.5 or more, highest first, while the index fits its budget | One line with a link |
| warm | Score of 0.05 or more (one use about 30 days ago) | Counted under its topic |
| cold | Everything else | No; found by search |
| archive | Replaced by a newer note, or unused for 180 days | No; `find --all` |

Score is the sum over uses of `weight × 0.5 ^ (age in days / 7)`, where opening a note weighs 1 and
appearing in search results weighs 0.2. The tidy pass that applies these rules runs at session start and
from the hourly job, whenever your cadence has elapsed or a note has changed, under a lock, with no model
calls. Several agent sessions can run at once in different folders: a note one saves is handed to the
others when their prompt matches it, and is in every new session's index.
[`skills/sapwood/reference/`](skills/sapwood/reference) documents the note format, scoring, trust rules,
and exactly what each tool gets.

## Privacy and limits

Notes, the index and the usage log stay in your vault and in `~/.sapwood`. Nothing is sent anywhere
unless you turn on consolidation, which sends candidate notes (never held ones) to the model you
chose. Approving and pinning need a terminal, and an approval covers a note's text: if the note
changes, it goes back to untrusted. This protects against text injected through web pages and tools,
not against an agent you tell to edit Sapwood's own files in `~/.sapwood`. Codex runs new hooks only after you trust them in Codex, and its sandbox may ask before an agent
saves a note through the shell (the MCP server avoids that). Cursor and OpenCode work through the MCP
server or an AGENTS.md block; neither has been tested yet. Files attached with `@` in Claude Code are
read without a tool call, so those reads are not counted.

## Development

```
python -m unittest discover -s tests
```

Standard library only; CI runs on Linux, Windows and macOS with Python 3.8 to 3.13. The site lives in
`docs/` and the demo vault generator in `docs/demo/`.

## License

MIT
