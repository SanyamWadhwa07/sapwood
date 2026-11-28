#!/usr/bin/env python3
"""E3: which policy keeps the right notes in the always-loaded index?

Replays a trace of note uses in time order. Every `cadence` hours the policy picks the notes that
go in the index from the uses seen so far; each later use is a hit if its note was already in the
index (the agent saw it without searching), a miss otherwise. A note's first-ever use can never be
a hit, so hit rates are reported over repeat uses.

Policies:
  decayed-lfu  Sapwood: sum of 0.5 ** (age_days / half_life) over past uses, top K
  lru          the K most recently used notes
  lfu          the K most used notes, all time
  age-7d       every note used in the last 7 days (smixs/agent-memory-skill's "active" tier)
  age-24h      every note used in the last 24 hours (memory-tiers' promotion rule)
  random       K notes picked at random from those ever used

Traces:
  real       memory-file reads and writes replayed from this machine's Claude Code transcripts
             (the "claude-code-history" events in ~/.sapwood/access.jsonl); aggregates only
  synthetic  300 notes, Zipf-distributed use, the popular set shifting every 14 days, 90 days

usage: python evals/policy_replay.py [--out evals/results/policy_replay.json]
"""
import argparse
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "skills", "sapwood", "scripts"))

import _common as c  # noqa: E402

HALF_LIFE = 7.0


def real_trace():
    return sorted((c.parse_time(e["ts"]), e["note"]) for e in c.read_uses() if e.get("harness") == "claude-code-history")


def synthetic_trace(seed=7, notes=300, days=90, per_day=35, shift_days=14, zipf_s=1.1):
    rng = random.Random(seed)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    weights = [1.0 / (r + 1) ** zipf_s for r in range(notes)]
    order = list(range(notes))
    trace = []
    for day in range(days):
        if day % shift_days == 0:
            rng.shuffle(order)
        for _ in range(per_day):
            rank = rng.choices(range(notes), weights=weights)[0]
            t = start + timedelta(days=day, seconds=rng.randint(0, 86399))
            trace.append((t, "note-%03d" % order[rank]))
    return sorted(trace)


def choose(policy, history, now, k, rng):
    if not history:
        return set()
    if policy == "decayed-lfu":
        score = {}
        for t, n in history:
            score[n] = score.get(n, 0.0) + 0.5 ** ((now - t).total_seconds() / 86400.0 / HALF_LIFE)
        return set(sorted(score, key=lambda n: -score[n])[:k])
    if policy == "lru":
        last = {}
        for t, n in history:
            last[n] = t
        return set(sorted(last, key=lambda n: last[n], reverse=True)[:k])
    if policy == "lfu":
        count = {}
        for _, n in history:
            count[n] = count.get(n, 0) + 1
        return set(sorted(count, key=lambda n: -count[n])[:k])
    if policy in ("age-7d", "age-24h"):
        window = timedelta(days=7) if policy == "age-7d" else timedelta(hours=24)
        return {n for t, n in history if now - t <= window}
    if policy == "random":
        seen = sorted({n for _, n in history})
        return set(rng.sample(seen, min(k, len(seen))))
    raise ValueError(policy)


def replay(trace, policy, k, cadence_hours=8, seed=1):
    rng = random.Random(seed)
    cadence = timedelta(hours=cadence_hours)
    hot, next_refresh, seen = set(), None, set()
    hits = repeats = 0
    sizes = []
    for i, (t, note) in enumerate(trace):
        if next_refresh is None or t >= next_refresh:
            hot = choose(policy, trace[:i], t, k, rng)
            sizes.append(len(hot))
            next_refresh = t + cadence
        if note in seen:
            repeats += 1
            hits += note in hot
        seen.add(note)
    return {"hit_rate": round(hits / repeats, 3) if repeats else None, "repeat_uses": repeats,
            "mean_index_size": round(sum(sizes) / len(sizes), 1) if sizes else 0}


POLICIES = ("decayed-lfu", "lru", "lfu", "age-7d", "age-24h", "random")


def run(trace, budgets):
    out = {"uses": len(trace), "notes": len({n for _, n in trace})}
    if trace:
        out["days"] = round((trace[-1][0] - trace[0][0]).total_seconds() / 86400.0, 1)
    for k in budgets:
        out["K=%d" % k] = {p: replay(trace, p, k) for p in POLICIES if not p.startswith("age")}
    out["age rules (no budget)"] = {p: replay(trace, p, 0) for p in POLICIES if p.startswith("age")}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "results", "policy_replay.json"))
    args = ap.parse_args()
    result = {"real": run(real_trace(), (5, 10, 16)), "synthetic": run(synthetic_trace(), (5, 10, 16, 30))}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
