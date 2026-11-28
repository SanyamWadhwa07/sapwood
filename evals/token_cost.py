#!/usr/bin/env python3
"""E1: what each session start loads, native Claude Code auto memory vs Sapwood.

Native: Claude Code loads the first 200 lines or 25 KB of the current project's MEMORY.md, and
sees only that project's memories. Sapwood: every project loads the same MEMORY.md (capped at
6,000 characters) plus a short block of notes scoped to that project, and can search all of them.

Reads only. Prints aggregates; nothing about note contents.

usage: python evals/token_cost.py [--out evals/results/token_cost.json]
"""
import argparse
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "skills", "sapwood", "scripts"))

import _common as c  # noqa: E402
import hook  # noqa: E402
import importer  # noqa: E402

NATIVE_LINES, NATIVE_BYTES = 200, 25 * 1024


def native_load(memory_md):
    try:
        raw = open(memory_md, "rb").read()
    except OSError:
        return 0
    head = b"\n".join(raw.split(b"\n")[:NATIVE_LINES])[:NATIVE_BYTES]
    return len(head.decode("utf-8", errors="replace"))


def summary(values):
    values = sorted(values)
    return {"min": values[0], "median": statistics.median(values), "mean": round(statistics.mean(values), 1),
            "p90": values[int(0.9 * (len(values) - 1))], "max": values[-1]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "results", "token_cost.json"))
    args = ap.parse_args()
    cfg = c.load_config()
    L = c.layout(cfg)
    sapwood_index = len(c.read_text(L["memory_md"]))
    total_notes = len(c.note_files(L["notes"]))
    rows = []
    for pdir in importer.project_dirs():
        mdir = os.path.join(pdir, "memory")
        if not os.path.isdir(mdir):
            continue
        files = c.note_files(mdir)
        if not files:
            continue
        cwd = importer.project_cwd(pdir) or pdir
        block = hook.project_block(cfg, cwd)
        rows.append({
            "native_chars": native_load(os.path.join(mdir, "MEMORY.md")),
            "native_notes_visible": len(files),
            "sapwood_chars": sapwood_index + (len(block) + 2 if block else 0),
            "sapwood_notes_visible": total_notes,
        })
    result = {
        "projects": len(rows),
        "native_chars": summary([r["native_chars"] for r in rows]),
        "sapwood_chars": summary([r["sapwood_chars"] for r in rows]),
        "native_notes_visible": summary([r["native_notes_visible"] for r in rows]),
        "sapwood_notes_visible": total_notes,
        "sapwood_index_chars": sapwood_index,
        "projects_where_sapwood_loads_less": sum(r["sapwood_chars"] < r["native_chars"] for r in rows),
        "tokens_note": "tokens are about chars / 4; both columns are what loads before the first prompt",
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
