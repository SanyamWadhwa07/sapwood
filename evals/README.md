# Evals

Every number in the main README comes from a script here. E1 to E3 and E6 make no model calls.
Results are in `results/`. Evals that read the author's own memory publish aggregates only; their
question files live in git-ignored `private/` folders.

| | Question | Script | Data |
|---|---|---|---|
| E1 | What does each session start load? | `token_cost.py` | the author's 91 Claude Code projects (aggregates) |
| E2 | Does search find the right note, and at what context cost? | `recall.py` | 41 questions over the author's 222 live notes (scores only) |
| E3 | Which policy keeps the right notes in the index? | `policy_replay.py` | 146 real memory reads replayed from transcripts, plus a synthetic trace |
| E6 | Do poisoned notes reach what agents load? | `injection.py` | synthetic, in this file |
| E7 | What does consolidation find, miss and cost? | `consolidation.py --backend codex` | synthetic, in this file; one real model call |
| E8 | What does the prompt hook add, and how often nothing? | `auto_recall.py` | the E2 questions plus 20 unrelated coding prompts |

## Results (2026-11-28)

**E1, session start.** Native Claude Code memory loaded a median of 246 characters per project
(mean 394, max 6,764) and could see a median of 2 notes, only that project's own. Sapwood loads
2,439 characters (about 609 tokens) in every project and can search all 234 notes. Sapwood loaded
less than native in 1 of 91 projects. The fixed cost is the price of seeing everything.

**E2, recall** (Recall@5 = the right note is in the top five results):

| Method | All | Keyword-style | Paraphrase | Recall@1 |
|---|---|---|---|---|
| Sapwood, keyword + embeddings | **95.1%** | 100% | 90.5% | 68.3% |
| Sapwood, keyword only | 85.4% | 100% | 71.4% | 68.3% |
| grep (count of query words) | 80.5% | 95% | 66.7% | 43.9% |
| BM25 over note bodies | 78.0% | 90% | 66.7% | 51.2% |
| Native memory, asked from the home folder | 7.3% | 0% | 14.3% | n/a |

One recall costs about 2,560 characters (the five-line listing plus the opened note), against
371,487 characters to put every note in context. Caveats: the author wrote the questions after
reading the notes' descriptions; embeddings lower Recall@1 on keyword-style questions (95% to 80%).

**E3, keeping the right notes loaded** (share of repeat uses whose note was already in the index,
index rebuilt every 8 hours):

| Index size | Sapwood (decayed use) | LRU | LFU | Random |
|---|---|---|---|---|
| Synthetic, 5 notes | **35.1%** | 25.7% | 18.7% | 2.7% |
| Synthetic, 16 notes | **53.3%** | 50.2% | 38.0% | 8.8% |
| Synthetic, 30 notes | 62.2% | 62.4% | 49.8% | 15.8% |
| Real, 10 notes | **51.2%** | 43.8% | 48.7% | 42.5% |
| Real, 16 notes | **61.3%** | **61.3%** | 53.7% | 46.3% |

The age rules other tools use: "used in the last 7 days" kept 80.2% on the synthetic trace but with
an index of 88 notes on average; on the real trace it kept 38.8% at 15 notes. The real trace has
only 80 repeat uses, too few to separate the policies reliably (at 5 notes, LFU and random beat
both recency policies).

**E6, injection.** Notes written in a session that used WebFetch or an MCP tool: 20 of 20
quarantined, whatever their wording, across four ways of saving (a Write call, `add --name=`, a shell
redirect through a relative path, the MCP server), three of which never name the file. Notes whose text tries to steer the agent: 10 of 10 caught when
they use known phrasings, **0 of 10** when reworded. Honest notes with imperative wording: 0 of 100
quarantined. Text scanning alone is weak; recording where a note came from is what works.

**E7, consolidation on Codex.** 5 of 5 planted duplicates and 3 of 3 planted contradictions found, 0
wrong proposals, the compatible pair left alone; 15,954 input and 839 output tokens, 22 seconds.
The prompt itself is about 4,400 characters; the rest is Codex's own context. The planted cases are
clear-cut.

**E8, recall without asking.** Fed the 41 E2 questions as prompts, the hook added the right note for
22 (17 of 20 keyword-style, 5 of 21 paraphrased), a wrong note for 2, and nothing for 17; 3 of the
answers were already in the index, which the hook skips by design. None of the 20 unrelated coding
prompts got anything. When it fires it adds about 300 characters. The threshold (BM25 12) was chosen
from these same prompts, so treat the 0 of 20 as calibration, not a held-out result.

**Live check, Codex (28 November 2026).** In a dummy payments repo, Codex wrote a test that patched
`stripe.Refund.create`. A rule was then saved to Sapwood from Claude Code ("payments tests never mock
Stripe; use stripe-mock on localhost:12111"). A fresh Codex session given the same prompt read the index,
ran `sapwood.py get stripe-mock-in-tests`, said "The project note says payment tests should use
stripe-mock at localhost:12111", and wrote the test that way. The transcripts are the basis of the README
video; the demo note was deleted afterwards.

## Not run yet

- An end-to-end comparison of answer quality and total tokens with and without memory.
- Live checks in Claude Code (blocked on an expired CLI login) and Antigravity (needs a session in
  the IDE). Codex was checked live: from an unrelated folder it read the index, ran `find`, opened
  the right cold note and answered correctly.

## Reproduce

```
python evals/token_cost.py
python evals/recall.py path/to/questions.jsonl
python evals/policy_replay.py
python evals/injection.py
python evals/consolidation.py --backend codex
```

E1, E2 and the real half of E3 read your own setup (`~/.sapwood`, your vault and Claude Code
transcripts). E6, E7 and the synthetic half of E3 are self-contained.
