#!/usr/bin/env python3
"""E2: does search find the right note, and what does that cost in context?

Questions are JSONL lines {"q", "gold": [note names, any one counts], "kind": "keyword"|"paraphrase"}.
Questions about the author's own vault live in evals/recall/private/ (git-ignored); only the scores
are published.

Methods:
  sapwood-keyword   Sapwood's find: SQLite FTS5, BM25 with field weights, porter stemming
  sapwood-hybrid    the same fused with model2vec embeddings by reciprocal rank (needs model2vec)
  bm25-body         plain BM25 over note bodies only, no field weights, no stemming
  grep              notes ranked by how many query words they contain
  native-home       Claude Code auto memory from the home folder: no search; it can answer only
                    if the note is one of that project's own memory files

usage: python evals/recall.py [questions.jsonl] [--out evals/results/recall.json]
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "skills", "sapwood", "scripts"))

import _common as c  # noqa: E402
import search  # noqa: E402

K = 5


def words(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1 and w not in search.STOP]


def bm25_body(q, notes, k1=1.2, b=0.75):
    docs = [(n["stem"], words(n["body"])) for n in notes]
    avg = sum(len(d) for _, d in docs) / len(docs)
    qs = set(words(q))
    df = {t: sum(1 for _, d in docs if t in d) for t in qs}
    scored = []
    for stem, d in docs:
        s = 0.0
        for t in qs:
            f = d.count(t)
            if f:
                idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(d) / avg))
        if s > 0:
            scored.append((s, stem))
    return [stem for _, stem in sorted(scored, reverse=True)[:K]]


def grep(q, notes):
    qs = set(words(q))
    scored = []
    for n in notes:
        text = set(words(n["stem"] + " " + n["description"] + " " + n["body"]))
        hits = len(qs & text)
        if hits:
            scored.append((hits, n["stem"]))
    return [stem for _, stem in sorted(scored, key=lambda p: (-p[0], p[1]))[:K]]


def metrics(ranked, gold):
    rank = next((i + 1 for i, s in enumerate(ranked[:K]) if s in gold), None)
    return {"r1": rank == 1, "r5": rank is not None, "mrr": 1.0 / rank if rank else 0.0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("questions", nargs="?", default=os.path.join(HERE, "recall", "private", "questions.jsonl"))
    ap.add_argument("--out", default=os.path.join(HERE, "results", "recall.json"))
    args = ap.parse_args()
    cfg = c.load_config()
    notes = [n for n in c.load_notes(c.layout(cfg)["notes"]) if n["tier"] != "archive"]
    by_stem = {n["stem"]: n for n in notes}
    home = os.path.normcase(os.path.expanduser("~"))
    home_notes = {n["stem"] for n in notes
                  if os.path.normcase(str(n["meta"].get("imported_from") or "")).replace("/", os.sep)
                  .startswith(os.path.join(home, ".claude"))
                  and re.search(r"projects[\\/]c--users-asus[\\/]memory", str(n["meta"].get("imported_from") or "").lower())}
    qs = [json.loads(line) for line in open(args.questions, encoding="utf-8") if line.strip()]
    hybrid_ok = search.model() is not None
    methods = {
        "sapwood-keyword": lambda q: [r["stem"] for r in search.find(cfg, q, limit=K, mode="keyword")],
        "bm25-body": lambda q: bm25_body(q, notes),
        "grep": lambda q: grep(q, notes),
    }
    if hybrid_ok:
        methods["sapwood-hybrid"] = lambda q: [r["stem"] for r in search.find(cfg, q, limit=K)]
    results = {}
    for name, fn in methods.items():
        rows = [dict(metrics(fn(x["q"]), set(x["gold"])), kind=x["kind"]) for x in qs]
        results[name] = summarise(rows)
    native_rows = [dict(r1=False, r5=bool(set(x["gold"]) & home_notes), mrr=0.0, kind=x["kind"]) for x in qs]
    results["native-home"] = summarise(native_rows)
    # context cost of one recall: the find listing plus opening the top note
    find_chars = [len("\n".join("%s | %s | %s" % (r["stem"], r["tier"], r["description"])
                                for r in search.find(cfg, x["q"], limit=K, mode="keyword"))) for x in qs]
    top = [search.find(cfg, x["q"], limit=1, mode="keyword") for x in qs]
    open_chars = [len(by_stem[t[0]["stem"]]["body"]) if t and t[0]["stem"] in by_stem else 0 for t in top]
    out = {"questions": len(qs), "by_kind": {k: sum(1 for x in qs if x["kind"] == k) for k in ("keyword", "paraphrase")},
           "notes_searched": len(notes), "results": results,
           "context_chars_per_recall": {"find_listing_mean": round(sum(find_chars) / len(qs)),
                                        "open_top_note_mean": round(sum(open_chars) / len(qs)),
                                        "all_notes_dump": sum(len(n["body"]) for n in notes)}}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


def summarise(rows):
    def agg(rs):
        n = len(rs) or 1
        return {"recall@1": round(sum(r["r1"] for r in rs) / n, 3), "recall@5": round(sum(r["r5"] for r in rs) / n, 3),
                "mrr@5": round(sum(r["mrr"] for r in rs) / n, 3)}
    return {"all": agg(rows), "keyword": agg([r for r in rows if r["kind"] == "keyword"]),
            "paraphrase": agg([r for r in rows if r["kind"] == "paraphrase"])}


if __name__ == "__main__":
    main()
