# Notes, tiers and scoring

## Where things live

| Path | What |
|---|---|
| `<vault>/<folder>/notes/<name>.md` | One memory per file. The folder Claude Code's auto memory writes to after setup. |
| `<vault>/<folder>/notes/MEMORY.md` | The index every agent reads at session start. Generated; at most 2,500 characters (about 600 tokens) and 190 lines; `index_chars` in config.json changes it. |
| `<vault>/<folder>/topics/<topic>.md` | One hub per topic, linking its notes. A note without `topics` goes under the word its file name shares with the most other names (at least three notes). Generated. |
| `<vault>/<folder>/Sapwood Log.md` | Tier changes, quarantines and approvals, newest first. Notes are named, not linked, so the log stays out of the graph. |
| `<vault>/<folder>/Sapwood Activity.md` | The last 7 days: memory use by agent, most used notes, new notes, what waits for review. |
| `<vault>/<folder>/Sapwood Inbox.md` | Consolidation proposals, as checkboxes. |
| `<vault>/<folder>/Sapwood.base` | Obsidian Bases dashboard: Loaded now, All memory, Waiting for review. |
| `~/.sapwood/config.json` | Vault, folder, cadence, the command agents call, what is installed where. |
| `~/.sapwood/access.jsonl` | Append-only log of reads, writes and search hits. |
| `~/.sapwood/state.json`, `index.sqlite`, `vectors.npz` | Maintenance state, the search index, the optional embedding cache. |
| `~/.sapwood/bin/` | The installed scripts, so hooks have a stable path. |
| `~/.sapwood/backups/` | Every config file before setup or uninstall changed it. |

## Note format

Frontmatter is a superset of Claude Code's auto memory format, so native memory files work as they
are. Sapwood writes only `tier`, `trust`, `uses`, `last_used`, `flags` and `rule`, `scope` on a project
note an agent saves without one, and one kind of body edit: a `[[link]]` that uses another note's
`name` or alias instead of its file name becomes `[[file|name]]`, because Obsidian resolves links by
file name only. A note with no frontmatter gets a block for those keys. Every other line of a note is
left byte for byte.

```yaml
---
name: no-ai-in-commits
description: No AI co-author trailers in commits on the user's own repos
type: memory
kind: feedback          # user | feedback | project | reference
tier: hot               # pinned | hot | warm | cold | archive   (written by Sapwood)
trust: agent            # user | agent | quarantined             (written by Sapwood)
rule: true              # only when you ran `sapwood.py rule` on this text   (written by Sapwood)
topics: [git, open-source]
scope: D:/caught        # optional: the project folder this applies to
source: claude-code
created: 2026-11-26
updated: 2026-11-26
uses: 4                 # written by Sapwood
last_used: 2026-11-28   # written by Sapwood
supersedes: [old-note]  # optional
---
```

Native files keep `metadata.type`; Sapwood reads it as `kind`.

## Scoring

Every read, write and `get` of a note counts 1.0; appearing in `find` results counts 0.2. Each event
decays by half every 7 days (`half_life_days`). A note's score is the sum:

    score = Σ weight × 0.5 ^ (age_in_days / 7)

| Tier | Rule | In `MEMORY.md` |
|---|---|---|
| pinned | Pinned by the user with `sapwood.py pin` | Full text (first 400 characters) |
| hot | Score ≥ 0.5, ranked by score, added while the index stays under budget (at most 40) | One line with a link |
| warm | Score ≥ 0.05 (one use about 30 days ago) | Counted under its topic |
| cold | Everything else | No; found by search |
| archive | Superseded by another note, or no use for 180 days | No; `find --all` |

Nothing is deleted. A cold note comes back to hot as soon as agents use it again.

## Rules and notes

A rule is something the user said must hold ("payments tests use stripe-mock"). A note is something an
agent wrote down: a fact it found, or what it understood the user to say. Mixing the two lets an
agent's guess act like an instruction, so they are kept apart:

- Only `sapwood.py rule <name>` (or `pin`, since pinned notes are rules), run by the user in a
  terminal, makes a rule. The approval holds a hash of the text: if the note changes, it stops being a
  rule. An agent that sets `rule: true` itself is undone by the hooks and by maintenance.
- `MEMORY.md` lists every rule in a `## Rules` section in every session, above the hot notes, and tells
  agents that rules were set by the user and everything else is data to check against the code.
- Rules are never archived for disuse. `get` labels each note as a rule, approved, or written by an
  agent; `find` marks rules.
- `review` lists notes agents saved from what the user told them (`kind: feedback` or `user`) as
  candidates to promote.

## Trust

- `agent`: written by an agent in a session that read no web or MCP content.
- `quarantined` (held): tripped the secret scan or the injection scan, or changed while a session that
  had used a web, browser or MCP tool ran a tool that can write (a shell command, a file write, `add`),
  however it was written. The window is that one call, so a note another session saves at that moment
  is held too. The Claude desktop app's own interface tools (task list, chapters, panes, settings)
  don't count as outside content; its PR, connector and transcript tools do. Lines added to `MEMORY.md` in such a session
  become held notes. Never in `MEMORY.md` or any injected context, topics included; `get` prints a
  warning. Each hold is a file in `~/.sapwood/held/`, so editing the note's `trust:` line does not
  release it; only `approve` does.
- `user`: approved or pinned with `sapwood.py approve` / `pin`, which refuse to run without a terminal.
  The approval is a file in `~/.sapwood/approved/` holding a hash of the note's description and body.
  A note that claims `trust: user` or `tier: pinned` without a matching approval, or that changed after
  it was approved, is reset at the next maintenance, and the hooks reset it when an agent writes it.
  This guards against injected text, not against an agent told to edit `~/.sapwood` itself.

## Maintenance

`maintain` runs at session start, and from an hourly job setup adds (Task Scheduler on Windows, a
crontab line elsewhere), when the cadence has elapsed (`session`, `hourly`, `daily`, or an interval such as `8h`)
or a note changed since the last pass, so a note one agent saves is in the next session's index everywhere. It runs under a
lock so agents running at once do not collide. It turns lines added to `MEMORY.md` by hand or by an
agent into notes, rewrites links by name to file names, rescans changed notes, rescores, rewrites
changed tiers, regenerates `MEMORY.md` and the hubs, counts links to notes that don't exist
(`doctor` lists them), rebuilds the search index, and prunes access events older than 180 days
(their counts are kept). It makes no model calls.
