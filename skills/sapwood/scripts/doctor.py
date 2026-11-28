"""`sapwood.py doctor`: check every piece of the install and say what to fix.

Runs the installed hook command itself, the way each agent tool would, so a wrong Python path or a
broken script shows up here instead of silently in a session. Read-only apart from that hook run.
"""
import json
import os
import subprocess
from datetime import timedelta

import _common as c
import links

OK, WARN, FAIL = "ok  ", "warn", "FAIL"


def run_hook(cfg, event, harness, payload):
    try:
        out = subprocess.run("%s hook %s --harness %s" % (cfg["cmd"], event, harness), shell=True,
                             input=json.dumps(payload), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, str(e)
    return out.returncode, out.stdout.strip()


def checks(cfg):
    import install
    import obsidian
    L = c.layout(cfg)
    rows = []
    add = lambda status, what, fix="": rows.append((status, what, fix))  # noqa: E731

    if os.path.isdir(L["notes"]):
        add(OK, "vault notes at %s (%d notes)" % (L["notes"], len(c.note_files(L["notes"]))))
    else:
        add(FAIL, "no notes folder at %s" % L["notes"],
            "if you moved the vault, run: sapwood.py setup --vault <new path> --yes; otherwise run setup again")
    try:
        mem = c.read_text(L["memory_md"])
        status = OK if len(mem) <= cfg["index_chars"] + 200 else WARN
        add(status, "MEMORY.md is %d characters (about %d tokens; budget %d)" % (len(mem), len(mem) // 4, cfg["index_chars"]))
    except FileNotFoundError:
        add(FAIL, "MEMORY.md is missing", "run: sapwood.py maintain")
    state = c.load_state()
    last = c.parse_time(state.get("last_maintain"))
    limit = max(c.cadence_seconds(cfg["cadence"]), 86400) * 2
    if last is None or (c.now_utc() - last).total_seconds() > limit:
        add(WARN, "last tidy: %s" % (state.get("last_maintain") or "never"),
            "no agent session has started lately, or the session-start hook isn't running")
    else:
        add(OK, "last tidy %s (cadence %s)" % (state["last_maintain"], cfg["cadence"]))

    bin_script = os.path.join(c.home(), "bin", "sapwood.py")
    if not os.path.isfile(bin_script):
        add(FAIL, "installed scripts missing in %s" % os.path.dirname(bin_script), "run setup --yes again")
    code, out = run_hook(cfg, "session-start", "codex", {"cwd": os.getcwd()})
    if code == 0 and out.startswith("{"):
        add(OK, "hook command runs: %s" % cfg["cmd"])
    else:
        add(FAIL, "hook command failed (%s): %s" % (code, (out or "")[:200]),
            "the Python path in config.json 'cmd' must work from Git Bash, PowerShell and cmd")

    installed = cfg.get("installed") or {}
    for harness in ("claude-code", "codex", "antigravity", "obsidian"):
        if harness not in installed:
            continue
        pending = [ch for ch in install.ADAPTERS[harness](cfg) if (ch["old"] or "") != ch["new"]]
        if pending:
            add(WARN, "%s config differs from what setup would write (%s)" % (
                harness, ", ".join(os.path.basename(ch["path"]) for ch in pending)),
                "run: sapwood.py setup --yes" + ("" if harness == "obsidian" else " --harness " + harness))
        else:
            add(OK, "%s is connected" % harness)

    week = c.now_utc() - timedelta(days=7)
    seen = {}
    for ev in c.read_uses():
        t = c.parse_time(ev.get("ts"))
        if t and t >= week:
            seen[ev.get("harness")] = seen.get(ev.get("harness"), 0) + 1
    for harness in ("claude-code", "codex", "antigravity"):
        if harness in installed:
            n = seen.get(harness, 0)
            hint = {"codex": "trust Sapwood's hooks once in Codex (/hooks), then use it",
                    "antigravity": "open a chat in Antigravity; if this stays 0, its hooks aren't loading",
                    "claude-code": "start a new Claude Code session"}[harness]
            add(OK if n else WARN, "%s: %d memory events in the last 7 days" % (harness, n), "" if n else hint)

    errors = os.path.join(c.home(), "hook-errors.log")
    if os.path.isfile(errors) and os.path.getsize(errors):
        add(WARN, "hook errors logged in %s" % errors, "read the last entry; hooks never block your agent")
    if os.path.isfile(os.path.join(c.home(), "index.sqlite")):
        add(OK, "search index present")
    else:
        add(WARN, "no search index yet", "run: sapwood.py maintain")
    try:
        import model2vec  # noqa: F401
        if os.environ.get("SAPWOOD_EMBEDDINGS") == "0":
            add(OK, "embeddings off (SAPWOOD_EMBEDDINGS=0); keyword search only")
        else:
            add(OK, "embeddings on (model2vec)")
    except ImportError:
        add(OK, "embeddings off; keyword search only (pip install model2vec to add them)")
    notes = c.load_notes(L["notes"])
    waiting = sum(1 for n in notes if n["trust"] == "quarantined")
    if waiting:
        add(WARN, "%d notes waiting for your review" % waiting, "run: sapwood.py review")
    broken = links.missing(notes, cfg["vault"])
    if broken:
        add(WARN, "%d links point at notes that don't exist: %s" % (
            len(broken), "; ".join("%s -> %s" % b for b in broken[:8]) + ("; ..." if len(broken) > 8 else "")),
            "write those notes, or edit the links (Obsidian draws them as grey nodes)")
    if cfg.get("schedule"):
        import sapwood
        if sapwood.tidy_job_present():
            add(OK, "hourly tidy job is scheduled")
        else:
            add(WARN, "hourly tidy job is missing, so the vault updates only when a session starts",
                "run: sapwood.py setup --yes")
    graph = obsidian.graph_change(cfg)
    if graph and graph[0]["old"] != graph[0]["new"]:
        add(WARN, "Obsidian graph colours are missing or out of date", "run: sapwood.py setup --yes, with Obsidian closed")
    return rows


def run(cfg):
    rows = checks(cfg)
    for status, what, fix in rows:
        print("[%s] %s%s" % (status, what, ("\n       fix: " + fix) if fix else ""))
    fails = sum(1 for r in rows if r[0] == FAIL)
    print("\nsapwood: %d checks, %d to fix, %d warnings." % (len(rows), fails, sum(1 for r in rows if r[0] == WARN)))
    return 1 if fails else 0
