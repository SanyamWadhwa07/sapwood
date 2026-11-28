"""Import existing Claude Code auto memory into the vault, and replay past use from transcripts.

Originals are never changed. Each memory file is copied into Sapwood's notes folder with Sapwood's
keys added; exact duplicates (same body) are skipped. Reads and writes of memory files found in
past session transcripts are replayed into the access log with their original timestamps, so tiers
reflect how memory was actually used instead of starting everyone cold.
"""
import json
import os
import re
from datetime import datetime

import _common as c

TOOLS = {"Read": "read", "Write": "write", "Edit": "write", "MultiEdit": "write"}


def claude_bases():
    bases, seen = [], set()
    for b in (os.environ.get("CLAUDE_CONFIG_DIR"), os.path.join(os.path.expanduser("~"), ".claude")):
        if not b:
            continue
        projects = os.path.join(b, "projects")
        real = os.path.normcase(os.path.realpath(projects))
        if os.path.isdir(projects) and real not in seen:
            seen.add(real)
            bases.append(projects)
    return bases


def project_dirs():
    """Every Claude Code project folder, once each (the config dir may link to ~/.claude)."""
    out, seen = [], set()
    for projects in claude_bases():
        for name in sorted(os.listdir(projects)):
            full = os.path.join(projects, name)
            real = os.path.normcase(os.path.realpath(full))
            if os.path.isdir(full) and real not in seen:
                seen.add(real)
                out.append(full)
    return out


def project_cwd(project_dir):
    """The folder a project's sessions ran in, read from its transcripts."""
    for name in sorted(os.listdir(project_dir)):
        if not name.endswith(".jsonl"):
            continue
        with open(os.path.join(project_dir, name), encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh):
                if i > 50:
                    break
                m = re.search(r'"cwd"\s*:\s*"((?:[^"\\]|\\.)*)"', line)
                if m:
                    return json.loads('"%s"' % m.group(1))
    return None


def _norm(path):
    return os.path.normcase(os.path.realpath(path))


def plan(cfg):
    """What an import would do, without writing anything."""
    notes_dir = c.layout(cfg)["notes"]
    home = _norm(os.path.expanduser("~"))
    existing = {}
    for n in c.load_notes(notes_dir):
        existing[c.content_hash(n["body"].strip())] = n["stem"]
        src = n["meta"].get("imported_from")
        if src:
            existing[_norm(src)] = n["stem"]
    items, dupes, taken = [], 0, set()
    for pdir in project_dirs():
        mdir = os.path.join(pdir, "memory")
        if not os.path.isdir(mdir):
            continue
        cwd = project_cwd(pdir)
        for path in c.note_files(mdir):
            note = c.load_note(path)
            h = c.content_hash(note["body"].strip())
            if not note["body"].strip():
                continue
            if h in existing or _norm(path) in existing:
                existing.setdefault(_norm(path), existing.get(h) or existing.get(_norm(path)))
                dupes += 1
                continue
            stem = note["stem"]
            base, i = stem, 2
            while stem.lower() in taken or os.path.exists(os.path.join(notes_dir, stem + ".md")):
                stem, i = "%s-%d" % (base, i), i + 1
            taken.add(stem.lower())
            existing[h] = stem
            existing[_norm(path)] = stem
            global_note = note["kind"] in ("user", "feedback") or not cwd or _norm(cwd) == home
            items.append({"src": path, "stem": stem, "note": note,
                          "scope": None if global_note else c.posix(cwd), "project": os.path.basename(pdir)})
    return items, dupes, existing


def note_with_keys(item):
    note = item["note"]
    created = c.parse_time(note["created"]) or datetime.fromtimestamp(os.path.getmtime(item["src"]))
    fields = {"tier": "cold", "trust": "agent", "source": "claude-code import",
              "imported_from": c.posix(item["src"]), "created": created.strftime("%Y-%m-%d")}
    if item["scope"]:
        fields["scope"] = item["scope"]
    if str(note["name"]) != item["stem"] and "aliases" not in note["meta"]:
        fields["aliases"] = [str(note["name"])]
    return c.set_fields(note["text"], fields)


def history(path_to_stem):
    """Replay memory-file reads and writes from Claude Code transcripts. Returns [(stem, op, ts)]."""
    events, seen = [], set()
    for pdir in project_dirs():
        for name in os.listdir(pdir):
            if not name.endswith(".jsonl"):
                continue
            with open(os.path.join(pdir, name), encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if "memory" not in line or '"tool_use"' not in line:
                        continue
                    try:
                        o = json.loads(line)
                    except ValueError:
                        continue
                    ts = o.get("timestamp")
                    msg = o.get("message") or {}
                    if not ts or not isinstance(msg.get("content"), list):
                        continue
                    for b in msg["content"]:
                        if not isinstance(b, dict) or b.get("type") != "tool_use" or b.get("name") not in TOOLS:
                            continue
                        fp = (b.get("input") or {}).get("file_path")
                        if not fp or b.get("id") in seen:
                            continue
                        stem = path_to_stem.get(_norm(fp))
                        if stem:
                            seen.add(b.get("id"))
                            events.append((stem, TOOLS[b["name"]], ts))
    events.sort(key=lambda e: e[2])
    return events


def run(cfg, apply=False, replay=True):
    notes_dir = c.layout(cfg)["notes"]
    items, dupes, mapping = plan(cfg)
    by_project = {}
    for it in items:
        by_project[it["project"]] = by_project.get(it["project"], 0) + 1
    path_to_stem = {k: v for k, v in mapping.items() if os.sep in k or "/" in k}
    events = history(path_to_stem) if replay else []
    print("sapwood: %d memory files to import, %d duplicates skipped, from %d projects."
          % (len(items), dupes, len(by_project)))
    for proj, n in sorted(by_project.items(), key=lambda kv: -kv[1])[:10]:
        print("  %4d  %s" % (n, proj))
    if replay:
        print("sapwood: %d past reads and writes of memory files found in transcripts." % len(events))
    if not apply:
        print("sapwood: nothing written. Re-run with --yes to import (originals are not touched).")
        return {"items": len(items), "dupes": dupes, "events": len(events)}
    os.makedirs(notes_dir, exist_ok=True)
    for it in items:
        c.write_text(os.path.join(notes_dir, it["stem"] + ".md"), note_with_keys(it))
    state = c.load_state()
    done = set(state.get("replayed", []))
    fresh = [e for e in events if "%s|%s|%s" % e not in done]
    for stem, op, ts in fresh:
        c.log_use(stem, op, harness="claude-code-history", when=c.parse_time(ts))
    state["replayed"] = sorted(done | {"%s|%s|%s" % e for e in fresh})
    c.save_state(state)
    import sapwood
    res = sapwood.maintain(cfg, force=True)
    print("sapwood: imported %d notes and replayed %d events." % (len(items), len(fresh)))
    return {"items": len(items), "dupes": dupes, "events": len(fresh), "maintain": res}
