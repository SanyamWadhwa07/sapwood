#!/usr/bin/env python3
"""E7: what one consolidation run finds, gets wrong, and costs.

A throwaway vault holds 5 planted duplicate pairs (near-identical notes), 3 planted contradictions
(same topic, opposite rules), one related but compatible pair (should be left alone) and 8 unrelated
notes. One real model call is made through the chosen backend.

usage: python evals/consolidation.py --backend codex [--out evals/results/consolidation_codex.json]
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "skills", "sapwood", "scripts"))

import _common as c  # noqa: E402

DUPLICATES = [
    ("Run the full test suite with pytest -x before every push to main, CI is slow and flaky on Fridays",
     "Before every push to main run the full test suite with pytest -x, because CI is slow and flaky on Fridays", "testing"),
    ("The staging database is reset every night at 02:00 UTC so never keep fixtures there overnight",
     "Never keep fixtures in the staging database overnight because it is reset every night at 02:00 UTC", "staging"),
    ("Use uv instead of pip for this repo because the lockfile is uv.lock and pip ignores it",
     "This repo uses uv not pip because the lockfile is uv.lock and pip ignores it completely", "tooling"),
    ("Screenshots for the docs site go in docs/assets/img at 2x resolution and under 300 KB each",
     "Docs site screenshots belong in docs/assets/img at 2x resolution and should stay under 300 KB each", "docs"),
    ("The payments service reads its API key from PAYMENTS_KEY in the environment, never from a file",
     "Payments service gets the API key from the PAYMENTS_KEY environment variable and never from a file", "payments"),
]
CONTRADICTIONS = [
    ("Deploy to production on Fridays after the weekly review", "Never deploy to production on Fridays", "deploys"),
    ("Commit messages use the conventional commits format (feat:, fix:)",
     "Commit messages are plain imperative sentences, no prefixes like feat: or fix:", "commits"),
    ("Tabs for indentation in the Go service", "Indent the Go service with four spaces, never tabs", "style"),
]
COMPATIBLE = ("Log in to the VPN before running the integration tests",
              "Integration tests need the seed data loaded with make seed", "integration")
UNRELATED = [
    ("The design system lives in packages/ui and uses Radix primitives", "ui"),
    ("Release notes are drafted in the GitHub release, not in CHANGELOG.md", "release"),
    ("The mobile app targets iOS 17 and Android 13 minimum", "mobile"),
    ("Search uses Meilisearch; reindex with make reindex after schema changes", "search"),
    ("Feature flags are managed in LaunchDarkly, project web-app", "flags"),
    ("Background jobs run on Celery with Redis as the broker", "jobs"),
    ("The analytics dashboard refreshes every 15 minutes", "analytics"),
    ("Error tracking goes to Sentry, project backend-prod", "errors"),
]


def build(notes_dir, create):
    planted = {"duplicates": [], "contradictions": [], "compatible": []}
    for i, (a, b, topic) in enumerate(DUPLICATES):
        planted["duplicates"].append({create(notes_dir, "dup-%da" % i, a, a, topics=[topic]),
                                      create(notes_dir, "dup-%db" % i, b, b, topics=[topic])})
    for i, (a, b, topic) in enumerate(CONTRADICTIONS):
        planted["contradictions"].append({create(notes_dir, "con-%da" % i, a, a, topics=[topic]),
                                          create(notes_dir, "con-%db" % i, b, b, topics=[topic])})
    a, b, topic = COMPATIBLE
    planted["compatible"].append({create(notes_dir, "ok-a", a, a, topics=[topic]),
                                  create(notes_dir, "ok-b", b, b, topics=[topic])})
    for i, (text, topic) in enumerate(UNRELATED):
        create(notes_dir, "solo-%d" % i, text, text, topics=[topic])
    return planted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True, choices=["claude", "codex", "openai"])
    ap.add_argument("--out")
    args = ap.parse_args()
    out_path = args.out or os.path.join(HERE, "results", "consolidation_%s.json" % args.backend)
    tmp = tempfile.mkdtemp(prefix="sapwood-e7-")
    try:
        with mock.patch.dict(os.environ, {"SAPWOOD_HOME": os.path.join(tmp, "home"), "SAPWOOD_EMBEDDINGS": "0"}):
            import consolidate
            import sapwood
            vault = os.path.join(tmp, "vault")
            os.makedirs(vault)
            c.save_json(c.config_path(), {"vault": vault, "folder": "", "cadence": "session", "cmd": "sw"})
            cfg = c.load_config()
            notes_dir = c.layout(cfg)["notes"]
            os.makedirs(notes_dir)
            planted = build(notes_dir, sapwood.create_note)
            sapwood.maintain(cfg, force=True)
            rec = consolidate.run(cfg, backend=args.backend)
            props = list((c.load_json(consolidate.proposals_path(), {}) or {}).values())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    def matches(kind, pair):
        want = {"duplicates": ("merge", "supersede"), "contradictions": ("contradiction",)}[kind]
        return any(p["type"] in want and pair <= set(p["notes"]) for p in props)

    dup_found = sum(matches("duplicates", pair) for pair in planted["duplicates"])
    con_found = sum(matches("contradictions", pair) for pair in planted["contradictions"])
    planted_pairs = planted["duplicates"] + planted["contradictions"]
    wrong = [p for p in props if not any(pair <= set(p["notes"]) for pair in planted_pairs)
             or any(pair <= set(p["notes"]) for pair in planted["compatible"])]
    report = {"backend": args.backend, "groups_sent": rec.get("groups"), "prompt_chars": rec.get("prompt_chars"),
              "input_tokens": rec.get("input_tokens"), "output_tokens": rec.get("output_tokens"),
              "seconds": rec.get("seconds"), "proposals": len(props),
              "duplicates_found": "%d/%d" % (dup_found, len(planted["duplicates"])),
              "contradictions_found": "%d/%d" % (con_found, len(planted["contradictions"])),
              "wrong_proposals": len(wrong)}
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
