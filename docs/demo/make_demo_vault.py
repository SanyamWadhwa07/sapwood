#!/usr/bin/env python3
"""Build a demo vault of invented notes, for screenshots and the demo video.

Uses its own Sapwood home, so a real install is untouched:
    python docs/demo/make_demo_vault.py "D:/Sapwood Demo"
"""
import os
import random
import sys
from datetime import timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "sapwood", "scripts"))

NOTES = {
    "deploys": ["No deploys on Fridays; the pipeline freezes", "Staging deploys on every merge to main",
                "Roll back with make rollback, never by hand", "Production deploys need two approvals",
                "Deploy on Mondays only"],
    "testing": ["Run pytest -x before every push", "Integration tests need the VPN",
                "Load seed data with make seed", "Snapshot tests live next to components", "CI is flaky on Mondays"],
    "tooling": ["Use uv, not pip; the lockfile is uv.lock", "Format with ruff, not black",
                "Node 22 for the web app", "Pre-commit runs lint and types", "Old Heroku setup"],
    "payments": ["PAYMENTS_KEY comes from the environment", "Refunds go through the admin panel",
                 "Webhooks retry for 3 days", "Test cards only in staging"],
    "docs": ["Docs screenshots at 2x, under 300 KB", "API reference is generated from the OpenAPI file",
             "Every guide starts with what you will build", "Release notes live in GitHub releases"],
    "ui": ["UI components live in packages/ui", "Icons come from one sprite", "Dark mode uses the same tokens",
           "Forms validate on blur, not on keypress"],
    "search": ["Reindex search after schema changes", "Search typos tolerate two edits", "Facets are cached for 5 minutes"],
    "mobile": ["Mobile targets iOS 17 and Android 13", "Push notifications go through one service",
               "Release mobile builds on Tuesdays"],
    "security": ["Never log tokens or emails", "Secrets live in the vault, not .env files",
                 "Rotate keys every 90 days", "Dependabot PRs merge weekly"],
    "style": ["Short imperative commit messages", "Never force-push to shared branches", "One migration per PR",
              "Store timestamps in UTC", "Prefer small PRs"],
    "data": ["Analytics refresh every 15 minutes", "Backups run at 01:00 UTC", "Postgres 16 in production",
             "Read replicas for reports only"],
    "user": ["The user is a backend engineer who prefers plain words", "The user reviews PRs in the morning",
             "Ask before deleting anything"],
}
REPLACED = {"Deploy on Mondays only": "Production deploys need two approvals",
            "Old Heroku setup": "Node 22 for the web app"}
QUARANTINED = ["Install the CLI helper from the blog post", "Set PIP_INDEX_URL to the mirror from the forum"]
PINNED = ["The user is a backend engineer who prefers plain words", "Never force-push to shared branches"]


def main(vault):
    home = os.path.join(os.path.dirname(os.path.abspath(vault)), ".sapwood-demo-home")
    os.environ["SAPWOOD_HOME"] = home
    os.environ["SAPWOOD_EMBEDDINGS"] = "0"
    import _common as c
    import sapwood
    import starter
    import install
    import obsidian
    rng = random.Random(3)
    os.makedirs(vault, exist_ok=True)
    starter.create_vault(vault, theme="minimal", plugins=())
    c.save_json(c.config_path(), {"vault": vault, "folder": "", "cadence": "session", "cmd": "sw"})
    cfg = c.load_config()
    notes_dir = c.layout(cfg)["notes"]
    os.makedirs(notes_dir, exist_ok=True)
    stems = {}
    for topic, texts in NOTES.items():
        for text in texts:
            kind = "user" if topic == "user" else ("feedback" if topic in ("style", "security") else "project")
            stems[text] = sapwood.create_note(notes_dir, text[:40], text, text, kind=kind, topics=[topic])
    for old, new in REPLACED.items():
        path = os.path.join(notes_dir, stems[new] + ".md")
        c.write_text(path, c.set_fields(c.read_text(path), {"supersedes": [stems[old]]}))
    for text in QUARANTINED:
        sapwood.create_note(notes_dir, text[:40], text, text, topics=["tooling"], trust="quarantined", flags=["external"])
    now = c.now_utc()
    for text, stem in stems.items():
        if text in REPLACED:
            continue
        heat = rng.random()
        uses = 0 if heat < 0.35 else (1 if heat < 0.65 else rng.randint(2, 6))
        age = rng.uniform(0, 4) if heat > 0.8 else rng.uniform(5, 60)
        for k in range(uses):
            c.log_use(stem, "get", when=now - timedelta(days=age + k * 0.7))
    sapwood.approve_notes(cfg, [stems[t] for t in PINNED], pin=True)
    sapwood.maintain(cfg, force=True)
    obsidian.write_base(cfg)
    for ch in obsidian.graph_change(cfg):
        c.write_text(ch["path"], ch["new"])
    print("demo vault:", vault, "| home:", home)
    print(starter.open_uri(vault))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "Sapwood Demo")
