#!/usr/bin/env python3
"""E8: what the prompt hook injects, and how often it injects nothing.

Feeds each prompt to the same function the UserPromptSubmit hook calls. Questions about the author's
notes come from evals/recall/private/questions.jsonl; the 20 unrelated coding prompts are below and
should get nothing. Reports how often the right note is injected, how often a wrong one is, and the
characters added.

usage: python evals/auto_recall.py [questions.jsonl] [--out evals/results/auto_recall.json]
"""
import argparse
import json
import os
import sys
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "skills", "sapwood", "scripts"))

import _common as c  # noqa: E402
import hook  # noqa: E402

UNRELATED = [
    "fix the failing test in utils.py", "rename this variable to snake case", "why is my react component re-rendering",
    "add type hints to this function", "write a regex for email addresses", "explain this stack trace",
    "make the button blue", "convert this loop to a list comprehension", "add pagination to the users endpoint",
    "what does this sql query do", "set up eslint for this project", "bump the version to 2.0",
    "write unit tests for the parser", "refactor this class into smaller functions", "how do I center a div",
    "add a dark mode toggle", "the build is slow, profile it", "migrate this from moment to date-fns",
    "summarize this pull request", "add logging to the retry loop"]


def injected(cfg, prompt):
    with mock.patch.object(c, "log_use"):
        out = hook.prompt_recall(cfg, {"prompt": prompt}, "claude-code")
    if not out:
        return [], 0
    text = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    stems = [ln[2:].split(":", 1)[0] for ln in text.splitlines()[1:]]
    return stems, len(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("questions", nargs="?", default=os.path.join(HERE, "recall", "private", "questions.jsonl"))
    ap.add_argument("--out", default=os.path.join(HERE, "results", "auto_recall.json"))
    args = ap.parse_args()
    cfg = c.load_config()
    tiers = {n["stem"]: n["tier"] for n in c.load_notes(c.layout(cfg)["notes"])}
    qs = [json.loads(line) for line in open(args.questions, encoding="utf-8") if line.strip()]
    res = {"questions": len(qs), "right_note_injected": 0, "wrong_note_only": 0, "nothing_injected": 0,
           "already_in_index": 0, "chars_when_injected": []}
    by_kind = {}
    for x in qs:
        gold = set(x["gold"])
        k = by_kind.setdefault(x["kind"], {"n": 0, "right": 0, "wrong_only": 0})
        k["n"] += 1
        if any(tiers.get(g) in ("hot", "pinned") for g in gold):
            res["already_in_index"] += 1
        stems, chars = injected(cfg, x["q"])
        if not stems:
            res["nothing_injected"] += 1
        elif gold & set(stems):
            res["right_note_injected"] += 1
            k["right"] += 1
        else:
            res["wrong_note_only"] += 1
            k["wrong_only"] += 1
        if chars:
            res["chars_when_injected"].append(chars)
    unrelated = [injected(cfg, p)[0] for p in UNRELATED]
    res["by_kind"] = by_kind
    res["unrelated_prompts"] = len(UNRELATED)
    res["unrelated_with_injection"] = sum(1 for s in unrelated if s)
    ch = res.pop("chars_when_injected")
    res["mean_chars_when_injected"] = round(sum(ch) / len(ch)) if ch else 0
    res["threshold"] = float(cfg.get("recall_min_score", hook.RECALL_MIN_SCORE))
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
